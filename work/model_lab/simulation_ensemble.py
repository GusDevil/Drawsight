"""Run independent-seed pool scenarios until a specified Monte Carlo precision."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import platform
import shutil
import statistics
import subprocess
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from work.model_lab.integration_audit import candidate_audit
from work.model_lab.synthetic_evidence import run as synthetic_evidence
from work.model_lab.walk_forward_draws import ROOT


PROXIES = (
    "cec_proxy", "french_proxy", "healthcare_eligibility_proxy", "stem_eligibility_proxy",
    "trades_eligibility_proxy", "education_eligibility_proxy", "transport_eligibility_proxy",
    "physicians_eligibility_proxy", "seniormanagers_eligibility_proxy",
    "researchers_eligibility_proxy", "nominated_estimate",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(vectors, absolute, relative, minimum):
    if not vectors:
        raise ValueError("No seed results")
    keys = set(vectors[0])
    if any(set(vector) != keys for vector in vectors):
        raise ValueError("Seed outputs use different metrics")
    n = len(vectors)
    metrics, zero_metrics = {}, []
    for key in sorted(keys):
        samples = [v[key] for v in vectors]
        if any(not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 for value in samples):
            raise ValueError(f"Invalid simulation metric {key}")
        mean = statistics.mean(samples)
        sd = statistics.stdev(samples) if n >= 2 else None
        mcse = sd / math.sqrt(n) if sd is not None else None
        threshold = max(absolute or 0, (relative or 0) * abs(mean))
        if mean == 0:
            zero_metrics.append(key)
        metrics[key] = {"mean": mean, "sample_sd": sd, "mcse": mcse,
                        "tolerance": threshold, "zero_in_all_seeds": mean == 0}
    if absolute is None and relative is None:
        status = "threshold_not_specified"
    elif n < minimum:
        status = "insufficient_seeds"
    elif len(zero_metrics) == len(metrics):
        status = "all_metrics_unobserved"
    elif all(row["mcse"] <= row["tolerance"] for row in metrics.values() if not row["zero_in_all_seeds"]):
        status = "sampled_mcse_target_met_with_unresolved_zeros" if zero_metrics else "sampled_mcse_target_met"
    else:
        status = "continue_sampling"
    return {
        "seed_count": n, "status": status, "metrics": metrics, "zero_in_all_seeds": zero_metrics,
        "method": {"absolute_mcse": absolute, "relative_mcse": relative, "minimum_seeds": minimum,
                   "tolerance": "max(absolute, relative * mean) for each nonzero metric"},
        "limitations": [
            "The MCSE estimates variability across seeds for this fixed model and input scenario only.",
            "Precision does not establish factual accuracy, calibrate model uncertainty, or cover missing data and policy uncertainty.",
            "Zero across observed seeds is not proof that a category or band is absent.",
            "Rare events, dependence and small sample sizes can make the estimated MCSE unstable.",
            "Repeatedly checking an estimated MCSE is not a guaranteed sequential confidence procedure.",
        ],
    }


def collect(folder, rounds):
    evidence = synthetic_evidence(folder, rounds)
    vectors = []
    for seed in sorted(evidence["reconstruction_inputs"]):
        report = json.loads((folder / f"reconstruction_seed_{seed}.json").read_text(encoding="utf-8"))
        export = folder / f"synthetic_pool_{report['as_of']}_seed_{seed}.csv.gz"
        candidate_audit(export, report)
        frame = pd.read_csv(export, usecols=list(PROXIES))
        if any(not pd.api.types.is_bool_dtype(frame[column]) for column in PROXIES) or frame.isna().any().any():
            raise ValueError(f"Invalid category proxies in seed {seed}")
        vector = {"total_pool": report["pool_total"]}
        vector.update({f"score_band:{key}": value for key, value in report["bands"].items()})
        vector.update({f"proxy:{key}": int(frame[key].sum()) for key in PROXIES})
        vectors.append(vector)
    return evidence, vectors


def verify_existing_sources(folder, end):
    for path in folder.glob("manifest_seed_*.json"):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest["end"] != end or manifest["points_policy"] != "lmi_challenger":
            raise ValueError("Existing seeds use a different end date or scenario")
        for relative, expected in manifest["input_sha256"].items():
            path = Path(relative)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(f"Invalid manifest input path: {relative}")
            source = (ROOT / "work" / relative).resolve()
            if not source.is_relative_to((ROOT / "work").resolve()):
                raise ValueError(f"Manifest input escapes repository: {relative}")
            if not source.is_file() or digest(source) != expected:
                raise ValueError(f"Existing seed input differs from current input: {relative}")
        if manifest["lmi_policy_sha256"] != digest(ROOT / "work/model_lab/lmi_policy.py"):
            raise ValueError("Existing seed policy code differs from current code")


def bootstrap(source, target):
    cycle_report = source.parent / "report.json"
    if not cycle_report.is_file():
        raise ValueError("Bootstrap requires a research-cycle report recording environment and code hashes")
    cycle = json.loads(cycle_report.read_text(encoding="utf-8"))
    if cycle["python_version"] != sys.version or cycle["python_executable"] != sys.executable:
        raise ValueError("Bootstrap Python version differs")
    for package in ("numpy", "pandas"):
        if cycle["package_versions"][package] != importlib.metadata.version(package):
            raise ValueError(f"Bootstrap {package} version differs")
    for file in ("work/model_lab/reconstruct_pool.py", "work/model_lab/pool_replay.py",
                 "work/model_lab/collaborative_walk_forward.py"):
        if cycle["code_sha256"][file] != digest(ROOT / file):
            raise ValueError(f"Bootstrap code differs: {file}")
    paths = sorted(source.glob("reconstruction_seed_*.json"))
    if not paths:
        raise ValueError("No bootstrap reconstructions")
    synthetic_evidence(source, ROOT / "work/ee_model/data/ircc_rounds.csv")
    target.mkdir(parents=True, exist_ok=False)
    for path in paths:
        report = json.loads(path.read_text(encoding="utf-8"))
        seed, end = report["seed"], report["as_of"]
        if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
            raise ValueError("Invalid bootstrap seed")
        if date.fromisoformat(end).isoformat() != end:
            raise ValueError("Invalid bootstrap scenario date")
        names = [path.name, f"manifest_seed_{seed}.json", f"synthetic_pool_{end}_seed_{seed}.csv.gz"]
        for name in names:
            shutil.copy2(source / name, target / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end", required=True, help="scenario as-of date, YYYY-MM-DD")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--bootstrap-from", type=Path, help="existing cycle reconstruction directory")
    parser.add_argument("--absolute-mcse", type=float)
    parser.add_argument("--relative-mcse", type=float)
    parser.add_argument("--min-seeds", type=int, default=5)
    parser.add_argument("--start-seed", type=int, default=0)
    args = parser.parse_args()
    end = date.fromisoformat(args.end)
    if end > date.today():
        parser.error("--end cannot be in the future")
    if args.min_seeds < 2 or args.start_seed < 0:
        parser.error("--min-seeds must be at least 2 and --start-seed non-negative")
    if args.absolute_mcse is None and args.relative_mcse is None:
        parser.error("specify an absolute or relative Monte Carlo standard-error target")
    if any(not math.isfinite(value) or value < 0 for value in (args.absolute_mcse, args.relative_mcse)
           if value is not None):
        parser.error("Monte Carlo standard-error targets must be finite and non-negative")
    folder = args.output_dir.resolve()
    if args.bootstrap_from:
        bootstrap(args.bootstrap_from.resolve(), folder)
    else:
        folder.mkdir(parents=True, exist_ok=True)
    verify_existing_sources(folder, args.end)
    rounds = ROOT / "work/ee_model/data/ircc_rounds.csv"
    code = {file: digest(ROOT / file) for file in (
        "work/model_lab/simulation_ensemble.py", "work/model_lab/reconstruct_pool.py",
        "work/model_lab/pool_replay.py", "work/model_lab/synthetic_evidence.py",
        "work/model_lab/integration_audit.py", "work/model_lab/collaborative_walk_forward.py",
    )}
    environment = {
        "python_version": sys.version, "python_executable": sys.executable,
        "platform": platform.platform(), "machine": platform.machine(),
        "package_versions": {package: importlib.metadata.version(package) for package in ("numpy", "pandas")},
        "code_sha256": code, "scenario_end": args.end,
    }
    environment_file = folder / "environment.json"
    if environment_file.exists():
        if json.loads(environment_file.read_text(encoding="utf-8")) != environment:
            raise ValueError("Ensemble environment or code differs from the original run")
    else:
        if not args.bootstrap_from and any(folder.glob("reconstruction_seed_*.json")):
            raise ValueError("Cannot resume seed results without recorded ensemble environment")
        environment_file.write_text(json.dumps(environment, indent=2) + "\n", encoding="utf-8")
    while True:
        if any(digest(ROOT / file) != expected for file, expected in code.items()):
            raise ValueError("Simulation code changed while the ensemble was running")
        paths = sorted(folder.glob("reconstruction_seed_*.json"))
        if paths:
            evidence, vectors = collect(folder, rounds)
            result = summarize(vectors, args.absolute_mcse, args.relative_mcse, args.min_seeds)
            result["input_sha256"] = evidence["input_sha256"]
            result["seeds"] = sorted(evidence["reconstruction_inputs"])
            result["code_sha256"] = code
            (folder / "ensemble.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n",
                                                  encoding="utf-8")
            print(f"{result['seed_count']} seeds: {result['status']}", flush=True)
            if result["status"] == "all_metrics_unobserved":
                raise RuntimeError("All ensemble metrics are unobserved; precision cannot be assessed")
            if result["status"] in ("sampled_mcse_target_met", "sampled_mcse_target_met_with_unresolved_zeros"):
                break
        used = {json.loads(path.read_text(encoding="utf-8"))["seed"] for path in paths}
        seed = args.start_seed
        while seed in used:
            seed += 1
        command = [sys.executable, "-m", "work.model_lab.reconstruct_pool", "--lmi-challenger",
                   "--end", args.end, "--seed", str(seed), "--output-dir", str(folder)]
        completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
        (folder / f"seed_{seed}.log").write_text(completed.stdout + completed.stderr, encoding="utf-8")
        if completed.returncode:
            raise RuntimeError(f"Seed {seed} failed with exit code {completed.returncode}; see its log")
        verify_existing_sources(folder, args.end)


if __name__ == "__main__":
    main()
