"""Replay the synthetic sandbox using past-only draw-size scenarios."""

import argparse
import hashlib
import json
import math
import statistics
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from work.model_lab.pool_replay import ROOT, prepare_isolated_copy
from work.model_lab.walk_forward_draws import load_rounds


def size_assumptions(rounds):
    history, days, result = defaultdict(list), defaultdict(list), {}
    for row in rounds:
        days[row["date"]].append(row)
    for day, rows in sorted(days.items()):
        if len({r["type"] for r in rows}) != len(rows):
            raise ValueError(f"Multiple same-type draws on {day}; publication order is unknown")
        for row in rows:
            past = history[row["type"]]
            key = (day.isoformat(), row["type"])
            if not past:
                result[key] = None
                continue
            sizes = [r["size"] for r in past[-3:]]
            result[key] = {
                "last_size": sizes[-1],
                "median3_size": int(round(statistics.median(sizes))),
                "mean3_size": int(round(statistics.mean(sizes))),
                "last_cutoff": past[-1]["cutoff"],
                "previous_date": past[-1]["date"].isoformat(),
            }
        for row in rows:
            history[row["type"]].append(row)
    return result


def summarize(rows, start):
    candidates = [r for r in rows if r["date"] >= start and r["blind"] is not None]
    def sufficient(row):
        sizes = [row["actual_size"]] + [row["sizes"][f"{name}_size"] for name in ("last", "median3", "mean3")]
        return row["eligible_count"] >= max(sizes)

    selected = [
        r for r in candidates if sufficient(r)
    ]

    def metric(group):
        if not group:
            return None
        forecasts = {
            "previous_cutoff": [r["sizes"]["last_cutoff"] for r in group],
            **{name: [r["blind"][name] for r in group] for name in ("last", "median3", "mean3")},
            "known_size_diagnostic": [r["known_size"] for r in group],
        }
        output = {"n": len(group)}
        for name, values in forecasts.items():
            errors = [abs(value - row["actual_cutoff"]) for value, row in zip(values, group)]
            output[name] = {
                "exact": sum(error == 0 for error in errors),
                "within_one": sum(error <= 1 for error in errors),
                "mae": statistics.mean(errors),
            }
        return output

    return {
        "overall": metric(selected),
        "by_type": {kind: metric([r for r in selected if r["type"] == kind])
                    for kind in sorted({r["type"] for r in selected})},
        "excluded_insufficient_eligible": len(candidates) - len(selected),
        "excluded_insufficient_eligible_by_type": {
            kind: sum(not sufficient(r) for r in candidates if r["type"] == kind)
            for kind in sorted({r["type"] for r in candidates})
        },
    }


