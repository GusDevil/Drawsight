"""Compare pool inputs against a separately labeled third-party Git archive."""

import argparse
import hashlib
import json
import re
import subprocess
from datetime import date, datetime, time, timezone
from pathlib import Path

from work.model_lab.collaborative_walk_forward import load_snapshots
from work.model_lab.snapshot_vintage_audit import extract_snapshots
from work.model_lab.walk_forward_draws import ROOT


REPOSITORY = "https://github.com/amithkk/express-entry-flat.git"


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), "--no-pager", *args],
        capture_output=True, check=True,
    ).stdout


def versions(repo):
    remote = git(repo, "config", "--get", "remote.origin.url").decode().strip()
    if remote != REPOSITORY:
        raise ValueError(f"Unexpected archive origin: {remote}")
    output = git(repo, "log", "--format=%H%x09%cI", "--", "rounds.json").decode()
    result = []
    for line in output.splitlines():
        sha, timestamp = line.split("\t")
        if not re.fullmatch(r"[0-9a-f]{40,64}", sha):
            raise ValueError("Invalid archive commit hash")
        observed = datetime.fromisoformat(timestamp)
        if observed.tzinfo is None or observed.utcoffset() is None:
            raise ValueError(f"Commit time lacks timezone: {sha}")
        result.append((observed, sha))
    if not result:
        raise ValueError("Archive contains no round-file history")
    return result


def choose_version(history, target):
    cutoff = datetime.combine(date.fromisoformat(target), time.min, timezone.utc)
    candidates = [(timestamp, sha) for timestamp, sha in history if timestamp < cutoff]
    if not candidates:
        return None
    latest = max(timestamp for timestamp, _ in candidates)
    matches = [(timestamp, sha) for timestamp, sha in candidates if timestamp == latest]
    return matches[0] if len(matches) == 1 else None


def evaluate(predictions, snapshots, history, load_version):
    local = {snapshot["asof"].isoformat(): tuple(snapshot["bands"]) for snapshot in snapshots}
    cache, results = {}, []
    for row in predictions:
        target = row["target_asof"]
        selected = choose_version(history, target)
        if selected is not None:
            observed, sha = selected
            if sha not in cache:
                cache[sha] = load_version(sha)
            archive = cache[sha]
        else:
            observed, sha, archive = None, None, None
        inputs = []
        for field in ("input_asof", "previous_input_asof"):
            day = row.get(field)
            if day is None:
                continue
            if day not in local or date.fromisoformat(day) >= date.fromisoformat(target):
                raise ValueError(f"Invalid pool input snapshot {day} for {target}")
            counts = archive["snapshots"].get(day) if archive is not None else None
            status = ("unavailable" if archive is None else "missing_or_conflicting" if counts is None
                      else "match" if counts == local[day] else "different")
            inputs.append({"as_of": day, "status": status})
        results.append({
            "target_asof": target, "inputs": inputs,
            "all_inputs_match": bool(inputs) and all(item["status"] == "match" for item in inputs),
            "commit": sha, "commit_time": observed.isoformat() if observed else None,
            "blob_git_sha": archive["blob_git_sha"] if archive else None,
            "blob_sha256": archive["blob_sha256"] if archive else None,
            "invalid_feed_rows": archive["invalid_feed_rows"] if archive else None,
        })
    return results, len(cache)


def run(repo, pool_path, rounds):
    history_hash = hashlib.sha256(rounds.read_bytes()).hexdigest()
    pool = json.loads(pool_path.read_text(encoding="utf-8"))
    if pool["input_sha256"] != history_hash:
        raise ValueError("Pool report uses different draw history")
    history = versions(repo)

    def load_version(sha):
        blob_sha = git(repo, "rev-parse", "--verify", f"{sha}:rounds.json").decode().strip()
        data = git(repo, "show", "--no-textconv", f"{sha}:rounds.json")
        calculated = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if calculated != blob_sha:
            raise ValueError(f"Git blob hash mismatch for {sha}")
        if not isinstance(json.loads(data), list):
            raise ValueError(f"Unexpected archive format at {sha}")
        snapshots, invalid = extract_snapshots(data)
        return {"blob_git_sha": blob_sha, "blob_sha256": hashlib.sha256(data).hexdigest(),
                "snapshots": snapshots, "invalid_feed_rows": invalid}

    results, loaded = evaluate(pool["predictions"], load_snapshots(rounds), history, load_version)
    return {
        "input_sha256": history_hash, "pool_report_sha256": hashlib.sha256(pool_path.read_bytes()).hexdigest(),
        "source": REPOSITORY, "source_kind": "third-party transformed Git history, not official archive",
        "versions_in_history": len(history), "distinct_versions_read": loaded,
        "targets_checked": len(results), "targets_with_all_inputs_matching": sum(r["all_inputs_match"] for r in results),
        "results": results,
        "limitations": [
            "Git commit times are unsigned third-party claims, not independently verified capture or IRCC publication times.",
            "The archive transforms the feed; matching counts do not authenticate the official source or verify every field.",
            "Only the latest archived commit strictly before midnight UTC on each target date is compared.",
            "Missing or different data are not proof that IRCC had not published or revised the snapshot.",
            "This checks pool input bands, not the vintage of training outcomes or other forecast inputs.",
            "Third-party evidence never satisfies the separate official-source timing gate.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True, help="local clone of the third-party archive")
    parser.add_argument("--pool-report", type=Path, required=True)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.archive.resolve(), args.pool_report, args.rounds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("versions_in_history", "distinct_versions_read",
                                                   "targets_checked", "targets_with_all_inputs_matching")}, indent=2))


if __name__ == "__main__":
    main()
