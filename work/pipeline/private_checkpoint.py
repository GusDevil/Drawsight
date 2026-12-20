"""Preserve unfinished simulation outputs in the private machine archive."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

from work.model_lab.s3_evidence_archive import validate_location

KEY = "machine-checkpoints/pending-simulation-v1.zip"
MAX_SIZE = 512 * 1024 * 1024
PREFIX = re.compile(r"r[0-9]{21,}\Z")
OUTPUT = re.compile(r"(?:A|B|worst|best)_s[0-9]+_p(?:0|0\.17)_(?:cec|nocec)\.json\Z")


def _pending(value):
    if not isinstance(value, dict) or not isinstance(value.get("input_identity"), dict):
        raise ValueError("Invalid pending simulation identity")
    prefix = value.get("prefix")
    if not isinstance(prefix, str) or not PREFIX.fullmatch(prefix):
        raise ValueError("Invalid pending simulation prefix")
    return prefix


def create(work, archive):
    work = Path(work)
    state = json.loads((work / "pipeline/machine_state.json").read_text(encoding="utf-8"))
    pending = state.get("pending_simulation")
    if not pending:
        return False
    prefix = _pending(pending)
    data = work / "sandbox/data"
    files = []
    for path in data.glob(prefix + "*.json"):
        if path.is_symlink() or not path.is_file() or not OUTPUT.fullmatch(path.name[len(prefix):]):
            raise ValueError(f"Invalid simulation checkpoint output: {path.name}")
        files.append(path)
    if sum(path.stat().st_size for path in files) > MAX_SIZE:
        raise ValueError("Simulation checkpoint exceeds size limit")
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as target:
        target.writestr("pending.json", json.dumps(pending, allow_nan=False))
        for path in sorted(files):
            target.write(path, path.name)
    return True


def restore(work, archive):
    work = Path(work)
    with zipfile.ZipFile(archive) as source:
        entries = source.infolist()
        names = [entry.filename for entry in entries]
        if (len(names) != len(set(names)) or "pending.json" not in names
                or sum(entry.file_size for entry in entries) > MAX_SIZE):
            raise ValueError("Invalid simulation checkpoint contents")
        pending = json.loads(source.read("pending.json"))
        prefix = _pending(pending)
        data = work / "sandbox/data"
        data.mkdir(parents=True, exist_ok=True)
        outputs = []
        for entry in entries:
            name = entry.filename
            if name == "pending.json":
                continue
            if not name.startswith(prefix) or not OUTPUT.fullmatch(name[len(prefix):]):
                raise ValueError("Invalid simulation checkpoint filename")
            path = data / name
            if path.is_symlink():
                raise ValueError("Simulation checkpoint output is a symbolic link")
            content = source.read(entry)
            if path.exists() and path.read_bytes() != content:
                raise ValueError("Simulation checkpoint conflicts with existing output")
            outputs.append((path, content))
        for path, content in outputs:
            path.write_bytes(content)
    state_path = work / "pipeline/machine_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state.update(pending_simulation=pending, pending_category_replays=True,
                 pending_rebuild=True, status="review")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=state_path.parent, delete=False) as target:
        name = target.name
        json.dump(state, target, indent=1)
    os.replace(name, state_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("save", "restore", "clear"))
    parser.add_argument("--work", type=Path, default=Path("work"))
    args = parser.parse_args()
    bucket = os.environ["SOURCE_ARCHIVE_BUCKET"]
    endpoint = os.environ["SOURCE_ARCHIVE_ENDPOINT"]
    region = os.environ["SOURCE_ARCHIVE_REGION"]
    validate_location(bucket, endpoint, region)
    common = ["--endpoint-url", endpoint, "--region", region, "--no-cli-pager"]

    def aws(*command):
        return subprocess.run(["aws", "s3api", *command, *common],
                              check=True, capture_output=True, text=True)

    if args.action == "clear":
        aws("delete-object", "--bucket", bucket, "--key", KEY)
        return
    with tempfile.TemporaryDirectory(prefix="drawsight-private-checkpoint-") as temp:
        path = Path(temp) / "checkpoint.zip"
        if args.action == "save":
            if not create(args.work, path):
                return
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            aws("put-object", "--bucket", bucket, "--key", KEY, "--body", str(path),
                "--metadata", f"sha256={digest}")
            path.unlink()
            response = json.loads(aws("get-object", "--bucket", bucket, "--key", KEY, str(path)).stdout)
            if (response.get("Metadata", {}).get("sha256") != digest
                    or hashlib.sha256(path.read_bytes()).hexdigest() != digest):
                raise ValueError("Private simulation checkpoint failed read-back")
        else:
            listing = json.loads(aws("list-objects-v2", "--bucket", bucket, "--prefix", KEY).stdout)
            if not any(item.get("Key") == KEY for item in listing.get("Contents", [])):
                return
            response = json.loads(aws("get-object", "--bucket", bucket, "--key", KEY, str(path)).stdout)
            expected = response.get("Metadata", {}).get("sha256")
            if not re.fullmatch(r"[0-9a-f]{64}", expected or "") or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError("Private simulation checkpoint hash mismatch")
            restore(args.work, path)


if __name__ == "__main__":
    main()