def worker(work, seed, output, nomination_beta):
    import pandas as pd

    sys.path.insert(0, str(work / "sandbox/src"))
    import engine
    import run as runner
    from final_bt import FINAL

    assumptions = size_assumptions(load_rounds(work / "ee_model/data/ircc_rounds.csv"))
    original_predict = engine.Pool.predict
    predictions = {}

    def observe(pool, day, kind, actual_size):
        target = str((engine.D0 + pd.Timedelta(days=int(day))).date())
        key = (target, kind)
        if key in predictions:
            raise ValueError(f"Repeated sandbox prediction for {key}")
        ids = pool.ids()
        _, canadian_experience = pool.score(day, ids, parts=True)
        eligible_count = int(pool.eligible(day, kind, ids, canadian_experience).sum())
        known = original_predict(pool, day, kind, actual_size)
        inputs = assumptions[key]
        blind = None if inputs is None else {
            name: original_predict(pool, day, kind, inputs[f"{name}_size"])
            for name in ("last", "median3", "mean3")
        }
        predictions[key] = {
            "known_size": known, "sizes": inputs, "blind": blind, "eligible_count": eligible_count,
        }
        return known

    config = json.loads((work / "sandbox/data/config_AF9.json").read_text(encoding="utf-8"))
    config["lib_w"] = str(work / "sandbox/data/library_w1.npz")
    config["occ_recon"] = str(work / "sandbox/data/occ_targets_oct19_cat2.json")
    config.pop("occ_delta", None)
    params = {**runner.PRM, **FINAL, **config}
    if nomination_beta is not None:
        params["nom_beta0"] = nomination_beta
    engine.Pool.predict = observe
    try:
        _, snapshots, rounds = runner.run(params, seed=seed, verbose=False)
    finally:
        engine.Pool.predict = original_predict
    rows = []
    for row in rounds:
        day = str((engine.D0 + pd.Timedelta(days=int(row["day"]))).date())
        key = (day, row["kind"])
        if key not in predictions:
            continue
        values = predictions[key]
        if row["pred"] != values["known_size"]:
            raise ValueError(f"Sandbox known-size prediction changed: {key}")
        rows.append({
            "date": day, "round": row["round"], "type": row["kind"],
            "actual_size": row["size"], "actual_cutoff": row["actual"], **values,
        })
    if len(rows) != len(predictions):
        raise ValueError("Sandbox predictions do not match replayed rounds")
    report = {
        "seed": seed, "nomination_beta_override": nomination_beta,
        "caveats": [
            "Raw cutoffs are invalid when their requested size exceeds eligible_count.",
            "Summaries use only rounds where every compared size fits; realized size is used for this "
            "diagnostic filter and the resulting subset may be biased.",
            "Settings use later data; these results do not establish prospective accuracy.",
        ],
        "summaries": {start: summarize(rows, start) for start in ("2025-01-01", "2026-01-01")},
        "rows": rows,
        "snapshots": [
            {"date": str((engine.D0 + pd.Timedelta(days=int(s["day"]))).date()),
             "pred": s["pred"], "actual": s["actual"]}
            for s in snapshots
        ],
    }
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"seed {seed}: {len(rows)} recorded forecasts", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", nargs="+", type=int, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--nomination-beta", type=float)
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if len(set(args.seeds)) != len(args.seeds) or any(seed < 0 for seed in args.seeds):
        parser.error("seeds must be unique non-negative integers")
    if args.nomination_beta is not None and not math.isfinite(args.nomination_beta):
        parser.error("nomination beta must be finite")
    output = args.output_dir.resolve()
    if args.worker:
        if len(args.seeds) != 1:
            parser.error("worker requires one seed")
        worker(args.worker, args.seeds[0], output / f"seed-{args.seeds[0]}.json", args.nomination_beta)
        return
    targets = [output / "manifest.json", *(output / f"seed-{seed}.json" for seed in args.seeds)]
    if any(path.exists() for path in targets):
        parser.error("output already contains a manifest or requested seed report")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="drawsight-blind-sandbox-") as temp:
        directory = Path(temp)
        manifest = prepare_isolated_copy(ROOT, directory)
        for seed in args.seeds:
            command = [sys.executable, "-m", "work.model_lab.sandbox_blind_walk_forward",
                       "--worker", str(directory / "work"), "--seeds", str(seed),
                       "--output-dir", str(output)]
            if args.nomination_beta is not None:
                command.extend(["--nomination-beta", str(args.nomination_beta)])
            subprocess.run(command, cwd=ROOT, check=True)
    script_files = ("work/model_lab/sandbox_blind_walk_forward.py", "work/model_lab/pool_replay.py",
                    "work/model_lab/walk_forward_draws.py")
    report = {
        "input_sha256": manifest,
        "code_sha256": {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in script_files},
        "seeds": args.seeds, "nomination_beta_override": args.nomination_beta,
        "caveats": [
            "Research only: fixed sandbox settings and invitee priors were developed using later data.",
            "Forecasts condition on the realized category and date, using previous same-type sizes.",
            "Known-size cutoff uses the actual target size and is a diagnostic, not a pre-draw forecast.",
            "Snapshots are gated by first-associated local rounds, not verified historical publication.",
            "Policy, eligibility, and the post-November 2026 rescore assumptions are not independently validated.",
            "Earlier outcomes are assimilated; the sandbox excludes Military rounds and uses the captured history.",
            "Different seeds are repeated model simulations, not independent historical draws.",
            "A cutoff returned when fewer simulated candidates are eligible than requested is not a valid cutoff.",
            "Summary metrics use only rounds where all compared sizes fit the simulated eligible pool; "
            "this diagnostic subset uses realized size and may be biased.",
        ],
    }
    (output / "manifest.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
