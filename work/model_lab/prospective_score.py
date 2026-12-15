"""Score saved research comparisons against a later official feed; never promote models."""

import argparse
import hashlib
import json
import math
import re
import statistics
from datetime import date, datetime, time, timezone
from pathlib import Path

from work.ee_model.live.typemap import round_type
from work.model_lab.prospective_candidate import MODEL_ID, verify_source_snapshot


def number(value):
    try:
        result = float(str(value).replace(",", ""))
    except ValueError as exc:
        raise ValueError("Invalid official outcome") from exc
    if not math.isfinite(result) or not result.is_integer() or result <= 0:
        raise ValueError("Invalid official outcome")
    return int(result)


def timestamp(value):
    result = datetime.fromisoformat(value)
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("Timestamp must include a timezone")
    return result.astimezone(timezone.utc)


def paired_at_size(candidate, size):
    pairs = candidate.get("by_size")
    if not isinstance(pairs, list):
        raise ValueError("Invalid paired forecast table")
    fields = ("baseline", "challenger", "baseline_low", "baseline_high")
    seen = set()
    for pair in pairs:
        if not isinstance(pair, dict):
            raise ValueError("Invalid paired forecast row")
        n = pair.get("size")
        if isinstance(n, bool) or not isinstance(n, int) or n <= 0 or n in seen:
            raise ValueError("Invalid or duplicate paired forecast size")
        seen.add(n)
        for field in fields:
            value = pair.get(field)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"Invalid paired forecast field {field}")
        if not pair["baseline_low"] <= pair["baseline"] <= pair["baseline_high"]:
            raise ValueError("Invalid baseline interval")
        lo, hi = pair.get("challenger_low"), pair.get("challenger_high")
        if (lo is None) != (hi is None):
            raise ValueError("Incomplete challenger interval")
        if lo is not None and (any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                                   for v in (lo, hi)) or not lo <= pair["challenger"] <= hi):
            raise ValueError("Invalid challenger interval")
    policy = candidate.get("size_policy")
    if policy not in (None, "mean_last3_size_independent_v1", "log_interpolate_within_grid_v1"):
        raise ValueError("Unknown paired forecast size policy")
    if policy == "mean_last3_size_independent_v1":
        if candidate.get("baseline_source") != "mean_last3" or not pairs:
            raise ValueError("Invalid size-independent forecast")
        keys = fields + ("challenger_low", "challenger_high")
        if any(any(pair.get(key) != pairs[0].get(key) for key in keys) for pair in pairs):
            raise ValueError("Inconsistent size-independent forecast")
    exact = next((pair for pair in pairs if pair["size"] == size), None)
    if exact:
        return exact, "exact", None
    if policy is None:
        return None, None, None
    if policy == "mean_last3_size_independent_v1":
        return pairs[0], "size_independent", None
    ordered = sorted(pairs, key=lambda pair: pair["size"])
    for left, right in zip(ordered, ordered[1:]):
        if left["size"] < size < right["size"]:
            fraction = math.log(size / left["size"]) / math.log(right["size"] / left["size"])
            result = {"size": size}
            for field in fields + ("challenger_low", "challenger_high"):
                a, b = left.get(field), right.get(field)
                result[field] = None if a is None or b is None else a + fraction * (b - a)
            return result, "interpolated", [left["size"], right["size"]]
    return None, None, None


