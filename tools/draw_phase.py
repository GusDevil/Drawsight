#!/usr/bin/env python3
"""Build a public, conservative snapshot of the draw cycle.

Dates and naive source timestamps are Toronto time, as in the machine. Round
dates do not include times; two calendar days ago is therefore indeterminate.
Only closed days published in week.json are known; older gaps use bounds.
"""
import argparse
import json
import math
import statistics
import sys
import xml.etree.ElementTree as ET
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
    return value if 0 <= value <= 1 and math.isfinite(value) else None


def finite_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def read(path, required=True):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        message = f"Cannot read {'required' if required else 'optional'} {path}: {error}"
        if required:
            raise ValueError(message) from error
        print(message, file=sys.stderr)
        return None


def required_inputs(rounds, week, meta, pool, today):
    if not isinstance(rounds, list) or not rounds or any(
        not isinstance(row, dict) or day(row.get("date")) is None or
        not isinstance(row.get("type"), str) or not row["type"] or
        isinstance(row.get("n"), bool) or not isinstance(row.get("n"), int) or
        row["n"] <= 0 or day(row.get("date")) > today
        for row in rounds
    ):
        raise ValueError("rounds.json must be a non-empty list of numbered, dated stream rounds")
    if (not isinstance(week, dict) or timestamp(week.get("made_at")) is None or
        day(week.get("today")) is None or
        any(not isinstance(week.get(key), dict) or day(week[key].get("monday")) is None
            for key in ("this_week", "next_week"))):
        raise ValueError("week.json must contain made_at, today, and dated this_week and next_week objects")
    for key, field in (("this_week", "p_now"), ("next_week", "p_before_week")):
        part = week[key]
        entries, closed_days = part.get("expected"), part.get("closed_days")
        start = day(part["monday"])
        if (start.weekday() != 0 or not isinstance(entries, list) or not isinstance(closed_days, list) or
            any(not isinstance(row, dict) or not isinstance(row.get("type"), str) or
                not row["type"] or chance(row.get(field)) is None for row in entries) or
            any(not isinstance(row, dict) or day(row.get("date")) is None or
                not start <= day(row["date"]) < start + timedelta(days=7) for row in closed_days)):
            raise ValueError(f"week.json {key} must contain valid expected chances and closed_days")
        if len({row["type"] for row in entries}) != len(entries):
            raise ValueError(f"week.json {key} has duplicate stream chances")
    if (not isinstance(meta, dict) or not {"last_feed_ok", "status", "fetch_failures"} <= meta.keys()):
        raise ValueError("meta.json must contain last_feed_ok, status and fetch_failures")
    if ((meta["last_feed_ok"] is not None and timestamp(meta["last_feed_ok"]) is None) or
        not isinstance(meta["status"], str) or isinstance(meta["fetch_failures"], bool) or
        not isinstance(meta["fetch_failures"], int) or meta["fetch_failures"] < 0):
        raise ValueError("meta.json has invalid feed status or timestamp")
    if (not isinstance(pool, dict) or not isinstance(pool.get("latest"), dict) or
            day(pool["latest"].get("asof")) is None or day(pool["latest"]["asof"]) > today):
        raise ValueError("pool.json must contain a non-future latest.asof ISO date")


def news_signal(atom, now):
    """True for a known recent item; false only when the ordered feed covers 48h."""
    if atom is None:
        return None
    try:
        from policy_watch import ATOM, RELEVANT
        root = ET.fromstring(atom)
        if root.tag != ATOM + "feed":
            return None
        entries = root.findall(ATOM + "entry")
        if not entries:
            return None
        times = []
        found = False
        for entry in entries:
            raw = entry.findtext(ATOM + "published")
            published = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if published.tzinfo is None or published > now:
                return None
            times.append(published)
            title = entry.findtext(ATOM + "title") or ""
            summary = entry.findtext(ATOM + "summary") or ""
            if not title or not any((link.get("href") or "").startswith("https://")
                                    for link in entry.findall(ATOM + "link")):
                return None
            if now - timedelta(hours=48) <= published <= now and RELEVANT.search(title + " " + summary):
                found = True
        if any(a < b for a, b in zip(times, times[1:])):
            return None
        if found:
            return True
        return False if times[-1] <= now - timedelta(hours=48) else None
    except (ET.ParseError, TypeError, ValueError, AttributeError):
        return None


