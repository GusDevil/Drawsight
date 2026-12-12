"""Research-only daily draw timing estimates, conditional on confirmed history."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ONE_DAY = timedelta(days=1)
TRAINING_START = date(2025, 1, 1)
WINDOW_DAYS = 365
ANY_PRIOR = 20
CATEGORY_PRIOR = 10


def gap_bucket(days):
    if days <= 0:
        raise ValueError("gap must be positive")
    if days == 1:
        return "1"
    if days <= 3:
        return "2-3"
    if days <= 7:
        return "4-7"
    if days <= 14:
        return "8-14"
    return "15+"


def load_calendar(path, confirmed_through):
    """Only use events on or before a separately confirmed complete date."""
    calendar = defaultdict(set)
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not {"date", "type"}.issubset(reader.fieldnames):
            raise ValueError("Round file must contain date and type columns")
        for row in reader:
            day = date.fromisoformat(row["date"])
            kind = row["type"].strip()
            if not kind:
                raise ValueError(f"Missing draw type on {day}")
            if day <= confirmed_through:
                calendar[day].add(kind)
    if not calendar:
        raise ValueError("No rounds available through the confirmed date")
    return dict(calendar)


def make_days(calendar, end):
    if not calendar:
        raise ValueError("A prior draw calendar is required")
    current = min(TRAINING_START, min(calendar))
    last_draw = None
    days = []
    while current <= end:
        kinds = calendar.get(current, set())
        if current >= TRAINING_START and last_draw is not None:
            gap = (current - last_draw).days
            days.append({"date": current, "weekday": current.weekday(), "gap": gap,
                         "bucket": gap_bucket(gap), "draws": kinds})
        if kinds:
            last_draw = current
        current += ONE_DAY
    return days


def forecast(training, target, categories):
    """Estimate next-day draw probability and type probabilities given a draw."""
    start = target["date"] - timedelta(days=WINDOW_DAYS)
    matching = [
        row for row in training
        if start <= row["date"] < target["date"] and row["weekday"] == target["weekday"]
    ]
    if not matching:
        raise ValueError(f"No prior matching weekdays for {target['date']}")
    bucket = [row for row in matching if row["bucket"] == target["bucket"]]
    draw_days = sum(bool(row["draws"]) for row in matching)
    bucket_draws = sum(bool(row["draws"]) for row in bucket)
    base_any = (draw_days + 0.5) / (len(matching) + 1)
    pivot_any = (bucket_draws + ANY_PRIOR * base_any) / (len(bucket) + ANY_PRIOR)
    result = {
        "target_date": target["date"].isoformat(),
        "days_since_last_draw": target["gap"],
        "gap_bucket": target["bucket"],
        "matching_weekdays": len(matching),
        "matching_weekday_draw_days": draw_days,
        "matching_gap_days": len(bucket),
        "matching_gap_draw_days": bucket_draws,
        "any_draw": {"weekday_baseline": base_any, "gap_challenger": pivot_any},
        "categories": {},
    }
    for kind in sorted(categories):
        hits = sum(kind in row["draws"] for row in matching)
        bucket_hits = sum(kind in row["draws"] for row in bucket)
        base_cond = (hits + 0.5) / (draw_days + 1)
        pivot_cond = (bucket_hits + CATEGORY_PRIOR * base_cond) / (bucket_draws + CATEGORY_PRIOR)
        result["categories"][kind] = {
            "observed_draw_days_in_matching_weekdays": hits,
            "observed_draw_days_in_matching_gap": bucket_hits,
            "given_any_draw": {"weekday_baseline": base_cond, "gap_challenger": pivot_cond},
            "occurs_on_day": {
                "weekday_baseline": base_any * base_cond,
                "gap_challenger": pivot_any * pivot_cond,
            },
        }
    return result


def backtest(days, start):
    sums = defaultdict(lambda: {"n": 0, "events": 0, "weekday_baseline": 0.0, "gap_challenger": 0.0})
    seen_categories = set()
    for i, current in enumerate(days):
        if current["date"] < start:
            seen_categories.update(current["draws"])
            continue
        prediction = forecast(days[:i], current, seen_categories)
        outcomes = {"any_draw": (bool(current["draws"]), prediction["any_draw"])}
        outcomes.update({
            kind: (kind in current["draws"], values["occurs_on_day"])
            for kind, values in prediction["categories"].items()
        })
        for kind, (actual, probs) in outcomes.items():
            result = sums[kind]
            result["n"] += 1
            result["events"] += int(actual)
            for method in ("weekday_baseline", "gap_challenger"):
                result[method] += (probs[method] - int(actual)) ** 2
        seen_categories.update(current["draws"])
    for row in sums.values():
        for method in ("weekday_baseline", "gap_challenger"):
            row[method] /= row["n"]
    return dict(sums)


def run(path, confirmed_through, evidence):
    if not evidence.strip():
        raise ValueError("Evidence of data completeness is required")
    if confirmed_through > date.today():
        raise ValueError("Confirmation cannot be in the future")
    calendar = load_calendar(path, confirmed_through)
    categories = sorted(set().union(*calendar.values()))
    observed_days = make_days(calendar, confirmed_through)
    if not observed_days:
        raise ValueError("Insufficient calendar history")
    last_draw = max(calendar)
    target_day = confirmed_through + ONE_DAY
    gap = (target_day - last_draw).days
    target = {"date": target_day, "weekday": target_day.weekday(), "gap": gap, "bucket": gap_bucket(gap)}
    return {
        "confirmed_through": confirmed_through.isoformat(),
        "completeness_evidence": evidence,
        "latest_draw_date": last_draw.isoformat(),
        "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "prediction": forecast(observed_days, target, categories),
        "walk_forward_2026": backtest(observed_days, date(2026, 1, 1)),
        "caveats": [
            "Research challenger, not a validated or production forecast.",
            "Complete daily history through the supplied date is a user-supplied evidence assertion.",
            "Known draws and dates are used; future data and same-day publication times are not.",
            "The gap challenger and prior strengths are assumptions and are not an IRCC schedule.",
            "Several categories can occur on one date; conditional type probabilities need not sum to one.",
            "Unseen or newly introduced categories are not estimated; rare-category results are unstable.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=Path, default=ROOT / "work/ee_model/data/ircc_rounds.csv")
    parser.add_argument("--confirmed-through", required=True, type=date.fromisoformat)
    parser.add_argument("--evidence", required=True, help="Source and retrieval time supporting assumed history completeness")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.rounds, args.confirmed_through, args.evidence)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Research forecast for {result['prediction']['target_date']} written to {args.output}")


if __name__ == "__main__":
    main()
