"""Estimate Monte Carlo precision for the published pool-simulation outputs."""

import json
import math
import statistics
from pathlib import Path

try:
    from .simulation_capacity import PILES, SIZES, validate_healthcare
except ImportError:
    from simulation_capacity import PILES, SIZES, validate_healthcare


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Invalid simulation metric {name}")
    return float(value)


def _rank_at_491(scenario):
    try:
        rank = scenario["3500"]["rank"]
        above = scenario["hc_above_491"]
        if type(rank) is not int or rank < 1 or type(above) is not int or above < 0:
            raise ValueError("Invalid 491-rank inputs")
        counts = dict(scenario["n_eq"])
        if any(type(counts[str(score)]) is not int or counts[str(score)] < 0 for score in (490, 491)):
            raise ValueError("Invalid counts at 490 or 491")
        counts["491"] -= 1
        fraction = (rank - 1 - above) / max(counts["491"], 1)
        return above + counts["491"] + fraction * counts["490"] + 1
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Simulation is missing the 491-rank distribution") from error


def _probability_at_score(scenario, score, size_probabilities):
    if score != 491:
        raise ValueError(f"Unsupported candidate score for simulation probability: {score}")
    rank = _rank_at_491(scenario)
    probability = sum(value for size, value in size_probabilities.items() if rank <= size)
    if not math.isfinite(probability) or not 0 <= probability <= 1:
        raise ValueError("Invalid simulated invitation probability")
    return probability


def _load(path):
    with path.open(encoding="utf-8") as file:
        result = json.load(file)
    validate_healthcare(result)
    return result


def seed_metrics(directory, prefixes, seed, size_probabilities):
    """Return one metric vector for a seed, combining the exact published run variants."""
    directory = Path(directory)
    metrics = {}
    for model in ("A", "B", "worst", "best"):
        prefix = prefixes[model]
        for pile in PILES[model]:
            for scenario_name in ("cec", "nocec"):
                name = f"{model}:{pile}:{scenario_name}"
                result = _load(directory / f"{prefix}_s{seed}_p{pile}_{scenario_name}.json")
                for day, scenario in result["by_date"].items():
                    for size in SIZES:
                        key = f"cutoff:{name}:{day}:{size}"
                        metrics[key] = _number(scenario[str(size)]["cutoff"], key)
                    for score in (491,):
                        key = f"probability:{name}:{day}:{score}"
                        metrics[key] = _probability_at_score(scenario, score, size_probabilities)
                if model in ("A", "B") and scenario_name == "cec":
                    for observation, item in (result.get("other") or {}).items():
                        if not isinstance(item, dict):
                            raise ValueError(f"Invalid category output in {name}:{observation}")
                        eligible = item.get("n_eligible")
                        if type(eligible) is not int or eligible < 0:
                            continue
                        for size_text, cutoff in item.get("by_size", {}).items():
                            size = int(size_text)
                            if size <= eligible:
                                key = f"category_cutoff:{model}:{pile}:{observation}:{size}"
                                metrics[key] = _number(cutoff, key)
    if not metrics:
        raise ValueError("No published simulation metrics were available")
    return metrics


