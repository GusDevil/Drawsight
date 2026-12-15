#!/usr/bin/env python3
"""Refresh crawlable public draw tables embedded in category guide pages."""

import argparse
import html
import json
import re
from datetime import date as calendar_date
from pathlib import Path

CATEGORIES = {
    "CEC": ("cec-draws.html", "Canadian Experience Class"),
    "French": ("french-draws.html", "French-language"),
    "PNP": ("pnp-draws.html", "Provincial Nominee Program"),
    "Healthcare": ("healthcare-draws.html", "Healthcare and social services"),
    "STEM": ("stem-draws.html", "STEM"),
    "Trades": ("trade-draws.html", "Trade occupations"),
}
START = "<!-- CATEGORY_RESULTS_START -->"
END = "<!-- CATEGORY_RESULTS_END -->"


def _number(value, label, *, allow_missing=False):
    if allow_missing and value is None:
        return "—"
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"round {label} must be a non-negative integer")
    return f"{value:,}"


def _render_table(category, title, rounds):
    matching = []
    for round_data in rounds:
        if not isinstance(round_data, dict) or round_data.get("type") != category:
            continue
        date = round_data.get("date")
        if not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            raise ValueError(f"{category} round has an invalid date")
        n = round_data.get("n")
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            raise ValueError(f"{category} round has an invalid number")
        matching.append((date, n, round_data))

    latest = sorted(matching, key=lambda row: (row[0], row[1]), reverse=True)[:5]
    if not latest:
        return '<p>No confirmed draws of this type are available in the current data.</p>'

    rows = []
    for date, n, item in latest:
        year, month, day = map(int, date.split("-"))
        display_date = calendar_date(year, month, day).strftime("%b %-d, %Y")
        size = _number(item.get("size"), "invitations", allow_missing=True)
        cutoff = _number(item.get("cutoff"), "cutoff", allow_missing=True)
        rows.append(
            f"<tr><td>#{n}</td><td>{html.escape(display_date)}</td>"
            f'<td class="r num">{size}</td><td class="r num">{cutoff}</td></tr>'
        )
    return (
        f'<p class="small muted">Recent confirmed {html.escape(title)} rounds in the published data (up to five). '
        "This table is refreshed with the site's data.</p>"
        '<div class="tbl" role="region" aria-label="Recent confirmed draws, scroll horizontally for more columns" tabindex="0">'
        "<table><thead><tr><th>Round</th><th>Date</th>"
        '<th class="r">Invitations</th><th class="r">CRS cutoff</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )


def update_pages(rounds_path, site_dir):
    rounds = json.loads(Path(rounds_path).read_text(encoding="utf-8"))
    if not isinstance(rounds, list):
        raise ValueError("published rounds data must be a JSON array")

    updates = []
    for category, (filename, title) in CATEGORIES.items():
        path = Path(site_dir) / filename
        page = path.read_text(encoding="utf-8")
        if page.count(START) != 1 or page.count(END) != 1:
            raise ValueError(f"{filename} must contain one category-results marker pair")
        start = page.index(START) + len(START)
        end = page.index(END)
        if end < start:
            raise ValueError(f"{filename} has reversed category-results markers")
        updated = page[:start] + "\n" + _render_table(category, title, rounds) + "\n" + page[end:]
        if updated != page:
            updates.append((path, updated))
    for path, updated in updates:
        path.write_text(updated, encoding="utf-8")
    return [path.name for path, _ in updates]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", default="site/data/rounds.json")
    parser.add_argument("--site", default="site")
    args = parser.parse_args()
    changed = update_pages(args.rounds, args.site)
    print(f"Refreshed {len(changed)} category guide page(s)")


if __name__ == "__main__":
    main()
