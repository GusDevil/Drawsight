"""Verify and archive official-source evidence to a private S3-compatible bucket."""

import argparse
import hashlib
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from work.model_lab.source_evidence_import import import_evidence


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_location(bucket, endpoint, region):
    parsed = urlsplit(endpoint)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Archive endpoint must be an HTTPS URL without credentials, query or fragment")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", bucket) or ".." in bucket:
        raise ValueError("Invalid archive bucket name")
    if not re.fullmatch(r"[A-Za-z0-9-]+", region):
        raise ValueError("Invalid archive region")


def archive(source_dir, bucket, endpoint, region, run_id, attempt, kind, execute=subprocess.run):
    if source_dir.is_symlink():
        raise ValueError("Evidence directory is a symbolic link")
    source_dir = source_dir.resolve()
    validate_location(bucket, endpoint, region)
    if not run_id.isdigit() or not attempt.isdigit() or kind not in ("machine", "research"):
        raise ValueError("Invalid archive run identity")
    for folder in ("observations", "snapshots"):
        if (source_dir / folder).is_symlink():
            raise ValueError(f"Evidence folder is a symbolic link: {folder}")
    for folder in ("observations", "snapshots"):
        directory = source_dir / folder
        if not directory.exists():
            continue
        for path in sorted(directory.iterdir()):
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"Unexpected evidence entry: {path}")
    with tempfile.TemporaryDirectory(prefix="drawsight-evidence-verify-") as temp:
        verified_dir = Path(temp) / "verified"
        verified = import_evidence(source_dir, verified_dir)
        files = [path for folder in ("observations", "snapshots")
                 for path in sorted((verified_dir / folder).glob("*"))]
        if not files:
            raise ValueError("No official evidence to archive")
        for path in files:
            relative = path.relative_to(verified_dir).as_posix()
            key = f"official-source-evidence/{kind}/{run_id}-{attempt}/{relative}"
            expected = sha256(path)
            common = ["--endpoint-url", endpoint, "--region", region, "--no-cli-pager"]
            execute(["aws", "s3api", "put-object", "--bucket", bucket, "--key", key,
                     "--body", str(path), "--metadata", f"sha256={expected}", *common],
                    check=True, capture_output=True, text=True)
            download = Path(temp) / "download"
            execute(["aws", "s3api", "get-object", "--bucket", bucket, "--key", key,
                     *common, str(download)],
                    check=True, capture_output=True, text=True)
            if sha256(download) != expected:
                raise ValueError(f"Archived evidence failed read-back verification: {key}")
            download.unlink()
    return {"reports_checked": verified["reports_checked"], "files_verified": len(files),
            "prefix": f"official-source-evidence/{kind}/{run_id}-{attempt}/"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--kind", choices=("machine", "research"), required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True)
    args = parser.parse_args()
    for name in ("SOURCE_ARCHIVE_BUCKET", "SOURCE_ARCHIVE_ENDPOINT", "SOURCE_ARCHIVE_REGION",
                 "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        if not os.environ.get(name):
            parser.error(f"{name} must be configured")
    result = archive(args.source_dir, os.environ["SOURCE_ARCHIVE_BUCKET"], os.environ["SOURCE_ARCHIVE_ENDPOINT"],
                     os.environ["SOURCE_ARCHIVE_REGION"], args.run_id, args.attempt, args.kind)
    print(f"Archived and verified {result['files_verified']} files under {result['prefix']}")


if __name__ == "__main__":
    main()
