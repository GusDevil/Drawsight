"""Explore a guarded, past-only model selector; never promote it automatically."""

import argparse
import hashlib
import json
import math
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path

from work.model_lab.walk_forward_draws import ROOT, load_rounds


MIN_COMPARISONS = 5
WINDOW = 10
REQUIRED_CUTOFF_IMPROVEMENT = 0.10


def evaluate(rows):
    history = defaultdict(list)
    days = defaultdict(list)
    for row in rows:
        day = date.fromisoformat(row["date"])
        if date.fromisoformat(row["latest_input_date"]) >= day:
            raise ValueError(f"Non-past model input for {day}")
        days[day].append(row)
    output = []
    for day in sorted(days):
        if len({r["type"] for r in days[day]}) != len(days[day]):
            raise ValueError(f"Ambiguous same-type draws on {day}")
        pending = []
        for row in days[day]:
            kind = row["type"]
            values = {
                "last_cutoff": row["cutoff"]["last_size"],
                "shared_cutoff": row["cutoff"]["shared_size"],
                "last_size": row["size_experts"]["last"],
                "shared_size": row["shared_size"],
                "actual_cutoff": row["actual_cutoff"], "actual_size": row["actual_size"],
            }
            if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values.values()):
                raise ValueError(f"Invalid forecast or outcome for {day}")
            if values["actual_size"] <= 0 or values["last_size"] <= 0 or values["shared_size"] <= 0:
                raise ValueError(f"Invalid draw size for {day}")
            prior = history[kind][-WINDOW:]
            method = "last_size"
            if len(prior) >= MIN_COMPARISONS:
                last_cutoff_error = statistics.mean(p["last_cutoff"] for p in prior)
                shared_cutoff_error = statistics.mean(p["shared_cutoff"] for p in prior)
                last_size_error = statistics.mean(p["last_size"] for p in prior)
                shared_size_error = statistics.mean(p["shared_size"] for p in prior)
                if (shared_cutoff_error < (1 - REQUIRED_CUTOFF_IMPROVEMENT) * last_cutoff_error
                        and shared_size_error <= last_size_error):
                    method = "shared_size"
            output.append({
                "round": row["round"], "date": row["date"], "type": kind, "method": method,
                "prior_comparisons": len(prior), "actual_size": values["actual_size"],
                "actual_cutoff": values["actual_cutoff"], "last_size": values["last_size"],
                "selected_size": values["shared_size"] if method == "shared_size" else values["last_size"],
                "last_cutoff": values["last_cutoff"],
                "selected_cutoff": values["shared_cutoff"] if method == "shared_size" else values["last_cutoff"],
            })
            pending.append((kind, {
                "last_cutoff": abs(values["last_cutoff"] - values["actual_cutoff"]),
                "shared_cutoff": abs(values["shared_cutoff"] - values["actual_cutoff"]),
                "last_size": abs(values["last_size"] - values["actual_size"]),
                "shared_size": abs(values["shared_size"] - values["actual_size"]),
            }))
        for kind, errors in pending:
            history[kind].append(errors)
    return output


def summarize(rows, start, end=None):
    chosen = [r for r in rows if r["date"] >= start and (end is None or r["date"] < end)]

    def metrics(group):
        if not group:
            return None
        result = {"n": len(group), "shared_size_selected": sum(r["method"] == "shared_size" for r in group)}
        for field in ("size", "cutoff"):
            for method in ("last", "selected"):
                errors = sorted(abs(r[f"{method}_{field}"] - r[f"actual_{field}"]) for r in group)
                result[f"{method}_{field}_mae"] = statistics.mean(errors)
                result[f"{method}_{field}_p90_error"] = errors[math.ceil(0.9 * len(errors)) - 1]
                result[f"{method}_{field}_max_error"] = errors[-1]
        return result

    return {
        "overall": metrics(chosen),
        "by_type": {kind: metrics([r for r in chosen if r["type"] == kind])
                    for kind in sorted({r["type"] for r in chosen})},
    }


