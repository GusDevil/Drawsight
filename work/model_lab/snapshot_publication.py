"""Find the first local round associated with each snapshot, not its release date."""

import csv
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROUNDS = ROOT / "work/ee_model/data/ircc_rounds.csv"


def publication_dates(path=DEFAULT_ROUNDS, earliest_asof=None):
    """Return first associated round dates; archival publication dates are unknown."""
    published = {}
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not {"date", "asof"} <= set(reader.fieldnames):
            raise ValueError("Round history missing date or asof")
        for row in reader:
            if not row["asof"]:
                continue
            asof, day = date.fromisoformat(row["asof"]), date.fromisoformat(row["date"])
            if earliest_asof is not None and asof < earliest_asof:
                continue
            if asof > day:
                raise ValueError(f"Snapshot {asof} is after its recorded publication {day}")
            published[asof] = min(day, published.get(asof, day))
    return published
