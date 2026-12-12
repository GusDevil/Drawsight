"""Compare a past-only category-specific draw-size correction against baselines."""

import argparse
import hashlib
import json
import math
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path

from work.model_lab.research_advancement import validate_ledger
from work.model_lab.walk_forward_draws import ROOT, load_rounds


MIN_COMPARISONS = 5
WINDOW = 10


def evaluate(rows):
    days = defaultdict(list)
    for row in rows:
        day = date.fromisoformat(row["date"])
        if date.fromisoformat(row["latest_input_date"]) >= day:
            raise ValueError(f"Non-past model input for {day}")
        days[day].append(row)
    history = defaultdict(list)
    predictions = []
    for day in sorted(days):
        if len({r["type"] for r in days[day]}) != len(days[day]):
            raise ValueError(f"Ambiguous same-type draws on {day}")
        pending = []
        for row in days[day]:
            kind = row["type"]
            last, shared, actual = row["size_experts"]["last"], row["shared_size"], row["actual_size"]
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                       and math.isfinite(v) and v > 0 for v in (last, shared, actual)):
                raise ValueError(f"Invalid draw-size forecast or outcome for {day}")
            prior = history[kind][-WINDOW:]
            correction = statistics.median(p["shared_error"] for p in prior) if prior else 0
            corrected = max(1.0, shared + correction)
            comparable = [p for p in prior if p["corrected_error"] is not None]
            use_corrected = (
                len(comparable) >= MIN_COMPARISONS
                and statistics.mean(p["corrected_error"] for p in comparable)
                < statistics.mean(p["last_error"] for p in comparable)
            )
            chosen = corrected if use_corrected else last
            predictions.append({
                "round": row["round"], "date": row["date"], "type": kind, "actual": actual,
                "last": last, "shared": shared, "corrected": corrected, "selected": chosen,
                "correction_history": len(prior), "selection_history": len(comparable),
                "selected_method": "corrected" if use_corrected else "last",
            })
            pending.append((kind, {
                "shared_error": actual - shared,
                "last_error": abs(actual - last),
                "corrected_error": abs(actual - corrected) if prior else None,
            }))
        for kind, record in pending:
            history[kind].append(record)
    return predictions


def summarize(rows, start, end=None):
    selected = [r for r in rows if r["date"] >= start and (end is None or r["date"] < end)]

    def metrics(group):
        return {
            "n": len(group),
            "corrected_selected": sum(r["selected_method"] == "corrected" for r in group),
            "mae": {name: statistics.mean(abs(r[name] - r["actual"]) for r in group)
                    for name in ("last", "shared", "corrected", "selected")},
        }

    return {
        "overall": metrics(selected) if selected else None,
        "by_type": {kind: metrics([r for r in selected if r["type"] == kind])
                    for kind in sorted({r["type"] for r in selected})},
    }


def run(collaboration_path, rounds_path):
    data = json.loads(collaboration_path.read_text(encoding="utf-8"))
    history_hash = hashlib.sha256(rounds_path.read_bytes()).hexdigest()
    if data["input_sha256"] != history_hash:
        raise ValueError("Collaboration ledger uses different draw history")
    validate_ledger(data["predictions"], load_rounds(rounds_path))
    predictions = evaluate(data["predictions"])
    return {
        "input_sha256": history_hash,
        "collaboration_sha256": hashlib.sha256(collaboration_path.read_bytes()).hexdigest(),
        "method": {
            "candidate": "shared size plus median prior same-category shared-size residual",
            "selection": "choose corrected only if its earlier same-category MAE beats last size",
            "window": WINDOW, "minimum_comparisons": MIN_COMPARISONS,
            "fallback": "previous same-category draw size",
        },
        "summaries": {
            "2025": summarize(predictions, "2025-01-01", "2026-01-01"),
            "2026": summarize(predictions, "2026-01-01", "2027-01-01"),
        },
        "excluded": data["excluded"],
        "limitations": [
            "Forecasts condition on the realized category and date, not occurrence.",
            "Retrospective selection, model choices and publication vintages require future holdout verification.",
            "This size-only challenger is not paired with a validated cutoff forecast and is not production-ready.",
        ],
        "predictions": predictions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collaboration", type=Path, required=True)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.collaboration, args.rounds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summaries"]["2026"], indent=2))


if __name__ == "__main__":
    main()
