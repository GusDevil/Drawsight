"""Summarize joint CRS-profile support in the synthetic template library."""
from __future__ import annotations

import argparse
import csv
import gzip
from pathlib import Path
from typing import Any, Iterator

import numpy as np
import pandas as pd


CLASSES = ("in", "ab", "in_fr", "ab_fr")
EDUCATION = ("secondary", "one_year", "two_year", "bachelor", "two_or_more", "masters", "doctoral")
SCORE_EDGES = np.array([0, 51, 101, 151, 201, 251, 301, 351, 401, 451, 501, 551, 601])
GROUP_COLUMNS = [
    "score_band", "age_band", "highest_education",
    "canadian_education_points", "canadian_experience_years",
    "foreign_experience_years", "minimum_first_language_clb",
    "spouse_present", "spouse_education_index",
    "spouse_minimum_language_clb", "spouse_canadian_experience_years",
    "sibling_in_canada", "french_crs_points",
]


def _score_band(scores: np.ndarray) -> np.ndarray:
    labels = np.array(
        [
            "0-50", "51-100", "101-150", "151-200", "201-250", "251-300",
            "301-350", "351-400", "401-450", "451-500", "501-550", "551-600",
        ],
        dtype=object,
    )
    index = np.searchsorted(SCORE_EDGES, scores, side="right") - 1
    return np.where(index >= len(labels), "601+", labels[np.clip(index, 0, len(labels) - 1)])


def _age_band(age: np.ndarray) -> np.ndarray:
    return np.select(
        [age < 25, age < 30, age < 35, age < 40],
        ["19-24", "25-29", "30-34", "35-39"],
        default="40+",
    )


def _chunk_frame(
    profile_class: str,
    profiles: dict[str, np.ndarray],
    weights: np.ndarray,
    lmif_points: int,
    start: int,
    end: int,
) -> pd.DataFrame:
    weight = weights[start:end]
    active = weight > 0
    if not active.any():
        return pd.DataFrame()
    sl = slice(start, end)
    cdn = profiles["cdn"][sl][active].astype(int)
    score = profiles["crs"][sl][active].astype(int)
    if lmif_points and profile_class.startswith("in"):
        score = score + np.where(cdn >= 1, lmif_points, 0)
    clb = profiles["clb"][sl][active]
    sp_clb = profiles["sp_clb"][sl][active]
    return pd.DataFrame({
        "score_band": _score_band(score),
        "age_band": _age_band(profiles["age"][sl][active]),
        "highest_education": np.asarray(EDUCATION)[profiles["edu"][sl][active]],
        "canadian_education_points": profiles["cedu"][sl][active].astype(int),
        "canadian_experience_years": cdn,
        "foreign_experience_years": profiles["frn"][sl][active].astype(int),
        "minimum_first_language_clb": clb.min(axis=1).astype(int),
        "spouse_present": profiles["sp"][sl][active].astype(bool),
        "spouse_education_index": profiles["sp_edu"][sl][active].astype(int),
        "spouse_minimum_language_clb": sp_clb.min(axis=1).astype(int),
        "spouse_canadian_experience_years": profiles["sp_cdn"][sl][active].astype(int),
        "sibling_in_canada": profiles["sib"][sl][active].astype(bool),
        "french_crs_points": (
            profiles["frb"][sl][active] + profiles["fr2"][sl][active]
        ).astype(int),
        "template_weight": weight[active].astype(float),
    })


