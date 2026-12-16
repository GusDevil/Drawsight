"""Explore guarded category forecasts combining history and blind-size sandbox results."""

import argparse
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np

from work.model_lab.analogue_walk_forward import evaluate as analogue_evaluate
from work.model_lab.expert_meeting import evaluate as committee_evaluate
from work.model_lab.sandbox_blind_walk_forward import size_assumptions
from work.model_lab.walk_forward_draws import ROOT, load_rounds


CHALLENGERS = ("analogue", "committee", "hybrid")


def hybrid_estimate(previous, vector, baseline):
    examples = previous[-30:]
    if len(examples) < 8:
        return None
    X = np.array([x for x, _ in examples], dtype=float)
    y = np.array([y for _, y in examples], dtype=float)
    mean, scale = X.mean(axis=0), X.std(axis=0)
    scale[scale == 0] = 1
    X = (X - mean) / scale
    target = (np.array(vector, dtype=float) - mean) / scale
    coefs = np.linalg.solve(X.T @ X + 10 * np.eye(X.shape[1]), X.T @ (y - y.mean()))
    return float(baseline + np.clip(y.mean() + target @ coefs, -100, 100))


def choose(forecasts, previous):
    eligible = []
    for name in CHALLENGERS:
        if forecasts[name] is None:
            continue
        paired = [row for row in previous[-10:] if row[name] is not None]
        if len(paired) < 5:
            continue
        hits = sum(row[name] <= 1 for row in paired)
        baseline_hits = sum(row["baseline"] <= 1 for row in paired)
        mae = statistics.mean(row[name] for row in paired)
        baseline_mae = statistics.mean(row["baseline"] for row in paired)
        if hits > baseline_hits and mae <= baseline_mae:
            eligible.append((-(hits - baseline_hits), mae, CHALLENGERS.index(name), name))
    return min(eligible)[-1] if eligible else "baseline"


def evaluate(rounds, sandbox_rows):
    assumptions = size_assumptions(rounds)
    analogue_rows, _ = analogue_evaluate(rounds)
    committee_rows, _ = committee_evaluate(rounds)
    key = lambda row: (row["date"], row["type"])
    analogue = {key(row): row for row in analogue_rows}
    committee = {key(row): row for row in committee_rows}
    if len(analogue) != len(analogue_rows) or len(committee) != len(committee_rows):
        raise ValueError("Duplicate historical prediction dates")
    sandbox = {key(row): row for row in sandbox_rows}
    if len(sandbox) != len(sandbox_rows):
        raise ValueError("Duplicate sandbox prediction dates")
    actual = {(r["date"].isoformat(), r["type"]): r for r in rounds}
    for identity, row in sandbox.items():
        truth = actual.get(identity)
        if truth is None or (
            str(row["round"]), row["actual_size"], row["actual_cutoff"]
        ) != (truth["round"], truth["size"], truth["cutoff"]):
            raise ValueError(f"Sandbox outcome does not match history: {identity}")
        count = row.get("eligible_count")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError(f"Invalid or missing sandbox eligible count: {identity}")
        expected = assumptions[identity]
        if expected is None:
            if row["sizes"] is not None or row["blind"] is not None:
                raise ValueError(f"Sandbox prediction lacks earlier history: {identity}")
        elif row["sizes"] is None or any(
            row["sizes"].get(name) != expected[name]
            for name in ("last_size", "median3_size", "mean3_size", "last_cutoff")
        ):
            raise ValueError(f"Sandbox prior inputs do not match history: {identity}")
        elif row["blind"] is None or any(
            not isinstance(row["blind"].get(name), (int, float))
            or isinstance(row["blind"].get(name), bool)
            or not math.isfinite(row["blind"][name])
            for name in ("last", "median3", "mean3")
        ):
            raise ValueError(f"Invalid blind sandbox forecast: {identity}")

    days, training, errors = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in rounds:
        days[row["date"]].append(row)
    predictions, excluded = [], []
    for day, rows in sorted(days.items()):
        pending = []
        for row in rows:
            identity = (day.isoformat(), row["type"])
            prior = assumptions[identity]
            if prior is None:
                excluded.append({"round": row["round"], "date": identity[0], "type": row["type"]})
                continue
            if identity not in analogue or identity not in committee:
                raise ValueError(f"Missing history benchmark for {identity}")
            baseline = prior["last_cutoff"]
            sandbox_row = sandbox.get(identity)
            features = None
            if (sandbox_row is not None and sandbox_row["blind"] is not None
                    and sandbox_row["eligible_count"] >= prior["last_size"]):
                gap = (day - date.fromisoformat(prior["previous_date"])).days
                features = [baseline, sandbox_row["blind"]["last"] - baseline,
                            math.log1p(prior["last_size"]), math.log1p(gap)]
            forecasts = {
                "baseline": float(baseline),
                "analogue": float(analogue[identity]["analogue"]),
                "committee": float(committee[identity]["committee"]),
                "hybrid": (
                    hybrid_estimate(training[row["type"]], features, baseline)
                    if features is not None else None
                ),
            }
            selected = choose(forecasts, errors[row["type"]])
            predictions.append({
                "round": row["round"], "date": identity[0], "type": row["type"],
                "actual_cutoff": row["cutoff"], "previous_date": prior["previous_date"],
                "forecasts": forecasts, "selected_method": selected, "selected": forecasts[selected],
            })
            pending.append((row["type"], features, row["cutoff"] - baseline, {
                name: None if value is None else abs(value - row["cutoff"])
                for name, value in forecasts.items()
            }))
        for kind, features, delta, result_errors in pending:
            if features is not None:
                training[kind].append((features, delta))
            errors[kind].append(result_errors)
    return predictions, excluded


