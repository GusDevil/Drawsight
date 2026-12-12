"""Compare active category methods with retrospective challengers."""

import json
import math
import statistics
from collections import Counter
from datetime import date
from pathlib import Path


def review_categories(tests, active_methods):
    flags, checked, skipped = [], [], []
    for kind, current in active_methods.items():
        if current is None:
            skipped.append({"category": kind, "reason": "no active site method"})
            continue
        result = tests["types"].get(kind)
        if not result or not result.get("rows"):
            skipped.append({"category": kind, "reason": "no retrospective category rounds"})
            continue
        rows = result["rows"]
        counts = Counter(date.fromisoformat(row["date"]) for row in rows)
        unambiguous = [row for row in rows if counts[date.fromisoformat(row["date"])] == 1]
        methods = [method for method in result.get("methods", {}) if method != current]
        comparisons = []
        for method in methods:
            paired = [row for row in unambiguous if current in row and method in row]
            if not paired:
                continue
            for row in paired:
                for field in ("actual", current, method):
                    value = row[field]
                    if (isinstance(value, bool) or not isinstance(value, (int, float)) or
                            not math.isfinite(value)):
                        raise ValueError(f"Invalid category review score for {kind}")
            years = sorted({row["date"][:4] for row in paired})
            baseline_mae = statistics.mean(abs(row[current] - row["actual"]) for row in paired)
            challenger_mae = statistics.mean(abs(row[method] - row["actual"]) for row in paired)
            by_year = {}
            for year in years:
                annual = [row for row in paired if row["date"].startswith(year)]
                by_year[year] = {
                    "rounds": len(annual),
                    "baseline_mae": statistics.mean(abs(row[current] - row["actual"]) for row in annual),
                    "challenger_mae": statistics.mean(abs(row[method] - row["actual"]) for row in annual),
                }
            eligible = len(paired) >= 3 and len(years) >= 2
            comparisons.append({"challenger": method, "paired_rounds": len(paired), "by_year": by_year,
                                "baseline_mae": baseline_mae, "challenger_mae": challenger_mae,
                                "eligible_for_review_rule": eligible})
            if (eligible and challenger_mae < baseline_mae * 0.95 and
                    all(value["challenger_mae"] < value["baseline_mae"] * 0.95 for value in by_year.values())):
                flags.append(
                    f'{kind}: "{method}" beats the method in use ("{current}") in every year '
                    f'(average miss {challenger_mae:.1f} vs {baseline_mae:.1f} on {len(paired)} paired rounds)'
                )
        if not comparisons:
            skipped.append({"category": kind, "reason": "no paired active-method and challenger forecasts"})
            continue
        checked.append({"category": kind, "active_method": current, "comparisons": comparisons,
                        "ambiguous_same_day_rounds": len(rows) - len(unambiguous)})
    return {"checked": checked, "skipped": skipped, "flags": flags}


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent
    with (directory / "category_tests.json").open(encoding="utf-8") as file:
        tests = json.load(file)
    with (directory / "category_methods.json").open(encoding="utf-8") as file:
        methods = json.load(file)
    report = review_categories(tests, methods)
    with (directory / "category_review_latest.json").open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=1, allow_nan=False)
    print("CATEGORY REVIEW:", len(report["checked"]), "compared,", len(report["skipped"]), "not compared;",
          len(report["flags"]), "retrospective flags")
