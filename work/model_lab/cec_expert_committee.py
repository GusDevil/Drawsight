"""Combine the CEC pool challenger with the time-ordered expert committee."""

import argparse
import hashlib
import json
import math
import statistics
from datetime import date
from pathlib import Path

from work.model_lab.expert_meeting import weights_for
from work.model_lab.snapshot_publication import publication_dates
from work.model_lab.walk_forward_draws import ROOT


def evaluate(pool_report, meeting_report, published):
    meeting = {(r["date"], r["type"]): r for r in meeting_report["predictions"]}
    pool_rows = sorted((r for r in pool_report["rows"] if r["type"] == "CEC"), key=lambda r: r["date"])
    if not pool_rows or len({r["date"] for r in pool_rows}) != len(pool_rows):
        raise ValueError("Missing or duplicate CEC pool results")
    prior_errors, output = [], []
    for row in pool_rows:
        key = (row["date"], "CEC")
        if key not in meeting:
            raise ValueError(f"Missing history benchmark for {key}")
        base = meeting[key]
        if (row["itas"], row["actual"], row["prev_size"]) != (
            base["actual_size"], base["actual_cutoff"], base["assumed_size"]
        ):
            raise ValueError(f"Pool and committee outcomes or assumed sizes differ for {key}")
        asof = date.fromisoformat(row["snapshot"])
        if asof not in published or published[asof] >= date.fromisoformat(row["date"]):
            raise ValueError(f"Snapshot was not recorded before {row['date']}")
        pool = row["pool_blind"]
        if not isinstance(pool, (int, float)) or not math.isfinite(pool):
            raise ValueError(f"Invalid pool prediction for {key}")
        experts = {**base["experts"], "pool": pool}
        weights = weights_for(experts, prior_errors)
        committee = sum(experts[name] * weight for name, weight in weights.items())
        ablation_weights = weights_for(base["experts"], prior_errors)
        ablation = sum(base["experts"][name] * weight for name, weight in ablation_weights.items())
        output.append({
            "round": base["round"], "date": row["date"], "actual_size": row["itas"],
            "assumed_size": row["prev_size"], "actual_cutoff": row["actual"],
            "snapshot_as_of": row["snapshot"], "first_associated_round": published[asof].isoformat(),
            "experts": experts, "weights": weights, "committee": committee,
            "ablation_weights": ablation_weights, "same_warmup_history_committee": ablation,
            "history_only_committee": base["committee"], "prior_comparisons": len(prior_errors),
        })
        prior_errors.append({name: None if value is None else abs(value - row["actual"])
                             for name, value in experts.items()})

    def summary(rows):
        if not rows:
            return None
        return {
            "n": len(rows),
            "last_mae": statistics.mean(abs(r["experts"]["last"] - r["actual_cutoff"]) for r in rows),
            "pool_mae": statistics.mean(abs(r["experts"]["pool"] - r["actual_cutoff"]) for r in rows),
            "history_committee_mae": statistics.mean(abs(r["history_only_committee"] - r["actual_cutoff"]) for r in rows),
            "same_warmup_history_committee_mae": statistics.mean(abs(r["same_warmup_history_committee"] - r["actual_cutoff"]) for r in rows),
            "pool_committee_mae": statistics.mean(abs(r["committee"] - r["actual_cutoff"]) for r in rows),
        }
    return {
        "all": summary(output),
        "after_five_prior_cec_comparisons": summary([r for r in output if r["prior_comparisons"] >= 5]),
        "predictions": output,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", type=Path, default=ROOT / "work/model_lab/cec_pool_walkforward.json")
    parser.add_argument("--meeting", type=Path, default=ROOT / "work/model_lab/expert_meeting.json")
    parser.add_argument("--output", type=Path, default=ROOT / "work/model_lab/cec_expert_committee.json")
    args = parser.parse_args()
    pool = json.loads(args.pool.read_text(encoding="utf-8"))
    meeting = json.loads(args.meeting.read_text(encoding="utf-8"))
    if pool["input_sha256"] != meeting["input_sha256"]:
        raise ValueError("Pool and history benchmarks use different round history")
    result = evaluate(pool, meeting, publication_dates(earliest_asof=date(2025, 1, 1)))
    result["source_sha256"] = {
        "pool_report": hashlib.sha256(args.pool.read_bytes()).hexdigest(),
        "meeting_report": hashlib.sha256(args.meeting.read_bytes()).hexdigest(),
        "history": pool["input_sha256"],
    }
    result["caveats"] = [
        "Pool parameters and expert formulas are retrospectively developed, not independently preregistered.",
        "The pool is a statistical score-distribution model, not the individual-candidate sandbox.",
        "Predictions condition on the actual category and date and use previous same-type size, never actual target size.",
        "Committee learns weights only from earlier CEC forecasts; snapshots are gated by first associated local round, not verified release dates.",
        "Historical release times and revisions are not archived; same-day snapshot publications are excluded.",
        "The pool does not implement a verified November 2026 CRS rescore.",
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"all": result["all"], "after_warmup": result["after_five_prior_cec_comparisons"]}, indent=2))


if __name__ == "__main__":
    main()
