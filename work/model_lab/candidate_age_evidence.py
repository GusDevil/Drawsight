"""Summarize a captured candidate-age dataset without imputing suppressed cells."""

import argparse
import csv
import hashlib
import io
import json
import tempfile
from collections import defaultdict
from pathlib import Path

from work.model_lab.source_evidence_import import import_evidence
from work.model_lab.source_monitor import validate_content


def summarize_age_csv(data):
    validate_content({"format": "ircc_candidates_age_csv"}, data)
    rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter="\t")
    groups = defaultdict(lambda: {"reported_cells": 0, "suppressed_cells": 0,
                                  "numeric_cells": 0, "published_numeric_sum": 0})
    seen = set()
    for row in rows:
        key = (row["EN_YEAR"], row["EN_PROVINCE_TERRITORY"], row["EN_INVITATION_CATEGORY"], row["EN_AGE"])
        if key in seen:
            raise ValueError(f"Duplicate candidate age cell: {key}")
        seen.add(key)
        value = row["TOTAL"]
        if value != "--" and int(value) % 5:
            raise ValueError(f"Unexpected unrounded candidate count: {value}")
        group = groups[(row["EN_YEAR"], row["EN_INVITATION_CATEGORY"], row["EN_AGE"])]
        group["reported_cells"] += 1
        if value == "--":
            group["suppressed_cells"] += 1
        else:
            group["numeric_cells"] += 1
            group["published_numeric_sum"] += int(value)
    for group in groups.values():
        if not group["numeric_cells"]:
            group["published_numeric_sum"] = None
    return [
        {"year": year, "invitation_category": category, "age_group": age, **group}
        for (year, category, age), group in sorted(groups.items())
    ]


def analyze(source_dir, expected_age_sha256):
    with tempfile.TemporaryDirectory(prefix="candidate-age-evidence-") as temp:
        verified = Path(temp) / "verified"
        import_evidence(Path(source_dir), verified)
        observations = []
        for path in (verified / "observations").glob("*.json"):
            report = json.loads(path.read_text(encoding="utf-8"))
            observations.extend(row for row in report["sources"] if row["id"] in
                                ("ircc_candidates_age_csv", "ircc_candidates_catalog")
                                and row["status"] in ("baseline", "changed", "unchanged"))
        age_rows = [row for row in observations if row["id"] == "ircc_candidates_age_csv"]
        catalog_rows = [row for row in observations if row["id"] == "ircc_candidates_catalog"]
        if len(age_rows) != 1 or len(catalog_rows) != 1:
            raise ValueError("Expected one captured age dataset and one catalog observation")
        age, catalog = age_rows[0], catalog_rows[0]
        if age["sha256"] != expected_age_sha256:
            raise ValueError("Age dataset hash does not match the independently supplied hash")
        data = (verified / "snapshots" / age["sha256"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected_age_sha256:
            raise ValueError("Age dataset content hash mismatch")
        metadata = json.loads((verified / "snapshots" / catalog["sha256"]).read_text(encoding="utf-8-sig"))
        return {
            "schema_version": 1,
            "age_source": {key: age[key] for key in ("url", "sha256", "observed_at")},
            "catalog_source": {key: catalog[key] for key in ("url", "sha256", "observed_at")},
            "catalog_metadata_modified": metadata["result"].get("metadata_modified"),
            "groups": summarize_age_csv(data),
            "limitations": [
                "Candidate records are not an active-pool census; confirm the precise population in source documentation.",
                "Numeric values are rounded to the nearest 5; suppressed cells are not imputed.",
                "Published numeric sums omit suppressed and unreported cells and are not national totals.",
                "The age file has annual observations; the final year's coverage period requires source verification.",
                "A later capture of an earlier year is not proof the same values were available at that earlier time.",
                "This descriptive analysis does not alter model inputs or authorize promotion.",
            ],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--age-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.source_dir, args.age_sha256)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Analyzed {len(result['groups'])} year/category/age groups; production remains unchanged.")


if __name__ == "__main__":
    main()