def select_phase(signals, this_chances, next_chances, this_complete, next_complete, weekday):
    likely_now = any(v >= 0.5 for v in this_chances.values())
    likely_next = weekday >= 3 and any(v >= 0.5 for v in next_chances.values())
    if signals["round_today"] is True:
        return "round_today"
    if signals["surprise_last_round"] is True:
        return "surprise"
    if signals["round_in_last_48h"] is True:
        return "after_round"
    if signals["round_today"] is not False or signals["round_in_last_48h"] is not False:
        return "unknown"
    if signals["ircc_news_48h"] is True or signals["pool_snapshot_new"] is True:
        return "policy_news"
    if likely_now or likely_next:
        return "pre_window"
    if (this_complete and (weekday < 3 or next_complete) and
            signals["ircc_news_48h"] is False and signals["pool_snapshot_new"] is False):
        return "quiet"
    return "unknown"


def build(rounds, week, meta, scorecard, now, pool=None, news=None):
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
        if rounds_fresh and dates and elapsed >= 180:
            state = "dormant"
        elif rounds_fresh and calendar_ok and dates:
            effective_max = elapsed - len({d for d in closed if dates[-1] < d <= today})
            effective_min = (today - max(dates[-1], monday - timedelta(days=1))).days
            effective_min -= len({d for d in closed if max(dates[-1], monday - timedelta(days=1)) < d <= today})
            if typical is not None and effective_min > 3 * typical:
                state = "dormant"
            elif typical is not None:
                if effective_max <= 1.25 * typical:
                    state = "normal"
                elif effective_min > 1.25 * typical and effective_max <= 3 * typical:
                    state = "long"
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
                        any(not finite_number(v) for v in (low, high, cutoff)) or low > high):
                    results.append(None)
                else:
                    results.append(not low <= cutoff <= high)
            surprise = True if True in results else False if results and all(v is False for v in results) else None

    asof = day((pool.get("latest") or {}).get("asof")) if isinstance(pool, dict) and isinstance(pool.get("latest"), dict) else None
    pool_new = True if asof is not None and 0 <= (today - asof).days <= 1 else None
    signals = {"round_today": round_today, "round_in_last_48h": recent,
               "surprise_last_round": surprise, "ircc_news_48h": news_signal(news, now),
               "pool_snapshot_new": pool_new,
               "holiday_closed_days": [d.isoformat() for d in sorted(set(closed))] if calendar_ok else None}
    phase = select_phase(signals, this_chances, next_chances, this_complete, next_complete, today.weekday())
    return {"made_at": now.isoformat(timespec="seconds"), "phase": phase,
            "streams": streams, "signals": signals,
            "sources": ["site/data/rounds.json", "site/data/week.json",
                        "site/data/meta.json", "site/data/scorecard.json", "site/data/pool.json",
                        "IRCC news feed (tools/policy_watch.py)"],
            "source_status": {"rounds_current": rounds_fresh, "week_current": week_fresh,
                              "closed_days_current": calendar_ok}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "site/data")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--no-news", action="store_true", help="do not fetch optional IRCC news feed")
    args = parser.parse_args()
    data = args.data_dir
    try:
        rounds, week, meta, pool = (read(data / name) for name in
                                    ("rounds.json", "week.json", "meta.json", "pool.json"))
        required_inputs(rounds, week, meta, pool, datetime.now(TORONTO).date())
    except ValueError as error:
        parser.exit(2, f"draw_phase: {error}\n")
    scorecard = read(data / "scorecard.json", required=False)
    if scorecard is not None and not isinstance(scorecard, dict):
        print("Optional scorecard.json must contain an object; surprise is unknown", file=sys.stderr)
        scorecard = None
    news = None
    if not args.no_news:
        try:
            from policy_watch import SOURCES, fetch
            news = fetch(next(source["url"] for source in SOURCES if source["id"] == "ircc_news"))
        except Exception as error:
            print(f"Optional IRCC news feed unavailable: {error}", file=sys.stderr)
    now = datetime.now(timezone.utc)
    result = build(rounds, week, meta, scorecard, now, pool, news)
    (args.output or data / "phase.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
