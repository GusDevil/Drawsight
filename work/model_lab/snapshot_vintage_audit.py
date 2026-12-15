"""Check whether pool forecast inputs were captured from IRCC before target dates."""

import argparse
import hashlib
import json
from collections import Counter
from datetime import date, datetime, time, timezone
from pathlib import Path

from work.model_lab.collaborative_walk_forward import load_snapshots
from work.model_lab.rebuild_pool_walkforward import BANDS, whole
from work.model_lab.source_monitor import SOURCES, validate_content
from work.model_lab.walk_forward_draws import ROOT


ROUND_SOURCES = {source["id"]: source for source in SOURCES if source["format"] == "rounds_json"}


def extract_snapshots(data):
    payload = json.loads(data.decode("utf-8-sig"))
    rows = payload if isinstance(payload, list) else payload["rounds"]
    versions, invalid = {}, 0
    for row in rows:
        value = row.get("drawDistributionAsOn")
        if not value:
            continue
        try:
            day = datetime.strptime(value, "%B %d, %Y").date()
            counts = tuple(whole(str(row[field]).replace(",", "")) for _, _, _, field in BANDS)
            if sum(counts) != whole(str(row["dd18"]).replace(",", "")):
                raise ValueError("Pool bands do not sum to total")
        except (KeyError, TypeError, ValueError):
            invalid += 1
            continue
        versions.setdefault(day.isoformat(), set()).add(counts)
    return {day: next(iter(values)) for day, values in versions.items() if len(values) == 1}, invalid


def collect_observations(state_dir):
    evidence, invalid_rows = [], 0
    for path in sorted((state_dir / "observations").glob("*.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        for source in report["sources"]:
            if source["id"] not in ROUND_SOURCES or source["status"] not in ("baseline", "changed", "unchanged"):
                continue
            expected_source = ROUND_SOURCES[source["id"]]
            if source["url"] != expected_source["url"]:
                raise ValueError(f"Unexpected IRCC source URL in {path}")
            observed = datetime.fromisoformat(source["observed_at"])
            if observed.tzinfo is None or observed.utcoffset() is None:
                raise ValueError(f"Observation has no timezone in {path}")
            sha = source["sha256"]
            if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
                raise ValueError(f"Invalid source hash in {path}")
            data = (state_dir / "snapshots" / sha).read_bytes()
            if hashlib.sha256(data).hexdigest() != sha:
                raise ValueError(f"Source snapshot hash mismatch in {path}")
            validate_content(expected_source, data)
            snapshots, invalid = extract_snapshots(data)
            invalid_rows += invalid
            evidence.append({"observed_at": observed, "sha256": sha,
                             "observation": str(path), "snapshots": snapshots})
    return evidence, invalid_rows


def evaluate(predictions, snapshots, observations):
    local = {snapshot["asof"].isoformat(): tuple(snapshot["bands"]) for snapshot in snapshots}
    results = []
    for row in predictions:
        cutoff = datetime.combine(date.fromisoformat(row["target_asof"]), time.min, timezone.utc)
        inputs = []
        for key in ("input_asof", "previous_input_asof"):
            day = row.get(key)
            if day is None:
                continue
            if day not in local:
                raise ValueError(f"Missing local snapshot {day}")
            if date.fromisoformat(day) >= cutoff.date():
                raise ValueError(f"Snapshot {day} is not before target {row['target_asof']}")
            relevant = [item for item in observations
                        if item["observed_at"].astimezone(timezone.utc).date() >= date.fromisoformat(day)
                        and day in item["snapshots"]]
            prior = [item for item in relevant if item["observed_at"] < cutoff]
            latest_time = max((item["observed_at"] for item in prior), default=None)
            latest = [item for item in prior if item["observed_at"] == latest_time]
            matches = [item for item in prior if item["snapshots"][day] == local[day]]
            first = (min(matches, key=lambda item: item["observed_at"])
                     if matches and all(item["snapshots"][day] == local[day] for item in latest) else None)
            if first:
                status = "verified_before_target"
            elif prior:
                status = "prior_version_differs"
            elif any(item["snapshots"][day] == local[day] for item in relevant):
                status = "matching_version_observed_later"
            elif relevant:
                status = "only_different_versions_observed"
            else:
                status = "no_observation"
            inputs.append({
                "as_of": day, "archived_before_target": first is not None,
                "evidence_status": status,
                "observed_at": first["observed_at"].isoformat() if first else None,
                "source_sha256": first["sha256"] if first else None,
                "observation": first["observation"] if first else None,
            })
        results.append({"target_asof": row["target_asof"], "inputs": inputs,
                        "all_input_snapshots_archived": bool(inputs) and all(
                            item["archived_before_target"] for item in inputs)})
    return results


def run(pool_path, rounds, state_dir):
    pool = json.loads(pool_path.read_text(encoding="utf-8"))
    history_hash = hashlib.sha256(rounds.read_bytes()).hexdigest()
    if pool["input_sha256"] != history_hash:
        raise ValueError("Pool report uses different draw history")
    observations, invalid = collect_observations(state_dir)
    results = evaluate(pool["predictions"], load_snapshots(rounds), observations)
    evidence_statuses = Counter(item["evidence_status"] for result in results for item in result["inputs"])
    return {
        "input_sha256": history_hash, "pool_report_sha256": hashlib.sha256(pool_path.read_bytes()).hexdigest(),
        "observations_checked": len(observations), "invalid_or_incomplete_feed_rows": invalid,
        "targets_checked": len(results),
        "targets_with_all_inputs_archived": sum(r["all_input_snapshots_archived"] for r in results),
        "input_evidence_status_counts": dict(sorted(evidence_statuses.items())),
        "results": results,
        "limitations": [
            "A local observation time and byte hash are not a cryptographic timestamp or proof of first publication.",
            "This checks input snapshot counts only, not the vintages of training outcomes or other forecast inputs.",
            "Only captures from configured official feeds are accepted; missing archive evidence is not proof of unavailability.",
            "A later conflicting pre-target observation supersedes an earlier matching version; conflicting simultaneous versions are not verified.",
            "Pre-target means strictly before midnight UTC on the target date, a conservative time proxy.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool-report", type=Path, required=True)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--source-state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.pool_report, args.rounds, args.source_state)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("observations_checked", "targets_checked",
                                                   "targets_with_all_inputs_archived")}, indent=2))


if __name__ == "__main__":
    main()
