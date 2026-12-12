"""Build a cautious NOC 2021 screening matrix from checked-in occupation data."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


def _read_object(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def build_matrix(root: Path, requirements_path: Path | None = None) -> list[dict[str, Any]]:
    noc_path = root / "work/pipeline/noc_2021.json"
    lmif_path = root / "work/pipeline/highwage_2026.json"
    noc_source = _read_object(noc_path)
    lmif_source = _read_object(lmif_path)
    nocs = noc_source.get("nocs")
    lmif_nocs = lmif_source.get("nocs")
    if not isinstance(nocs, list) or not isinstance(lmif_nocs, list):
        raise ValueError("Both input files must contain an 'nocs' list")

    requirements_by_code: dict[str, list[str]] = {}
    if requirements_path is not None:
        requirement_rows = _read_object(requirements_path).get("occupations")
        if not isinstance(requirement_rows, list):
            raise ValueError("NOC requirements must contain an 'occupations' list")
        for row in requirement_rows:
            code, requirements = row.get("noc_2021"), row.get("requirements")
            if not isinstance(code, str) or code in requirements_by_code:
                raise ValueError(f"Invalid or duplicate NOC requirements code: {code!r}")
            if not isinstance(requirements, list) or not requirements or not all(
                isinstance(item, str) and item for item in requirements
            ):
                raise ValueError(f"Missing NOC requirements for {code}")
            requirements_by_code[code] = requirements

    lmif_by_code: dict[str, int] = {}
    for row in lmif_nocs:
        code = row.get("code")
        level = row.get("level")
        if not isinstance(code, str) or len(code) != 5 or not code.isdigit():
            raise ValueError(f"Invalid NOC code in {lmif_path}: {code!r}")
        if code in lmif_by_code:
            raise ValueError(f"Duplicate NOC code in {lmif_path}: {code}")
        if level not in (20, 40, 70):
            raise ValueError(f"Invalid 2026 occupation-point level for {code}: {level!r}")
        lmif_by_code[code] = level

    matrix: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in nocs:
        code = row.get("code")
        title = row.get("title")
        teer = row.get("teer")
        if not isinstance(code, str) or len(code) != 5 or not code.isdigit():
            raise ValueError(f"Invalid NOC code in {noc_path}: {code!r}")
        if code in seen:
            raise ValueError(f"Duplicate NOC code in {noc_path}: {code}")
        seen.add(code)
        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"Missing NOC title for {code}")
        if not isinstance(teer, int) or teer not in range(6):
            raise ValueError(f"Invalid TEER level for {code}: {teer!r}")
        if requirements_path is not None and code not in requirements_by_code:
            raise ValueError(f"NOC requirements missing for {code}")
        matrix.append({
            "noc_2021": code,
            "title": title,
            "teer": teer,
            "teer_0_to_3_screen": teer <= 3,
            "fst_occupation_eligibility": "unknown_not_in_local_source",
            "listed_lmif_points_2026": lmif_by_code.get(code),
            "noc_employment_requirements": (
                json.dumps(requirements_by_code[code], ensure_ascii=False)
                if requirements_path is not None else "not_joined"
            ),
            "age_education_joint_prior": "not_observed",
        })

    unknown_lmif = sorted(set(lmif_by_code) - seen)
    if unknown_lmif:
        raise ValueError(f"2026 occupation-point codes missing from NOC list: {unknown_lmif[:10]}")
    return matrix


def write_csv(rows: list[dict[str, Any]], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else []
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    default_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_root, help="Repository root")
    parser.add_argument(
        "--requirements",
        type=Path,
        default=Path("work/model_lab/noc_2021_requirements.json"),
        help="Source-backed NOC requirement extract (relative to --root unless absolute)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("work/model_lab/noc_eligibility.csv"),
        help="Output CSV path (relative to --root unless absolute)",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output if args.output.is_absolute() else root / args.output
    requirements = args.requirements if args.requirements.is_absolute() else root / args.requirements
    rows = build_matrix(root, requirements)
    write_csv(rows, output)
    lmif_count = sum(row["listed_lmif_points_2026"] is not None for row in rows)
    print(f"Wrote {len(rows)} NOC rows; {lmif_count} have a listed 2026 occupation-point level.")
    print("TEER screening is not a determination of individual Express Entry program eligibility.")


if __name__ == "__main__":
    main()
