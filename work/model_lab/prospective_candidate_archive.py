"""Archive or restore a research candidate without changing production forecasts."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from work.model_lab.prospective_candidate import run
from work.model_lab.s3_evidence_archive import sha256, validate_location


def validate_identity(run_id, attempt, kind):
    if (not re.fullmatch(r"[0-9]+", run_id) or not re.fullmatch(r"[0-9]+", attempt) or
            kind not in ("manual", "diagnostic", "machine")):
        raise ValueError("Invalid candidate archive identity")


def archive(forecast_dir, source_dir, forecast_hash, bucket, endpoint, region, run_id, attempt, kind,
            execute=subprocess.run):
    validate_location(bucket, endpoint, region)
    validate_identity(run_id, attempt, kind)
    candidate = run(forecast_dir, source_dir, forecast_hash, datetime.now(timezone.utc))
    data = (json.dumps(candidate, indent=2, allow_nan=False) + "\n").encode()
    prefix = f"prospective-candidate-evidence/{kind}/{run_id}-{attempt}/"
    manifest = {
        "schema_version": 1, "kind": kind, "run_id": run_id, "attempt": attempt,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "candidate_sha256": hashlib.sha256(data).hexdigest(),
        "candidate_bytes": len(data),
        "forecast_manifest_sha256": forecast_hash,
        "limitations": [
            "The runner time and hashes do not independently prove preregistration before a draw.",
            "This research candidate is not approved for production.",
        ],
    }
    manifest_data = (json.dumps(manifest, indent=2, allow_nan=False) + "\n").encode()
    common = ["--endpoint-url", endpoint, "--region", region, "--no-cli-pager"]
    with tempfile.TemporaryDirectory(prefix="drawsight-candidate-archive-") as temp:
        upload, download = Path(temp) / "upload", Path(temp) / "download"
        for name, content in (("candidate.json", data), ("manifest.json", manifest_data)):
            upload.write_bytes(content)
            expected = hashlib.sha256(content).hexdigest()
            execute(["aws", "s3api", "put-object", "--bucket", bucket, "--key", prefix + name,
                     "--body", str(upload), "--if-none-match", "*", "--metadata", f"sha256={expected}",
                     *common], check=True, capture_output=True, text=True)
            execute(["aws", "s3api", "get-object", "--bucket", bucket, "--key", prefix + name,
                     *common, str(download)], check=True, capture_output=True, text=True)
            if sha256(download) != expected:
                raise ValueError(f"Candidate archive failed read-back verification: {name}")
            download.unlink()
    return {"prefix": prefix, "manifest_sha256": hashlib.sha256(manifest_data).hexdigest(),
            "candidate_sha256": hashlib.sha256(data).hexdigest(), "categories": len(candidate["categories"])}


def restore(destination, bucket, endpoint, region, run_id, attempt, kind, expected_hash, execute=subprocess.run):
    validate_location(bucket, endpoint, region)
    validate_identity(run_id, attempt, kind)
    if not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
        raise ValueError("Invalid candidate manifest hash")
    destination = Path(destination)
    if destination.exists() or destination.is_symlink() or not destination.parent.is_dir():
        raise ValueError("Restore destination must be new with an existing parent")
    prefix = f"prospective-candidate-evidence/{kind}/{run_id}-{attempt}/"
    common = ["--endpoint-url", endpoint, "--region", region, "--no-cli-pager"]
    with tempfile.TemporaryDirectory(prefix=".drawsight-candidate-restore-", dir=destination.parent) as temp:
        snapshot = Path(temp) / "snapshot"
        snapshot.mkdir()

        def download(name):
            path = snapshot / name
            execute(["aws", "s3api", "get-object", "--bucket", bucket, "--key", prefix + name,
                     *common, str(path)], check=True, capture_output=True, text=True)
            return path

        manifest_path = download("manifest.json")
        if sha256(manifest_path) != expected_hash:
            raise ValueError("Candidate manifest hash mismatch")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        digest, size = manifest.get("candidate_sha256"), manifest.get("candidate_bytes")
        if (manifest.get("schema_version") != 1 or manifest.get("kind") != kind or
                manifest.get("run_id") != run_id or manifest.get("attempt") != attempt or
                not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest) or
                isinstance(size, bool) or not isinstance(size, int) or size <= 0):
            raise ValueError("Invalid candidate manifest")
        candidate_path = download("candidate.json")
        if candidate_path.stat().st_size != size or sha256(candidate_path) != digest:
            raise ValueError("Candidate archive hash or size mismatch")
        candidate = json.loads(candidate_path.read_text(encoding="utf-8"))
        if candidate.get("forecast_archive", {}).get("manifest_sha256") != manifest.get("forecast_manifest_sha256"):
            raise ValueError("Candidate forecast archive link mismatch")
        if destination.exists() or destination.is_symlink():
            raise ValueError("Restore destination already exists")
        os.rename(snapshot, destination)
    return {"destination": str(destination), "candidate_sha256": digest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--kind", choices=("manual", "diagnostic", "machine"), required=True)
    parser.add_argument("--forecast-dir", type=Path)
    parser.add_argument("--source-dir", type=Path)
    parser.add_argument("--forecast-manifest-sha256")
    parser.add_argument("--restore-dir", type=Path)
    parser.add_argument("--manifest-sha256")
    args = parser.parse_args()
    restoring = bool(args.restore_dir)
    if restoring:
        if not args.manifest_sha256 or args.forecast_dir or args.source_dir or args.forecast_manifest_sha256:
            parser.error("--restore-dir requires --manifest-sha256 and no forecast inputs")
    elif not args.forecast_dir or not args.source_dir or not args.forecast_manifest_sha256 or args.manifest_sha256:
        parser.error("archiving requires --forecast-dir, --source-dir and --forecast-manifest-sha256")
    for name in ("SOURCE_ARCHIVE_BUCKET", "SOURCE_ARCHIVE_ENDPOINT", "SOURCE_ARCHIVE_REGION",
                 "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        if not os.environ.get(name):
            parser.error(f"{name} must be configured")
    location = (os.environ["SOURCE_ARCHIVE_BUCKET"], os.environ["SOURCE_ARCHIVE_ENDPOINT"],
                os.environ["SOURCE_ARCHIVE_REGION"])
    if restoring:
        result = restore(args.restore_dir, *location, args.run_id, args.attempt, args.kind, args.manifest_sha256)
    else:
        result = archive(args.forecast_dir, args.source_dir, args.forecast_manifest_sha256, *location,
                         args.run_id, args.attempt, args.kind)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