def summarize(vectors, absolute_cutoff, absolute_probability, relative, minimum):
    if not vectors:
        raise ValueError("No simulation seed results")
    if any(not isinstance(vector, dict) for vector in vectors):
        raise ValueError("Invalid simulation seed metrics")
    common = set(vectors[0])
    all_keys = set(common)
    for vector in vectors[1:]:
        common.intersection_update(vector)
        all_keys.update(vector)
    omitted = sorted(all_keys - common)
    category_groups = {
        key.split(":", 3)[3]
        for key in all_keys if key.startswith("category_cutoff:")
    }
    unavailable_categories = sorted(
        group for group in category_groups
        if not all(
            f"category_cutoff:{model}:{pile}:{group}" in common
            for model in ("A", "B") for pile in PILES[model]
        )
    )
    unavailable_set = set(unavailable_categories)
    common = {
        key for key in common
        if not (key.startswith("category_cutoff:")
                and key.split(":", 3)[3] in unavailable_set)
    }
    if not common:
        raise ValueError("Simulation seeds have no common published metrics")
    results, unresolved_zero = {}, []
    for key in sorted(common):
        values = [_number(vector[key], key) for vector in vectors]
        mean = statistics.mean(values)
        deviation = statistics.stdev(values) if len(values) >= 2 else None
        mcse = deviation / math.sqrt(len(values)) if deviation is not None else None
        target = absolute_probability if key.startswith("probability:") else absolute_cutoff
        tolerance = max(target, relative * abs(mean))
        if mean == 0:
            unresolved_zero.append(key)
        results[key] = {
            "mean": mean, "sample_sd": deviation, "mcse": mcse,
            "tolerance": tolerance, "zero_in_all_seeds": mean == 0,
        }
    if len(vectors) < minimum:
        status = "insufficient_seeds"
    elif all(row["mcse"] <= row["tolerance"] for key, row in results.items()
             if not row["zero_in_all_seeds"]):
        status = "sampled_mcse_target_met_with_unresolved_zeros" if unresolved_zero else "sampled_mcse_target_met"
    else:
        status = "continue_sampling"
    return {
        "seed_count": len(vectors), "status": status, "metrics": results,
        "zero_in_all_seeds": unresolved_zero, "metrics_not_common_to_all_seeds": omitted,
        "category_comparisons_not_publishable": unavailable_categories,
        "method": {
            "absolute_cutoff_mcse_points": absolute_cutoff,
            "absolute_probability_mcse": absolute_probability,
            "relative_mcse": relative, "minimum_seeds": minimum,
            "tolerance": "max(absolute target by metric type, relative target * absolute mean)",
        },
        "limitations": [
            "Seed MCSE estimates variability for the fixed simulation model and recorded inputs; it is not predictive uncertainty.",
            "Meeting a Monte Carlo precision target does not establish factual accuracy or reduce model, data, policy, or sampling bias.",
            "Zero in every seed is unresolved, not proof of absence.",
            "Category-size comparisons require all A and B pile outputs for every seed; unavailable comparisons are not published.",
            "Repeatedly checking sample MCSE is not a guaranteed sequential confidence procedure.",
        ],
    }


def precision_from_directory(directory, prefixes, seeds, size_probabilities,
                             absolute_cutoff, absolute_probability, relative, minimum):
    vectors = [seed_metrics(directory, prefixes, seed, size_probabilities) for seed in seeds]
    return precision_from_vectors(
        vectors, seeds, prefixes, absolute_cutoff, absolute_probability, relative, minimum,
    )


def precision_from_vectors(vectors, seeds, prefixes, absolute_cutoff,
                           absolute_probability, relative, minimum):
    """Summarize already-loaded seed metrics without re-reading simulation outputs."""
    result = summarize(vectors, absolute_cutoff, absolute_probability, relative, minimum)
    result["seeds"] = list(seeds)
    result["prefixes"] = dict(prefixes)
    return result


def validate_settings(settings):
    if not isinstance(settings, dict):
        raise ValueError("Simulation settings must be an object")
    seeds = settings.get("seeds")
    if (not isinstance(seeds, list) or not seeds
            or any(type(seed) is not int or seed < 0 for seed in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError("Simulation seeds must be unique non-negative integers")
    adaptive = settings.get("adaptive")
    if not isinstance(adaptive, dict):
        raise ValueError("Adaptive simulation precision settings are required")
    minimum = adaptive.get("minimum_seeds")
    if type(minimum) is not int or minimum < 5:
        raise ValueError("Adaptive simulation minimum_seeds must be at least 5")
    fixed_seeds = adaptive.get("fixed_seeds", False)
    if type(fixed_seeds) is not bool:
        raise ValueError("Simulation fixed_seeds must be a boolean")
    if fixed_seeds and len(seeds) < minimum:
        raise ValueError("Fixed simulation seeds must meet minimum_seeds")
    for key in ("cutoff_mcse_points", "probability_mcse"):
        value = adaptive.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"Adaptive simulation {key} must be finite and positive")
    relative = adaptive.get("relative_mcse", 0)
    if (isinstance(relative, bool) or not isinstance(relative, (int, float))
            or not math.isfinite(relative) or relative < 0):
        raise ValueError("Adaptive simulation relative_mcse must be finite and non-negative")
    budget = adaptive.get("run_budget_seconds")
    if type(budget) is not int or budget <= 0:
        raise ValueError("Adaptive simulation run_budget_seconds must be a positive integer")
    minimum_worker_budget = adaptive.get("minimum_worker_budget_seconds", min(120, budget))
    if (type(minimum_worker_budget) is not int or minimum_worker_budget <= 0
            or minimum_worker_budget > budget):
        raise ValueError("Adaptive simulation minimum_worker_budget_seconds must be positive and within the run budget")
    return seeds, adaptive