def iter_class_cohorts(
    profile_class: str,
    profiles: dict[str, np.ndarray],
    weights: np.ndarray,
    chunk_size: int = 200_000,
) -> Iterator[pd.DataFrame]:
    """Aggregate weighted profile cohorts; LMIF variants are explicit what-if cases."""
    if profile_class not in CLASSES:
        raise ValueError(f"Unknown profile class: {profile_class}")
    required = {
        "crs", "age", "edu", "cedu", "cdn", "frn", "clb", "sp", "sp_edu",
        "sp_clb", "sp_cdn", "sib", "frb", "fr2",
    }
    missing = required.difference(profiles)
    if missing:
        raise ValueError(f"Missing profile fields for {profile_class}: {', '.join(sorted(missing))}")
    n = len(profiles["crs"])
    if any(len(profiles[field]) != n for field in required) or len(weights) != n:
        raise ValueError("Profile fields and weights must have equal lengths")
    if np.any(~np.isfinite(weights)) or np.any(weights < 0):
        raise ValueError("Profile weights must be finite and non-negative")
    if np.any((profiles["edu"] < 0) | (profiles["edu"] >= len(EDUCATION))):
        raise ValueError("Education indices must map to the CRS education grid")
    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive")

    scenarios = (0, 20, 40, 70) if profile_class.startswith("in") else (0,)
    for lmif_points in scenarios:
        chunks = []
        for start in range(0, n, chunk_size):
            frame = _chunk_frame(
                profile_class, profiles, weights, lmif_points,
                start, min(start + chunk_size, n),
            )
            if frame.empty:
                continue
            chunks.append(
                frame.groupby(GROUP_COLUMNS, observed=True, sort=True)
                .agg(
                    template_count=("template_weight", "size"),
                    calibrated_weight_sum=("template_weight", "sum"),
                )
                .reset_index()
            )
        if not chunks:
            continue
        grouped = (
            pd.concat(chunks, ignore_index=True)
            .groupby(GROUP_COLUMNS, observed=True, sort=True, as_index=False)
            .agg(
                template_count=("template_count", "sum"),
                calibrated_weight_sum=("calibrated_weight_sum", "sum"),
            )
        )
        totals = grouped.groupby("score_band", observed=True)["calibrated_weight_sum"].transform("sum")
        grouped["within_class_band_weight_share"] = grouped["calibrated_weight_sum"] / totals
        grouped["profile_class"] = profile_class
        grouped["lmif_scenario_points"] = lmif_points
        grouped["scenario_note"] = (
            "base CRS; no LMIF"
            if lmif_points == 0
            else "hypothetical LMIF if listed NOC and qualifying Canadian work both apply"
        )
        yield grouped


def build_class_cohorts(
    profile_class: str,
    profiles: dict[str, np.ndarray],
    weights: np.ndarray,
) -> list[dict[str, Any]]:
    """Small in-memory adapter for focused tests."""
    return [
        row
        for frame in iter_class_cohorts(profile_class, profiles, weights, max(len(weights), 1))
        for row in frame.to_dict(orient="records")
    ]


def write_profile_cohorts(
    library_path: Path,
    weights_path: Path,
    destination: Path,
    chunk_size: int = 200_000,
) -> int:
    library = np.load(library_path)
    calibrated = np.load(weights_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    total_rows = 0
    header_written = False
    with gzip.open(destination, "wt", newline="", encoding="utf-8") as handle:
        for profile_class in CLASSES:
            prefix = f"{profile_class}__"
            profiles = {key[len(prefix):]: library[key] for key in library.files if key.startswith(prefix)}
            if profile_class not in calibrated.files:
                raise ValueError(f"Missing calibrated weights for {profile_class} in {weights_path}")
            for frame in iter_class_cohorts(profile_class, profiles, calibrated[profile_class], chunk_size):
                frame.to_csv(handle, index=False, header=not header_written)
                header_written = True
                total_rows += len(frame)
        if not header_written:
            csv.writer(handle).writerow(GROUP_COLUMNS + [
                "template_count", "calibrated_weight_sum", "within_class_band_weight_share",
                "profile_class", "lmif_scenario_points", "scenario_note",
            ])
    return total_rows


def main() -> None:
    default_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_root, help="Repository root")
    parser.add_argument(
        "--library",
        type=Path,
        default=Path("work/sandbox/data/library.npz"),
        help="Synthetic profile library",
    )
    parser.add_argument(
        "--weights",
        type=Path,
        default=Path("work/sandbox/data/library_w1.npz"),
        help="Calibrated profile weights",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("work/model_lab/profile_cohort_support.csv.gz"),
        help="Gzip-compressed output CSV",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    resolve = lambda value: value if value.is_absolute() else root / value
    destination = resolve(args.output)
    rows = write_profile_cohorts(resolve(args.library), resolve(args.weights), destination)
    print(f"Wrote {rows:,} weighted joint profile cohorts to {destination}")
    print("Cohort weights are synthetic priors, not observed NOC-specific probabilities.")


if __name__ == "__main__":
    main()
