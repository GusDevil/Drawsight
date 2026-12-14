"""Research-only cutoff forecasts from earlier same-category draw transitions."""

import argparse
import hashlib
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

from work.model_lab.walk_forward_draws import ROOT, load_rounds


def analogue_forecast(past, day):
    last = past[-1]
    gap = (day - last["date"]).days
    if gap <= 0:
        raise ValueError("Historical inputs must precede the target date")
    if len(past) < 6:
        return last["cutoff"]
    transitions = []
    for previous, outcome in zip(past, past[1:]):
        historical_gap = (outcome["date"] - previous["date"]).days
        if historical_gap <= 0:
            raise ValueError("Historical same-category dates must increase")
        distance = (
            ((previous["cutoff"] - last["cutoff"]) / 25) ** 2
            + math.log(historical_gap / gap) ** 2
            + math.log(previous["size"] / last["size"]) ** 2
        )
        transitions.append((distance, outcome["date"], outcome["cutoff"] - previous["cutoff"]))
    nearest = sorted(transitions)[:3]
    return last["cutoff"] + statistics.median(item[2] for item in nearest)


def evaluate(rounds):
    history = defaultdict(list)
    days = defaultdict(list)
    for row in rounds:
        days[row["date"]].append(row)
    predictions, excluded = [], []
    for day, day_rows in sorted(days.items()):
        if len({r["type"] for r in day_rows}) != len(day_rows):
            raise ValueError(f"Multiple same-type draws on {day}; publication order is unknown")
        for row in day_rows:
            past = history[row["type"]]
            if not past:
                excluded.append({"round": row["round"], "date": day.isoformat(), "type": row["type"]})
                continue
            predictions.append({
                "round": row["round"], "date": day.isoformat(), "type": row["type"],
                "latest_input_date": past[-1]["date"].isoformat(), "prior_round_count": len(past),
                "actual_cutoff": row["cutoff"], "last": past[-1]["cutoff"],
                "analogue": analogue_forecast(past, day),
            })
        for row in day_rows:
            history[row["type"]].append(row)
    return predictions, excluded


def summarize(predictions, start):
    selected = [r for r in predictions if r["date"] >= start]

    def metric(group):
        if not group:
            return None
        result = {"n": len(group)}
        for method in ("last", "analogue"):
            errors = [abs(r[method] - r["actual_cutoff"]) for r in group]
            result[method] = {
                "exact": sum(e == 0 for e in errors),
                "within_one": sum(e <= 1 for e in errors),
                "within_five": sum(e <= 5 for e in errors),
                "mae": statistics.mean(errors),
            }
        return result

    return {
        "overall": metric(selected),
        "by_type": {kind: metric([r for r in selected if r["type"] == kind])
                    for kind in sorted({r["type"] for r in selected})},
    }


def run(path):
    rounds = load_rounds(path)
    predictions, excluded = evaluate(rounds)
    return {
        "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "latest_input_date": rounds[-1]["date"].isoformat(),
        "method": (
            "Median cutoff change among the three nearest earlier same-category transitions, "
            "matched on prior cutoff, gap and previous size; use last cutoff below six prior rounds."
        ),
        "caveats": [
            "Research only; not a pool simulation, live forecast or production model.",
            "Category and target date are supplied; target invitation count and cutoff are not used.",
            "Only earlier draw dates are used; publication times and revisions are not independently verified.",
            "Parameters and comparisons are exploratory, not a locked holdout or proof of prospective skill.",
        ],
        "summaries": {start: summarize(predictions, start) for start in ("2025-01-01", "2026-01-01")},
        "excluded": excluded,
        "predictions": predictions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.rounds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summaries"]["2026-01-01"], indent=2))


if __name__ == "__main__":
    main()
