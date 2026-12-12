"""Import downloaded official-source artifacts without overwriting existing evidence."""

import argparse
import hashlib
import json
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path

from work.model_lab.source_monitor import SOURCES, validate_content


def import_evidence(source_dir, state_dir, restore_monitor_state=False):
    source_dir, state_dir = source_dir.resolve(), state_dir.resolve()
    for folder in ("observations", "snapshots"):
        if (source_dir / folder).is_symlink() or (state_dir / folder).is_symlink():
            raise ValueError(f"Evidence directory is a symbolic link: {folder}")
    sources = {source["id"]: source for source in SOURCES}
    observations = sorted((source_dir / "observations").glob("*.json"))
    if not observations:
        raise ValueError("No observation reports found")
    pending, newest = {}, {}
    for path in observations:
        if path.is_symlink() or not re.fullmatch(r"[0-9a-f]{32}\.json", path.name):
            raise ValueError(f"Invalid observation file: {path.name}")
        report_bytes = path.read_bytes()
        report = json.loads(report_bytes)
        if not isinstance(report.get("sources"), list) or not report["sources"]:
            raise ValueError(f"Invalid observation report: {path.name}")
        if len({row["id"] for row in report["sources"]}) != len(report["sources"]):
            raise ValueError(f"Duplicate source in {path.name}")
        for row in report["sources"]:
            source = sources.get(row["id"])
            if source is None or row["url"] != source["url"] or row["format"] != source["format"]:
                raise ValueError(f"Unrecognized source in {path.name}")
            status = row["status"]
            if status == "unavailable":
                continue
            if status not in ("baseline", "changed", "unchanged"):
                raise ValueError(f"Invalid source status in {path.name}")
            observed = datetime.fromisoformat(row["observed_at"])
            if observed.tzinfo is None or observed.utcoffset() is None:
                raise ValueError(f"Observation has no timezone in {path.name}")
            sha = row["sha256"]
            if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise ValueError(f"Invalid source hash in {path.name}")
            blob = source_dir / "snapshots" / sha
            if blob.is_symlink():
                raise ValueError(f"Source snapshot is a symbolic link: {sha}")
            data = blob.read_bytes()
            if hashlib.sha256(data).hexdigest() != sha:
                raise ValueError(f"Source snapshot hash mismatch: {sha}")
            validate_content(source, data)
            pending[Path("snapshots") / sha] = data
            previous = newest.get(source["id"])
            if previous is not None and observed == previous[0] and sha != previous[2]:
                raise ValueError(f"Conflicting source observations at the same time: {source['id']}")
            if previous is None or observed > previous[0]:
                newest[source["id"]] = (observed, source["url"], sha)
        pending[Path("observations") / path.name] = report_bytes
    for relative, content in pending.items():
        target = state_dir / relative
        if target.is_symlink():
            raise ValueError(f"Destination is a symbolic link: {relative}")
        if target.exists() and target.read_bytes() != content:
            raise ValueError(f"Destination evidence differs: {relative}")
    added = 0
    for relative, content in pending.items():
        target = state_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open("xb") as handle:
                handle.write(content)
            added += 1
    restored = 0
    if restore_monitor_state:
        state_file = state_dir / "last_successful.json"
        if state_file.is_symlink():
            raise ValueError("Monitor state is a symbolic link")
        previous = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
        if not isinstance(previous, dict):
            raise ValueError("Monitor state must be a JSON object")
        for source_id, (observed, url, sha) in newest.items():
            old = previous.get(source_id)
            if old is not None:
                old_time = datetime.fromisoformat(old["last_successful_at"])
                if old_time.tzinfo is None or old_time.utcoffset() is None:
                    raise ValueError(f"Existing monitor timestamp has no timezone: {source_id}")
                if old_time == observed and old["sha256"] != sha:
                    raise ValueError(f"Conflicting monitor baseline at the same time: {source_id}")
                if old_time >= observed:
                    continue
            previous[source_id] = {"url": url, "sha256": sha, "last_successful_at": observed.isoformat()}
            restored += 1
        if restored:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=state_dir,
                                             prefix=".source-state-", delete=False) as handle:
                temporary = Path(handle.name)
                try:
                    json.dump(previous, handle, indent=2)
                    handle.write("\n")
                    handle.flush()
                    os.replace(temporary, state_file)
                finally:
                    temporary.unlink(missing_ok=True)
    return {"reports_checked": len(observations), "files_added": added, "baselines_restored": restored}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--state-dir", type=Path, required=True)
    parser.add_argument("--restore-monitor-state", action="store_true",
                        help="use the newest imported observations as change-detection baselines")
    args = parser.parse_args()
    print(json.dumps(import_evidence(args.input_dir, args.state_dir, args.restore_monitor_state), indent=2))


if __name__ == "__main__":
    main()
