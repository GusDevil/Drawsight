import copy
import unittest
from datetime import date, timedelta

from work.model_lab.analogue_walk_forward import analogue_forecast, evaluate, summarize


def draws():
    return [
        {"round": str(i + 1), "date": date(2025, 1, 1) + timedelta(days=7 * i),
         "type": "CEC", "size": 1000, "cutoff": 500 - i}
        for i in range(20)
    ]


class AnalogueWalkForwardTests(unittest.TestCase):
    def test_forecast_uses_prior_transitions_and_falls_back_when_sparse(self):
        rows = draws()
        self.assertEqual(analogue_forecast(rows[:5], rows[5]["date"]), 496)
        self.assertEqual(analogue_forecast(rows[:6], rows[6]["date"]), 494)
        with self.assertRaisesRegex(ValueError, "must precede"):
            analogue_forecast(rows[:6], rows[5]["date"])

    def test_target_and_future_outcomes_do_not_affect_forecast(self):
        rows = draws()
        original, _ = evaluate(rows)
        changed = copy.deepcopy(rows)
        for row in changed[12:]:
            row["size"] += 50000
            row["cutoff"] += 300
        updated, _ = evaluate(changed)
        self.assertEqual(original[11]["analogue"], updated[11]["analogue"])
        self.assertEqual(original[11]["last"], updated[11]["last"])
        self.assertLess(original[11]["latest_input_date"], original[11]["date"])

    def test_same_day_ambiguity_fails_closed(self):
        rows = draws()
        with self.assertRaisesRegex(ValueError, "publication order is unknown"):
            evaluate(rows + [dict(rows[-1], **{"round": "other"})])

    def test_metrics_use_inclusive_one_point_threshold(self):
        rows = [
            {"date": "2026-01-01", "type": "CEC", "actual_cutoff": 500,
             "last": 500, "analogue": 501},
            {"date": "2026-01-02", "type": "CEC", "actual_cutoff": 500,
             "last": 502, "analogue": 498},
        ]
        result = summarize(rows, "2026-01-01")["overall"]
        self.assertEqual(result["last"]["exact"], 1)
        self.assertEqual(result["analogue"]["within_one"], 1)
        self.assertEqual(result["analogue"]["within_five"], 2)


if __name__ == "__main__":
    unittest.main()
