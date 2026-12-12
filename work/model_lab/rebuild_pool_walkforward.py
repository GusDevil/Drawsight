"""Rebuild CEC pool benchmarks using conservative first-associated-round dates."""

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from work.model_lab.walk_forward_draws import ROOT


BANDS = [
    ("0-300", 0, 300, "dd17"), ("301-350", 301, 350, "dd16"), ("351-400", 351, 400, "dd15"),
    ("401-410", 401, 410, "dd14"), ("411-420", 411, 420, "dd13"), ("421-430", 421, 430, "dd12"),
    ("431-440", 431, 440, "dd11"), ("441-450", 441, 450, "dd10"), ("451-460", 451, 460, "dd8"),
    ("461-470", 461, 470, "dd7"), ("471-480", 471, 480, "dd6"), ("481-490", 481, 490, "dd5"),
    ("491-500", 491, 500, "dd4"), ("501-600", 501, 600, "dd2"), ("601-1200", 601, 1200, "dd1"),
]


def whole(value):
    number = float(value)
    if not number.is_integer() or number < 0:
        raise ValueError(f"Invalid count {value}")
    return int(number)


def prepare_inputs(history_path, output):
    with history_path.open(encoding="utf-8", newline="") as handle:
        rows = sorted(csv.DictReader(handle), key=lambda r: (r["date"], r["round"]))
    if not rows:
        raise ValueError("Empty round history")
    draws = [r for r in rows if r["date"] >= "2025-01-01"]
    snapshots = {}
    for row in rows:
        asof = row["asof"]
        if not asof or asof < "2025-01-01":
            continue
        if asof > row["date"]:
            raise ValueError(f"Invalid publication date for snapshot {asof}")
        if asof not in snapshots:
            values = [whole(row[field]) for _, _, _, field in BANDS]
            if sum(values) != whole(row["dd18"]):
                raise ValueError(f"Band counts do not sum to published total for {asof}")
            snapshots[asof] = values
    with (output / "draws_all.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["date", "type", "itas", "crs"])
        writer.writerows((r["date"], r["type"], whole(r["itas"]), whole(r["crs"])) for r in draws)
    dates = sorted(snapshots)
    with (output / "snapshots_all.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["band", "lo", "hi", *dates])
        for i, (name, lo, hi, _) in enumerate(BANDS):
            writer.writerow([name, lo, hi, *(snapshots[day][i] for day in dates)])
    return len(draws), len(snapshots)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "work/model_lab/cec_pool_walkforward.json")
    args = parser.parse_args()
    # The legacy model's publication lookup is tied to this exact history file.
    if args.rounds.resolve() != (ROOT / "work/ee_model/data/ircc_rounds.csv").resolve():
        parser.error("this runner requires the repository's IRCC history file")
    script = ROOT / "work/bt/backtest2026.py"
    with tempfile.TemporaryDirectory(prefix="drawsight-cec-walkforward-") as temp:
        work = Path(temp)
        draw_count, snapshot_count = prepare_inputs(args.rounds, work)
        subprocess.run([sys.executable, str(script)], cwd=work, check=True)
        rows = json.loads((work / "bt_rows.json").read_text(encoding="utf-8"))
    report = {
        "input_sha256": hashlib.sha256(args.rounds.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
        "draw_count": draw_count, "snapshot_count": snapshot_count,
        "caveats": [
            "CEC pool model and fixed hyperparameters were developed retrospectively and are not independently preregistered.",
            "Model is conditional on target type and date. Blind cutoff assumes previous same-type draw size.",
            "Known-size cutoff uses the realized size and is a scenario diagnostic, not a pre-draw forecast.",
            "Snapshots are gated by the first local round carrying their as-of date, not verified historical publication dates; exact times and revisions are not archived.",
            "Model does not implement a verified November 2026 CRS rescore.",
        ],
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Saved {len(rows)} 2026 round records to {args.output}")


if __name__ == "__main__":
    main()
