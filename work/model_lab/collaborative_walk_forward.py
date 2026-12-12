"""Research-only, all-category size and cutoff collaboration with pool signals."""

import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path

from work.model_lab.expert_meeting import model_forecasts, weights_for
from work.model_lab.rebuild_pool_walkforward import BANDS, whole
from work.model_lab.walk_forward_draws import (
    ERROR_WINDOW,
    METHODS,
    MIN_COMPARISONS,
    ROOT,
    candidates,
    load_rounds,
)


def load_snapshots(path):
    """Use first-associated local rows, which are not verified archival releases."""
    with path.open(encoding="utf-8", newline="") as handle:
        rows = sorted(csv.DictReader(handle), key=lambda r: (r["date"], r["round"]))
    snapshots = {}
    for row in rows:
        asof = row["asof"]
        if not asof or asof < "2025-01-01":
            continue
        asof, day = date.fromisoformat(asof), date.fromisoformat(row["date"])
        if asof > day:
            raise ValueError(f"Snapshot {asof} is after its associated round {day}")
        values = tuple(whole(row[field]) for _, _, _, field in BANDS)
        if sum(values) != whole(row["dd18"]):
            raise ValueError(f"Snapshot bands do not sum to total for {asof}")
        if asof not in snapshots:
            snapshots[asof] = {"asof": asof, "first_associated_round": day, "bands": values}
        elif snapshots[asof]["first_associated_round"] == day and snapshots[asof]["bands"] != values:
            raise ValueError(f"Conflicting snapshot values first associated with {day}")
    return sorted(snapshots.values(), key=lambda s: s["asof"])


def pool_signal(snapshots, day, last_cutoff):
    """Percentage change in the previous cutoff's public pool band."""
    available = [s for s in snapshots if s["first_associated_round"] < day]
    if len(available) < 2:
        return None
    before, latest = available[-2:]
    for index, (_, lo, hi, _) in enumerate(BANDS):
        if lo <= last_cutoff <= hi:
            a, b = before["bands"][index], latest["bands"][index]
            if a + b == 0:
                return None
            return {
                "value": 200.0 * (b - a) / (a + b),
                "band": [lo, hi],
                "previous_asof": before["asof"].isoformat(),
                "latest_asof": latest["asof"].isoformat(),
                "previous_first_associated_round": before["first_associated_round"].isoformat(),
                "latest_first_associated_round": latest["first_associated_round"].isoformat(),
            }
    return None


def pool_forecast(last_cutoff, signal, training):
    """Shrink the learned band-change/cutoff-change slope toward zero."""
    if signal is None or len(training) < 5:
        return None
    window = training[-10:]
    slope = sum(x * y for x, y in window) / (400.0 + sum(x * x for x, _ in window))
    adjustment = max(-50.0, min(50.0, slope * signal["value"]))
    return float(last_cutoff + adjustment)


def evaluate(rounds, snapshots, cec_forecasts=None):
    cec_forecasts = cec_forecasts or {}
    history = defaultdict(list)
    size_errors = defaultdict(list)
    cutoff_errors = {name: defaultdict(list) for name in
                     ("last_size", "shared_size", "shared_pool", "shared_all")}
    snapshot_dates = {s["asof"].isoformat(): s["first_associated_round"] for s in snapshots}
    pool_training = defaultdict(list)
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
            sizes = candidates(past, "size")
            previous_size_errors = size_errors[kind][-ERROR_WINDOW:]
            method = ("last" if len(previous_size_errors) < MIN_COMPARISONS else
                      min(METHODS, key=lambda m: statistics.mean(e[m] for e in previous_size_errors)))
            shared_size = sizes[method]
            signal = pool_signal(snapshots, day, past[-1]["cutoff"])
            pool = pool_forecast(past[-1]["cutoff"], signal, pool_training[kind])
            last_forecasts = model_forecasts(past, day, sizes["last"])
            shared_forecasts = model_forecasts(past, day, shared_size)
            cec = cec_forecasts.get(day.isoformat()) if kind == "CEC" else None
            cec_value = None
            if cec is not None:
                if (cec["itas"], cec["actual"], cec["prev_size"]) != (
                    row["size"], row["cutoff"], sizes["last"]
                ):
                    raise ValueError(f"CEC inputs or outcomes do not match for {day}")
                associated = snapshot_dates.get(cec["snapshot"])
                if associated is None or associated >= day:
                    raise ValueError(f"CEC snapshot not associated with an earlier round for {day}")
                cec_value = cec["pool_blind"]
                if not isinstance(cec_value, (int, float)) or not math.isfinite(cec_value):
                    raise ValueError(f"Invalid CEC pool forecast for {day}")
            forecasts = {
                "last_size": last_forecasts,
                "shared_size": shared_forecasts,
                "shared_pool": {**shared_forecasts, "pool_band": pool},
                "shared_all": {**shared_forecasts, "pool_band": pool, "cec_pool": cec_value},
            }
            weights = {name: weights_for(values, cutoff_errors[name][kind])
                       for name, values in forecasts.items()}
            estimates = {
                name: sum(values[expert] * weights[name][expert] for expert in weights[name])
                for name, values in forecasts.items()
            }
            predictions.append({
                "round": row["round"], "date": day.isoformat(), "type": kind,
                "latest_input_date": past[-1]["date"].isoformat(),
                "actual_size": row["size"], "actual_cutoff": row["cutoff"],
                "size_experts": sizes, "size_method": method, "shared_size": shared_size,
                "size_selection_history": len(previous_size_errors),
                "pool_signal": signal, "pool_training_count": len(pool_training[kind]),
                "cutoff_experts": forecasts, "weights": weights, "cutoff": estimates,
            })
            pending.append((kind, row, sizes, forecasts, signal, past[-1]["cutoff"]))
        for kind, row, sizes, forecasts, signal, previous_cutoff in pending:
            size_errors[kind].append({name: abs(value - row["size"]) for name, value in sizes.items()})
            for name, values in forecasts.items():
                cutoff_errors[name][kind].append({
                    expert: None if value is None else abs(value - row["cutoff"])
                    for expert, value in values.items()
                })
            if signal is not None:
                pool_training[kind].append((signal["value"], row["cutoff"] - previous_cutoff))
        for row in days[day]:
            history[row["type"]].append(row)
    return predictions, excluded


