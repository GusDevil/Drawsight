"""Load paired category replays and exclude infeasible simulated cutoffs."""

import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def validate_replay_seeds(seeds):
    if (not isinstance(seeds, list) or not seeds
            or any(type(seed) is not int or seed < 0 for seed in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError("Simulation seeds must be a nonempty list of unique non-negative integers")


def run_replays(seeds, run_one):
    validate_replay_seeds(seeds)
    with ThreadPoolExecutor(max_workers=2) as executor:
        return list(executor.map(run_one, seeds))


def load_replays(directory, seeds):
    predictions, infeasible = {}, set()
    identities = None
    for seed in seeds:
        path = Path(directory) / f"catbt_s{seed}.json"
        with path.open(encoding="utf-8") as file:
            rows = json.load(file)
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"Empty or invalid category replay: {path}")
        current = {}
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"Invalid category replay row: {path}")
            number, size, eligible, pred = (row.get(key) for key in ("round", "size", "n_eligible", "pred"))
            if (type(number) is not int or number <= 0 or number in current or
                    type(size) is not int or size <= 0 or
                    type(eligible) is not int or eligible < 0 or
                    isinstance(pred, bool) or not isinstance(pred, (int, float)) or not math.isfinite(pred) or
                    not isinstance(row.get("date"), str) or not isinstance(row.get("kind"), str) or
                    type(row.get("actual")) is not int):
                raise ValueError(f"Incomplete or invalid category replay row: {path}")
            current[number] = (row["date"], row["kind"], size, row["actual"])
            predictions.setdefault(number, []).append(pred)
            if size > eligible:
                infeasible.add(number)
        if identities is not None and current != identities:
            raise ValueError(f"Category replay outcomes differ for seed {seed}")
        identities = current
    return {number: values for number, values in predictions.items() if number not in infeasible}, infeasible
