"""Verify interfaces and invariants across research artifacts and synthetic pools."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import pandas as pd

from work.model_lab.collaborative_walk_forward import load_snapshots
from work.model_lab.category_reliability import evaluate_intervals
from work.model_lab.size_challenger import evaluate as evaluate_sizes
from work.model_lab.walk_forward_draws import ROOT


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def index(rows):
    result = {}
    for row in rows:
        key = (row["date"], row["type"], row["round"])
        require(key not in result, f"Duplicate draw {key}")
        result[key] = row
    return result


def audit_specialists(collaboration, advancement, reliability, sizes, collaboration_hash):
    history_hash = collaboration["input_sha256"]
    for report in (advancement, reliability, sizes):
        require(report["input_sha256"] == history_hash, "Specialist history mismatch")
        require(report["collaboration_sha256"] == collaboration_hash, "Specialist collaboration mismatch")
    require(reliability["method"]["nominal_coverage"] == 0.9, "Unexpected interval coverage target")
    expected_intervals = evaluate_intervals(advancement["predictions"])
    require(reliability["predictions"] == expected_intervals, "Category interval ledger mismatch")
    expected_sizes = evaluate_sizes(collaboration["predictions"])
    require(sizes["predictions"] == expected_sizes, "Size challenger ledger mismatch")
    return {"category_intervals_checked": len(expected_intervals), "size_predictions_checked": len(expected_sizes)}


def candidate_audit(path, reconstruction):
    fields = [
        "crs_estimate", "nominated_estimate", "canadian_education_points_estimate",
        "french_bonus_points_estimate", "sibling_estimate", "nomination_increment_points",
        "canadian_work_length_points", "eligible_occupation_points_scenario",
        "qualifying_job_offer_value_scenario", "job_offer_points_scenario",
        "occupation_points_scenario",
    ]
    frame = pd.read_csv(path, usecols=fields)
    require(len(frame) == reconstruction["pool_total"], f"Candidate total mismatch in {path}")
    scores = frame["crs_estimate"]
    require(not frame[fields].isna().any().any(), f"Missing candidate fields in {path}")
    require(((scores >= 0) & (scores <= 1200) & (scores % 1 == 0)).all(),
            f"Candidate score outside the integer CRS range in {path}")
    for label, expected in reconstruction["bands"].items():
        lo, hi = map(int, label.split("-"))
        actual = int(((scores >= lo) & (scores <= hi)).sum())
        require(actual == expected, f"Candidate score band mismatch for {label} in {path}")
    require(sum(reconstruction["bands"].values()) == len(frame), f"Candidate bands overlap or omit scores in {path}")
    extra = (frame["canadian_education_points_estimate"] + frame["french_bonus_points_estimate"]
             + 15 * frame["sibling_estimate"])
    nominated = frame["nominated_estimate"]
    require(pd.api.types.is_bool_dtype(nominated), f"Invalid nomination flags in {path}")
    require((frame.loc[nominated, "nomination_increment_points"] >= 0).all(),
            f"Negative nomination increment in {path}")
    require(((frame.loc[nominated, "nomination_increment_points"] + extra[nominated]) <= 600).all(),
            f"Additional-factor cap violated in {path}")
    if reconstruction["as_of"] >= "2026-11-03" and reconstruction["points_policy"] == "lmi_challenger":
        work = frame["canadian_work_length_points"]
        occupation = frame["eligible_occupation_points_scenario"]
        offer = frame["qualifying_job_offer_value_scenario"]
        offer_wins = offer > work + occupation
        expected_job = (offer - work).where(offer_wins, 0)
        expected_occupation = occupation.where(~offer_wins, 0)
        require((frame["job_offer_points_scenario"] == expected_job).all(),
                f"Work-or-offer scenario mismatch in {path}")
        require((frame["occupation_points_scenario"] == expected_occupation).all(),
                f"Occupation scenario mismatch in {path}")
    return {"seed": reconstruction["seed"], "synthetic_candidates_checked": len(frame),
            "nominated_candidates_checked": int(nominated.sum())}


def audit(folder, rounds):
    names = ("draws", "history_experts", "pool_bands", "cec_pool", "collaboration", "advancement")
    paths = {name: folder / f"{name}.json" for name in names}
    reports = {name: json.loads(path.read_text(encoding="utf-8")) for name, path in paths.items()}
    history_hash = digest(rounds)
    require(all(report["input_sha256"] == history_hash for report in reports.values()),
            "Different history inputs across components")
    require(reports["collaboration"]["cec_report_sha256"] == digest(paths["cec_pool"]),
            "Collaboration used a different CEC report")
    require(reports["advancement"]["collaboration_sha256"] == digest(paths["collaboration"]),
            "Advancement used a different collaboration report")
    draws, experts, shared, advancement = (
        index(reports[name]["predictions"]) for name in ("draws", "history_experts", "collaboration", "advancement")
    )
    require(draws.keys() == experts.keys() == shared.keys() == advancement.keys(),
            "Components evaluated different draw samples")
    for key in draws:
        d, e, c, a = draws[key], experts[key], shared[key], advancement[key]
        require((d["size"]["actual"], d["cutoff"]["actual"], d["latest_input_date"]) ==
                (c["actual_size"], c["actual_cutoff"], c["latest_input_date"]),
                f"Draw outcome or prior date mismatch for {key}")
        require((e["actual_size"], e["actual_cutoff"], e["assumed_size"]) ==
                (c["actual_size"], c["actual_cutoff"], c["size_experts"]["last"]),
                f"Expert input mismatch for {key}")
        require(d["size"]["adaptive"] == c["shared_size"], f"Shared size mismatch for {key}")
        require(math.isclose(e["committee"], c["cutoff"]["last_size"], rel_tol=1e-12, abs_tol=1e-12),
                f"Committee mismatch for {key}")
        require((a["actual_size"], a["actual_cutoff"]) == (c["actual_size"], c["actual_cutoff"]),
                f"Advancement outcome mismatch for {key}")
        method = a["method"]
        require(method in ("last_size", "shared_size"), f"Unknown advancement method for {key}")
        expected_size = c["size_experts"]["last"] if method == "last_size" else c["shared_size"]
        require(a["selected_size"] == expected_size and a["selected_cutoff"] == c["cutoff"][method],
                f"Incoherent advancement scenario for {key}")

    specialist_paths = [folder / "category_reliability.json", folder / "size_challenger.json"]
    specialist_results = None
    if any(path.exists() for path in specialist_paths):
        require(all(path.is_file() for path in specialist_paths), "Incomplete specialist reports")
        reliability, sizes = (json.loads(path.read_text(encoding="utf-8")) for path in specialist_paths)
        specialist_results = audit_specialists(
            reports["collaboration"], reports["advancement"], reliability, sizes, digest(paths["collaboration"])
        )

    snapshots = {s["asof"].isoformat(): s for s in load_snapshots(rounds)}
    for row in reports["pool_bands"]["predictions"]:
        target = snapshots[row["target_asof"]]
        source = snapshots[row["input_asof"]]
        require(source["first_associated_round"].isoformat() < row["target_asof"],
                f"Pool input not available under local timing gate for {row['target_asof']}")
        require([b["actual"] for b in row["bands"]] == list(target["bands"]),
                f"Pool outcome mismatch for {row['target_asof']}")

    reconstructions = []
    reconstruction_dir = folder / "reconstruction"
    if reconstruction_dir.is_dir():
        for path in sorted(reconstruction_dir.glob("reconstruction_seed_*.json")):
            result = json.loads(path.read_text(encoding="utf-8"))
            for snapshot in result["snapshots"]:
                actual = snapshots[snapshot["as_of"]]
                bands = snapshot["bands"]
                require([b["actual"] for b in bands] == list(actual["bands"]),
                        f"Reconstruction snapshot mismatch for {snapshot['as_of']}")
                for field in ("actual", "before", "after"):
                    require(sum(b[field] for b in bands) == snapshot[f"{field}_total"],
                            f"Reconstruction {field} total mismatch for {snapshot['as_of']}")
                require(all(b["after"] - b["actual"] == b["remaining_error"] for b in bands),
                        f"Reconciliation arithmetic mismatch for {snapshot['as_of']}")
            export = reconstruction_dir / f"synthetic_pool_{result['as_of']}_seed_{result['seed']}.csv.gz"
            reconstructions.append(candidate_audit(export, result))
    return {
        "input_sha256": history_hash, "draws_checked": len(draws),
        "pool_snapshots_checked": len(reports["pool_bands"]["predictions"]),
        "reconstructions": reconstructions, "specialists": specialist_results, "status": "passed",
        "caveats": [
            "Checks component interfaces and synthetic arithmetic, not truth of individual profiles or model accuracy.",
            "Snapshot publication times, revisions and policy interpretations remain unverified.",
            "Reconciled snapshots use retrospective information, and these checks do not prove future forecasts.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycle-dir", type=Path, required=True)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.cycle_dir, args.rounds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
