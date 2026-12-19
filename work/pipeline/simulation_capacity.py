"""Validate recorded healthcare simulation capacity before reuse."""

import json
from pathlib import Path

SIZES = (1000, 2000, 2500, 3000, 3500, 4000, 4500, 5000)
PILES = {"A": ("0", "0.17"), "B": ("0", "0.17"), "worst": ("0",), "best": ("0.17",)}


def validate_healthcare(result):
    if isinstance(result, dict) and result.get("other_err"):
        raise ValueError(f"Simulation contains category forecast errors: {result['other_err']}")
    dates = result.get("by_date") if isinstance(result, dict) else None
    if not isinstance(dates, dict) or not dates:
        raise ValueError("Simulation has no healthcare forecasts")
    for day, scenario in dates.items():
        if not isinstance(scenario, dict):
            raise ValueError(f"Invalid healthcare forecast for {day}")
        eligible = scenario.get("n_eligible")
        if type(eligible) is not int or eligible < 0:
            raise ValueError(f"Missing or invalid healthcare eligible count for {day}")
        for size in SIZES:
            if not isinstance(scenario.get(str(size)), dict):
                raise ValueError(f"Missing healthcare scenario {size} for {day}")
            if size > eligible:
                raise ValueError(f"Healthcare scenario {size} exceeds {eligible} eligible candidates for {day}")


def validate_standing(standing, directory):
    if not isinstance(standing, dict):
        raise ValueError("Missing standing simulation metadata")
    seeds = standing.get("seeds", [7, 11])
    if (not isinstance(seeds, list) or not seeds
            or any(type(seed) is not int or seed < 0 for seed in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError("Invalid standing simulation seeds")
    alt = standing.get("alt", {})
    if not isinstance(alt, dict):
        raise ValueError("Invalid alternate standing simulations")
    for kind, piles in PILES.items():
        prefixes = [standing.get(kind)]
        if kind in ("A", "B") and alt.get(kind):
            prefixes.append(alt[kind])
        for prefix in prefixes:
            if not isinstance(prefix, str) or not prefix or Path(prefix).name != prefix:
                raise ValueError(f"Invalid standing simulation prefix for {kind}")
            for seed in seeds:
                for pile in piles:
                    for scenario in ("cec", "nocec"):
                        path = Path(directory) / f"{prefix}_s{seed}_p{pile}_{scenario}.json"
                        try:
                            with path.open(encoding="utf-8") as file:
                                validate_healthcare(json.load(file))
                        except (OSError, json.JSONDecodeError, ValueError) as error:
                            raise ValueError(f"Invalid standing simulation {path}: {error}") from error
