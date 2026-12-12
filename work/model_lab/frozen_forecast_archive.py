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


def archive(root, bucket, endpoint, region, run_id, attempt, revision, execute=subprocess.run, kind="machine"):
    validate_location(bucket, endpoint, region)
    if not run_id.isascii() or not run_id.isdigit() or not attempt.isascii() or not attempt.isdigit():
        raise ValueError("Invalid archive run identity")
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", revision):
        raise ValueError("Invalid source revision")
    if kind not in ("machine", "diagnostic"):
        raise ValueError("Invalid forecast archive kind")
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--kind", choices=("machine", "diagnostic"), default="machine")
    args = parser.parse_args()
    for name in ("SOURCE_ARCHIVE_BUCKET", "SOURCE_ARCHIVE_ENDPOINT", "SOURCE_ARCHIVE_REGION",
                 "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        if not os.environ.get(name):
            parser.error(f"{name} must be configured")
    result = archive(args.root, os.environ["SOURCE_ARCHIVE_BUCKET"], os.environ["SOURCE_ARCHIVE_ENDPOINT"],
                     os.environ["SOURCE_ARCHIVE_REGION"], args.run_id, args.attempt, args.revision, kind=args.kind)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
