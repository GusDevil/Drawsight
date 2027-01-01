#!/usr/bin/env python3
"""Build a public, conservative snapshot of the draw cycle.

Dates and naive source timestamps are Toronto time, as in the machine. Round
dates do not include times; two calendar days ago is therefore indeterminate.
Only closed days published in week.json are known. A gap crossing outside the
published weekly calendar has an unknown state, not an assumed holiday history.
"""
import argparse
import json
import math
import statistics
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
TORONTO = ZoneInfo("America/Toronto")


def day(value):
    try:
        return date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def timestamp(value):
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return result.replace(tzinfo=TORONTO) if result.tzinfo is None else result.astimezone(TORONTO)
    except (AttributeError, ValueError):
        return None


def chance(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if math.isfinite(value) and 0 <= value <= 1 else None


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def build(rounds, week, meta, scorecard, now):
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    now = now.astimezone(TORONTO)
    today = now.date()
    monday = today - timedelta(days=today.weekday())
    week = week if isinstance(week, dict) else {}
    meta = meta if isinstance(meta, dict) else {}
    scorecard = scorecard if isinstance(scorecard, dict) else {}
    week_made = timestamp(week.get("made_at"))
    week_fresh = (week_made is not None and week_made <= now and
                  week_made.date() == today and day(week.get("today")) == today)
    feed_checked = timestamp(meta.get("last_feed_ok"))
    feed_fresh = (feed_checked is not None and feed_checked <= now and
                  feed_checked.date() == today and meta.get("fetch_failures") == 0
                  and meta.get("status") == "ok")

    valid_rounds = []
    rounds_valid = isinstance(rounds, list) and bool(rounds)
    for row in rounds if isinstance(rounds, list) else []:
        if (not isinstance(row, dict) or day(row.get("date")) is None or
                day(row.get("date")) > today or not isinstance(row.get("type"), str) or
                not row["type"] or isinstance(row.get("n"), bool) or
                not isinstance(row.get("n"), int)):
            rounds_valid = False
            continue
        valid_rounds.append(row)
    rounds_fresh = rounds_valid and feed_fresh
    latest = max((day(r["date"]) for r in valid_rounds), default=None)
    days_since = (today - latest).days if latest else None
    round_today = True if days_since == 0 else (False if rounds_fresh else None)
    recent = (True if days_since is not None and days_since <= 1 else
              None if days_since == 2 or not rounds_fresh else False)

    current = week.get("this_week") if isinstance(week.get("this_week"), dict) else {}
    following = week.get("next_week") if isinstance(week.get("next_week"), dict) else {}
    current_ok = week_fresh and day(current.get("monday")) == monday
    next_ok = week_fresh and day(following.get("monday")) == monday + timedelta(days=7)

    def chances(part, key, valid):
        rows = part.get("expected")
        if not valid or not isinstance(rows, list) or not rows:
            return {}, False
        result = {}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("type"), str):
                return {}, False
            value = chance(row.get(key))
            if value is None or row["type"] in result:
                return {}, False
            result[row["type"]] = value
        return result, True

    this_chances, this_complete = chances(current, "p_now", current_ok)
    next_chances, next_complete = chances(following, "p_before_week", next_ok)
    # A weekly list of closed dates is a complete calendar only when the field
    # exists and every entry is a valid, in-week date.
    closed = []
    calendar_ok = current_ok and isinstance(current.get("closed_days"), list)
    if calendar_ok:
        for entry in current["closed_days"]:
            value = day(entry.get("date")) if isinstance(entry, dict) else None
            if value is None or not monday <= value < monday + timedelta(days=7):
                calendar_ok = False
                break
            closed.append(value)
    if not calendar_ok:
        closed = []

    streams = {}
    for stream in sorted({r["type"] for r in valid_rounds} | set(this_chances) | set(next_chances)):
        rows = sorted((r for r in valid_rounds if r["type"] == stream),
                      key=lambda r: (r["date"], r["n"]))
        last = rows[-1] if rows else None
        dates = [day(r["date"]) for r in rows[-8:]]
        gaps = [(b - a).days for a, b in zip(dates, dates[1:])]
        typical = statistics.median(gaps) if gaps else None
        elapsed = (today - dates[-1]).days if dates else None
        state = None
        if (rounds_fresh and calendar_ok and dates and dates[-1] >= monday):
            effective = elapsed - len({d for d in closed if dates[-1] < d <= today})
            if effective >= 180 or (typical is not None and effective > 3 * typical):
                state = "dormant"
            elif typical is not None:
                state = "long" if effective > 1.25 * typical else "normal"
        streams[stream] = {"days_since_last": elapsed, "typical_gap_days": typical,
                           "gap_state": state, "chance_this_week": this_chances.get(stream),
                           "last_round": last["n"] if last else None}

    surprise = None
    if recent is True and latest:
        latest_rows = [r for r in valid_rounds if day(r["date"]) == latest]
        records = scorecard.get("live")
        if isinstance(records, list):
            results = []
            for row in latest_rows:
                matches = [r for r in records if isinstance(r, dict) and r.get("round") == row["n"]]
                if len(matches) != 1:
                    results.append(None)
                    continue
                record = matches[0]
                saved = timestamp(record.get("made_at"))
                low, high, cutoff = record.get("low"), record.get("high"), row.get("cutoff")
                if (saved is None or saved.date() >= latest or
                        any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                            for v in (low, high, cutoff)) or low > high):
                    results.append(None)
                else:
                    results.append(not low <= cutoff <= high)
            surprise = True if True in results else False if results and all(v is False for v in results) else None

    signals = {"round_today": round_today, "round_in_last_48h": recent,
               "surprise_last_round": surprise, "ircc_news_48h": None,
               "pool_snapshot_new": None,
               "holiday_closed_days": [d.isoformat() for d in sorted(set(closed))] if calendar_ok else None}
    likely_now = any(v >= 0.5 for v in this_chances.values())
    likely_next = today.weekday() >= 3 and any(v >= 0.5 for v in next_chances.values())
    if round_today is True:
        phase = "round_today"
    elif surprise is True:
        phase = "surprise"
    elif recent is True:
        phase = "after_round"
    elif round_today is False and recent is False and (likely_now or likely_next):
        phase = "pre_window"
    elif (round_today is False and recent is False and this_complete and
          (today.weekday() < 3 or next_complete) and
          signals["ircc_news_48h"] is False and signals["pool_snapshot_new"] is False):
        phase = "quiet"
    else:
        phase = "unknown"
    return {"made_at": now.isoformat(timespec="seconds"), "phase": phase,
            "streams": streams, "signals": signals,
            "sources": ["site/data/rounds.json", "site/data/week.json",
                        "site/data/meta.json", "site/data/scorecard.json"],
            "source_status": {"rounds_current": rounds_fresh, "week_current": week_fresh,
                              "closed_days_current": calendar_ok}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "site/data")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    data = args.data_dir
    result = build(read(data / "rounds.json"), read(data / "week.json"),
                   read(data / "meta.json"), read(data / "scorecard.json"),
                   datetime.now(timezone.utc))
    (args.output or data / "phase.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
