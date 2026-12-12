"""Describe factual constraints and residuals for synthetic pool reconstructions."""

import argparse
import hashlib
import json
import statistics
from pathlib import Path

from work.model_lab.collaborative_walk_forward import load_snapshots
from work.model_lab.walk_forward_draws import ROOT


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare_snapshots(reports, snapshots):
    indexed = {snapshot["asof"].isoformat(): snapshot for snapshot in snapshots}
    by_day, seen = {}, set()
    for report in reports:
        for snapshot in report["snapshots"]:
            day = snapshot["as_of"]
            if (report["seed"], day) in seen:
                raise ValueError(f"Duplicate snapshot for seed {report['seed']} on {day}")
            seen.add((report["seed"], day))
            if day not in indexed:
                raise ValueError(f"No corresponding local snapshot for {day}")
            bands = snapshot["bands"]
            if [b["actual"] for b in bands] != list(indexed[day]["bands"]):
                raise ValueError(f"Local snapshot counts differ for {day}")
            if not bands:
                raise ValueError(f"Empty snapshot for {day}")
            for name in ("actual", "before", "after"):
                if sum(b[name] for b in bands) != snapshot[f"{name}_total"]:
                    raise ValueError(f"Snapshot {name} total differs for {day}")
            if any(b["after"] - b["actual"] != b["remaining_error"] for b in bands):
                raise ValueError(f"Snapshot remaining error differs for {day}")
            by_day.setdefault(day, []).append({
                "seed": report["seed"], "before_total": snapshot["before_total"],
                "after_total": snapshot["after_total"],
                "before_band_mae": statistics.mean(abs(b["before"] - b["actual"]) for b in bands),
                "after_band_mae": statistics.mean(abs(b["after"] - b["actual"]) for b in bands),
            })
    return [{
        "as_of": day, "first_associated_local_round": indexed[day]["first_associated_round"].isoformat(),
        "recorded_total": sum(indexed[day]["bands"]), "seed_results": sorted(rows, key=lambda x: x["seed"]),
    } for day, rows in sorted(by_day.items())]


def run(reconstruction_dir, rounds):
    paths = sorted(reconstruction_dir.glob("reconstruction_seed_*.json"))
    if not paths:
        raise ValueError("No reconstruction reports found")
    history_hash = digest(rounds)
    reports, inputs, common = [], {}, None
    for path in paths:
        report = json.loads(path.read_text(encoding="utf-8"))
        seed = report["seed"]
        if seed in inputs:
            raise ValueError(f"Duplicate reconstruction seed: {seed}")
        manifest_path = reconstruction_dir / f"manifest_seed_{seed}.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["seed"] != seed or manifest["end"] != report["as_of"]:
            raise ValueError(f"Reconstruction manifest mismatch for seed {seed}")
        if manifest["input_sha256"]["ee_model/data/ircc_rounds.csv"] != history_hash:
            raise ValueError(f"Reconstruction history mismatch for seed {seed}")
        provenance = (manifest["end"], manifest["points_policy"], manifest["lmi_policy_sha256"],
                      manifest["input_sha256"])
        if common is None:
            common = provenance
        elif provenance != common:
            raise ValueError("Reconstruction seeds use different horizons, policies or inputs")
        inputs[seed] = {
            "report_sha256": digest(path), "manifest_sha256": digest(manifest_path),
            "occupation_derivative_sha256": manifest["input_sha256"]["sandbox/data/occ_targets_oct19_cat2.json"],
            "template_library_sha256": manifest["input_sha256"]["sandbox/data/library.npz"],
            "template_weights_sha256": manifest["input_sha256"]["sandbox/data/library_w1.npz"],
        }
        reports.append(report)
    return {
        "input_sha256": history_hash, "reconstruction_inputs": inputs,
        "snapshot_comparisons": compare_snapshots(reports, load_snapshots(rounds)),
        "evidence_classification": [
            {"field": "aggregate CRS-band counts",
             "status": "recorded aggregate, not individual records",
             "source": "local IRCC-round history; exact release vintage and later revisions unverified",
             "use": "retrospective snapshot reconciliation; post-reconciliation agreement is imposed"},
            {"field": "occupation and program proportions",
             "status": "derived, rounded and partly suppressed aggregate",
             "source": "28-group October 19 derivative of IRCC's Oct 19 table (request RTS000000043447)",
             "use": "dated October 19 constraint, not a current or superior source; "
                    "the original workbook and exact NOC cells are unavailable"},
            {"field": "age, education, language, experience and spouse attributes",
             "status": "synthetic, not observed for these candidates",
             "source": "synthetic templates and weights informed by separate historical invitee margins",
             "use": "scenario assumptions; invitee margins are not verified joint distributions of the pool"},
            {"field": "NOC, category eligibility and offers",
             "status": "estimated proxies and scenarios",
             "source": "modeled NOC 2011 assignment, category maps and assumed offer distributions",
             "use": "not observed candidate occupations, eligibility or job offers"},
            {"field": "population after the last recorded snapshot",
             "status": "scenario projection",
             "source": "simulated arrivals, exits and recorded draws",
             "use": "not a verified count; completeness after the latest local draw is unknown"},
        ],
        "limitations": [
            "Matching reconciled aggregates does not prove that modeled people or hidden attributes are factual.",
            "Before-reconciliation errors are retrospective diagnostics, not clean out-of-sample forecasts.",
            "Seed variation measures only sampling variability under one fixed model and prior, not total uncertainty.",
            "Published rounding and suppression and unknown historical data revisions limit recoverability.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reconstruction-dir", type=Path, required=True)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.reconstruction_dir, args.rounds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"seeds": sorted(report["reconstruction_inputs"]),
                      "latest_snapshot": report["snapshot_comparisons"][-1]
                      if report["snapshot_comparisons"] else None}, indent=2))


if __name__ == "__main__":
    main()