def summarize(predictions, start):
    rows = [r for r in predictions if r["date"] >= start]

    def metric(group):
        if not group:
            return None
        result = {"n": len(group), "selected_methods": dict(Counter(r["selected_method"] for r in group))}
        for name in ("baseline", "selected"):
            errors = [
                abs((r["selected"] if name == "selected" else r["forecasts"][name]) - r["actual_cutoff"])
                for r in group
            ]
            result[name] = {
                "exact": sum(error == 0 for error in errors),
                "within_one": sum(error <= 1 for error in errors),
                "mae": statistics.mean(errors),
            }
        return result

    return {
        "overall": metric(rows),
        "by_type": {kind: metric([r for r in rows if r["type"] == kind])
                    for kind in sorted({r["type"] for r in rows})},
    }


def run(rounds_path, sandbox_path):
    sandbox_report = json.loads(sandbox_path.read_text(encoding="utf-8"))
    manifest_path = sandbox_path.parent / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    history_hash = hashlib.sha256(rounds_path.read_bytes()).hexdigest()
    if manifest["input_sha256"]["ee_model/data/ircc_rounds.csv"] != history_hash:
        raise ValueError("Sandbox and current round history do not match")
    if sandbox_report["seed"] not in manifest["seeds"]:
        raise ValueError("Sandbox seed is not recorded in its manifest")
    predictions, excluded = evaluate(load_rounds(rounds_path), sandbox_report["rows"])
    return {
        "source_sha256": {
            "history": history_hash,
            "sandbox_report": hashlib.sha256(sandbox_path.read_bytes()).hexdigest(),
            "sandbox_manifest": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        },
        "seed": sandbox_report["seed"],
        "method": "Select an available challenger only if at least five paired earlier same-category "
                  "forecasts in the last ten have more within-one hits and no greater MAE than baseline.",
        "caveats": [
            "Research only; model assumptions and evaluation periods have been examined retrospectively.",
            "Category and date are supplied; actual current invitation size and cutoff are not forecast inputs.",
            "Sandbox predictions are saved inputs, not independently validated by this selector.",
            "Sandbox settings and priors use later data; publication dates, revisions, and policy assumptions are unverified.",
            "The hybrid abstains when the prior-size scenario exceeds the simulated eligible count.",
            "Counts use unrounded research predictions; seeds are not independent historical draws.",
            "Different expert histories and small category samples do not establish prospective accuracy.",
        ],
        "summaries": {start: summarize(predictions, start) for start in ("2025-01-01", "2026-01-01")},
        "excluded": excluded,
        "predictions": predictions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--sandbox-report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.rounds, args.sandbox_report)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summaries"]["2026-01-01"], indent=2))


if __name__ == "__main__":
    main()
