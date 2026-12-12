"""One-step aggregate pool-band forecasts without retrospective reconciliation."""

import argparse
import hashlib
import json
import statistics
from pathlib import Path

from work.model_lab.collaborative_walk_forward import load_snapshots
from work.model_lab.rebuild_pool_walkforward import BANDS
from work.model_lab.walk_forward_draws import ROOT


def evaluate(snapshots):
    results, excluded = [], []
    for target in snapshots:
        day = target["asof"]
        available = [s for s in snapshots if s["asof"] < day and s["first_associated_round"] < day]
        if not available:
            excluded.append(day.isoformat())
            continue
        latest = available[-1]
        previous = available[-2] if len(available) > 1 else None
        errors = [r for r in results if r["target_first_associated_round"] < day.isoformat()][-10:]
        forecasts = []
        for i, (name, _, _, _) in enumerate(BANDS):
            last = latest["bands"][i]
            trend = None
            if previous is not None:
                old_gap = (latest["asof"] - previous["asof"]).days
                horizon = (day - latest["asof"]).days
                if old_gap <= 0:
                    raise ValueError("Pool snapshots must have distinct as-of dates")
                trend = max(0.0, last + (last - previous["bands"][i]) * horizon / old_gap)
            comparable = [r["bands"][i] for r in errors if r["bands"][i]["trend"] is not None]
            method = "last"
            if trend is not None and len(comparable) >= 5:
                last_error = statistics.mean(abs(b["last"] - b["actual"]) for b in comparable)
                trend_error = statistics.mean(abs(b["trend"] - b["actual"]) for b in comparable)
                if trend_error < last_error:
                    method = "trend"
            forecasts.append({
                "band": name, "actual": target["bands"][i], "last": last, "trend": trend,
                "selected": last if method == "last" else trend, "method": method,
                "prior_comparisons": len(comparable),
            })
        results.append({
            "target_asof": day.isoformat(),
            "target_first_associated_round": target["first_associated_round"].isoformat(),
            "input_asof": latest["asof"].isoformat(),
            "input_first_associated_round": latest["first_associated_round"].isoformat(),
            "previous_input_asof": previous["asof"].isoformat() if previous else None,
            "horizon_days": (day - latest["asof"]).days,
            "bands": forecasts,
        })
    return results, excluded


def summarize(results, start):
    rows = [r for r in results if r["target_asof"] >= start]
    if not rows:
        return None
    with_trend = [r for r in rows if r["bands"][0]["trend"] is not None]

    def band_mae(group, key):
        return statistics.mean(abs(b[key] - b["actual"]) for r in group for b in r["bands"])

    def total_mae(group, key):
        return statistics.mean(abs(sum(b[key] for b in r["bands"]) -
                                   sum(b["actual"] for b in r["bands"])) for r in group)

    by_band = {}
    for i, (name, _, _, _) in enumerate(BANDS):
        bands = [row["bands"][i] for row in rows]
        by_band[name] = {
            "n": len(bands),
            "mae": {method: statistics.mean(abs(b[method] - b["actual"]) for b in bands)
                    for method in ("last", "selected")},
            "bias": {method: statistics.mean(b[method] - b["actual"] for b in bands)
                     for method in ("last", "selected")},
        }

    return {
        "snapshots": len(rows),
        "band_count": len(BANDS),
        "by_band": by_band,
        "mean_band_mae": {name: band_mae(rows, name) for name in ("last", "selected")},
        "total_pool_mae": {name: total_mae(rows, name) for name in ("last", "selected")},
        "trend_common_snapshots": len(with_trend),
        "trend_common_band_mae": ({name: band_mae(with_trend, name)
                                    for name in ("last", "trend", "selected")} if with_trend else None),
        "trend_common_total_mae": ({name: total_mae(with_trend, name)
                                     for name in ("last", "trend", "selected")} if with_trend else None),
    }


def run(path):
    snapshots = load_snapshots(path)
    results, excluded = evaluate(snapshots)
    return {
        "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "method": {
            "target": "actual next snapshot as-of date, treated as a known scenario",
            "last": "repeat last available aggregate score-band counts",
            "trend": "extrapolate last two available band counts linearly, floored at zero",
            "selected": "select per band by previous 10 available snapshot errors, with five comparisons required",
        },
        "caveats": [
            "Research only: public pool bands, not an individual pool or category-membership forecast.",
            "First associated local round must precede the target as-of date; original publication dates and vintages are unverified.",
            "Target as-of date is supplied retrospectively; publication timing and future snapshot occurrence are not forecast.",
            "Bands are predicted independently, and total is their sum; no aggregate reconciliation is performed.",
            "Adaptive choices, trend model and retrospective data are not preregistered or guaranteed to improve future errors.",
        ],
        "summaries": {start: summarize(results, start) for start in ("2025-01-01", "2026-01-01")},
        "excluded": excluded,
        "predictions": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "work/model_lab/pool_band_walk_forward.json")
    args = parser.parse_args()
    report = run(args.rounds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summaries"]["2026-01-01"], indent=2))


if __name__ == "__main__":
    main()
