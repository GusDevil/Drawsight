import csv
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from work.model_lab.daily_timing import backtest, forecast, gap_bucket, load_calendar, make_days, run


class DailyTimingTests(unittest.TestCase):
    def test_calendar_excludes_unconfirmed_future_draws(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "rounds.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerows([["date", "type"], ["2025-01-01", "PNP"], ["2025-01-01", "CEC"],
                                  ["2025-01-03", "French"]])
            calendar = load_calendar(path, date(2025, 1, 2))
            self.assertEqual(calendar, {date(2025, 1, 1): {"PNP", "CEC"}})
            days = make_days(calendar, date(2025, 1, 2))
            self.assertEqual(days[-1]["gap"], 1)
            self.assertEqual(days[-1]["draws"], set())

    def test_forecast_does_not_consume_target_or_future_outcomes(self):
        day = date(2026, 1, 8)
        history = [
            {"date": day - timedelta(days=7), "weekday": day.weekday(), "gap": 2,
             "bucket": gap_bucket(2), "draws": {"PNP"}},
            {"date": day, "weekday": day.weekday(), "gap": 2,
             "bucket": gap_bucket(2), "draws": {"CEC"}},
        ]
        target = {"date": day, "weekday": day.weekday(), "gap": 2, "bucket": gap_bucket(2)}
        result = forecast(history, target, {"PNP", "CEC"})
        self.assertEqual(result["matching_weekdays"], 1)
        self.assertEqual(result["categories"]["CEC"]["observed_draw_days_in_matching_weekdays"], 0)
        for data in result["categories"].values():
            for method in ("weekday_baseline", "gap_challenger"):
                self.assertLessEqual(data["occurs_on_day"][method], result["any_draw"][method])

    def test_no_draw_advances_gap_and_unseen_types_are_not_backtested_early(self):
        calendar = {date(2025, 1, 1): {"PNP"}, date(2026, 1, 3): {"NewCategory"}}
        days = make_days(calendar, date(2026, 1, 5))
        day2 = next(row for row in days if row["date"] == date(2025, 1, 2))
        day3 = next(row for row in days if row["date"] == date(2025, 1, 3))
        self.assertEqual((day2["gap"], day3["gap"]), (1, 2))
        scores = backtest(days, date(2026, 1, 1))
        self.assertEqual(scores["any_draw"]["n"], 5)
        self.assertEqual(scores["NewCategory"]["n"], 2)

    def test_requires_nonempty_completeness_evidence(self):
        with self.assertRaisesRegex(ValueError, "Evidence"):
            run(Path("does-not-exist"), date(2026, 1, 1), " ")


if __name__ == "__main__":
    unittest.main()
