"""Extract NOC 2021 V1.0 occupation requirements without inferring eligibility."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE_SHA256 = "2757edfe6f659ac425846b2ede47adceef5f1bb6e7e666e0534aff62c1bd0274"
SOURCE_URL = (
    "https://github.com/bcgov/workbc-ssot/blob/2f1ddf097fa0173258d058c4d70a0dcd9914d422/"
    "migration/data/NOC2021/noc_2021_version_1.0_-_elements.csv"
)


def parse_requirements(text):
    reader = csv.DictReader(io.StringIO(text, newline=""))
    required = {"Code - NOC 2021 V1.0", "Class title", "Element Type Label English", "Element Description English"}
    if not reader.fieldnames or not required.issubset(reader.fieldnames):
        raise ValueError("NOC elements file is missing required columns")
    occupations = {}
    for row in reader:
        if row["Element Type Label English"] != "Employment requirements":
            continue
        code = row["Code - NOC 2021 V1.0"].strip()
        title = row["Class title"].strip()
        requirement = row["Element Description English"].strip()
        if len(code) != 5 or not code.isdigit() or int(code[1]) not in range(6) or not title or not requirement:
            raise ValueError(f"Invalid employment-requirement row for {code!r}")
        if code not in occupations:
            occupations[code] = {"noc_2021": code, "title": title, "teer": int(code[1]), "requirements": []}
        if occupations[code]["title"] != title:
            raise ValueError(f"Conflicting titles for NOC {code}")
        occupations[code]["requirements"].append(requirement)
    if not occupations:
        raise ValueError("No NOC employment requirements found")
    return occupations


def build_extract(source, inventory):
    raw = gzip.decompress(source.read_bytes())
    digest = hashlib.sha256(raw).hexdigest()
    if digest != SOURCE_SHA256:
        raise ValueError(f"Unexpected NOC source SHA-256: {digest}")
    occupations = parse_requirements(raw.decode("utf-8-sig"))
    if len(occupations) != 516:
        raise ValueError(f"Expected 516 NOC unit groups, found {len(occupations)}")
    data = json.loads(inventory.read_text(encoding="utf-8"))
    inventory_codes = {row["code"] for row in data["nocs"]}
    missing = sorted(inventory_codes - occupations.keys())
    if missing:
        raise ValueError(f"NOCs absent from source: {missing}")
    for code, row in occupations.items():
        row["in_local_ee_noc_inventory"] = code in inventory_codes
    return {
        "source": {
            "title": "National Occupational Classification 2021 Version 1.0, English elements",
            "publisher": "Statistics Canada; copied from the Government of British Columbia WorkBC repository",
            "official_classification_url": "https://www.statcan.gc.ca/en/subjects/standard/noc/2021/indexV1",
            "retrieved_from": SOURCE_URL,
            "source_sha256_uncompressed": digest,
            "retrieved_on": "2026-12-12",
        },
        "caveats": [
            "Classification requirements describe occupations, not a finding of individual Express Entry eligibility.",
            "Requirements are not measured education, age, or experience probabilities for pool members.",
            "Direct retrieval from Statistics Canada was unavailable; this is a government-hosted mirror.",
            "This is version 1.0, not a claim that it is the latest classification version.",
        ],
        "occupations": [occupations[code] for code in sorted(occupations)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "work/model_lab/sources/noc_2021_v1_elements_bcgov.csv.gz")
    parser.add_argument("--inventory", type=Path, default=ROOT / "work/pipeline/noc_2021.json")
    parser.add_argument("--output", type=Path, default=ROOT / "work/model_lab/noc_2021_requirements.json")
    args = parser.parse_args()
    result = build_extract(args.source, args.inventory)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(result['occupations'])} occupation requirement records to {args.output}")


if __name__ == "__main__":
    main()
