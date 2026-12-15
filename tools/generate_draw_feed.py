#!/usr/bin/env python3
"""Generate an RSS feed of confirmed rounds from published draw data."""

import argparse
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

HOME = "https://expressentrydrawsight.com/"


def render_feed(rounds):
    if not isinstance(rounds, list) or not rounds:
        raise ValueError("published rounds must be a non-empty array")
    entries = []
    seen = set()
    for row in rounds:
        if not isinstance(row, dict):
            raise ValueError("round must be an object")
        n, day, category, name = (row.get(k) for k in ("n", "date", "type", "name"))
        if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
            raise ValueError("round number must be a positive integer")
        if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
            raise ValueError(f"round {n} has an invalid date")
        if any(not isinstance(value, str) or not value.strip() for value in (category, name)):
            raise ValueError(f"round {n} has an invalid category or name")
        if (n, category) in seen:
            raise ValueError(f"round {n} has a duplicate category")
        for field in ("size", "cutoff"):
            value = row.get(field)
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
                raise ValueError(f"round {n} has an invalid {field}")
        seen.add((n, category))
        entries.append((day, n, category, name, row.get("size"), row.get("cutoff")))

    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")
    for tag, text in (
        ("title", "DrawSight: confirmed Express Entry rounds"),
        ("link", HOME),
        ("description", "Confirmed IRCC round results, independently republished by DrawSight. Updates depend on the feed reader."),
        ("language", "en-ca"),
    ):
        ET.SubElement(channel, tag).text = text
    for day, n, category, name, size, cutoff in sorted(entries, reverse=True)[:20]:
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = f"Round #{n}: {name} ({day})"
        ET.SubElement(item, "link").text = HOME + "explore.html?" + urlencode({"type": category})
        ET.SubElement(item, "guid", {"isPermaLink": "false"}).text = f"drawsight-ircc-round-{n}-{category}"
        invitations = "unavailable" if size is None else f"{size:,}"
        score = "unavailable" if cutoff is None else f"{cutoff:,}"
        ET.SubElement(item, "description").text = (
            f"Draw date: {day}. Invitations: {invitations}. CRS cutoff: {score}. "
            "Source: IRCC, as published by DrawSight; check official results for confirmation."
        )
    ET.indent(rss, space="  ")
    result = ET.tostring(rss, encoding="unicode", xml_declaration=True) + "\n"
    ET.fromstring(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", default="site/data/rounds.json")
    parser.add_argument("--output", default="site/draws.xml")
    args = parser.parse_args()
    rounds = json.loads(Path(args.rounds).read_text(encoding="utf-8"))
    Path(args.output).write_text(render_feed(rounds), encoding="utf-8")


if __name__ == "__main__":
    main()
