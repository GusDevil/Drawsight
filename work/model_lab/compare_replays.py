"""Compare paired research replays without fitting to their evaluation outcomes."""

import argparse
import csv
import json
from pathlib import Path


def compare(replays, historical_rounds):
    """Compare scenarios on the same seeds, snapshots, and draw outcomes."""
    if not replays or any(not rows for rows in replays.values()):
        raise ValueError("each scenario needs at least one replay")
    seed_sets = [{row["seed"] for row in rows} for rows in replays.values()]
    if any(len(seeds) != len(rows) for seeds, rows in zip(seed_sets, replays.values())):
        raise ValueError("duplicate seed")
    if any(seeds != seed_sets[0] for seeds in seed_sets[1:]):
        raise ValueError("scenarios must use the same seeds")

    reference = next(iter(replays.values()))[0]
    snapshot_truth = {
        s["snapshot_as_of"]: [(b["band"], b["actual"]) for b in s["bands"]]
        for s in reference["snapshot_diagnostics"]
    }
    round_truth = {
        r["round"]: (r["date"], r["type"], r["actual"])
        for r in reference["rounds"]
    }
    if not snapshot_truth or not round_truth:
        raise ValueError("replay is missing snapshot or round outcomes")
    for rows in replays.values():
        for row in rows:
            snapshots = {
                s["snapshot_as_of"]: [(b["band"], b["actual"]) for b in s["bands"]]
                for s in row["snapshot_diagnostics"]
            }
            rounds = {r["round"]: (r["date"], r["type"], r["actual"]) for r in row["rounds"]}
            if snapshots != snapshot_truth or rounds != round_truth:
                raise ValueError("replay outcomes do not match")
            if len(snapshots) != len(row["snapshot_diagnostics"]) or len(rounds) != len(row["rounds"]):
                raise ValueError("duplicate snapshot or round")
            if row["pool_total"] != sum(row["bands"].values()):
                raise ValueError("pool total differs from band counts")
            for snapshot in row["snapshot_diagnostics"]:
                bands = snapshot["bands"]
                if sum(b["actual"] for b in bands) != snapshot["actual_total"]:
                    raise ValueError("snapshot actual total differs from band counts")
                if sum(b["asof_predicted"] for b in bands) != snapshot["asof_predicted_total"]:
                    raise ValueError("snapshot predicted total differs from band counts")

    result = {
        "seeds": sorted(seed_sets[0]),
        "caveats": [
            "The scenarios and underlying simulator use later-tuned settings; results are retrospective diagnostics.",
            "Snapshots after their as-of dates are reconciled on publication dates.",
            "Comparing these few outcomes cannot establish a calibrated uncertainty interval or best model.",
        ],
        "scenarios": {},
    }
    for name, rows in replays.items():
        snapshots = {}
        for date in snapshot_truth:
            observations = [
                next(s for s in row["snapshot_diagnostics"] if s["snapshot_as_of"] == date)
                for row in rows
            ]
            snapshots[date] = {
                "actual_total": observations[0]["actual_total"],
                "predicted_total_range": [
                    min(s["asof_predicted_total"] for s in observations),
                    max(s["asof_predicted_total"] for s in observations),
                ],
                "mean_absolute_band_error": sum(
                    s["asof_mean_absolute_band_error"] for s in observations
                ) / len(observations),
                "mean_absolute_post_reconciliation_band_error": sum(
                    s["post_reconciliation_mean_absolute_band_error"] for s in observations
                ) / len(observations),
            }
        by_type = {}
        for number, (date, kind, actual) in round_truth.items():
            predictions = [
                next(r["predicted"] for r in row["rounds"] if r["round"] == number)
                for row in rows
            ]
            by_type.setdefault(kind, []).append({
                "round": number,
                "date": date,
                "actual": actual,
                "predicted_range": [min(predictions), max(predictions)],
                "mean_absolute_error": sum(abs(pred - actual) for pred in predictions) / len(predictions),
            })
        result["scenarios"][name] = {
            "snapshots": snapshots,
            "rounds_by_type": {
                kind: {
                    "round_count": len(rounds),
                    "mean_absolute_error": sum(r["mean_absolute_error"] for r in rounds) / len(rounds),
                    "rounds": rounds,
                }
                for kind, rounds in by_type.items()
            },
        }

    pnp = sorted(
        (r for r in historical_rounds if r["type"] == "PNP" and r["crs"]),
        key=lambda r: (r["date"], int(r["round"])),
    )
    previous = []
    for number, (date, kind, actual) in round_truth.items():
        if kind != "PNP":
            continue
        earlier = [r for r in pnp if (r["date"], int(r["round"])) < (date, number)]
        if not earlier:
            raise ValueError(f"no previous PNP cutoff for round {number}")
        cutoff = int(float(earlier[-1]["crs"]))
        previous.append({
            "round": number, "date": date, "actual": actual,
            "previous_cutoff": cutoff, "absolute_error": abs(cutoff - actual),
        })
    result["previous_pnp_cutoff"] = {
        "round_count": len(previous),
        "mean_absolute_error": (
            sum(row["absolute_error"] for row in previous) / len(previous) if previous else None
        ),
        "rounds": previous,
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, nargs="+", required=True, help="baseline result directories")
    parser.add_argument("--post-inflow", type=Path, nargs="+", required=True, help="post-inflow result directories")
    parser.add_argument("--rounds", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    replays = {}
    for scenario, directories in (("baseline", args.baseline), ("post_inflow", args.post_inflow)):
        files = [path for directory in directories for path in sorted(directory.glob("pool_replay_seed_*.json"))]
        replays[scenario] = [json.loads(path.read_text(encoding="utf-8")) for path in files]
        if any(row.get("scenario") != scenario for row in replays[scenario]):
            raise ValueError(f"incorrect scenario in {scenario} inputs")
    with args.rounds.open(encoding="utf-8", newline="") as handle:
        result = compare(replays, list(csv.DictReader(handle)))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