def summarize(predictions, start):
    rows = [r for r in predictions if r["date"] >= start]

    def metric(group):
        if not group:
            return None
        pool_available = [r for r in group if r["cutoff_experts"]["shared_pool"]["pool_band"] is not None]
        return {
            "n": len(group),
            "size_last_mae": statistics.mean(abs(r["size_experts"]["last"] - r["actual_size"]) for r in group),
            "size_shared_mae": statistics.mean(abs(r["shared_size"] - r["actual_size"]) for r in group),
            "cutoff_last_mae": statistics.mean(abs(r["cutoff_experts"]["last_size"]["last"] - r["actual_cutoff"]) for r in group),
            "cutoff_committee_mae": {
                name: statistics.mean(abs(r["cutoff"][name] - r["actual_cutoff"]) for r in group)
                for name in ("last_size", "shared_size", "shared_pool", "shared_all")
            },
            "pool_expert_available": len(pool_available),
            "cec_pool_expert_available": sum(
                r["cutoff_experts"]["shared_all"]["cec_pool"] is not None for r in group
            ),
            "pool_expert_mae_when_available": (
                statistics.mean(abs(r["cutoff_experts"]["shared_pool"]["pool_band"] - r["actual_cutoff"])
                                for r in pool_available) if pool_available else None
            ),
        }

    return {
        "overall": metric(rows),
        "by_type": {kind: metric([r for r in rows if r["type"] == kind])
                    for kind in sorted({r["type"] for r in rows})},
    }


def run(path, cec_path):
    rounds = load_rounds(path)
    snapshots = load_snapshots(path)
    history_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    cec_report = json.loads(cec_path.read_text(encoding="utf-8"))
    script = ROOT / "work/bt/backtest2026.py"
    if (cec_report["input_sha256"] != history_hash or
            cec_report["script_sha256"] != hashlib.sha256(script.read_bytes()).hexdigest()):
        raise ValueError("CEC pool report is stale or uses different source data")
    cec_rows = [r for r in cec_report["rows"] if r["type"] == "CEC"]
    cec_forecasts = {r["date"]: r for r in cec_rows}
    if len(cec_forecasts) != len(cec_rows):
        raise ValueError("CEC pool report contains duplicate dates")
    predictions, excluded = evaluate(rounds, snapshots, cec_forecasts)
    return {
        "input_sha256": history_hash,
        "cec_report_sha256": hashlib.sha256(cec_path.read_bytes()).hexdigest(),
        "latest_input_date": rounds[-1]["date"].isoformat(),
        "method": {
            "size": "select past-only last, median3, median5 or mean3 by previous same-type errors",
            "cutoff": "compare independently weighted committees using last size, shared predicted size, pool band expert, and available blind CEC pool expert",
            "pool_expert": "shrunken regression of prior same-type cutoff changes on prior public-band percentage changes; capped at 50 CRS points",
            "pool_data": "first-associated local round strictly before target; original snapshot publication and vintage are unverified",
        },
        "caveats": [
            "Research only. The target category and date are given, not predicted.",
            "No target outcome or actual target invitation count is used by a prediction; same-day outcomes are withheld.",
            "The pool signal is an aggregate score-band proxy, not the individual synthetic pool or category eligibility.",
            "The separate CEC pool expert assumes previous same-type size and abstains when its report has no forecast.",
            "Snapshot vintages, publication dates, and historical revisions are not independently verified.",
            "Pool regression, clipping, committee and size selection are retrospective research assumptions, not preregistered or guaranteed optimal.",
            "No automated monitoring, policy ingestion, or production model updates are implied.",
        ],
        "summaries": {start: summarize(predictions, start) for start in ("2025-01-01", "2026-01-01")},
        "excluded": excluded,
        "predictions": predictions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--cec-report", type=Path, default=ROOT / "work/model_lab/cec_pool_walkforward.json")
    parser.add_argument("--output", type=Path, default=ROOT / "work/model_lab/collaborative_walk_forward.json")
    args = parser.parse_args()
    report = run(args.rounds, args.cec_report)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summaries"]["2026-01-01"], indent=2))


if __name__ == "__main__":
    main()