def score(reports, official, observed_at, start):
    if observed_at.tzinfo is None or observed_at.utcoffset() is None:
        raise ValueError("Official observation time must include a timezone")
    observed_at = observed_at.astimezone(timezone.utc)
    reports = sorted(reports, key=lambda report: timestamp(report["generated_at"]))
    if any(report.get("schema_version") != 1 or report.get("model_id") != MODEL_ID or
           not isinstance(report.get("categories"), dict) or not isinstance(report.get("code_sha256"), dict)
           for report in reports):
        raise ValueError("Invalid candidate report")
    versions = set()
    for report in reports:
        code = report["code_sha256"]
        if (set(code) != {"candidate", "walk_forward_draws", "typemap"} or
                any(not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha) for sha in code.values())):
            raise ValueError("Invalid candidate code fingerprints")
        versions.add(tuple(sorted(code.items())))
    if len(versions) > 1:
        raise ValueError("Candidate code changed within the evaluation")
    times = [timestamp(report["generated_at"]) for report in reports]
    if len(set(times)) != len(times):
        raise ValueError("Ambiguous candidate report times")
    categories = {kind for report in reports for kind in report["categories"]}
    rounds = []
    seen = set()
    for row in official:
        day = date.fromisoformat(row["drawDate"])
        kind = round_type(row["drawName"])
        if day < start or kind not in categories:
            continue
        ident = str(row["drawNumber"])
        if ident in seen:
            raise ValueError("Duplicate official round")
        seen.add(ident)
        rounds.append({"round": ident, "date": day, "type": kind, "size": number(row["drawSize"]),
                       "actual": number(row["drawCRS"])})
    day_counts = {}
    for row in rounds:
        key = (row["date"], row["type"])
        day_counts[key] = day_counts.get(key, 0) + 1
    scored, excluded = [], []
    for row in sorted(rounds, key=lambda r: (r["date"], r["round"])):
        day_start = datetime.combine(row["date"], time.min, timezone.utc)
        base = {"round": row["round"], "date": row["date"].isoformat(), "type": row["type"],
                "size": row["size"], "actual": row["actual"]}
        if observed_at < day_start:
            raise ValueError("Official outcome was observed before its draw date")
        if day_counts[(row["date"], row["type"])] > 1:
            excluded.append({**base, "reason": "multiple same-category rounds on one day"})
            continue
        eligible = [report for report in reports if timestamp(report["generated_at"]) < day_start]
        if not eligible:
            excluded.append({**base, "reason": "no earlier candidate report"})
            continue
        report = eligible[-1]
        if row["type"] not in report["categories"]:
            excluded.append({**base, "reason": "latest candidate report does not include this category"})
            continue
        candidate = report["categories"][row["type"]]
        if not isinstance(candidate.get("baseline_source"), str) or not candidate["baseline_source"]:
            raise ValueError("Invalid baseline model source")
        pair, size_basis, size_bounds = paired_at_size(candidate, row["size"])
        if pair is None:
            excluded.append({**base, "reason": "latest paired report does not include the actual size"})
            continue
        lo, hi = pair.get("challenger_low"), pair.get("challenger_high")
        scored.append({
            **base, "generated_at": report["generated_at"], "baseline_source": candidate["baseline_source"],
            "candidate_code_sha256": report["code_sha256"], "baseline_revision": report["forecast_archive"]["source_revision"],
            "baseline": pair["baseline"], "challenger": pair["challenger"],
            "size_basis": size_basis, "size_bounds": size_bounds,
            "baseline_low": pair["baseline_low"], "baseline_high": pair["baseline_high"],
            "challenger_low": lo, "challenger_high": hi,
            "baseline_error": pair["baseline"] - row["actual"],
            "challenger_error": pair["challenger"] - row["actual"],
            "baseline_in_range": pair["baseline_low"] <= row["actual"] <= pair["baseline_high"],
            "challenger_in_range": None if lo is None else lo <= row["actual"] <= hi,
        })
    summary = {}
    for kind in sorted(categories):
        group = [row for row in scored if row["type"] == kind]
        if len({row["baseline_source"] for row in group}) > 1:
            raise ValueError(f"Baseline model source changed for {kind}")
        baseline_revisions = {row["baseline_revision"] for row in group}
        if len(baseline_revisions) > 1:
            raise ValueError(f"Baseline model revision changed for {kind}")
        intervals = [row["challenger_in_range"] for row in group if row["challenger_in_range"] is not None]
        summary[kind] = {
            "paired_rounds": len(group),
            "baseline_within_one": sum(abs(row["baseline_error"]) <= 1 for row in group),
            "challenger_within_one": sum(abs(row["challenger_error"]) <= 1 for row in group),
            "baseline_within_five": sum(abs(row["baseline_error"]) <= 5 for row in group),
            "challenger_within_five": sum(abs(row["challenger_error"]) <= 5 for row in group),
            "challenger_better": sum(abs(row["challenger_error"]) < abs(row["baseline_error"]) for row in group),
            "baseline_better": sum(abs(row["baseline_error"]) < abs(row["challenger_error"]) for row in group),
            "equal_absolute_error": sum(abs(row["baseline_error"]) == abs(row["challenger_error"]) for row in group),
            "baseline_mae": statistics.mean(abs(row["baseline_error"]) for row in group) if group else None,
            "challenger_mae": statistics.mean(abs(row["challenger_error"]) for row in group) if group else None,
            "baseline_bias": statistics.mean(row["baseline_error"] for row in group) if group else None,
            "challenger_bias": statistics.mean(row["challenger_error"] for row in group) if group else None,
            "baseline_interval_coverage": statistics.mean(row["baseline_in_range"] for row in group) if group else None,
            "baseline_mean_interval_width": statistics.mean(row["baseline_high"] - row["baseline_low"] for row in group) if group else None,
            "challenger_interval_count": len(intervals),
            "challenger_interval_coverage": statistics.mean(intervals) if intervals else None,
            "challenger_mean_interval_width": statistics.mean(row["challenger_high"] - row["challenger_low"]
                for row in group if row["challenger_low"] is not None) if intervals else None,
            "excluded_rounds": sum(row["type"] == kind for row in excluded),
        }
    return {
        "schema_version": 1, "start": start.isoformat(), "official_observed_at": observed_at.isoformat(),
        "model_id": MODEL_ID, "summary": summary, "scored": scored, "excluded": excluded,
        "promotion_status": "blocked",
        "limitations": [
            "The supplied report hashes and local timestamps are not independent proof of preregistration.",
            "The promotion gate requires an independently reviewed, time-anchored protocol and frozen candidate and baseline identities.",
            "This descriptive report does not establish a statistically reliable improvement or authorize promotion.",
            "Interpolated values estimate the forecast between saved sizes; no out-of-grid extrapolation is scored.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, required=True, help="JSON list of report paths and expected sha256 hashes")
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    entries = json.loads(args.reports.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not entries:
        parser.error("--reports must contain a nonempty JSON list")
    reports = []
    for entry in entries:
        path = Path(entry["path"])
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError(f"Candidate report hash mismatch: {path}")
        reports.append(json.loads(data))
    observed, official = verify_source_snapshot(
        args.source_dir, args.source_manifest_sha256, args.run_id, args.attempt)
    result = score(reports, official, observed, args.start)
    result["scorer_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Scored {len(result['scored'])} paired rounds; promotion remains blocked.")


if __name__ == "__main__":
    main()
