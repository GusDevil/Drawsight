"""Verify and archive official-source evidence to a private S3-compatible bucket."""

import argparse
import hashlib
import json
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
        prefix = f"official-source-evidence/{kind}/{run_id}-{attempt}/"
        manifest = {
            "schema_version": 1,
            "kind": kind,
            "run_id": run_id,
            "attempt": attempt,
            "files": [{"path": path.relative_to(verified_dir).as_posix(), "bytes": path.stat().st_size,
                       "sha256": sha256(path)} for path in files],
        }
        manifest_path = Path(temp) / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        for path in [*files, manifest_path]:
            relative = "manifest.json" if path == manifest_path else path.relative_to(verified_dir).as_posix()
            key = prefix + relative
            expected = sha256(path)
            common = ["--endpoint-url", endpoint, "--region", region, "--no-cli-pager"]
            execute(["aws", "s3api", "put-object", "--bucket", bucket, "--key", key,
                     "--body", str(path), "--if-none-match", "*", "--metadata", f"sha256={expected}", *common],
                    check=True, capture_output=True, text=True)
            download = Path(temp) / "download"
            execute(["aws", "s3api", "get-object", "--bucket", bucket, "--key", key,
                     *common, str(download)],
                    check=True, capture_output=True, text=True)
            if sha256(download) != expected:
                raise ValueError(f"Archived evidence failed read-back verification: {key}")
            download.unlink()
        return {"reports_checked": verified["reports_checked"], "files_verified": len(files),
                "prefix": prefix, "manifest_sha256": sha256(manifest_path)}


def restore(destination, bucket, endpoint, region, run_id, attempt, kind, manifest_sha256, execute=subprocess.run):
    validate_location(bucket, endpoint, region)
    if not run_id.isascii() or not run_id.isdigit() or not attempt.isascii() or not attempt.isdigit() or kind not in ("machine", "research"):
        raise ValueError("Invalid archive run identity")
    if not re.fullmatch(r"[0-9a-f]{64}", manifest_sha256):
        raise ValueError("Invalid expected manifest hash")
    destination = Path(destination)
    if destination.exists() or destination.is_symlink() or not destination.parent.is_dir():
        raise ValueError("Restore destination must be new with an existing parent")
    prefix = f"official-source-evidence/{kind}/{run_id}-{attempt}/"
    common = ["--endpoint-url", endpoint, "--region", region, "--no-cli-pager"]
    with tempfile.TemporaryDirectory(prefix=".drawsight-source-restore-", dir=destination.parent) as temp:
        snapshot = Path(temp) / "snapshot"
        snapshot.mkdir()

        def download(key, path):
            execute(["aws", "s3api", "get-object", "--bucket", bucket, "--key", key,
                     *common, str(path)], check=True, capture_output=True, text=True)

        manifest_path = snapshot / "manifest.json"
        download(prefix + "manifest.json", manifest_path)
        if sha256(manifest_path) != manifest_sha256:
            raise ValueError("Official evidence manifest hash mismatch")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entries = manifest.get("files")
        if (manifest.get("schema_version") != 1 or manifest.get("kind") != kind or
                manifest.get("run_id") != run_id or manifest.get("attempt") != attempt or
                not isinstance(entries, list) or not entries):
            raise ValueError("Official evidence manifest identity or file list is invalid")
        seen = set()
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError("Invalid official evidence manifest entry")
            name, digest, size = entry.get("path"), entry.get("sha256"), entry.get("bytes")
            if (not isinstance(name, str) or not re.fullmatch(r"(?:observations/[0-9a-f]{32}\.json|snapshots/[0-9a-f]{64})", name)
                    or name in seen or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                    or isinstance(size, bool) or not isinstance(size, int) or size <= 0):
                raise ValueError("Invalid official evidence manifest entry")
            seen.add(name)
            path = snapshot / name
            path.parent.mkdir(parents=True, exist_ok=True)
            download(prefix + name, path)
            if path.stat().st_size != size or sha256(path) != digest:
                raise ValueError(f"Official evidence hash or size mismatch: {name}")
        verified = Path(temp) / "verified"
        result = import_evidence(snapshot, verified)
        verified_files = {path.relative_to(verified).as_posix() for folder in ("observations", "snapshots")
                          for path in (verified / folder).glob("*")}
        if verified_files != seen:
            raise ValueError("Official evidence manifest contains unreferenced files")
        if destination.exists() or destination.is_symlink():
            raise ValueError("Restore destination already exists")
        os.rename(snapshot, destination)
    return {"reports_checked": result["reports_checked"], "files_verified": len(seen), "destination": str(destination)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    parser.add_argument("--kind", choices=("machine", "research"), required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--restore-dir", type=Path)
    parser.add_argument("--manifest-sha256")
    args = parser.parse_args()
    if bool(args.restore_dir) != bool(args.manifest_sha256) or bool(args.source_dir) == bool(args.restore_dir):
        parser.error("provide --source-dir to archive or --restore-dir and --manifest-sha256 to restore")
    if args.restore_dir and args.receipt:
        parser.error("--receipt is only valid when archiving")
    for name in ("SOURCE_ARCHIVE_BUCKET", "SOURCE_ARCHIVE_ENDPOINT", "SOURCE_ARCHIVE_REGION",
                 "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        if not os.environ.get(name):
            parser.error(f"{name} must be configured")
    if args.restore_dir:
        result = restore(args.restore_dir, os.environ["SOURCE_ARCHIVE_BUCKET"], os.environ["SOURCE_ARCHIVE_ENDPOINT"],
                         os.environ["SOURCE_ARCHIVE_REGION"], args.run_id, args.attempt, args.kind, args.manifest_sha256)
        print(f"Restored and verified {result['files_verified']} files to {result['destination']}")
    else:
        result = archive(args.source_dir, os.environ["SOURCE_ARCHIVE_BUCKET"], os.environ["SOURCE_ARCHIVE_ENDPOINT"],
                         os.environ["SOURCE_ARCHIVE_REGION"], args.run_id, args.attempt, args.kind)
        if args.receipt:
            args.receipt.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Archived and verified {result['files_verified']} files under {result['prefix']}")


if __name__ == "__main__":
    main()