def audit_past_only(rows, baseline):
    """Perturb target-and-later outcomes while preserving saved expert predictions."""
    expected = {(r["date"], r["type"]): r for r in baseline}
    checks = 0
    for day in sorted({r["date"] for r in rows}):
        changed = [
            {**r, "actual_size": r["actual_size"] + 100000, "actual_cutoff": r["actual_cutoff"] + 1000}
            if r["date"] >= day else r for r in rows
        ]
        for result in evaluate(changed):
            if result["date"] == day:
                original = expected[(day, result["type"])]
                for field in ("method", "prior_comparisons", "selected_size", "selected_cutoff"):
                    if original[field] != result[field]:
                        raise ValueError(f"Future outcome changed {field} for {day} {result['type']}")
                checks += 1
    return checks


def validate_ledger(rows, rounds):
    history = defaultdict(list)
    expected = {}
    for row in rounds:
        kind = row["type"]
        if history[kind]:
            if history[kind][-1]["date"] >= row["date"]:
                raise ValueError(f"Ambiguous same-type draw order on {row['date']}")
            expected[(row["date"].isoformat(), kind, row["round"])] = (row, history[kind][-1])
        history[kind].append(row)
    seen = set()
    for row in rows:
        key = (row["date"], row["type"], row["round"])
        if key in seen or key not in expected:
            raise ValueError(f"Unexpected or duplicate ledger draw: {key}")
        seen.add(key)
        actual, previous = expected[key]
        if (row["actual_size"], row["actual_cutoff"], row["latest_input_date"],
                row["size_experts"]["last"]) != (
            actual["size"], actual["cutoff"], previous["date"].isoformat(), previous["size"]
        ):
            raise ValueError(f"Ledger outcomes or prior draw do not match history: {key}")
    if seen != set(expected):
        raise ValueError("Collaboration ledger omits eligible draws")


def run(path, rounds_path):
    data = json.loads(path.read_text(encoding="utf-8"))
    history_hash = hashlib.sha256(rounds_path.read_bytes()).hexdigest()
    if data["input_sha256"] != history_hash:
        raise ValueError("Collaboration ledger uses different draw history")
    validate_ledger(data["predictions"], load_rounds(rounds_path))
    predictions = evaluate(data["predictions"])
    checks = audit_past_only(data["predictions"], predictions)
    return {
        "input_sha256": history_hash, "collaboration_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "method": {
            "candidate": "choose shared size and matching cutoff only when earlier same-type errors improve cutoff by over 10% and do not worsen size",
            "window": WINDOW, "minimum_comparisons": MIN_COMPARISONS,
            "fallback": "last-size committee and previous same-type size",
            "selection": "past-only, with all target-day updates deferred",
        },
        "temporal_audit": {
            "target_predictions_checked": checks,
            "scope": "selector outcomes only; saved expert predictions are held fixed",
        },
        "summaries": {
            "2025": summarize(predictions, "2025-01-01", "2026-01-01"),
            "2026": summarize(predictions, "2026-01-01", "2027-01-01"),
        },
        "excluded": data["excluded"],
        "review_status": "research_only",
        "promotion_blockers": [
            "Expert formulas, selector and thresholds are retrospectively developed, not independently preregistered.",
            "Archived snapshot vintages, publication dates and source completeness remain unverified.",
            "Forecasts condition on the realized category and date; occurrence and category are not predicted.",
            "Future holdout evidence and independent verification are required; no production promotion is automatic.",
        ],
        "predictions": predictions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collaboration", type=Path, default=ROOT / "work/model_lab/collaborative_walk_forward.json")
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "work/model_lab/research_advancement.json")
    args = parser.parse_args()
    report = run(args.collaboration, args.rounds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"2026": report["summaries"]["2026"]["overall"],
                      "temporal_audit": report["temporal_audit"]}, indent=2))


if __name__ == "__main__":
    main()
