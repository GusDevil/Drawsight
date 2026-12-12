"""Compare paired synthetic-pool scenarios without treating them as observations."""

import argparse
import hashlib
import json
import statistics
from pathlib import Path

import pandas as pd

from work.model_lab.simulation_ensemble import PROXIES


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_scenario(folder):
    reports = {}
    for path in sorted(folder.glob("reconstruction_seed_*.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        seed, as_of = report["seed"], report["as_of"]
        if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0 or seed in reports:
            raise ValueError(f"Invalid or duplicate seed in {path}")
        manifest_path = folder / f"manifest_seed_{seed}.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["seed"] != seed or manifest["end"] != as_of:
            raise ValueError(f"Manifest does not match {path}")
        policy = report.get("points_policy")
        if manifest.get("points_policy") is not None and manifest["points_policy"] != policy:
            raise ValueError(f"Policy does not match {path}")
        export = folder / f"synthetic_pool_{as_of}_seed_{seed}.csv.gz"
        frame = pd.read_csv(export, usecols=["crs_estimate", *PROXIES])
        if len(frame) != report["pool_total"] or frame.isna().any().any():
            raise ValueError(f"Candidate total or values do not match {path}")
        if any(not pd.api.types.is_bool_dtype(frame[column]) for column in PROXIES):
            raise ValueError(f"Invalid candidate proxies in {export}")
        scores = frame["crs_estimate"]
        if not pd.api.types.is_integer_dtype(scores) or ((scores < 0) | (scores > 1200)).any():
            raise ValueError(f"Invalid candidate scores in {export}")
        bands = {}
        for label, recorded in report["bands"].items():
            lo, hi = map(int, label.split("-"))
            count = int(scores.between(lo, hi).sum())
            if count != recorded:
                raise ValueError(f"Candidate score band mismatch for {label} in {export}")
            bands[f"band:{label}"] = count
        if sum(bands.values()) != len(frame):
            raise ValueError(f"Score bands overlap or do not cover {export}")
        reports[seed] = {
            "as_of": as_of, "policy": policy or "not_recorded",
            "rounds_sha256": manifest["input_sha256"]["ee_model/data/ircc_rounds.csv"],
            "input_sha256": manifest["input_sha256"],
            "policy_sha256": manifest.get("lmi_policy_sha256"),
            "report_sha256": digest(path), "manifest_sha256": digest(manifest_path),
            "candidate_export_sha256": digest(export),
            "metrics": {"pool_total": len(frame), **bands,
                        **{f"proxy:{column}": int(frame[column].sum()) for column in PROXIES}},
        }
    if not reports:
        raise ValueError(f"No reconstruction reports in {folder}")
    return reports


def compare(scenarios, baseline):
    if baseline not in scenarios or len(scenarios) < 2:
        raise ValueError("A baseline and at least one other scenario are required")
    seeds = set.intersection(*(set(rows) for rows in scenarios.values()))
    if not seeds:
        raise ValueError("Scenarios have no paired seeds")
    reference = scenarios[baseline][min(seeds)]
    for name, rows in scenarios.items():
        for seed, row in rows.items():
            if row["as_of"] != reference["as_of"] or row["rounds_sha256"] != reference["rounds_sha256"]:
                raise ValueError(f"Scenario {name} has a different horizon or round history")
            if set(row["metrics"]) != set(reference["metrics"]):
                raise ValueError(f"Scenario {name} has different metrics")
    result = {
        "baseline": baseline, "as_of": reference["as_of"], "paired_seeds": sorted(seeds),
        "scenarios": {}, "limitations": [
            "These are modeled scenarios, not observed live pool counts or calibrated uncertainty intervals.",
            "Paired seeds do not eliminate sampling variation when scenarios consume random numbers differently.",
            "The scenarios may differ in code or other assumptions, not just the named policy.",
            "Retrospective reconciliation and unverified policy interpretations do not establish factual accuracy.",
            "Scenario coverage is incomplete; the resulting spread is not a bound on total uncertainty.",
        ],
    }
    for name, rows in scenarios.items():
        result["scenarios"][name] = {
            "unpaired_seeds": sorted(set(rows) - seeds),
            "provenance": {str(seed): {key: value for key, value in rows[seed].items() if key != "metrics"}
                           for seed in sorted(seeds)},
            "metrics": {
                key: {
                    "paired_mean": statistics.mean(rows[seed]["metrics"][key] for seed in seeds),
                    "paired_mean_difference_from_baseline": statistics.mean(
                        rows[seed]["metrics"][key] - scenarios[baseline][seed]["metrics"][key] for seed in seeds),
                    "paired_differences": {str(seed): rows[seed]["metrics"][key] -
                                           scenarios[baseline][seed]["metrics"][key] for seed in sorted(seeds)},
                }
                for key in sorted(reference["metrics"])
            },
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", action="append", required=True, metavar="NAME=DIR")
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    scenarios = {}
    for entry in args.scenario:
        name, sep, folder = entry.partition("=")
        if not sep or not name or not folder or name in scenarios:
            parser.error("each scenario must have a unique NAME=DIR")
        scenarios[name] = load_scenario(Path(folder))
    result = compare(scenarios, args.baseline)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"as_of": result["as_of"], "paired_seeds": result["paired_seeds"],
                      "scenarios": list(result["scenarios"])}))


if __name__ == "__main__":
    main()
