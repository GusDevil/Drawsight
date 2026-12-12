"""Evaluate a past-only adaptive blend of CEC baseline and pool forecasts."""

import argparse
import json
import math
from pathlib import Path


def _metric(errors):
    if not errors:
        return {"n": 0, "mae": None, "rmse": None, "bias": None}
    return {
        "n": len(errors),
        "mae": sum(abs(error) for error in errors) / len(errors),
        "rmse": math.sqrt(sum(error * error for error in errors) / len(errors)),
        "bias": sum(errors) / len(errors),
    }


def evaluate(rows, min_train=4):
    """Make each blend forecast using only earlier rows' scored predictions."""
    cec_rows = sorted(
        (row for row in rows if row.get("type") == "CEC"),
        key=lambda row: row["date"],
    )
    dates = [row["date"] for row in cec_rows]
    if len(dates) != len(set(dates)):
        raise ValueError("duplicate CEC forecast dates")

    required = ("actual", "naive", "pool_blind")
    for row in cec_rows:
        missing = [key for key in required if row.get(key) is None]
        if missing:
            raise ValueError(f"{row.get('date')}: missing required fields {missing}")

    forecasts = []
    for index in range(min_train, len(cec_rows)):
        training = cec_rows[:index]
        weight = min(
            (step / 20 for step in range(21)),
            key=lambda candidate: (
                sum(
                    abs(
                        candidate * row["pool_blind"]
                        + (1 - candidate) * row["naive"]
                        - row["actual"]
                    )
                    for row in training
                ),
                abs(candidate - 0.5),
            ),
        )
        current = cec_rows[index]
        prediction = math.floor(
            weight * current["pool_blind"]
            + (1 - weight) * current["naive"]
            + 0.5
        )
        forecasts.append({
            "date": current["date"],
            "actual": current["actual"],
            "weight_pool": weight,
            "challenger": prediction,
            "naive": current["naive"],
            "pool_blind": current["pool_blind"],
        })

    metrics = {}
    for method in ("challenger", "naive", "pool_blind"):
        metrics[method] = _metric([
            row[method] - row["actual"] for row in forecasts
        ])
    return {
        "candidate": "cec_past_only_adaptive_blend",
        "protocol": (
            "Chronological 2026 replay; first min_train outcomes warm up blend "
            "selection. Each later pool weight is selected from earlier rows only."
        ),
        "min_train": min_train,
        "scored_dates": [row["date"] for row in forecasts],
        "metrics": metrics,
        "forecasts": forecasts,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rows", type=Path, help="JSON rows emitted by backtest2026.py")
    parser.add_argument("--min-train", type=int, default=4)
    args = parser.parse_args()
    if args.min_train < 1:
        parser.error("--min-train must be at least 1")
    result = evaluate(json.loads(args.rows.read_text(encoding="utf-8")), args.min_train)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
