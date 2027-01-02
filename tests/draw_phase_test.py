import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import draw_phase


class PhaseTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2027, 1, 7, 12, 0, tzinfo=ZoneInfo("America/Toronto"))
        self.rounds = [
            {"n": 1, "date": "2026-12-20", "type": "CEC", "cutoff": 500},
            {"n": 2, "date": "2026-12-25", "type": "CEC", "cutoff": 500},
            {"n": 3, "date": "2027-01-04", "type": "CEC", "cutoff": 500},
        ]
        self.week = {
            "made_at": "2027-01-07T10:00", "today": "2027-01-07",
            "this_week": {"monday": "2027-01-04", "closed_days": [],
                          "expected": [{"type": "CEC", "p_now": 0.3}]},
            "next_week": {"monday": "2027-01-11",
                          "expected": [{"type": "CEC", "p_before_week": 0.4}]},
        }
        self.meta = {"last_feed_ok": "2027-01-07T11:00", "status": "ok", "fetch_failures": 0}
        self.score = {"live": []}

    def build(self):
        return draw_phase.build(self.rounds, self.week, self.meta, self.score, self.now)

    def test_unknown_signals_and_structure(self):
        result = self.build()
        self.assertEqual(result["phase"], "unknown")
        self.assertEqual(result["signals"], {
            "round_today": False, "round_in_last_48h": False, "surprise_last_round": None,
            "ircc_news_48h": None, "pool_snapshot_new": None, "holiday_closed_days": []})
        self.assertEqual(result["streams"]["CEC"], {
            "days_since_last": 3, "typical_gap_days": 7.5, "gap_state": "normal",
            "chance_this_week": 0.3, "last_round": 3})
        self.assertEqual(result["source_status"], {
            "rounds_current": True, "week_current": True, "closed_days_current": True})
        self.assertEqual(result["made_at"], "2027-01-07T12:00:00-05:00")

    def test_today_after_and_date_only_48_hour_ambiguity(self):
        self.rounds[-1]["date"] = "2027-01-07"
        result = self.build()
        self.assertEqual(result["phase"], "round_today")
        self.assertTrue(result["signals"]["round_today"])
        self.rounds[-1]["date"] = "2027-01-06"
        self.assertEqual(self.build()["phase"], "after_round")
        self.rounds[-1]["date"] = "2027-01-05"
        result = self.build()
        self.assertIsNone(result["signals"]["round_in_last_48h"])
        self.assertEqual(result["phase"], "unknown")
        self.week["this_week"]["expected"][0]["p_now"] = 0.8
        self.assertEqual(self.build()["phase"], "unknown")

    def test_surprise_requires_matching_pre_round_range(self):
        self.rounds[-1]["date"] = "2027-01-06"
        row = {"round": 3, "made_at": "2027-01-05T23:59", "low": 480, "high": 499}
        self.score["live"] = [row]
        self.assertTrue(self.build()["signals"]["surprise_last_round"])
        self.assertEqual(self.build()["phase"], "surprise")
        row["high"] = 500
        self.assertFalse(self.build()["signals"]["surprise_last_round"])
        self.assertEqual(self.build()["phase"], "after_round")
        row["made_at"] = "2027-01-06T00:00"
        self.assertIsNone(self.build()["signals"]["surprise_last_round"])
        row["made_at"] = "2027-01-05"
        row["low"] = float("nan")
        self.assertIsNone(self.build()["signals"]["surprise_last_round"])
        row["low"] = 10 ** 400
        self.assertIsNone(self.build()["signals"]["surprise_last_round"])
        row["low"] = 480
        self.score["live"].append(deepcopy(row))
        self.assertIsNone(self.build()["signals"]["surprise_last_round"])

    def test_pre_window_threshold_day_and_chance_validation(self):
        self.week["this_week"]["expected"][0]["p_now"] = 0.5
        self.assertEqual(self.build()["phase"], "pre_window")
        self.week["this_week"]["expected"][0]["p_now"] = 0.49
        self.week["next_week"]["expected"][0]["p_before_week"] = 0.5
        self.assertEqual(self.build()["phase"], "pre_window")
        self.now -= timedelta(days=1)
        self.week["today"] = "2027-01-06"
        self.week["made_at"] = "2027-01-06T10:00"
        self.meta["last_feed_ok"] = "2027-01-06T11:00"
        self.assertEqual(self.build()["phase"], "unknown")
        for invalid in [True, -0.1, 1.1, 10 ** 400, float("nan"), None, "0.9"]:
            self.week["this_week"]["expected"][0]["p_now"] = invalid
            self.assertIsNone(self.build()["streams"]["CEC"]["chance_this_week"])
            self.assertEqual(self.build()["phase"], "unknown")

    def test_gap_thresholds_holidays_and_missing_history(self):
        self.rounds = [
            {"n": 1, "date": "2027-01-02", "type": "CEC"},
            {"n": 2, "date": "2027-01-03", "type": "CEC"},
            {"n": 3, "date": "2027-01-04", "type": "CEC"}]
        self.assertEqual(self.build()["streams"]["CEC"]["gap_state"], "long")
        self.week["this_week"]["closed_days"] = [{"date": "2027-01-06"}]
        self.assertEqual(self.build()["streams"]["CEC"]["gap_state"], "long")
        self.week["this_week"]["closed_days"].append({"date": "2027-01-05"})
        self.assertEqual(self.build()["streams"]["CEC"]["gap_state"], "normal")
        self.assertEqual(self.build()["signals"]["holiday_closed_days"], ["2027-01-05", "2027-01-06"])
        self.now += timedelta(days=1)
        self.week["today"] = "2027-01-08"
        self.week["made_at"] = "2027-01-08T10:00"
        self.meta["last_feed_ok"] = "2027-01-08T11:00"
        self.week["this_week"]["closed_days"] = []
        self.assertEqual(self.build()["streams"]["CEC"]["gap_state"], "dormant")
        self.rounds = [{"n": 1, "date": "2026-12-28", "type": "CEC"},
                       {"n": 2, "date": "2026-12-30", "type": "CEC"},
                       {"n": 3, "date": "2027-01-01", "type": "CEC"}]
        self.assertIsNone(self.build()["streams"]["CEC"]["gap_state"])
        self.week["this_week"]["closed_days"] = [{"date": "2026-12-25"}]
        self.assertIsNone(self.build()["signals"]["holiday_closed_days"])

    def test_last_eight_rounds_and_single_round(self):
        self.rounds = [{"n": i, "date": (self.now.date() - timedelta(days=9-i)).isoformat(),
                        "type": "CEC"} for i in range(1, 10)]
        self.rounds[0]["date"] = "2026-01-01"
        result = self.build()["streams"]["CEC"]
        self.assertEqual(result["typical_gap_days"], 1)
        self.assertEqual(result["last_round"], 9)
        self.rounds = [self.rounds[-1]]
        result = self.build()["streams"]["CEC"]
        self.assertIsNone(result["typical_gap_days"])
        self.assertIsNone(result["gap_state"])

    def test_exact_gap_threshold_and_known_closed_day(self):
        self.now += timedelta(days=2)
        self.week["today"] = "2027-01-09"
        self.week["made_at"] = "2027-01-09T10:00"
        self.meta["last_feed_ok"] = "2027-01-09T11:00"
        self.rounds = [{"n": 1, "date": "2026-12-27", "type": "CEC"},
                       {"n": 2, "date": "2026-12-31", "type": "CEC"},
                       {"n": 3, "date": "2027-01-04", "type": "CEC"}]
        self.assertEqual(self.build()["streams"]["CEC"]["gap_state"], "normal")
        self.rounds[0]["date"] = "2026-12-31"
        self.assertEqual(self.build()["streams"]["CEC"]["gap_state"], "long")
        self.week["this_week"]["closed_days"] = [{"date": f"2027-01-0{d}"} for d in (5, 6, 7)]
        self.assertEqual(self.build()["streams"]["CEC"]["gap_state"], "normal")

    def test_latest_rounds_with_incomplete_saved_ranges(self):
        self.rounds[-1]["date"] = "2027-01-06"
        self.rounds.append({"n": 4, "date": "2027-01-06", "type": "PNP", "cutoff": 600})
        self.score["live"] = [{"round": 3, "made_at": "2027-01-05", "low": 480, "high": 510}]
        self.assertIsNone(self.build()["signals"]["surprise_last_round"])
        self.score["live"][0]["high"] = 499
        self.assertTrue(self.build()["signals"]["surprise_last_round"])

    def test_toronto_offset_conversion(self):
        now = datetime.fromisoformat("2027-07-07T04:30:00+00:00")
        result = draw_phase.build([], {}, {}, {}, now)
        self.assertEqual(result["made_at"], "2027-07-07T00:30:00-04:00")
        self.assertEqual(draw_phase.timestamp("2027-07-07T04:30:00Z"), now)

    def test_next_week_only_stream_and_observed_round_with_stale_feed(self):
        self.week["next_week"]["expected"].append({"type": "Education", "p_before_week": 0.6})
        stream = self.build()["streams"]["Education"]
        self.assertEqual(stream, {"days_since_last": None, "typical_gap_days": None,
                                  "gap_state": None, "chance_this_week": None, "last_round": None})
        self.rounds[-1]["date"] = "2027-01-07"
        self.meta["last_feed_ok"] = None
        result = self.build()
        self.assertEqual(result["phase"], "round_today")
        self.assertTrue(result["signals"]["round_today"])
        self.assertFalse(result["source_status"]["rounds_current"])

    def test_missing_and_duplicate_weekly_chances_are_unknown(self):
        self.week["this_week"]["expected"] = []
        self.assertIsNone(self.build()["streams"]["CEC"]["chance_this_week"])
        self.week["this_week"]["expected"] = [{"type": "CEC", "p_now": 0.8},
                                                {"type": "CEC", "p_now": 0.2}]
        self.assertIsNone(self.build()["streams"]["CEC"]["chance_this_week"])
        self.assertEqual(self.build()["phase"], "unknown")

    def test_historical_gap_bounds_and_180_day_inactivity(self):
        self.rounds = [{"n": 1, "date": "2026-12-30", "type": "CEC"},
                       {"n": 2, "date": "2027-01-01", "type": "CEC"}]
        self.assertEqual(self.build()["streams"]["CEC"]["gap_state"], "long")
        self.week["this_week"]["closed_days"] = [{"date": "2027-01-05"}, {"date": "2027-01-06"}]
        self.assertIsNone(self.build()["streams"]["CEC"]["gap_state"])
        self.rounds = [{"n": 1, "date": (self.now.date() - timedelta(days=180)).isoformat(), "type": "CEC"}]
        self.assertEqual(self.build()["streams"]["CEC"]["gap_state"], "dormant")
        self.week["made_at"] = "2027-01-06T11:00"
        self.assertEqual(self.build()["streams"]["CEC"]["gap_state"], "dormant")
        self.meta["last_feed_ok"] = "2027-01-06T11:00"
        self.assertIsNone(self.build()["streams"]["CEC"]["gap_state"])

    def test_news_feed_coverage_and_policy_phase(self):
        def feed(entries):
            return ('<feed xmlns="http://www.w3.org/2005/Atom">' + entries + '</feed>').encode()
        def item(when, title="Museum visit", link="https://www.canada.ca/example"):
            return f'<entry><published>{when}</published><title>{title}</title><link href="{link}"/></entry>'
        recent = item("2027-01-07T16:00:00Z", "Express Entry news")
        older = item("2027-01-05T16:59:59Z")
        self.assertTrue(draw_phase.news_signal(feed(recent + older), self.now))
        result = draw_phase.build(self.rounds, self.week, self.meta, self.score, self.now, news=feed(recent + older))
        self.assertEqual(result["phase"], "policy_news")
        self.assertFalse(draw_phase.news_signal(feed(item("2027-01-07T16:00:00Z") + older), self.now))
        for invalid in [None, b"<broken", feed(""), feed(item("2027-01-07T16:00:00Z")),
                        feed(older + recent), feed(item("2027-01-07T18:00:00Z")),
                        feed(item("2027-01-07T16:00:00", "Express Entry")),
                        feed(item("2027-01-07T16:00:00Z", "Express Entry", ""))]:
            self.assertIsNone(draw_phase.news_signal(invalid, self.now))

    def test_pool_recency_is_positive_only_and_quiet_requires_proof(self):
        for asof in ["2027-01-07", "2027-01-06"]:
            result = draw_phase.build(self.rounds, self.week, self.meta, self.score, self.now,
                                      pool={"latest": {"asof": asof}})
            self.assertTrue(result["signals"]["pool_snapshot_new"])
            self.assertEqual(result["phase"], "policy_news")
        for asof in ["2027-01-05", "2027-01-08", "bad"]:
            result = draw_phase.build(self.rounds, self.week, self.meta, self.score, self.now,
                                      pool={"latest": {"asof": asof}})
            self.assertIsNone(result["signals"]["pool_snapshot_new"])
        signals = {"round_today": False, "round_in_last_48h": False, "surprise_last_round": None,
                   "ircc_news_48h": False, "pool_snapshot_new": False}
        self.assertEqual(draw_phase.select_phase(signals, {"CEC": 0.49}, {"CEC": 0.49}, True, True, 3), "quiet")
        signals["pool_snapshot_new"] = None
        self.assertEqual(draw_phase.select_phase(signals, {"CEC": 0.49}, {"CEC": 0.49}, True, True, 3), "unknown")

    def test_stale_missing_future_malformed_and_timezones(self):
        for bad in [None, "2027-01-06T23:59", "2027-01-07T12:01", "bad"]:
            self.meta["last_feed_ok"] = bad
            result = self.build()
            self.assertIsNone(result["signals"]["round_today"])
            self.assertIsNone(result["streams"]["CEC"]["gap_state"])
        self.meta["last_feed_ok"] = "2027-01-07T16:00:00Z"
        self.assertTrue(self.build()["source_status"]["rounds_current"])
        self.week["made_at"] = "2027-01-06T23:59"
        self.assertIsNone(self.build()["streams"]["CEC"]["chance_this_week"])
        self.assertIsNone(self.build()["signals"]["holiday_closed_days"])
        self.rounds = None
        self.assertEqual(self.build()["streams"], {})
        self.assertIsNone(self.build()["signals"]["round_today"])
        with self.assertRaises(ValueError):
            draw_phase.build([], {}, {}, {}, datetime(2027, 1, 7))

    def test_cli_writes_public_artifact(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "phase-test-output.json"
        try:
            subprocess.run([sys.executable, str(root / "tools/draw_phase.py"),
                            "--output", str(path), "--no-news"], cwd=root, check=True)
            data = json.loads(path.read_text())
            self.assertEqual(set(data), {"made_at", "phase", "streams", "signals", "sources", "source_status"})
        finally:
            path.unlink(missing_ok=True)

    def test_cli_missing_and_invalid_required_and_optional_sources(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root) as directory:
            data = Path(directory)
            command = [sys.executable, str(root / "tools/draw_phase.py"), "--data-dir", directory, "--no-news"]
            missing = subprocess.run(command, cwd=root, capture_output=True, text=True)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn("required", missing.stderr)
            self.assertIn("rounds.json", missing.stderr)
            for name in ("rounds", "week", "meta", "pool"):
                (data / (name + ".json")).write_text((root / "site/data" / (name + ".json")).read_text())
            (data / "rounds.json").write_text("{broken")
            broken = subprocess.run(command, cwd=root, capture_output=True, text=True)
            self.assertNotEqual(broken.returncode, 0)
            self.assertIn("rounds.json", broken.stderr)
            (data / "rounds.json").write_text("[]")
            invalid = subprocess.run(command, cwd=root, capture_output=True, text=True)
            self.assertNotEqual(invalid.returncode, 0)
            self.assertIn("non-empty", invalid.stderr)
            (data / "rounds.json").write_text((root / "site/data/rounds.json").read_text())
            optional = subprocess.run(command, cwd=root, capture_output=True, text=True)
            self.assertEqual(optional.returncode, 0, optional.stderr)
            self.assertIn("optional", optional.stderr)
            self.assertTrue((data / "phase.json").exists())

    def test_invalid_required_source_fields_are_actionable(self):
        root = Path(__file__).resolve().parents[1]
        inputs = [json.loads((root / "site/data" / (name + ".json")).read_text())
                  for name in ("rounds", "week", "meta", "pool")]
        for index, mutate, message in (
            (0, lambda value: value[0].update(date="bad"), "rounds.json"),
            (1, lambda value: value["this_week"].update(expected=[{"type": "CEC", "p_now": "bad"}]), "week.json"),
            (1, lambda value: value["next_week"]["expected"].append(deepcopy(value["next_week"]["expected"][0])), "duplicate"),
            (2, lambda value: value.update(fetch_failures="0"), "meta.json"),
            (3, lambda value: value["latest"].update(asof="2100-01-01"), "pool.json"),
        ):
            fixture = deepcopy(inputs)
            mutate(fixture[index])
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                draw_phase.required_inputs(*fixture, self.now.date())


if __name__ == "__main__":
    unittest.main()
