"""Allocate simulation seeds until all stable published metrics meet sampled MCSE targets."""

import hashlib
import json
import math
import platform
import time
from datetime import date
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

try:
    from .simulation_capacity import PILES, validate_healthcare
    from .simulation_precision import precision_from_vectors, seed_metrics
except ImportError:
    from simulation_capacity import PILES, validate_healthcare
    from simulation_precision import precision_from_vectors, seed_metrics


INPUTS = (
    "ee_model/data/ircc_rounds.csv",
    "sandbox/data/config_AF9.json",
    "sandbox/data/config_BF9.json",
    "sandbox/data/config_corner_worst9.json",
    "sandbox/data/config_corner_best9.json",
    "sandbox/data/library.npz",
    "sandbox/data/library_w1.npz",
    "sandbox/data/noc_mix_2025_26.csv",
    "sandbox/data/occ_targets_oct19_cat2.json",
    "sandbox/data/inv_phys_delta_lam300.json",
    "recon/crs.py",
    "recon/hc_invitee_bands.json",
    "recon/post_nov3_nophys.json",
    "hc_noc/Healthcare_invitees_by_NOC_IRCC_data_2024_2026.csv",
    "hw/cec_listed.py",
    "hw/hw_list.py",
    "sandbox/src/category_bt.py",
    "sandbox/src/engine.py",
    "sandbox/src/final_bt.py",
    "sandbox/src/forecast.py",
    "sandbox/src/run.py",
    "sandbox/src/run_fc.py",
    "sandbox/src/tables.py",
    "sandbox/src/combine_auto.py",
    "pipeline/run_pipeline.py",
    "pipeline/adaptive_simulation.py",
    "pipeline/category_replay.py",
    "pipeline/category_tests.py",
    "pipeline/ircc_calendar.py",
    "pipeline/simulation_capacity.py",
    "pipeline/simulation_precision.py",
    "pipeline/export_site.py",
    "pipeline/simulation_settings.json",
    "model_lab/lmi_policy.py",
)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def input_identity(work, settings, snapshot_hash, schedule_as_of):
    root = Path(work)
    files = {}
    for relative in INPUTS:
        path = root / relative
        if not path.is_file():
            raise ValueError(f"Missing adaptive simulation input: {relative}")
        files[relative] = digest(path)
    healthcare = _read_json(root / "ee_model/live/hc_latest.json")
    week_call = _read_json(root / "ee_model/live/weekcall_latest.json")
    runtime = {
        "python": platform.python_version(),
        **{name: version(name) for name in ("numpy", "pandas", "scipy", "python-dateutil")},
    }
    try:
        runtime["tzdata"] = version("tzdata")
    except PackageNotFoundError:
        runtime["tzdata"] = None
    return {
        "inputs_sha256": files,
        "settings_sha256": hashlib.sha256(
            json.dumps(settings, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest(),
        "live_pool_snapshot_sha256": snapshot_hash,
        "schedule_as_of": schedule_as_of,
        "runtime": runtime,
        "healthcare_size_probabilities": healthcare.get("size_probs"),
        "week_call_probabilities": week_call.get("probs"),
    }


def compatible_model_identity(recorded, current):
    if not isinstance(recorded, dict) or not isinstance(current, dict):
        return False
    for identity in (recorded, current):
        schedule_as_of = identity.get("schedule_as_of")
        if not isinstance(schedule_as_of, str):
            return False
        try:
            if date.fromisoformat(schedule_as_of).isoformat() != schedule_as_of:
                return False
        except ValueError:
            return False
    return {key: value for key, value in recorded.items() if key != "schedule_as_of"} == {
        key: value for key, value in current.items() if key != "schedule_as_of"
    }


def compatible_pending_identity(recorded, current, schedule_auto):
    if not compatible_model_identity(recorded, current):
        return False
    old_date = date.fromisoformat(recorded["schedule_as_of"])
    new_date = date.fromisoformat(current["schedule_as_of"])
    if old_date > new_date:
        return False
    if old_date == new_date:
        return True
    return all(
        schedule_auto(cec, today=old_date) == schedule_auto(cec, today=new_date)
        for cec in (True, False)
    )


def _read_json(path):
    with Path(path).open(encoding="utf-8") as file:
        return json.load(file)


def complete_seed(directory, prefixes, seed, snapshot_hash):
    directory = Path(directory)
    try:
        for model in ("A", "B", "worst", "best"):
            if not complete_model_seed(directory, prefixes, model, seed, snapshot_hash):
                return False
        return True
    except (OSError, ValueError, json.JSONDecodeError):
        return False


def complete_model_seed(directory, prefixes, model, seed, snapshot_hash):
    directory = Path(directory)
    try:
        for pile in PILES[model]:
            for scenario in ("cec", "nocec"):
                result = _read_json(directory / f"{prefixes[model]}_s{seed}_p{pile}_{scenario}.json")
                validate_healthcare(result)
                if snapshot_hash and result.get("live_pool_snapshot_sha256") != snapshot_hash:
                    return False
        return True
    except (OSError, ValueError, json.JSONDecodeError):
        return False


def available_seeds(directory, prefixes, candidates, snapshot_hash):
    return [seed for seed in candidates if complete_seed(directory, prefixes, seed, snapshot_hash)]


def run_adaptive(work, directory, prefixes, settings, snapshot_hash, run_worker):
    """Run missing complete seeds and return a resumable state plus precision report."""
    seeds, adaptive = settings["seeds"], settings["adaptive"]
    fixed_seeds = adaptive.get("fixed_seeds", False)
    budget = adaptive["run_budget_seconds"]
    minimum_worker_budget = adaptive.get("minimum_worker_budget_seconds", min(120, budget))
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    initial = list(seeds)
    completed = available_seeds(directory, prefixes, initial, snapshot_hash)
    healthcare = _read_json(Path(work) / "ee_model/live/hc_latest.json")
    probabilities = {
        int(size): float(probability)
        for size, probability in healthcare["size_probs"].items()
    }
    metrics_by_seed = {
        seed: seed_metrics(directory, prefixes, seed, probabilities)
        for seed in completed
    }
    next_seed = max(initial) + 1
    while True:
        report = None
        missing_initial = [candidate for candidate in initial if candidate not in completed]
        if not missing_initial and not fixed_seeds:
            while complete_seed(directory, prefixes, next_seed, snapshot_hash):
                completed.append(next_seed)
                metrics_by_seed[next_seed] = seed_metrics(
                    directory, prefixes, next_seed, probabilities,
                )
                next_seed += 1
        if completed:
            report = precision_from_vectors(
                [metrics_by_seed[seed] for seed in completed],
                completed, prefixes,
                adaptive["cutoff_mcse_points"], adaptive["probability_mcse"],
                adaptive.get("relative_mcse", 0), adaptive["minimum_seeds"],
            )
            if not missing_initial and report["status"] in (
                "sampled_mcse_target_met",
                "sampled_mcse_target_met_with_unresolved_zeros",
            ):
                return {"status": "complete", "seeds": completed, "precision": report}
            if not missing_initial and fixed_seeds:
                # every run updates every category (owner, Dec 22, 2026): a finished fixed batch is published; numbers whose
                # seed-to-seed noise is above target get that noise added to their margins (export_site.NOISE)
                return {"status": "complete", "seeds": completed, "precision": report}
        if time.monotonic() - start >= budget:
            return {"status": "budget_exhausted", "seeds": completed, "precision": report}
        if missing_initial:
            seed = missing_initial[0]
        else:
            while next_seed in completed:
                next_seed += 1
            seed = next_seed
            next_seed += 1
        for model in ("A", "B", "worst", "best"):
            if complete_model_seed(directory, prefixes, model, seed, snapshot_hash):
                continue
            result = False
            for attempt in range(2):
                remaining = budget - (time.monotonic() - start)
                if remaining < minimum_worker_budget:
                    return {"status": "budget_exhausted", "seeds": completed, "precision": report}
                result = run_worker(model, seed, remaining)
                if result:
                    break
                remaining = budget - (time.monotonic() - start)
                if attempt == 0 and remaining >= minimum_worker_budget:
                    print(f"Adaptive simulation retrying {model} seed {seed} once after worker failure")
                    continue
                status = "budget_exhausted" if remaining < minimum_worker_budget else "worker_failed"
                return {"status": status, "seeds": completed, "precision": report}
        if not complete_seed(directory, prefixes, seed, snapshot_hash):
            return {"status": "incomplete_seed", "seeds": completed, "precision": report}
        completed.append(seed)
        metrics_by_seed[seed] = seed_metrics(directory, prefixes, seed, probabilities)


def precision_identity(settings, report):
    return {
        "status": report["status"],
        "seeds": report["seeds"],
        "method": report["method"],
        "metric_count": len(report["metrics"]),
        "metrics_not_common_count": len(report["metrics_not_common_to_all_seeds"]),
        "zero_metric_count": len(report["zero_in_all_seeds"]),
        "settings_sha256": hashlib.sha256(
            json.dumps(settings, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest(),
    }


def simulation_output_hashes(directory, prefixes, seeds):
    directory = Path(directory)
    if not isinstance(prefixes, dict) or not isinstance(seeds, list) or not seeds:
        raise ValueError("Simulation output identity is incomplete")
    if (any(type(seed) is not int or seed < 0 for seed in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError("Simulation output seeds must be unique non-negative integers")
    for model in ("A", "B", "worst", "best"):
        prefix = prefixes.get(model)
        if not isinstance(prefix, str) or not prefix or Path(prefix).name != prefix:
            raise ValueError(f"Invalid simulation output prefix for {model}")
    hashes = {}
    for model in ("A", "B", "worst", "best"):
        for seed in seeds:
            for pile in PILES[model]:
                for scenario in ("cec", "nocec"):
                    path = directory / f"{prefixes[model]}_s{seed}_p{pile}_{scenario}.json"
                    if path.is_symlink() or not path.is_file():
                        raise ValueError(f"Missing simulation output for precision report: {path.name}")
                    hashes[path.name] = digest(path)
    return hashes


def precision_outputs_match_standing(report, standing, directory):
    if not isinstance(report, dict) or not isinstance(standing, dict):
        return False
    if standing.get("alt"):
        return False
    seeds = standing.get("seeds")
    prefixes = {model: standing.get(model) for model in ("A", "B", "worst", "best")}
    if report.get("seeds") != seeds or report.get("prefixes") != prefixes:
        return False
    try:
        return report.get("simulation_outputs_sha256") == simulation_output_hashes(
            directory, prefixes, seeds,
        )
    except (OSError, TypeError, ValueError):
        return False
