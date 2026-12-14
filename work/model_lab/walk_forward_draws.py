"""Past-only, category-conditional draw size and cutoff research benchmarks."""

import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
METHODS = ("last", "median3", "median5", "mean3")
MIN_COMPARISONS = 5
ERROR_WINDOW = 10
MIN_CALIBRATION = 10
NOMINAL_COVERAGE = 0.8


def load_rounds(path):
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not {"round", "date", "type", "itas", "crs"} <= set(reader.fieldnames):
            raise ValueError("Round history missing required columns")
        rows = []
        seen = set()
        for row in reader:
            day = date.fromisoformat(row["date"])
            kind, number = row["type"].strip(), row["round"].strip()
            if not kind or not number:
                raise ValueError(f"Missing round number or type on {day}")
            def number_value(key):
                value = float(row[key])
                if not math.isfinite(value) or value <= 0 or not value.is_integer():
                    raise ValueError(f"Invalid {key} in round {number}")
                return int(value)
            identity = (day, number, kind)
            if identity in seen:
                raise ValueError(f"Duplicate draw {identity}")
            seen.add(identity)
            rows.append({"date": day, "round": number, "type": kind,
                         "size": number_value("itas"), "cutoff": number_value("crs")})
    if not rows:
        raise ValueError("No rounds")
    return sorted(rows, key=lambda row: (row["date"], row["round"], row["type"]))


def candidates(history, field):
    values = [row[field] for row in history]
    return {
        "last": values[-1],
        "median3": statistics.median(values[-3:]),
        "median5": statistics.median(values[-5:]),
        "mean3": statistics.mean(values[-3:]),
    }


def calibrated_radius(errors):
    n = len(errors)
    if n < MIN_CALIBRATION:
        return None
    rank = math.ceil((n + 1) * NOMINAL_COVERAGE)
    if rank > n:
        return None
    return sorted(errors)[rank - 1]


def walk_forward(rounds):
    """Make predictions before ingesting any result from the target calendar day."""
    history = defaultdict(list)
    errors = defaultdict(lambda: {"size": [], "cutoff": []})
    residuals = defaultdict(lambda: {"size": [], "cutoff": []})
    predictions, excluded = [], []
    days = defaultdict(list)
    for row in rounds:
        days[row["date"]].append(row)
    for day in sorted(days):
        if len({r["type"] for r in days[day]}) != len(days[day]):
            raise ValueError(f"Multiple same-type draws on {day}; publication order is unknown")
        pending = []
        for row in days[day]:
            kind = row["type"]
            past = history[kind]
            if not past:
                excluded.append({"round": row["round"], "date": day.isoformat(), "type": kind,
                                 "reason": "no earlier same-type round"})
                continue
            result = {"round": row["round"], "date": day.isoformat(), "type": kind,
                      "prior_round_count": len(past), "latest_input_date": past[-1]["date"].isoformat()}
            for field in ("size", "cutoff"):
                forecasts = candidates(past, field)
                previous = errors[kind][field][-ERROR_WINDOW:]
                if len(previous) < MIN_COMPARISONS:
                    selected = "last"
                else:
                    selected = min(METHODS, key=lambda m: statistics.mean(e[m] for e in previous))
                estimate = forecasts[selected]
                radius = calibrated_radius(residuals[kind][field])
                result[field] = {
                    "actual": row[field], "last": forecasts["last"], "adaptive": estimate,
                    "candidates": forecasts,
                    "selected_method": selected, "selection_sample": len(previous),
                    "interval": None if radius is None else [max(0, estimate - radius), estimate + radius],
                    "calibration_sample": len(residuals[kind][field]),
                }
                pending.append((kind, field, forecasts, estimate, row[field]))
            predictions.append(result)
        for kind, field, forecasts, estimate, actual in pending:
            errors[kind][field].append({name: abs(value - actual) for name, value in forecasts.items()})
            residuals[kind][field].append(abs(estimate - actual))
        for row in days[day]:
            history[row["type"]].append(row)
    return predictions, excluded


def metric(rows, field):
    if not rows:
        return None
    eligible = [r[field] for r in rows]
    intervals = [v for v in eligible if v["interval"] is not None]
    result = {
        "n": len(eligible),
        "last_mae": statistics.mean(abs(v["last"] - v["actual"]) for v in eligible),
        "candidate_mae": {
            method: statistics.mean(abs(v["candidates"][method] - v["actual"]) for v in eligible)
            for method in METHODS
        },
        "adaptive_mae": statistics.mean(abs(v["adaptive"] - v["actual"]) for v in eligible),
        "adaptive_bias": statistics.mean(v["adaptive"] - v["actual"] for v in eligible),
        "interval_n": len(intervals),
        "interval_coverage": (
            statistics.mean(v["interval"][0] <= v["actual"] <= v["interval"][1] for v in intervals)
            if intervals else None
        ),
        "interval_mean_width": (
            statistics.mean(v["interval"][1] - v["interval"][0] for v in intervals) if intervals else None
        ),
    }
    if field == "cutoff":
        result["within_one"] = {
            "last": sum(abs(v["last"] - v["actual"]) <= 1 for v in eligible),
            "adaptive": sum(abs(v["adaptive"] - v["actual"]) <= 1 for v in eligible),
            "candidates": {
                method: sum(abs(v["candidates"][method] - v["actual"]) <= 1 for v in eligible)
                for method in METHODS
            },
        }
    return result


def summarize(predictions, start):
    selected = [r for r in predictions if r["date"] >= start]
    kinds = sorted({r["type"] for r in selected})
    return {
        "start": start, "rounds": len(selected),
        "overall": {field: metric(selected, field) for field in ("size", "cutoff")},
        "by_type": {
            kind: {field: metric([r for r in selected if r["type"] == kind], field)
                   for field in ("size", "cutoff")}
            for kind in kinds
        },
    }


def run(path):
    rounds = load_rounds(path)
    predictions, excluded = walk_forward(rounds)
    return {
        "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "last_input_date": rounds[-1]["date"].isoformat(),
        "method": {
            "forecast_origin": "before target date; category given, target date and draw occurrence are not forecast",
            "candidates": list(METHODS), "fallback": "last",
            "minimum_previous_comparisons": MIN_COMPARISONS,
            "selection_error_window": ERROR_WINDOW,
            "interval": "past adaptive absolute errors, finite-sample 80% empirical rank; not a coverage guarantee",
            "minimum_calibration_rounds": MIN_CALIBRATION,
        },
        "caveats": [
            "Conditions on the realized category; not a full draw occurrence, date or category forecast.",
            "Neither cutoff nor size uses the actual target draw size or cutoff.",
            "Strictly earlier draw dates only; historical publication timing and past data revisions are not independently archived.",
            "Research-only benchmarks, not the synthetic pool; existing pool parameters and snapshots are contaminated by later tuning.",
            "Selection, priors and interval choices are fixed research assumptions, not optimized or guaranteed to be best.",
            "Empirical residual intervals assume stability; changing policy, rare categories and selection effects can undermine coverage.",
            "Latest input date does not establish that later draws did not occur.",
        ],
        "summaries": {start: summarize(predictions, start) for start in ("2025-01-01", "2026-01-01")},
        "excluded": excluded,
        "predictions": predictions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "work/model_lab/walk_forward_draws.json")
    args = parser.parse_args()
    report = run(args.rounds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summaries"]["2026-01-01"]["overall"], indent=2))


if __name__ == "__main__":
    main()
