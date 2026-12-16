"""Explore PNP-specific, past-only cutoff forecasts without using target draw size."""

import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path

from work.model_lab.walk_forward_draws import ROOT, load_rounds


def trend_forecast(history, window, penalty):
    last = history[-1]["cutoff"]
    baseline = statistics.mean(row["cutoff"] for row in history[-3:])
    transitions = [(math.log(b["size"] / a["size"]), b["cutoff"] - a["cutoff"])
                   for a, b in zip(history, history[1:])]
    # Train on the previous size change, never the unknown target invitation count.
    examples = list(zip(transitions, transitions[1:]))[-window:]
    if len(examples) < 5:
        return baseline
    xs = [previous[0] for previous, _ in examples]
    ys = [outcome[1] for _, outcome in examples]
    mean_x, mean_y = statistics.mean(xs), statistics.mean(ys)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / (
        sum((x - mean_x) ** 2 for x in xs) + penalty)
    change = mean_y + slope * (transitions[-1][0] - mean_x)
    return max(1.0, last + max(-50.0, min(50.0, change)))


def forecast(history):
    baseline = statistics.mean(row["cutoff"] for row in history[-3:])
    return baseline, trend_forecast(history, 20, 10)


TUNING_GRID = (("last", None, None), ("mean3", None, None)) + tuple(
    (f"trend-{window}-{penalty}", window, penalty)
    for window in (10, 20, 40) for penalty in (1, 10, 100)
)
TUNING_MIN_TRAIN = 7
TUNING_MIN_VALIDATION = 8
TUNING_VALIDATION_WINDOW = 12


def tuned_forecast(history):
    """Choose a candidate using only earlier rolling-origin validation forecasts."""
    def prediction(spec, prior):
        name, window, penalty = spec
        if name == "last":
            return prior[-1]["cutoff"]
        if name == "mean3":
            return statistics.mean(row["cutoff"] for row in prior[-3:])
        return trend_forecast(prior, window, penalty)

    start = max(TUNING_MIN_TRAIN, len(history) - TUNING_VALIDATION_WINDOW)
    origins = range(start, len(history))
    if len(origins) < TUNING_MIN_VALIDATION:
        return history[-1]["cutoff"], "last", len(origins)
    errors = [
        statistics.mean(abs(prediction(spec, history[:index]) - history[index]["cutoff"]) for index in origins)
        for spec in TUNING_GRID
    ]
    best = min(range(len(TUNING_GRID)), key=lambda index: (errors[index], index))
    if best and errors[best] >= 0.95 * errors[0]:
        best = 0
    return prediction(TUNING_GRID[best], history), TUNING_GRID[best][0], len(origins)


def evaluate(rounds):
    history, predictions = [], []
    pnp = [row for row in rounds if row["type"] == "PNP"]
    for row in pnp:
        if history and row["date"] <= history[-1]["date"]:
            raise ValueError("Ambiguous same-day PNP draws")
        if history:
            baseline, candidate = forecast(history)
            tuned, selected, validation_rounds = tuned_forecast(history)
            predictions.append({
                "round": row["round"], "date": row["date"].isoformat(),
                "latest_input_date": history[-1]["date"].isoformat(),
                "prior_round_count": len(history), "actual": row["cutoff"],
                "last": history[-1]["cutoff"], "mean3": baseline, "candidate": candidate,
                "tuned": tuned, "tuned_method": selected, "tuning_validation_rounds": validation_rounds,
            })
        history.append(row)
    return predictions


def summarize(rows, start, end):
    selected = [row for row in rows if start <= row["date"] < end]
    result = {"n": len(selected)}
    for method in ("last", "mean3", "candidate", "tuned"):
        errors = [abs(row[method] - row["actual"]) for row in selected]
        result[method] = {"within_one": sum(error <= 1 for error in errors),
                          "mae": statistics.mean(errors) if errors else None}
    return result


def run(path):
    rows = evaluate(load_rounds(path))
    return {
        "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "method": "Shrinkage regression of prior PNP cutoff changes on the preceding size change; "
                  "fallback to mean of the last three cutoffs with fewer than five training pairs.",
        "tuned_method": "At each target, compare a fixed grid of shrinkage/window settings and mean3 "
                        "with last-cutoff on up to 12 earlier rolling-origin forecasts. Require eight "
                        "validation forecasts and a 5% MAE advantage over last; otherwise use last.",
        "summaries": {str(year): summarize(rows, f"{year}-01-01", f"{year + 1}-01-01")
                      for year in (2025, 2026)},
        "predictions": rows,
        "limitations": [
            "Research only: not a production forecast or a promotion recommendation.",
            "Target category and date are supplied; target invitation size is not used.",
            "Dates do not prove historical availability; input vintages and revisions are not fully verified.",
            "Model and periods are exploratory; prospective paired evaluation is required.",
            "The tuning grid and thresholds were chosen retrospectively, and validation folds are not a locked holdout.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.rounds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summaries"], indent=2))


if __name__ == "__main__":
    main()
