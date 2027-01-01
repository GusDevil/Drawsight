import tempfile
import unittest
from pathlib import Path

from tools.generate_receipts import generate


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.rounds = [
            {"n": 1, "date": "2026-01-01", "type": "CEC", "name": "<CEC>", "size": 20, "cutoff": 500},
            {"n": 2, "date": "2026-02-01", "type": "CEC", "size": 30, "cutoff": 510},
            {"n": 3, "date": "2026-03-01", "type": "CEC", "size": 40, "cutoff": 525},
            {"n": 4, "date": "2026-04-01", "type": "Other", "size": 10, "cutoff": 400},
        ]
        self.live = {"live": [
            {"round": 2, "date": "2026-02-01", "type": "CEC", "actual": 510, "low": 500, "high": 510, "made_at": "2026-01-31"},
            {"round": 3, "date": "2026-03-01", "type": "CEC", "actual": 525, "low": 500, "high": 520, "made_at": "2026-02-28T15:00"},
            {"round": 4, "date": "2026-04-01", "type": "Other", "actual": 400, "low": None, "high": None},
        ]}
        self.forecasts = {"made_at": "2026-05-01T10:00", "types": {
            "CEC": {"next": {"rows": [{"size": 30, "low": 505, "high": 515, "secret": "never publish"}]}}
        }}

    def test_receipts_distinguish_history_hits_misses_and_missing_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            self.assertEqual(generate(self.rounds, self.live, self.forecasts, path), 5)
            old = (path / "1.html").read_text()
            for name in ("1.html", "index.html"):
                page = (path / name).read_text()
                self.assertIn('<link rel="icon" href="/favicon.png?v=20270101" type="image/png">', page)
                self.assertIn('<link rel="stylesheet" href="/assets/style.css?v=202701012132">', page)
                self.assertIn('<link rel="stylesheet" href="/assets/theme-dark.css?v=202701012132">', page)
                self.assertIn('<a href="/index.html"><img src="/assets/brand/wordmark.png?v=20270101" width="170" height="40" alt="DrawSight"></a>', page)
            self.assertIn("predates live forecast tracking", old)
            self.assertIn("&lt;CEC&gt;", old)
            self.assertIn("Time: not available", old)
            self.assertIn("Tie-break: not available", old)
            self.assertIn("not the forecast immediately after this round", old)
            self.assertNotIn("never publish", old)
            self.assertIn("Hit: the cutoff was inside", (path / "2.html").read_text())
            self.assertIn("saved estimate before the round", (path / "2.html").read_text())
            self.assertIn("5 points above the saved range", (path / "3.html").read_text())
            self.assertIn("No forecast saved", (path / "4.html").read_text())
            self.assertIn("No current next-round range available", (path / "4.html").read_text())
            self.assertIn('/rounds/4.html', (path / "index.html").read_text())

    def test_track_record_links_to_receipts_in_every_language(self):
        site = Path(__file__).resolve().parents[1] / "site"
        for directory, href in (("", "rounds/index.html"), ("fr", "../rounds/index.html"),
                                ("hi", "../rounds/index.html"), ("zh", "../rounds/index.html")):
            with self.subTest(directory=directory):
                record = site / directory / "record.html"
                self.assertIn(f'href="{href}"', record.read_text())
                self.assertTrue((record.parent / href).is_file())
        self.assertIn('src="assets/brand/wordmark.png?v=20270101"',
                      (site / "record.html").read_text())

    def test_unverified_timestamps_are_not_scored_as_prospective(self):
        for timestamp in (None, "2026-03-01", "2026-03-01T00:01", "2026-03-02",
                          "2026-02-28T25:00", "2026-02-28junk", "2026-02-30",
                          "2026-02-28T23:30-02:00", 123):
            with self.subTest(timestamp=timestamp), tempfile.TemporaryDirectory() as directory:
                record = self.live["live"][1]
                if timestamp is None:
                    record.pop("made_at", None)
                else:
                    record["made_at"] = timestamp
                generate(self.rounds, self.live, self.forecasts, directory)
                page = (Path(directory) / "3.html").read_text()
                self.assertIn("scorecard lists a range of 500–520", page)
                self.assertIn("not scored as a prospective forecast", page)
                self.assertNotIn("saved estimate before the round", page)
                self.assertNotIn("Hit:", page)
                self.assertNotIn("Miss:", page)

    def test_duplicate_round_number_preserves_both_streams(self):
        self.rounds.append({"n": 1, "date": "2026-01-01", "type": "PNP", "size": 2, "cutoff": 700})
        with tempfile.TemporaryDirectory() as directory:
            generate(self.rounds, self.live, self.forecasts, directory)
            page = (Path(directory) / "1.html").read_text()
            self.assertIn("Lowest CRS score: 500", page)
            self.assertIn("Lowest CRS score: 700", page)

    def test_inconsistent_live_data_fails_before_writing(self):
        self.live["live"][1]["actual"] = 524
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "inconsistent"):
                generate(self.rounds, self.live, self.forecasts, directory)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_snapshot_before_round_not_presented_as_next(self):
        self.forecasts["made_at"] = "2026-02-01"
        with tempfile.TemporaryDirectory() as directory:
            generate(self.rounds, self.live, self.forecasts, directory)
            self.assertIn("No current next-round range available", (Path(directory) / "2.html").read_text())

    def test_rejects_unmatched_live_record(self):
        self.live["live"][0]["round"] = 999
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "missing"):
                generate(self.rounds, self.live, self.forecasts, directory)


if __name__ == "__main__":
    unittest.main()
