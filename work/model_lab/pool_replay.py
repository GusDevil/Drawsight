"""Reproduce a research-only grouped October 19 pool replay."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
SOURCE_FILES = (
    "sandbox/src/engine.py",
    "sandbox/src/run.py",
    "sandbox/src/tables.py",
    "sandbox/src/final_bt.py",
    "sandbox/data/library.npz",
    "sandbox/data/library_w1.npz",
    "sandbox/data/noc_mix_2025_26.csv",
    "sandbox/data/occ_targets_oct19_cat2.json",
    "sandbox/data/config_AF9.json",
    "recon/crs.py",
    "recon/hc_invitee_bands.json",
    "hc_noc/Healthcare_invitees_by_NOC_IRCC_data_2024_2026.csv",
    "hw/cec_listed.py",
    "hw/hw_list.py",
    "ee_model/data/ircc_rounds.csv",
)
OPTIONAL_FILES = ("recon/post_nov3_nophys.json",)
PYTHON_SOURCES = {
    "sandbox/src/engine.py",
    "sandbox/src/run.py",
    "sandbox/src/tables.py",
    "sandbox/src/final_bt.py",
}


def prepare_isolated_copy(root: Path, destination: Path) -> dict[str, str]:
    """Copy the exact required inputs and redirect legacy absolute paths."""
    manifest = {}
    source_work = root / "work"
    target_work = destination / "work"
    for relative in SOURCE_FILES + OPTIONAL_FILES:
        source = source_work / relative
        if not source.exists() and relative in OPTIONAL_FILES:
            continue
        data = source.read_bytes()
        manifest[relative] = hashlib.sha256(data).hexdigest()
        target = target_work / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if relative in PYTHON_SOURCES:
            target.write_bytes(data.replace(b"/home/claude/work", str(target_work).encode()))
        else:
            target.write_bytes(data)
    return manifest


@contextmanager
def observe_snapshots(pool_class: Any, asof_days: set[int]):
    """Observe as-of states without applying unpublished snapshot counts."""
    original_advance = pool_class.advance
    original_snapshot = pool_class.snapshot
    asof_bands: dict[int, Any] = {}
    reconciled_bands: dict[int, Any] = {}

    def advance(pool: Any, start: int, end: int) -> None:
        for day in sorted(asof_days - asof_bands.keys()):
            if start < day <= end:
                original_advance(pool, start, day)
                asof_bands[day] = pool.bands(day).copy()
                start = day
        original_advance(pool, start, end)

    def snapshot(pool: Any, day: int, actual: Any, previous: Any) -> Any:
        result = original_snapshot(pool, day, actual, previous)
        reconciled_bands[day] = pool.bands(day).copy()
        return result

    pool_class.advance = advance
    pool_class.snapshot = snapshot
    try:
        yield asof_bands, reconciled_bands
    finally:
        pool_class.advance = original_advance
        pool_class.snapshot = original_snapshot


def export_candidates(pool: Any, engine: Any, day: int, path: Path) -> None:
    """Write synthetic records with the components used by the legacy score."""
    import numpy as np
    import pandas as pd

    ix = pool.ids()
    score, cdn = pool.score(day, ix, parts=True)
    if getattr(engine.Pool, "lmi_challenger", False) and day >= engine.NOV3:
        from work.model_lab.lmi_policy import work_points

        work = work_points(cdn, pool.sp[ix])
        occupation = pool.lm_pts(ix, cdn)
        offers = pool.offer[ix]
        offer_wins = offers > work + occupation
        offer_increment = np.where(offer_wins, offers - work, 0)
        occupation_increment = np.where(offer_wins, 0, occupation)
        extra_lmi = {
            "qualifying_job_offer_value_scenario": offers,
            "canadian_work_length_points": work,
            "eligible_occupation_points_scenario": occupation,
            "nomination_increment_points": pool.nomination_gain(ix),
        }
    else:
        offer_increment = np.where(day >= engine.NOV3, pool.offer[ix], 0)
        occupation_increment = pool.lm_pts(ix, cdn) if day >= engine.NOV3 else np.zeros(len(ix), dtype=int)
        extra_lmi = (
            {"nomination_increment_points": pool.nomination_gain(ix)}
            if getattr(engine.Pool, "lmi_challenger", False) else {}
        )
    categories = {
        kind: pool.eligible(day, kind, ix, cdn)
        for kind in ("Healthcare", "STEM", "Trades", "Education", "Transport", "Physicians", "SeniorManagers", "Researchers")
    }
    frame = pd.DataFrame({
        "synthetic_id": ix, "noc_2011_estimate": np.asarray(pool.codes, dtype=object)[pool.noc[ix]],
        "crs_estimate": score, "score_adjustment_points": pool.adj[ix],
        "nominated_estimate": pool.nominated[ix],
        "cec_proxy": pool.eligible(day, "CEC", ix, cdn),
        "french_proxy": pool.eligible(day, "French", ix, cdn),
        **{f"{k.lower()}_eligibility_proxy": v for k, v in categories.items()},
        "age_estimate": ((day - pool.birth[ix]) / 365.25).astype(int),
        "education_index_estimate": pool.edu[ix],
        "canadian_education_points_estimate": pool.cedu[ix],
        "canadian_experience_years_estimate": cdn,
        "foreign_experience_years_estimate": pool.frn[ix],
        "in_canada_estimate": pool.incan[ix],
        "spouse_estimate": pool.sp[ix],
        "spouse_education_index_estimate": pool.sp_edu[ix],
        "spouse_canadian_experience_years_estimate": pool.sp_cdn[ix],
        "sibling_estimate": pool.sib[ix],
        "french_bonus_points_estimate": pool.frb[ix],
        "second_language_points_estimate": pool.fr2[ix],
        "job_offer_points_scenario": offer_increment,
        "occupation_points_scenario": occupation_increment,
        **extra_lmi,
        **{f"first_language_clb_{i + 1}_estimate": pool.clb[ix, i] for i in range(4)},
        **{f"spouse_language_clb_{i + 1}_estimate": pool.sp_clb[ix, i] for i in range(4)},
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as handle:
        frame.to_csv(handle, index=False)


def worker(work: Path, seed: int, output: Path, candidates: bool, scenario: str) -> None:
    import numpy as np
    import pandas as pd

    sys.path.insert(0, str(work / "sandbox/src"))
    import engine as engine
    import run as runner
    from final_bt import FINAL

    config = json.loads((work / "sandbox/data/config_AF9.json").read_text(encoding="utf-8"))
    config["lib_w"] = str(work / "sandbox/data/library_w1.npz")
    config["occ_recon"] = str(work / "sandbox/data/occ_targets_oct19_cat2.json")
    config.pop("occ_delta", None)
    params = {**runner.PRM, **FINAL, **config}
    if scenario == "post_inflow":
        params.update(learn_post=True, learn_inflow_post=0.5)
    date = lambda day: str((engine.D0 + pd.Timedelta(days=int(day))).date())
    round_table = pd.read_csv(work / "ee_model/data/ircc_rounds.csv", parse_dates=["date", "asof"])
    round_table = round_table[
        (round_table["date"] >= "2025-04-13") & (round_table["date"] <= "2026-12-09")
    ].sort_values(["date", "round"])
    seen = set()
    snapshot_days = {}
    for row in round_table.itertuples():
        if pd.notna(row.asof) and row.asof not in seen:
            seen.add(row.asof)
            if row.date >= pd.Timestamp("2026-10-19"):
                event_day, asof_day = engine.day(row.date), engine.day(row.asof)
                if event_day in snapshot_days or asof_day > event_day:
                    raise ValueError(f"Ambiguous snapshot dates for {row.date}")
                snapshot_days[event_day] = asof_day
    with observe_snapshots(engine.Pool, set(snapshot_days.values())) as (asof_bands, reconciled_bands):
        pool, snapshots, rounds = runner.run(params, seed=seed, end="2026-12-09", verbose=False)
    report_snapshots = []
    for snap in snapshots:
        if snap["day"] < engine.day("2026-10-19"):
            continue
        predicted = np.asarray(snap["pred"], dtype=float)
        actual = np.asarray(snap["actual"], dtype=float)
        error = predicted - actual
        asof_day = snapshot_days[snap["day"]]
        if asof_day not in asof_bands:
            raise ValueError(f"Did not observe snapshot as of {date(asof_day)}")
        asof = np.asarray(asof_bands[asof_day], dtype=float)
        reconciled = np.asarray(reconciled_bands[snap["day"]], dtype=float)
        report_snapshots.append({
            "reconciled_on_event_date": date(snap["day"]),
            "snapshot_as_of": date(asof_day),
            "predicted_total": int(predicted.sum()),
            "actual_total": int(actual.sum()),
            "mean_absolute_band_error": float(np.mean(np.abs(error))),
            "asof_predicted_total": int(asof.sum()),
            "asof_mean_absolute_band_error": float(np.mean(np.abs(asof - actual))),
            "post_reconciliation_total": int(reconciled.sum()),
            "post_reconciliation_mean_absolute_band_error": float(np.mean(np.abs(reconciled - actual))),
            "bands": [
                {"band": f"{lo}-{hi}", "predicted": int(predicted[i]),
                 "actual": int(actual[i]), "error": int(error[i]),
                 "asof_predicted": int(asof[i]), "asof_error": int(asof[i] - actual[i]),
                 "post_reconciliation": int(reconciled[i])}
                for i, (_, lo, hi) in enumerate(engine.BANDS)
            ],
        })

    ix = pool.ids()
    score, cdn = pool.score(pool._t_last, ix, parts=True)
    bands = engine.band_of(score)
    cec = pool.eligible(pool._t_last, "CEC", ix, cdn)
    french = pool.eligible(pool._t_last, "French", ix, cdn)
    nominated = pool.nominated[ix]
    categories = {
        kind: pool.eligible(pool._t_last, kind, ix, cdn)
        for kind in ("Healthcare", "STEM", "Trades", "Education", "Transport", "Physicians", "SeniorManagers", "Researchers")
    }
    summary = {
        "seed": seed,
        "scenario": scenario,
        "as_of_event": date(pool._t_last),
        "pool_total": len(ix),
        "nominees": int(nominated.sum()),
        "cec_proxy": int(cec.sum()),
        "french_proxy": int(french.sum()),
        "category_eligibility_proxies": {k: int(v.sum()) for k, v in categories.items()},
        "bands": {
            f"{lo}-{hi}": int((bands == i).sum())
            for i, (_, lo, hi) in enumerate(engine.BANDS)
        },
        "snapshot_diagnostics": report_snapshots,
        "rounds": [
            {"date": date(r["day"]), "round": r["round"], "type": r["kind"],
             "size": r["size"], "predicted": r["pred"], "actual": r["actual"]}
            for r in rounds if r["day"] >= engine.day("2026-10-20")
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / f"pool_replay_seed_{seed}.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    if candidates:
        export_candidates(pool, engine, pool._t_last, output / f"synthetic_pool_seed_{seed}.csv.gz")
    print(f"seed {seed}: {len(ix):,} synthetic profiles on {summary['as_of_event']}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, nargs="+", default=[3, 7, 11])
    parser.add_argument("--output-dir", type=Path, default=ROOT / "work/model_lab/pool_replay_results")
    parser.add_argument("--write-candidates", action="store_true")
    parser.add_argument("--scenario", choices=("baseline", "post_inflow"), default="baseline")
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if args.worker:
        if len(args.seeds) != 1:
            parser.error("worker requires one seed")
        worker(args.worker, args.seeds[0], output, args.write_candidates, args.scenario)
        return
    if len(set(args.seeds)) != len(args.seeds) or any(seed < 0 for seed in args.seeds):
        parser.error("seeds must be unique non-negative integers")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="drawsight-pool-replay-") as temp:
        work = Path(temp)
        manifest = prepare_isolated_copy(ROOT, work)
        for seed in args.seeds:
            command = [
                sys.executable, str(Path(__file__).resolve()), "--worker", str(work / "work"),
                "--seeds", str(seed), "--output-dir", str(output),
                "--scenario", args.scenario,
            ]
            if args.write_candidates:
                command.append("--write-candidates")
            subprocess.run(command, check=True)
    (output / "manifest.json").write_text(json.dumps({
        "input_sha256": manifest,
        "seeds": args.seeds,
        "scenario": args.scenario,
        "configuration": "config_AF9 plus FINAL, grouped October 19 reset, inverse occupation adjustment disabled",
        "caveats": [
            "Retrospective diagnostic; settings were tuned using later data and are not point-in-time validated.",
            "The grouped reset does not reproduce original NOC-by-program cell counts or absolute totals.",
            "NOC codes are 2011-based estimates, not the table's NOC 2021 values.",
            "Snapshots are reconciled on the round publication date, not the snapshot as-of date.",
            "As-of observations split stochastic advance intervals and can change simulated trajectories.",
            "Candidate records are synthetic; program and category eligibility are model proxies.",
            "Scores include simulator adjustments and scenario-dependent points, not only verified CRS inputs.",
            "The legacy engine's dated policy and points assumptions have not been independently verified in this replay.",
            "Final pool is immediately after the last replayed round; it is not an observed present-day pool.",
        ],
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
