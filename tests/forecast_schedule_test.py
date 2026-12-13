import os
import runpy
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


class ForecastScheduleTests(unittest.TestCase):
    def setUp(self):
        engine = types.ModuleType("engine")
        engine.day = lambda value: value
        with mock.patch.dict(sys.modules, {"engine": engine, "run": types.ModuleType("run")}), \
             mock.patch.object(sys, "path", sys.path.copy()):
            self.schedule = runpy.run_path(str(ROOT / "work/sandbox/src/forecast.py"))["schedule_auto"]

    def events(self, rows, today, cec=True):
        frame = pd.DataFrame(rows)
        frame["date"] = pd.to_datetime(frame["date"])
        with mock.patch.object(pd, "read_csv", return_value=frame):
            return self.schedule(cec, today=today)

    def test_schedule_rolls_forward_after_a_week_without_a_draw(self):
        events = self.events([
            {"date": "2026-11-25", "type": "French"},
            {"date": "2026-12-09", "type": "CEC"},
        ], "2026-12-22")
        self.assertTrue(all(date >= "2026-12-22" for date, _, _ in events))
        # Christmas week has only Tue and Wed open, so PNP and CEC drop out
        self.assertEqual(next((date, kind) for date, kind, _ in events if kind != "French"),
                         ("2026-12-22", "Physicians"))
        self.assertNotIn(("2026-12-19", "French", 5000), events)

    def test_dates_avoid_weekends_and_holidays(self):
        events = self.events([
            {"date": "2026-11-25", "type": "French"},
            {"date": "2026-12-09", "type": "CEC"},
        ], "2026-12-14")
        dates = [(date, kind) for date, kind, _ in events]
        self.assertIn(("2026-12-21", "PNP"), dates)
        self.assertIn(("2026-12-23", "French"), dates)
        self.assertNotIn("2026-12-24", [date for date, _ in dates])
        self.assertTrue(all(pd.Timestamp(date).weekday() < 5 for date, _ in dates))

    def test_in_progress_week_uses_remaining_day(self):
        events = self.events([
            {"date": "2026-11-25", "type": "French"},
            {"date": "2026-12-09", "type": "CEC"},
        ], "2026-12-11")
        this_week = [(date, kind) for date, kind, _ in events if date <= "2026-12-11"]
        self.assertEqual(this_week, [("2026-12-11", "HC?")])

    def test_pipeline_date_is_shared_with_forecast_workers(self):
        frame = pd.DataFrame([
            {"date": "2026-11-25", "type": "French"},
            {"date": "2026-12-09", "type": "CEC"},
        ])
        frame["date"] = pd.to_datetime(frame["date"])
        with mock.patch.object(pd, "read_csv", return_value=frame), \
             mock.patch.dict(os.environ, {"DRAWSIGHT_SCHEDULE_AS_OF": "2026-12-22"}):
            events = self.schedule()
        self.assertTrue(all(date >= "2026-12-22" for date, _, _ in events))

    def test_completed_healthcare_week_is_not_repeated(self):
        events = self.events([
            {"date": "2026-11-25", "type": "French"},
            {"date": "2026-12-10", "type": "Healthcare"},
        ], "2026-12-11", cec=False)
        healthcare = [date for date, kind, _ in events if kind == "HC?"]
        self.assertEqual(healthcare[0], "2026-12-23")  # Dec 24 is in the Christmas break
        self.assertFalse(any(kind == "CEC" for _, kind, _ in events))


if __name__ == "__main__":
    unittest.main()
