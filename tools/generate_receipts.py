#!/usr/bin/env python3
"""Generate static round receipts from the published site data."""

import argparse
import html
import json
import math
import re
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

DOMAIN = "https://expressentrydrawsight.com"


def escape(value):
    return html.escape(str(value), quote=True)


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("invalid numeric value")
    return f"{value:,.1f}".removesuffix(".0")


def day(value):
    if not isinstance(value, str) or len(value) != 10:
        raise ValueError("invalid round date")
    return date.fromisoformat(value)


def saved_date(value):
    """Return a valid scorecard timestamp's date, or None when timing is unreliable."""
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?",
        value,
    ):
        return None
    try:
        if len(value) == 10:
            return date.fromisoformat(value)
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if timestamp.utcoffset() is not None:
            return max(timestamp.date(), timestamp.astimezone(timezone.utc).date())
        return timestamp.date()
    except (ValueError, OverflowError):
        return None


def page(title, body, path):
    return f"""<!DOCTYPE html>
<html lang="en-CA"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | DrawSight</title>
<meta name="description" content="Confirmed Express Entry round results and DrawSight's saved forecast record.">
<link rel="canonical" href="{DOMAIN}/{path}">
<link rel="icon" href="/favicon.png?v=20270101" type="image/png">
<link rel="stylesheet" href="/assets/style.css?v=202701012132">
<link rel="stylesheet" href="/assets/theme-dark.css?v=202701012132">
<style>header a, main li a {{display:inline-block; padding: 12px 0}}</style>
</head><body><a class="skip" href="#main">Skip to content</a>
<header class="wrap"><p><a href="/index.html"><img src="/assets/brand/wordmark.png?v=20270101" width="170" height="40" alt="DrawSight"></a> · <a href="/record.html">Track record</a> · <a href="/rounds/index.html">Round receipts</a></p></header>
<main id="main"><div class="wrap">{body}</div></main>
<footer class="wrap"><p>DrawSight is an independent project. It is not affiliated with Immigration, Refugees and Citizenship Canada (IRCC) or the Government of Canada. Forecasts are estimates and can be wrong, not immigration or legal advice.</p></footer>
</body></html>
"""


def result(item, live, tracking_start, forecasts):
    actual = item.get("cutoff")
    cutoff = number(actual) if actual is not None else "Not available in the published data"
    size = number(item["size"]) if item.get("size") is not None else "Not available in the published data"
    when = day(item.get("date"))
    title = escape(item.get("name") or item.get("type") or "Round")
    content = (f"<section><h2>{title}</h2><p>IRCC result, {when.isoformat()}</p>"
               f"<ul><li>Invitations: {size}</li><li>Lowest CRS score: {cutoff}</li>"
               "<li>Time: not available in the published round data</li>"
               "<li>Tie-break: not available in the published round data</li></ul>")
    match = live.get((item["n"], item.get("type"), item["date"]))
    if match is None:
        if tracking_start and when < tracking_start:
            content += "<p>This round predates live forecast tracking. No forecast has been back-filled.</p>"
        else:
            content += "<p>No forecast saved for this round.</p>"
    elif match.get("low") is None or match.get("high") is None:
        content += "<p>No forecast saved for this round.</p>"
    else:
        low, high = match["low"], match["high"]
        number(low)
        number(high)
        if low > high or actual is None or match.get("actual") != actual:
            raise ValueError("inconsistent saved forecast or actual cutoff")
        saved = match.get("made_at")
        saved_day = saved_date(saved)
        if saved_day is not None and saved_day < when:
            distance = max(low - actual, actual - high, 0)
            outcome = ("Hit: the cutoff was inside the saved range (0 points outside)."
                       if distance == 0 else
                       f"Miss: the cutoff was {number(distance)} points {'below' if actual < low else 'above'} the saved range.")
            content += (f"<p>DrawSight's saved estimate before the round: {number(low)}–{number(high)} CRS points."
                        f" Saved {escape(saved)}. {outcome}</p>")
        else:
            content += (f"<p>DrawSight's scorecard lists a range of {number(low)}–{number(high)} CRS points. "
                        "The scorecard timestamp does not establish that it was saved before the round. "
                        "It is not scored as a prospective forecast.</p>")

    snapshot = forecasts.get("made_at")
    forecast = forecasts.get("types", {}).get(item.get("type"), {})
    next_data = forecast.get("next") or {}
    rows = next_data.get("rows") or []
    # A current forecast is not a reconstruction of what followed a historical round.
    if isinstance(snapshot, str) and len(snapshot) >= 10 and day(snapshot[:10]) > when and rows:
        scenarios = []
        for row in rows:
            if all(row.get(key) is not None for key in ("size", "low", "high")):
                if row["low"] > row["high"]:
                    raise ValueError("invalid current forecast range")
                scenarios.append(f"<li>{number(row['size'])} invitations: {number(row['low'])}–{number(row['high'])} CRS points</li>")
        if scenarios:
            content += (f"<h3>Current next-round estimates for this stream</h3><p>DrawSight estimates as of "
                        f"{escape(snapshot)}; ranges depend on invitation size and are not the forecast immediately after this round.</p>"
                        f"<ul>{''.join(scenarios)}</ul>")
        else:
            content += "<p>No current next-round range available for this stream.</p>"
    else:
        content += "<p>No current next-round range available for this stream.</p>"
    return content + "</section>"


