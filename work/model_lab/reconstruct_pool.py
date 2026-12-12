"""Retrospectively reconcile pool snapshots on their as-of dates."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from work.model_lab.pool_replay import ROOT, export_candidates, prepare_isolated_copy


def retime_snapshots(events, asof_by_publication, first_retimed_day):
    """Move known snapshots to their as-of dates, preserving the draw order."""
    scheduled = []
    for index, (day, kind, snapshot, payload) in enumerate(events):
        if snapshot is not None and day >= first_retimed_day:
            if day not in asof_by_publication:
                raise ValueError(f"missing snapshot as-of date for day {day}")
            asof = asof_by_publication[day]
            if asof > day:
                raise ValueError(f"snapshot as-of date follows publication day {day}")
            scheduled.append((asof, 0, index, "snapshot", snapshot, day))
            snapshot = None
        scheduled.append((day, 1, index, kind, snapshot, payload))
    return sorted(scheduled, key=lambda event: event[:3])


def worker(work, output, seed, end, lmi_challenger=False):
    import numpy as np
    import pandas as pd

    sys.path.insert(0, str(work / "sandbox/src"))
    import engine
    import run as runner
    from final_bt import FINAL

    config = json.loads((work / "sandbox/data/config_AF9.json").read_text(encoding="utf-8"))
    config["lib_w"] = str(work / "sandbox/data/library_w1.npz")
    config["occ_recon"] = str(work / "sandbox/data/occ_targets_oct19_cat2.json")
    config.pop("occ_delta", None)
    params = {**runner.PRM, **FINAL, **config}
    if lmi_challenger:
        params["cap_nomination_additional"] = True
    table = pd.read_csv(work / "ee_model/data/ircc_rounds.csv", parse_dates=["date", "asof"])
    table = table[(table.date >= "2025-04-13") & (table.date <= end)].sort_values(["date", "round"])
    seen = set()
    dates = {}
    for row in table.itertuples():
        if pd.notna(row.asof) and row.asof not in seen:
            seen.add(row.asof)
            publication, asof = engine.day(row.date), engine.day(row.asof)
            if publication in dates:
                raise ValueError(f"multiple snapshots on publication day {row.date}")
            dates[publication] = asof

    events = runner.load_events("2025-04-13", end)
    if not events or events[0][2] is None:
        raise ValueError("the first event must include a snapshot")
    scheduled = retime_snapshots(events, dates, engine.day("2026-10-19"))
    end_day = engine.day(end)
    scheduled.append((end_day, 2, len(events), "end", None, None))
    scheduled.sort(key=lambda event: event[:3])
    rng = np.random.default_rng(seed)
    pool = engine.Pool(engine.Library(w=params.get("lib_w")), dict(params), rng)
    first_day, _, initial, _ = events[0]
    for band in range(engine.NB - 1):
        pool.enter_band(band, int(initial[band]), first_day, first_day - 365)
    pool.nominate(int(initial[-1]), first_day)
    pool.snapshot(first_day, initial, None)

    previous_event = previous_snapshot = first_day
    occ = json.loads(Path(params["occ_recon"]).read_text(encoding="utf-8"))
    occ_day = engine.day(occ["date"])
    nov3_done = False
    first = True
    snapshots, rounds = [], []
    date = lambda day: str((engine.D0 + pd.Timedelta(days=int(day))).date())
    output.mkdir(parents=True, exist_ok=True)
    for day, _, _, kind, snapshot, payload in scheduled:
        if occ is not None and day > occ_day and previous_event <= occ_day:
            pool.advance(previous_event, occ_day)
            pool.occ_recon(occ_day, occ)
            previous_event, occ = occ_day, None
        pool._t_last = previous_event
        if not nov3_done and day >= engine.NOV3:
            pool.advance(previous_event, engine.NOV3)
            if params.get("pile_share"):
                pool.pile_info = pool.set_pile_share(engine.NOV3 - 1, params["pile_share"])
            pool.nov3(engine.NOV3)
            previous_event, nov3_done = engine.NOV3, True
        pool.advance(previous_event, day)
        previous_event = day
        if kind == "round" and not first:
            typ, size, cutoff, number = payload
            predicted = pool.predict(day, typ, size)
        else:
            predicted = None
        if snapshot is not None and not first:
            before, _ = pool.snapshot(day, snapshot, previous_snapshot)
            previous_snapshot = day
            after = pool.bands(day)
            if kind == "snapshot":
                actual = np.asarray(snapshot, dtype=int)
                snapshots.append({
                    "as_of": date(day),
                    "published_with_round_on": date(payload),
                    "actual_total": int(actual.sum()),
                    "before_total": int(before.sum()),
                    "after_total": int(after.sum()),
                    "bands": [
                        {"band": f"{lo}-{hi}", "actual": int(actual[i]), "before": int(before[i]),
                         "after": int(after[i]), "remaining_error": int(after[i] - actual[i])}
                        for i, (_, lo, hi) in enumerate(engine.BANDS)
                    ],
                })
                if date(day) == "2026-12-06":
                    export_candidates(pool, engine, day, output / f"synthetic_snapshot_2026-12-06_seed_{seed}.csv.gz")
        if kind == "round":
            typ, size, cutoff, number = payload
            rec = pool.round(day, typ, size, cutoff)
            if day >= engine.day("2026-10-20"):
                rounds.append({
                    "date": date(day), "round": number, "type": typ, "size": size,
                    "retrospective_implied_cutoff": predicted, "actual_cutoff": cutoff,
                })
        if kind != "end":
            first = False
    pool._t_last = end_day
    final_bands = pool.bands(end_day)
    export_candidates(pool, engine, end_day, output / f"synthetic_pool_{end}_seed_{seed}.csv.gz")
    report = {
        "seed": seed,
        "points_policy": "lmi_challenger" if lmi_challenger else "legacy_scenario",
        "as_of": end,
        "latest_local_round_date": str(table.date.max().date()),
        "pool_total": int(final_bands.sum()),
        "bands": {f"{lo}-{hi}": int(final_bands[i]) for i, (_, lo, hi) in enumerate(engine.BANDS)},
        "snapshots": snapshots,
        "rounds": rounds,
        "caveats": [
            "Retrospective reconstruction: snapshots are applied at their as-of dates before publication.",
            "This is not a point-in-time forecast; reconstructed cutoffs are not independent validation.",
            "No draws after the latest local round are included; external completeness was not verified.",
            "The pool advances after the last known draw using model assumptions, not observed arrivals or exits.",
            "Individual records, NOC 2011 assignments, program eligibility and scores are modeled estimates.",
            "The original NOC 2021 by program and score table is unavailable; grouped targets do not reproduce its cells.",
            "The October 19 occupation derivative is a dated constraint, not a current or privileged official source.",
            "Matching aggregate snapshot bands does not validate hidden occupations or individual characteristics.",
            "Simulator policy and points assumptions have not been independently verified for this reconstruction.",
        ],
    }
    (output / f"reconstruction_seed_{seed}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"seed {seed}: {report['pool_total']:,} synthetic profiles on {end}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--end", default="2026-12-12")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "work/model_lab/reconstruction")
    parser.add_argument("--lmi-challenger", action="store_true", help="use the research-only work-or-offer scoring challenger")
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.seed < 0:
        parser.error("seed must be non-negative")
    if args.worker:
        if args.lmi_challenger:
            sys.path.insert(0, str(args.worker / "sandbox/src"))
            import engine
            from work.model_lab.lmi_policy import corrected_lmi

            with corrected_lmi(engine):
                worker(args.worker, args.output_dir.resolve(), args.seed, args.end, True)
        else:
            worker(args.worker, args.output_dir.resolve(), args.seed, args.end)
        return
    if args.lmi_challenger and args.output_dir.resolve() == (ROOT / "work/model_lab/reconstruction").resolve():
        parser.error("--lmi-challenger requires a separate --output-dir to preserve legacy results")
    with tempfile.TemporaryDirectory(prefix="drawsight-pool-reconstruction-") as temp:
        root = Path(temp)
        manifest = prepare_isolated_copy(ROOT, root)
        command = [
            sys.executable, "-m", "work.model_lab.reconstruct_pool", "--worker", str(root / "work"),
            "--seed", str(args.seed), "--end", args.end, "--output-dir", str(args.output_dir.resolve()),
        ]
        if args.lmi_challenger:
            command.append("--lmi-challenger")
        subprocess.run(command, check=True, cwd=ROOT)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / f"manifest_seed_{args.seed}.json").write_text(json.dumps({
        "input_sha256": manifest, "seed": args.seed, "end": args.end,
        "points_policy": "lmi_challenger" if args.lmi_challenger else "legacy_scenario",
        "lmi_policy_sha256": (
            hashlib.sha256((ROOT / "work/model_lab/lmi_policy.py").read_bytes()).hexdigest()
            if args.lmi_challenger else None
        ),
        "mode": "retrospective as-of reconciliation, not a point-in-time forecast",
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
