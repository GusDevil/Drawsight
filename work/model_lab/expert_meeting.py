"""Time-ordered research committee for category-conditional cutoff forecasts."""

import argparse
import hashlib
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

import numpy as np

from work.model_lab.walk_forward_draws import ROOT, load_rounds


EXPERTS = ("last", "median4", "flow", "level")
MIN_COMPARISONS = 5
ERROR_WINDOW = 10
ERROR_FLOOR = 5.0


def model_forecasts(past, day, assumed_size):
    """Evaluate the existing history-based flow and level formulas on earlier rounds."""
    last = past[-1]["cutoff"]
    gap = (day - past[-1]["date"]).days
    if gap <= 0:
        raise ValueError("Expert inputs must precede the target date")
    predictions = {
        "last": float(last),
        "median4": float(statistics.median(r["cutoff"] for r in past[-4:])),
        "flow": None, "level": None,
    }
    if len(past) >= 4:
        window = past[-11:]
        gaps = np.array([(b["date"] - a["date"]).days for a, b in zip(window, window[1:])])
        sizes = np.array([r["size"] for r in window[1:]])
        changes = np.diff([r["cutoff"] for r in window])
        if np.any(gaps <= 0):
            raise ValueError("Historical same-type dates must be strictly increasing")
        coefs = np.linalg.lstsq(np.column_stack((gaps, -sizes)), changes, rcond=None)[0]
        if np.all(coefs >= 0):
            predictions["flow"] = float(last + coefs[0] * gap - coefs[1] * assumed_size)
    if len(past) >= 5:
        window = past[-11:]
        gaps = np.array([(b["date"] - a["date"]).days for a, b in zip(window, window[1:])])
        sizes = np.array([r["size"] for r in window[1:]]) / 1000
        cuts = np.array([r["cutoff"] for r in window[1:]])
        matrix = np.column_stack((np.ones(len(gaps)), np.log(gaps), -sizes))
        coefs = np.linalg.lstsq(matrix, cuts, rcond=None)[0]
        if coefs[1] >= 0 and coefs[2] >= 0:
            predictions["level"] = float(coefs[0] + coefs[1] * np.log(gap) - coefs[2] * assumed_size / 1000)
        else:
            coefs = np.linalg.lstsq(matrix[:, :2], cuts, rcond=None)[0]
            if coefs[1] >= 0:
                predictions["level"] = float(coefs[0] + coefs[1] * np.log(gap))
    for name, value in predictions.items():
        if value is not None and not math.isfinite(value):
            raise ValueError(f"{name} produced non-finite forecast")
    return predictions


def weights_for(predictions, prior_errors):
    raw = {}
    for expert, value in predictions.items():
        errors = [row[expert] for row in prior_errors[-ERROR_WINDOW:] if row.get(expert) is not None]
        if value is not None and len(errors) >= MIN_COMPARISONS:
            raw[expert] = 1.0 / (statistics.mean(errors) + ERROR_FLOOR)
    if not raw:
        return {"last": 1.0}
    total = sum(raw.values())
    return {name: weight / total for name, weight in raw.items()}


def evaluate(rounds):
    history = defaultdict(list)
    prior_errors = defaultdict(list)
    days = defaultdict(list)
    for row in rounds:
        days[row["date"]].append(row)
    predictions, excluded = [], []
    for day in sorted(days):
        if len({r["type"] for r in days[day]}) != len(days[day]):
            raise ValueError(f"Multiple same-type draws on {day}; publication order is unknown")
        pending = []
        for row in days[day]:
            kind = row["type"]
            past = history[kind]
            if not past:
                excluded.append({"round": row["round"], "date": day.isoformat(), "type": kind})
                continue
            assumed_size = past[-1]["size"]
            forecasts = model_forecasts(past, day, assumed_size)
            weights = weights_for(forecasts, prior_errors[kind])
            committee = sum(forecasts[name] * weight for name, weight in weights.items())
            predictions.append({
                "round": row["round"], "date": day.isoformat(), "type": kind,
                "latest_input_date": past[-1]["date"].isoformat(), "prior_round_count": len(past),
                "assumed_size": assumed_size, "actual_size": row["size"], "actual_cutoff": row["cutoff"],
                "experts": forecasts, "weights": weights, "committee": committee,
                "selection_history": min(len(prior_errors[kind]), ERROR_WINDOW),
            })
            pending.append((kind, forecasts, row["cutoff"]))
        for kind, forecasts, actual in pending:
            prior_errors[kind].append({name: None if value is None else abs(value - actual)
                                       for name, value in forecasts.items()})
        for row in days[day]:
            history[row["type"]].append(row)
    return predictions, excluded


def summarize(predictions, start):
    rows = [r for r in predictions if r["date"] >= start]
    def metric(group):
        if not group:
            return None
        return {
            "n": len(group),
            "last_mae": statistics.mean(abs(r["experts"]["last"] - r["actual_cutoff"]) for r in group),
            "committee_mae": statistics.mean(abs(r["committee"] - r["actual_cutoff"]) for r in group),
            "committee_bias": statistics.mean(r["committee"] - r["actual_cutoff"] for r in group),
            "within_one": {
                "last": sum(abs(r["experts"]["last"] - r["actual_cutoff"]) <= 1 for r in group),
                "committee": sum(abs(r["committee"] - r["actual_cutoff"]) <= 1 for r in group),
            },
            "experts": {
                name: {
                    "n": len(available),
                    "mae": statistics.mean(abs(r["experts"][name] - r["actual_cutoff"]) for r in available)
                           if available else None,
                    "within_one": sum(abs(r["experts"][name] - r["actual_cutoff"]) <= 1
                                      for r in available),
                }
                for name in EXPERTS
                for available in [[r for r in group if r["experts"][name] is not None]]
            },
        }
    return {
        "overall": metric(rows),
        "by_type": {kind: metric([r for r in rows if r["type"] == kind])
                    for kind in sorted({r["type"] for r in rows})},
    }


def run(path):
    rounds = load_rounds(path)
    predictions, excluded = evaluate(rounds)
    return {
        "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "latest_input_date": rounds[-1]["date"].isoformat(),
        "method": {
            "experts": list(EXPERTS), "size_assumption": "previous same-type invitation count",
            "selection": "inverse (mean absolute error + 5), last 10 prior outcomes; minimum 5; else last cutoff",
            "flow_and_level_source": "work/bt/improve_cat.py",
        },
        "caveats": [
            "The draw type and scenario date are supplied; target invitation count and cutoff are not used in predictions.",
            "Training uses strictly earlier dates; archived revision and publication timestamps were not independently verified.",
            "Committee parameters and expert formulas are research assumptions, not guaranteed optimal or calibrated.",
            "Model comparisons are exploratory and missing experts have different sample sizes.",
            "Within-one counts use unrounded research predictions, not necessarily published forecast rounding.",
            "Synthetic-pool results are excluded because their full historical inputs were not proven point-in-time safe.",
            "Data ends at the latest locally recorded draw; later completeness is unverified.",
        ],
        "summaries": {start: summarize(predictions, start) for start in ("2025-01-01", "2026-01-01")},
        "excluded": excluded,
        "predictions": predictions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "work/model_lab/expert_meeting.json")
    args = parser.parse_args()
    report = run(args.rounds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summaries"]["2026-01-01"]["overall"], indent=2))


if __name__ == "__main__":
    main()
