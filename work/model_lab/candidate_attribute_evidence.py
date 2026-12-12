"""Summarize one verified IRCC candidate-attribute capture for research."""

import argparse
import csv
import io
import json
import tempfile
from collections import defaultdict
from pathlib import Path

from work.model_lab.source_evidence_import import import_evidence
from work.model_lab.source_monitor import SOURCES, validate_content


ATTRIBUTE_SOURCES = {
    source["id"]: source for source in SOURCES
    if source["format"] == "ircc_candidates_attribute_csv"
}


def summarize_csv(data, source):
    validate_content(source, data)
    rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter="\t")
    attribute = source["attribute"]
    has_category = attribute != "EN_OCCUPATION"
    if has_category and "EN_INVITATION_CATEGORY" not in rows.fieldnames:
        raise ValueError("Missing invitation category column")
    groups = defaultdict(lambda: {"reported_cells": 0, "numeric_cells": 0, "suppressed_cells": 0,
                                  "published_numeric_sum": 0, "reported_lower": 0,
                                  "reported_upper": 0, "regions": set()})
    seen = set()
    for row in rows:
        category = row["EN_INVITATION_CATEGORY"] if has_category else None
        if has_category and not category:
            raise ValueError("Missing invitation category")
        key = (row["EN_YEAR"], row["EN_PROVINCE_TERRITORY"], category, row[attribute])
        if key in seen:
            raise ValueError(f"Duplicate candidate attribute cell: {key}")
        seen.add(key)
        value = row["TOTAL"]
        if value != "--" and int(value) % 5:
            raise ValueError(f"Unexpected unrounded candidate count: {value}")
        group = groups[(row["EN_YEAR"], category, row[attribute])]
        group["reported_cells"] += 1
        group["regions"].add(row["EN_PROVINCE_TERRITORY"])
        if value == "--":
            group["suppressed_cells"] += 1
            group["reported_upper"] += 5
        else:
            n = int(value)
            group["numeric_cells"] += 1
            group["published_numeric_sum"] += n
            group["reported_lower"] += max(0, n - 2)
            group["reported_upper"] += n + 2
    result = []
    for (year, category, value), group in sorted(groups.items()):
        group["regions"] = sorted(group["regions"])
        if not group["numeric_cells"]:
            group["published_numeric_sum"] = None
        result.append({"year": year, "invitation_category": category, "attribute_value": value, **group})
    return result


def analyze(source_dir, source_id, expected_sha256):
    if source_id not in ATTRIBUTE_SOURCES:
        raise ValueError(f"Unsupported candidate attribute source: {source_id}")
    with tempfile.TemporaryDirectory(prefix="candidate-attribute-evidence-") as temp:
        verified = Path(temp) / "verified"
        import_evidence(Path(source_dir), verified)
        matches = []
        for path in (verified / "observations").glob("*.json"):
            report = json.loads(path.read_text(encoding="utf-8"))
            matches.extend(row for row in report["sources"] if row["id"] == source_id
                           and row["status"] in ("baseline", "changed", "unchanged"))
        if len(matches) != 1:
            raise ValueError(f"Expected one successful observation for {source_id}; found {len(matches)}")
        source = matches[0]
        if source["sha256"] != expected_sha256:
            raise ValueError("Dataset hash does not match the independently supplied hash")
        data = (verified / "snapshots" / expected_sha256).read_bytes()
        return {
            "schema_version": 1,
            "source": {key: source[key] for key in ("id", "url", "sha256", "observed_at")},
            "attribute_field": ATTRIBUTE_SOURCES[source_id]["attribute"],
            "groups": summarize_csv(data, ATTRIBUTE_SOURCES[source_id]),
            "limitations": [
                "Candidate records are not an active-pool census or a joint attribute distribution.",
                "Published numeric sums omit suppressed and unreported cells; they are not national totals.",
                "Bounds cover reported cells only, allowing 0-5 for suppression and nearest-five integer rounding.",
                "Regional coverage may differ between groups; missing rows are not assumed to be zero.",
                "Occupation streams are identified by source ID, not by an invitation category column.",
                "An observation time and hash are not independent proof of publication or historical availability.",
                "Annual coverage and finality are not established; these results do not authorize promotion.",
            ],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--source-id", required=True, choices=sorted(ATTRIBUTE_SOURCES))
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.source_dir, args.source_id, args.sha256)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Analyzed {len(result['groups'])} reported groups; production remains unchanged.")


if __name__ == "__main__":
    main()
