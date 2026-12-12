"""Preserve machine forecast inputs for later, independent evaluation.

These snapshots do not themselves prove publication time or authorize promotion.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from work.model_lab.s3_evidence_archive import sha256, validate_location


FILES = (
    "work/pipeline/model_weight_proposal.json",
    "work/pipeline/approved_model_weights.json",
    "work/sandbox/data/scenarios_final_current.json",
    "work/ee_model/live/hc_latest.json",
    "work/ee_model/live/config.json",
    "work/ee_model/live/forecast_history.jsonl",
    "work/ee_model/data/ircc_rounds.csv",
    "site/data/forecasts.json",
)


def validate_identity(run_id, attempt, kind):
    if not run_id.isascii() or not run_id.isdigit() or not attempt.isascii() or not attempt.isdigit():
        raise ValueError("Invalid archive run identity")
    if kind not in ("machine", "diagnostic"):
        raise ValueError("Invalid forecast archive kind")


def archive(root, bucket, endpoint, region, run_id, attempt, revision, execute=subprocess.run, kind="machine",
            official_receipt=None):
    validate_location(bucket, endpoint, region)
    validate_identity(run_id, attempt, kind)
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", revision):
        raise ValueError("Invalid source revision")
    official_manifest_sha256 = None
    if official_receipt is not None:
        expected_prefix = f"official-source-evidence/machine/{run_id}-{attempt}/"
        if not isinstance(official_receipt, dict):
            raise ValueError("Invalid official evidence receipt")
        official_manifest_sha256 = official_receipt.get("manifest_sha256")
        if (kind != "machine" or official_receipt.get("prefix") != expected_prefix or
                not isinstance(official_manifest_sha256, str) or
                not re.fullmatch(r"[0-9a-f]{64}", official_manifest_sha256)):
            raise ValueError("Invalid official evidence receipt")
    root = root.resolve()
    content = {}
    for name in FILES:
        path = root / name
        part = path
        while part != root:
            if part.is_symlink():
                raise ValueError(f"Forecast input contains a symbolic link: {name}")
            part = part.parent
        data = path.read_bytes()
        if not data:
            raise ValueError(f"Forecast input is empty: {name}")
        content[name] = data

    prefix = f"prospective-forecast-evidence/{kind}/{run_id}-{attempt}"
    manifest = {
        "schema_version": 1,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "source_revision": revision,
        "run_id": run_id,
        "attempt": attempt,
        "official_evidence_prefix": f"official-source-evidence/machine/{run_id}-{attempt}/" if kind == "machine" else None,
        "official_evidence_manifest_sha256": official_manifest_sha256,
        "files": [
            {"path": name, "bytes": len(content[name]), "sha256": hashlib.sha256(content[name]).hexdigest()}
            for name in FILES
        ],
        "limitations": [
            "The runner time and stored hashes are not independent proof of when a forecast or source was published.",
            "These inputs alone do not validate model performance or authorize production promotion.",
        ],
    }
    manifest_bytes = (json.dumps(manifest, indent=2, allow_nan=False) + "\n").encode()
    common = ["--endpoint-url", endpoint, "--region", region, "--no-cli-pager"]
    with tempfile.TemporaryDirectory(prefix="drawsight-frozen-forecast-") as temp:
        temp = Path(temp)
        upload, download = temp / "upload", temp / "download"
        for name, data in [*content.items(), ("manifest.json", manifest_bytes)]:
            upload.write_bytes(data)
            expected = hashlib.sha256(data).hexdigest()
            key = f"{prefix}/{name}"
            execute(["aws", "s3api", "put-object", "--bucket", bucket, "--key", key,
                     "--body", str(upload), "--if-none-match", "*", "--metadata", f"sha256={expected}",
                     *common], check=True, capture_output=True, text=True)
            execute(["aws", "s3api", "get-object", "--bucket", bucket, "--key", key,
                     *common, str(download)], check=True, capture_output=True, text=True)
            if sha256(download) != expected:
                raise ValueError(f"Forecast evidence failed read-back verification: {key}")
            download.unlink()
    return {"prefix": prefix + "/", "files_verified": len(content), "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest()}


def restore(destination, bucket, endpoint, region, run_id, attempt, manifest_sha256,
            execute=subprocess.run, kind="machine"):
    validate_location(bucket, endpoint, region)
    validate_identity(run_id, attempt, kind)
    if not re.fullmatch(r"[0-9a-f]{64}", manifest_sha256):
        raise ValueError("Invalid expected manifest hash")
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError("Restore destination already exists")
    if not destination.parent.is_dir():
        raise ValueError("Restore parent directory does not exist")
    prefix = f"prospective-forecast-evidence/{kind}/{run_id}-{attempt}"
    common = ["--endpoint-url", endpoint, "--region", region, "--no-cli-pager"]
    with tempfile.TemporaryDirectory(prefix=".drawsight-forecast-restore-", dir=destination.parent) as temp:
        snapshot = Path(temp) / "snapshot"
        snapshot.mkdir()

        def download(key, path):
            execute(["aws", "s3api", "get-object", "--bucket", bucket, "--key", key,
                     *common, str(path)], check=True, capture_output=True, text=True)

        manifest_path = snapshot / "manifest.json"
        download(f"{prefix}/manifest.json", manifest_path)
        if sha256(manifest_path) != manifest_sha256:
            raise ValueError("Forecast manifest hash mismatch")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entries = manifest.get("files")
        if (manifest.get("schema_version") != 1 or manifest.get("run_id") != run_id or
                manifest.get("attempt") != attempt or not isinstance(entries, list) or
                len(entries) != len(FILES) or
                any(not isinstance(e, dict) or not isinstance(e.get("path"), str) for e in entries) or
                {e["path"] for e in entries} != set(FILES) or
                not isinstance(manifest.get("source_revision"), str) or
                not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", manifest.get("source_revision", ""))):
            raise ValueError("Forecast manifest identity or file list is invalid")
        for entry in entries:
            digest = entry.get("sha256")
            size = entry.get("bytes")
            if (not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest) or
                    isinstance(size, bool) or not isinstance(size, int) or size <= 0):
                raise ValueError(f"Invalid forecast manifest entry: {entry['path']}")
            path = snapshot / entry["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            download(f"{prefix}/{entry['path']}", path)
            if path.stat().st_size != size or sha256(path) != digest:
                raise ValueError(f"Forecast evidence hash or size mismatch: {entry['path']}")
        if destination.exists() or destination.is_symlink():
            raise ValueError("Restore destination already exists")
        os.rename(snapshot, destination)
    return {"files_verified": len(entries), "destination": str(destination)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--revision")
    parser.add_argument("--kind", choices=("machine", "diagnostic"), default="machine")
    parser.add_argument("--restore-dir", type=Path)
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--official-receipt", type=Path)
    args = parser.parse_args()
    if bool(args.restore_dir) != bool(args.manifest_sha256):
        parser.error("--restore-dir and --manifest-sha256 must be supplied together")
    if args.restore_dir and args.official_receipt:
        parser.error("--official-receipt is only valid when archiving")
    if not args.restore_dir and not args.revision:
        parser.error("--revision is required when archiving")
    for name in ("SOURCE_ARCHIVE_BUCKET", "SOURCE_ARCHIVE_ENDPOINT", "SOURCE_ARCHIVE_REGION",
                 "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        if not os.environ.get(name):
            parser.error(f"{name} must be configured")
    if args.restore_dir:
        result = restore(args.restore_dir, os.environ["SOURCE_ARCHIVE_BUCKET"], os.environ["SOURCE_ARCHIVE_ENDPOINT"],
                         os.environ["SOURCE_ARCHIVE_REGION"], args.run_id, args.attempt, args.manifest_sha256,
                         kind=args.kind)
    else:
        result = archive(args.root, os.environ["SOURCE_ARCHIVE_BUCKET"], os.environ["SOURCE_ARCHIVE_ENDPOINT"],
                         os.environ["SOURCE_ARCHIVE_REGION"], args.run_id, args.attempt, args.revision, kind=args.kind,
                         official_receipt=json.loads(args.official_receipt.read_text(encoding="utf-8"))
                         if args.official_receipt else None)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
