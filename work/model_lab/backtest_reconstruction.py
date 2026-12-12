"""Compare retrospective pool cutoffs and past-only draw-size baselines."""

import argparse
import csv
import json
import statistics
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def integer(value):
    number = float(value)
    if not number.is_integer():
        raise ValueError(f"Expected whole number, got {value}")
    return int(number)


def compare(replays, history):
    if not replays or len({r["seed"] for r in replays}) != len(replays):
        raise ValueError("Replays require unique seeds")
    history_by_round = {}
    for row in history:
        history_by_round.setdefault(str(row["round"]), []).append(row)
    reference = replays[0]["rounds"]
    if not reference or len({str(r["round"]) for r in reference}) != len(reference):
        raise ValueError("Missing or duplicate replay rounds")
    rounds_by_seed = []
    for replay in replays:
        rows = {str(r["round"]): r for r in replay["rounds"]}
        if len(rows) != len(reference) or rows.keys() != {str(r["round"]) for r in reference}:
            raise ValueError("Replay rounds differ")
        rounds_by_seed.append(rows)
    output = []
    for row in reference:
        number = str(row["round"])
        matches = [h for h in history_by_round.get(number, []) if h["date"] == row["date"] and h["type"] == row["type"]]
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous historical round {number}")
        actual = matches[0]
        fields = (row["date"], row["type"], row["size"], row["actual_cutoff"])
        truth = (actual["date"], actual["type"], integer(actual["itas"]), integer(actual["crs"]))
        if fields != truth:
            raise ValueError(f"Round {number} differs from historical record")
        predictions = []
        for rows in rounds_by_seed:
            r = rows[number]
            if (r["date"], r["type"], r["size"], r["actual_cutoff"]) != fields:
                raise ValueError(f"Round {number} differs across seeds")
            predictions.append(r["retrospective_implied_cutoff"])
        if any(not isinstance(p, (int, float)) or isinstance(p, bool) for p in predictions):
            raise ValueError(f"Missing cutoff for round {number}")
        earlier = sorted(
            (h for h in history if h["type"] == row["type"] and h["date"] < row["date"]
             and h["itas"] and h["crs"]),
            key=lambda h: h["date"],
        )
        if not earlier:
            raise ValueError(f"No earlier same-type round for {number}")
        latest_date = earlier[-1]["date"]
        if sum(h["date"] == latest_date for h in earlier) != 1:
            raise ValueError(f"Ambiguous latest same-type round for {number}")
        last = earlier[-1]
        size_prediction, cutoff_prediction = integer(last["itas"]), integer(last["crs"])
        output.append({
            "round": number, "date": row["date"], "type": row["type"],
            "actual_size": row["size"], "actual_cutoff": row["actual_cutoff"],
            "previous_same_type_round": str(last["round"]),
            "previous_same_type_date": last["date"],
            "size_baseline": size_prediction,
            "size_baseline_error": size_prediction - row["size"],
            "cutoff_baseline": cutoff_prediction,
            "cutoff_baseline_error": cutoff_prediction - row["actual_cutoff"],
            "replay_cutoffs_by_seed": {str(replay["seed"]): pred for replay, pred in zip(replays, predictions)},
            "replay_cutoff_mean_absolute_error": statistics.mean(abs(p - row["actual_cutoff"]) for p in predictions),
        })
    def summary(rows):
        return {
            "rounds": len(rows),
            "size_baseline_mae": statistics.mean(abs(r["size_baseline_error"]) for r in rows),
            "cutoff_baseline_mae": statistics.mean(abs(r["cutoff_baseline_error"]) for r in rows),
            "replay_cutoff_mae": statistics.mean(r["replay_cutoff_mean_absolute_error"] for r in rows),
        }
    return {
        "seeds": sorted(r["seed"] for r in replays),
        "method": "Previous strictly earlier same-type round for size and cutoff baselines; mean absolute replay error over seeds, then rounds.",
        "caveats": [
            "Replay cutoff uses actual draw size and retrospectively reconciled snapshots, including information before publication.",
            "Replay parameters were tuned using later data; replay cutoff errors are not an out-of-sample backtest.",
            "Previous-size baseline is not a prediction by the pool simulator.",
            "Round types and local outcomes are taken from the checked-in IRCC history; source completeness is not independently verified.",
            "Three seeds and eight rounds do not establish precision or statistical significance.",
        ],
        "overall": summary(output),
        "by_type": {kind: summary([r for r in output if r["type"] == kind]) for kind in sorted({r["type"] for r in output})},
        "rounds": output,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replays", type=Path, default=ROOT / "work/model_lab/reconstruction_lmi_capped")
    parser.add_argument("--history", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "work/model_lab/reconstruction_lmi_capped/backtest.json")
    args = parser.parse_args()
    replays = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(args.replays.glob("reconstruction_seed_*.json"))]
    with args.history.open(encoding="utf-8", newline="") as handle:
        history = list(csv.DictReader(handle))
    result = compare(replays, history)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["overall"], indent=2))


if __name__ == "__main__":
    main()