def generate(rounds, scorecard, forecasts, output):
    if not isinstance(rounds, list) or not isinstance(scorecard.get("live"), list) or not isinstance(forecasts.get("types"), dict):
        raise ValueError("invalid published data")
    grouped = defaultdict(list)
    identities = set()
    for item in rounds:
        n = item.get("n")
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise ValueError("invalid round number")
        day(item.get("date"))
        key = (n, item.get("type"), item["date"])
        if key in identities:
            raise ValueError("duplicate round identity")
        identities.add(key)
        grouped[n].append(item)
    live = {}
    for item in scorecard["live"]:
        key = (item.get("round"), item.get("type"), item.get("date"))
        if key in live or key not in identities:
            raise ValueError("live scorecard round is duplicate or missing from published rounds")
        live[key] = item
    tracking_start = min((day(item["date"]) for item in live.values()), default=None)
    pages = {}
    links = []
    for n in sorted(grouped, reverse=True):
        entries = grouped[n]
        body = f"<h1>Round {n} receipt</h1>" + "".join(result(item, live, tracking_start, forecasts) for item in entries)
        body += '<p>Sources: <a href="/data/rounds.json">published round data</a>, <a href="/data/scorecard.json">live scorecard</a>, and <a href="/data/forecasts.json">current estimates</a>.</p>'
        pages[f"{n}.html"] = page(f"Round {n} receipt", body, f"rounds/{n}")
        descriptions = "; ".join(f"{escape(item['date'])} — {escape(item.get('type') or 'Round')}" for item in entries)
        links.append(f'<li><a href="/rounds/{n}.html">Round {n}</a> — {descriptions}</li>')
    body = ("<h1>Round receipts</h1><p>Confirmed results and scorecard ranges with their available timing. "
            "Only ranges established as saved before the round are scored as prospective forecasts. "
            "Current next-round ranges are estimates, not historical forecasts.</p><ul>" + "".join(links) + "</ul>")
    pages["index.html"] = page("Round receipts", body, "rounds/")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for filename, text in pages.items():
        (output / filename).write_text(text, encoding="utf-8")
    return len(pages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", default="site/data/rounds.json")
    parser.add_argument("--scorecard", default="site/data/scorecard.json")
    parser.add_argument("--forecasts", default="site/data/forecasts.json")
    parser.add_argument("--output", default="site/rounds")
    args = parser.parse_args()
    data = [json.loads(Path(path).read_text(encoding="utf-8")) for path in (args.rounds, args.scorecard, args.forecasts)]
    print(f"Generated {generate(*data, args.output)} receipt pages")


if __name__ == "__main__":
    main()
