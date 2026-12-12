"""Evaluate past-only category-specific forecast intervals for research review."""

import argparse
import hashlib
import json
import math
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path

from work.model_lab.research_advancement import evaluate, validate_ledger
from work.model_lab.walk_forward_draws import ROOT, load_rounds


def interval(center, errors, coverage):
    if not 0 < coverage < 1:
        raise ValueError("Coverage must be between zero and one")
    rank = math.ceil((len(errors) + 1) * coverage)
    if rank > len(errors):
        return None
    radius = sorted(errors)[rank - 1]
    return [max(0, center - radius), center + radius]


def evaluate_intervals(predictions, coverage=0.9):
    if not 0 < coverage < 1:
        raise ValueError("Coverage must be between zero and one")
    days = defaultdict(list)
    for row in predictions:
        days[date.fromisoformat(row["date"])].append(row)
    residuals = defaultdict(lambda: defaultdict(list))
    result = []
    for day in sorted(days):
        if len({row["type"] for row in days[day]}) != len(days[day]):
            raise ValueError(f"Ambiguous same-type draws on {day}")
        pending = []
        for row in days[day]:
            kind = row["type"]
            metrics = {}
            for field in ("cutoff", "size"):
                actual = row[f"actual_{field}"]
                forecast = row[f"selected_{field}"]
                if (not all(isinstance(value, (int, float)) and not isinstance(value, bool)
                            and math.isfinite(value) for value in (forecast, actual))
                        or forecast < 0 or actual < 0):
                    raise ValueError(f"Invalid {field} forecast or outcome for {day}")
                prior = residuals[kind][field]
                bounds = interval(forecast, prior, coverage)
                metrics[field] = {
                    "forecast": forecast, "actual": actual, "prior_errors": len(prior),
                    "interval": bounds,
                    "covered": None if bounds is None else bounds[0] <= actual <= bounds[1],
                }
                pending.append((kind, field, abs(actual - forecast)))
            result.append({
                "round": row["round"], "date": row["date"], "type": kind,
                "method": row["method"], "metrics": metrics,
            })
        for kind, field, error in pending:
            residuals[kind][field].append(error)
    return result


def summarize(rows, start, end=None):
    selected = [row for row in rows if row["date"] >= start and (end is None or row["date"] < end)]

    def metrics(group):
        fields = {}
        for field in ("cutoff", "size"):
            values = [row["metrics"][field] for row in group]
            available = [value for value in values if value["interval"] is not None]
            fields[field] = {
                "n": len(values),
                "point_mae": statistics.mean(abs(v["forecast"] - v["actual"]) for v in values),
                "intervals": len(available), "abstentions": len(values) - len(available),
                "empirical_coverage": (statistics.mean(v["covered"] for v in available)
                                       if available else None),
                "mean_width": (statistics.mean(v["interval"][1] - v["interval"][0]
                                               for v in available) if available else None),
            }
        return fields

    return {
        "overall": metrics(selected) if selected else None,
        "by_type": {kind: metrics([r for r in selected if r["type"] == kind])
                    for kind in sorted({r["type"] for r in selected})},
    }


def run(collaboration_path, rounds_path, coverage=0.9):
    collaboration = json.loads(collaboration_path.read_text(encoding="utf-8"))
    history_hash = hashlib.sha256(rounds_path.read_bytes()).hexdigest()
    if collaboration["input_sha256"] != history_hash:
        raise ValueError("Collaboration ledger uses different draw history")
    validate_ledger(collaboration["predictions"], load_rounds(rounds_path))
    selected = evaluate(collaboration["predictions"])
    predictions = evaluate_intervals(selected, coverage)
    return {
        "input_sha256": history_hash,
        "collaboration_sha256": hashlib.sha256(collaboration_path.read_bytes()).hexdigest(),
        "method": {
            "nominal_coverage": coverage,
            "residuals": "all earlier selected-forecast absolute errors of the same category",
            "quantile_rank": "ceil((n+1)*nominal_coverage); abstain if rank exceeds n",
            "same_day": "withhold all outcomes until after every prediction on that date",
        },
        "summaries": {
            "2025": summarize(predictions, "2025-01-01", "2026-01-01"),
            "2026": summarize(predictions, "2026-01-01", "2027-01-01"),
        },
        "excluded": collaboration["excluded"],
        "limitations": [
            "Nominal coverage is a target, not a guarantee; residuals may not be exchangeable over time.",
            "Observed coverage is retrospective and can be unstable for categories with few evaluated intervals.",
            "Saved expert predictions are not revalidated for historical data vintages by this stage.",
            "Intervals condition on the realized draw category and date; they do not forecast draw occurrence.",
            "Research only: no production forecasts or models are changed automatically.",
        ],
        "predictions": predictions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collaboration", type=Path, required=True)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.collaboration, args.rounds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summaries"]["2026"], indent=2))


if __name__ == "__main__":
    main()
