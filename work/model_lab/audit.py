#!/usr/bin/env python3
"""Summarize checked-in model scorecards and IRCC round coverage; never ranks or promotes models."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any


def _read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def build_audit(root: Path) -> dict[str, Any]:
    rounds_path = root / "work/ee_model/data/ircc_rounds.csv"
    forecasts_path = root / "site/data/forecasts.json"
    scorecard_path = root / "site/data/scorecard.json"

    with rounds_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        round_fields = set(reader.fieldnames or [])
        rounds = list(reader)

    required_round_fields = {"round", "date", "type", "itas", "crs"}
    if not required_round_fields.issubset(round_fields):
        missing = sorted(required_round_fields.difference(round_fields))
        raise ValueError(f"{rounds_path} is missing required columns: {', '.join(missing)}")

    forecasts = _read_json(forecasts_path)
    scorecard = _read_json(scorecard_path)

    by_type: dict[str, list[dict[str, str]]] = {}
    for row in rounds:
        if not row.get("type") or not row.get("date"):
            raise ValueError(f"Round row is missing type/date: {row}")
        by_type.setdefault(row["type"], []).append(row)

    types: dict[str, Any] = {}
    for round_type, forecast in sorted(forecasts.get("types", {}).items()):
        test = forecast.get("tests") or {}
        methods = test.get("methods") or {}
        common_mae = test.get("common_mae") or {}
        yearly = test.get("by_year") or {}
        history = by_type.get(round_type, [])
        recent_live = [
            row for row in scorecard.get("live", [])
            if row.get("type") == round_type and row.get("forecast") is not None
        ]
        latest = max(recent_live, key=lambda row: (row.get("date", ""), row.get("round", 0)), default=None)
        candidate_methods = {}
        for method_id, scores in sorted(methods.items()):
            candidate_methods[method_id] = {
                "n": scores.get("n"),
                "mae": scores.get("mae"),
                "bias": scores.get("bias"),
                "within5": scores.get("within5"),
                "p80": scores.get("p80"),
                "common_mae": common_mae.get(method_id),
                "by_year": {
                    year: metrics.get(method_id)
                    for year, metrics in sorted(yearly.items())
                    if method_id in metrics
                },
            }
        types[round_type] = {
            "current_method_id": forecast.get("method_id"),
            "current_method_description": forecast.get("method"),
            "round_count": len(history),
            "round_count_since_2025": sum(row["date"] >= "2025-01-01" for row in history),
            "first_round": min((row["date"] for row in history), default=None),
            "latest_round": max((row["date"] for row in history), default=None),
            "backtest_rounds": test.get("n_rounds"),
            "common_rounds": test.get("common_n"),
            "selected_method_common_mae": common_mae.get(forecast.get("method_id")),
            "methods": candidate_methods,
            "latest_scored_live_call": latest,
        }

    return {
        "forecast_data_as_of": forecasts.get("made_at"),
        "ircc_round_file": str(rounds_path.relative_to(root)),
        "ircc_round_count": len(rounds),
        "ircc_first_round": min((row["date"] for row in rounds), default=None),
        "ircc_latest_round": max((row["date"] for row in rounds), default=None),
        "round_counts_by_type": dict(sorted(Counter(row["type"] for row in rounds).items())),
        "types": types,
        "scope_note": "Descriptive inventory only; not a model ranking, promotion decision, or point-in-time backtest.",
    }


def main() -> None:
    default_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_root, help="Repository root (default: inferred from this file)")
    parser.add_argument("--output", type=Path, help="Optional path for JSON output (defaults to stdout)")
    args = parser.parse_args()

    result = build_audit(args.root.resolve())
    encoded = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding="utf-8")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
