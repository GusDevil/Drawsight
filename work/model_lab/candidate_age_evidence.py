"""Summarize a captured candidate-age dataset without imputing suppressed cells."""

import argparse
import csv
import hashlib
import io
import json
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from work.model_lab.source_evidence_import import import_evidence
from work.model_lab.source_monitor import validate_content


def summarize_age_csv(data):
    validate_content({"format": "ircc_candidates_age_csv"}, data)
    rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter="\t")
    groups = defaultdict(lambda: {"reported_cells": 0, "suppressed_cells": 0, "numeric_cells": 0,
                                  "published_numeric_sum": 0, "reported_lower": 0, "reported_upper": 0,
                                  "regions": set()})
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
        group["regions"].add(row["EN_PROVINCE_TERRITORY"])
        if value == "--":
            group["suppressed_cells"] += 1
            group["reported_upper"] += 5
        else:
            group["numeric_cells"] += 1
            n = int(value)
            group["published_numeric_sum"] += n
            group["reported_lower"] += max(0, n - 2)
            group["reported_upper"] += n + 2
    for group in groups.values():
        if not group["numeric_cells"]:
            group["published_numeric_sum"] = None
        group["regions"] = sorted(group["regions"])
    return [
        {"year": year, "invitation_category": category, "age_group": age, **group}
        for (year, category, age), group in sorted(groups.items())
    ]


CORE_AGES = ("19 to 29 years old", "30 to 39 years old", "40 to 64 years old")


def research_targets(analysis, forecast_at, years):
    observed = datetime.fromisoformat(analysis["age_source"]["observed_at"])
    if (observed.tzinfo is None or observed.utcoffset() is None or
            forecast_at.tzinfo is None or forecast_at.utcoffset() is None):
        raise ValueError("Observation and forecast times must include time zones")
    forecast_at, observed = forecast_at.astimezone(timezone.utc), observed.astimezone(timezone.utc)
    if observed >= forecast_at:
        raise ValueError("Age data was not captured before the forecast time")
    if not years or any(isinstance(year, bool) or not isinstance(year, int) or year >= forecast_at.year for year in years):
        raise ValueError("Select completed calendar years before the forecast year")
    requested = set(years)
    entries = defaultdict(dict)
    for row in analysis["groups"]:
        year = int(row["year"])
        if year in requested:
            category_groups = entries[(year, row["invitation_category"])]
            if row["age_group"] in CORE_AGES:
                category_groups[row["age_group"]] = row
    missing_years = requested - {year for year, _ in entries}
    if missing_years:
        raise ValueError(f"No candidate age data for requested years: {sorted(missing_years)}")
    targets, excluded = [], []
    for (year, category), groups in sorted(entries.items()):
        if set(groups) != set(CORE_AGES):
            excluded.append({"year": year, "invitation_category": category, "reason": "missing core age group"})
            continue
        regions = [set(groups[age]["regions"]) for age in CORE_AGES]
        if not regions[0] or any(region != regions[0] for region in regions[1:]):
            excluded.append({"year": year, "invitation_category": category, "reason": "different reported regions by age"})
            continue
        shares = {}
        for age in CORE_AGES:
            group = groups[age]
            others = [groups[other] for other in CORE_AGES if other != age]
            lower, upper = group["reported_lower"], group["reported_upper"]
            low_denom = lower + sum(other["reported_upper"] for other in others)
            high_denom = upper + sum(other["reported_lower"] for other in others)
            shares[age] = {
                "lower": lower / low_denom if low_denom else 0.0,
                "upper": upper / high_denom if high_denom else 1.0,
            }
        targets.append({"year": year, "invitation_category": category,
                        "reported_regions": sorted(regions[0]), "conditional_age_share_bounds": shares})
    return {
        "forecast_at": forecast_at.isoformat(),
        "observed_at": observed.isoformat(),
        "source_sha256": analysis["age_source"]["sha256"],
        "targets": targets,
        "excluded": excluded,
        "limitations": [
            "Research proxy only: the candidate population is not the active pool and may differ from all invitees.",
            "Shares are conditional on ages 19-64 and the listed reported regions, not the national population.",
            "Bounds allow suppressed counts from 0 to 5 and integer rounding to the nearest 5.",
            "A completed calendar year does not establish that its source data were final or complete.",
            "A local observation time and hash are not independent proof of publication or availability.",
            "These descriptive targets do not change production or authorize promotion.",
        ],
    }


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
    parser.add_argument("--forecast-at", type=datetime.fromisoformat,
                        help="time-zone-aware forecast time for research target selection")
    parser.add_argument("--target-year", type=int, action="append", default=[],
                        help="completed calendar year to include; repeat for multiple years")
    args = parser.parse_args()
    if bool(args.forecast_at) != bool(args.target_year):
        parser.error("--forecast-at and at least one --target-year must be supplied together")
    result = analyze(args.source_dir, args.age_sha256)
    if args.forecast_at:
        result["research_targets"] = research_targets(result, args.forecast_at, args.target_year)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Analyzed {len(result['groups'])} year/category/age groups; production remains unchanged.")


if __name__ == "__main__":
    main()
