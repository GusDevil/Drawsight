"""Run isolated category replays until a chosen per-round MCSE is reached."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from work.model_lab.pool_replay import ROOT, prepare_isolated_copy
from work.model_lab.simulation_ensemble import summarize
from work.pipeline.category_replay import load_replays


EXTRA_INPUTS = ("sandbox/src/category_bt.py", "sandbox/data/inv_phys_delta_lam300.json")
CODE = ("work/model_lab/category_ensemble.py", "work/model_lab/simulation_ensemble.py",
        "work/model_lab/pool_replay.py", "work/pipeline/category_replay.py")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seeds_in(folder):
    seeds = []
    for path in folder.glob("catbt_s*.json"):
        match = re.fullmatch(r"catbt_s(0|[1-9][0-9]*)\.json", path.name)
        if not match:
            raise ValueError(f"Invalid replay filename: {path.name}")
        seeds.append(int(match.group(1)))
    return sorted(seeds)


def verify_replays(folder, seeds, start):
    if seeds != list(range(start, start + len(seeds))):
        raise ValueError("Replay seeds are not the expected contiguous sequence")
    for seed in seeds:
        path = folder / f"catbt_s{seed}.json"
        checksum = folder / f"seed_{seed}.sha256"
        if not checksum.is_file() or checksum.read_text(encoding="ascii").strip() != digest(path):
            raise ValueError(f"Missing or mismatched replay checksum for seed {seed}")


def summarize_replays(folder, seeds, tolerance, minimum):
    predictions, excluded = load_replays(folder, seeds)
    if not predictions:
        raise ValueError("No historical rounds are feasible in every seed")
    vectors = [{str(number): values[index] for number, values in predictions.items()}
               for index in range(len(seeds))]
    result = summarize(vectors, tolerance, None, minimum)
    first = json.loads((folder / f"catbt_s{seeds[0]}.json").read_text(encoding="utf-8"))
    kinds = {row["kind"] for row in first}
    covered = {row["kind"] for row in first if row["round"] in predictions}
    missing = sorted(kinds - covered)
    if missing and result["status"] == "sampled_mcse_target_met":
        result["status"] = "sampled_mcse_target_met_with_unresolved_categories"
    result.update(seeds=seeds, excluded_infeasible_rounds=sorted(excluded),
                  categories_without_feasible_rounds=missing)
    result["limitations"].extend([
        "These retrospective replays use realized round sizes and later-tuned settings.",
        "Excluding a round when any seed has too few eligible candidates can bias the evaluated subset.",
        "This diagnostic cannot authorize production changes or establish predictive accuracy.",
    ])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--absolute-mcse", type=float, required=True,
                        help="maximum sampled MCSE in CRS points for each feasible round")
    parser.add_argument("--min-seeds", type=int, default=5)
    parser.add_argument("--start-seed", type=int, default=0)
    args = parser.parse_args()
    if not math.isfinite(args.absolute_mcse) or args.absolute_mcse <= 0:
        parser.error("--absolute-mcse must be finite and positive")
    if args.min_seeds < 5 or args.start_seed < 0:
        parser.error("--min-seeds must be at least 5 and --start-seed non-negative")
    folder = args.output_dir.resolve()
    if folder.is_relative_to(ROOT):
        parser.error("--output-dir must be outside the repository")
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="drawsight-category-ensemble-") as temp:
        target = Path(temp) / "work"
        inputs = prepare_isolated_copy(ROOT, Path(temp))
        for relative in EXTRA_INPUTS:
            source = ROOT / "work" / relative
            inputs[relative] = digest(source)
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            data = source.read_bytes()
            path.write_bytes(data.replace(b"/home/claude/work", str(target).encode())
                             if relative.endswith(".py") else data)
        config = target / "sandbox/data/config_AF9.json"
        config.write_bytes(config.read_bytes().replace(b"/home/claude/work", str(target).encode()))
        code = {path: digest(ROOT / path) for path in CODE}
        environment = {
            "schema_version": 1, "input_sha256": inputs, "code_sha256": code,
            "python_version": sys.version, "python_executable": sys.executable,
            "platform": platform.platform(),
            "package_versions": {name: importlib.metadata.version(name) for name in ("numpy", "pandas")},
            "absolute_mcse": args.absolute_mcse, "minimum_seeds": args.min_seeds,
            "start_seed": args.start_seed,
        }
        manifest = folder / "environment.json"
        if manifest.exists():
            if json.loads(manifest.read_text(encoding="utf-8")) != environment:
                raise ValueError("Replay environment, inputs, code, or precision settings changed")
        else:
            if seeds_in(folder):
                raise ValueError("Cannot resume replays without their recorded environment")
            manifest.write_text(json.dumps(environment, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        while True:
            for relative, expected in inputs.items():
                if digest(ROOT / "work" / relative) != expected:
                    raise ValueError(f"Replay input changed during the run: {relative}")
            for relative, expected in code.items():
                if digest(ROOT / relative) != expected:
                    raise ValueError(f"Replay code changed during the run: {relative}")
            seeds = seeds_in(folder)
            verify_replays(folder, seeds, args.start_seed)
            if seeds:
                result = summarize_replays(folder, seeds, args.absolute_mcse, args.min_seeds)
                result["input_sha256"] = inputs
                result["code_sha256"] = code
                result["replay_sha256"] = {
                    str(seed): digest(folder / f"catbt_s{seed}.json") for seed in seeds
                }
                (folder / "ensemble.json").write_text(
                    json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
                print(f"{len(seeds)} seeds: {result['status']}", flush=True)
                if result["status"] in ("sampled_mcse_target_met",
                                        "sampled_mcse_target_met_with_unresolved_zeros",
                                        "sampled_mcse_target_met_with_unresolved_categories"):
                    return
                if result["status"] == "all_metrics_unobserved":
                    raise RuntimeError("All feasible replay cutoffs are zero; precision cannot be assessed")
            seed = args.start_seed
            while seed in seeds:
                seed += 1
            command = [sys.executable, str(target / "sandbox/src/category_bt.py"), str(seed)]
            completed = subprocess.run(command, cwd=target / "sandbox", capture_output=True, text=True)
            (folder / f"seed_{seed}.log").write_text(completed.stdout + completed.stderr, encoding="utf-8")
            if completed.returncode:
                raise RuntimeError(f"Replay seed {seed} failed; see {folder / f'seed_{seed}.log'}")
            source = target / f"sandbox/data/catbt_s{seed}.json"
            checksum = folder / f"seed_{seed}.sha256"
            checksum.write_text(digest(source) + "\n", encoding="ascii")
            with tempfile.NamedTemporaryFile(dir=folder, prefix=".replay-", delete=False) as file:
                pending = Path(file.name)
            try:
                shutil.copyfile(source, pending)
                pending.replace(folder / f"catbt_s{seed}.json")
            finally:
                pending.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
