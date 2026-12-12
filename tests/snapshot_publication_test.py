import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from work.model_lab.rebuild_pool_walkforward import BANDS, prepare_inputs
from work.model_lab.snapshot_publication import publication_dates


class SnapshotPublicationTests(unittest.TestCase):
    def test_uses_round_carrying_snapshot_not_first_later_draw(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "rounds.csv"
            path.write_text(
                "date,asof\n2026-04-13,2026-03-29\n"
                "2026-04-14,2026-04-12\n2026-04-28,2026-04-12\n",
                encoding="utf-8",
            )
            mapping = publication_dates(path)
            self.assertEqual(mapping[date(2026, 4, 12)], date(2026, 4, 14))
            self.assertNotEqual(mapping[date(2026, 4, 12)], date(2026, 4, 13))

    def test_rejects_future_snapshot(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "rounds.csv"
            path.write_text("date,asof\n2026-04-13,2026-04-14\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "after"):
                publication_dates(path)

    def test_scoped_lookup_ignores_out_of_scope_bad_records(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "rounds.csv"
            path.write_text(
                "date,asof\n2022-07-06,2022-07-11\n"
                "2026-04-14,2026-04-12\n",
                encoding="utf-8",
            )
            mapping = publication_dates(path, earliest_asof=date(2025, 1, 1))
            self.assertEqual(mapping, {date(2026, 4, 12): date(2026, 4, 14)})

    def test_generated_snapshot_uses_first_published_values(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            path = folder / "rounds.csv"
            fields = ["date", "round", "type", "itas", "crs", "asof", "dd18"] + [b[3] for b in BANDS]
            row = {field: "1" for field in fields}
            row.update(date="2026-01-03", **{"round": "1"}, type="CEC", asof="2026-01-01", dd18="15")
            revised = dict(row, date="2026-01-10", **{"round": "2"})
            revised["dd17"], revised["dd18"] = "2", "16"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                writer.writerows([revised, row])
            self.assertEqual(prepare_inputs(path, folder), (2, 1))
            with (folder / "snapshots_all.csv").open(newline="", encoding="utf-8") as handle:
                self.assertEqual(next(csv.DictReader(handle))["2026-01-01"], "1")


if __name__ == "__main__":
    unittest.main()
