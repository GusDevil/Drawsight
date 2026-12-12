import copy
import unittest
from datetime import date, timedelta

from work.model_lab.category_reliability import evaluate_intervals, interval, summarize


def forecasts(kind, count):
    return [{
        "round": f"{kind}-{i}", "date": (date(2025, 1, 1) + timedelta(days=i)).isoformat(),
        "type": kind, "method": "last_size", "selected_cutoff": 500, "actual_cutoff": 510,
        "selected_size": 1000, "actual_size": 1200,
    } for i in range(count)]


class CategoryReliabilityTests(unittest.TestCase):
    def test_intervals_abstain_until_category_has_enough_prior_errors(self):
        rows = evaluate_intervals(forecasts("CEC", 11) + forecasts("PNP", 4))
        cec = [row for row in rows if row["type"] == "CEC"]
        pnp = [row for row in rows if row["type"] == "PNP"]
        self.assertIsNone(cec[8]["metrics"]["cutoff"]["interval"])
        self.assertEqual(cec[9]["metrics"]["cutoff"]["interval"], [490, 510])
        self.assertEqual(cec[9]["metrics"]["size"]["interval"], [800, 1200])
        self.assertTrue(all(row["metrics"]["cutoff"]["interval"] is None for row in pnp))
        summary = summarize(rows, "2025-01-01")
        self.assertEqual(summary["by_type"]["CEC"]["cutoff"]["intervals"], 2)
        self.assertEqual(summary["by_type"]["CEC"]["cutoff"]["empirical_coverage"], 1)
        self.assertIsNone(summary["by_type"]["PNP"]["size"]["empirical_coverage"])

    def test_current_and_future_outcomes_cannot_change_current_interval(self):
        rows = forecasts("CEC", 12)
        original = evaluate_intervals(rows)
        changed = copy.deepcopy(rows)
        for row in changed[9:]:
            row["actual_cutoff"] += 500
            row["actual_size"] += 5000
        updated = evaluate_intervals(changed)
        self.assertEqual(original[9]["metrics"]["cutoff"]["interval"],
                         updated[9]["metrics"]["cutoff"]["interval"])
        self.assertEqual(original[9]["metrics"]["size"]["interval"],
                         updated[9]["metrics"]["size"]["interval"])
        self.assertNotEqual(original[10]["metrics"]["size"]["interval"],
                            updated[10]["metrics"]["size"]["interval"])

    def test_invalid_inputs_and_ambiguous_day_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Coverage"):
            interval(1, [], 1)
        rows = forecasts("CEC", 1)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            evaluate_intervals(rows + rows)
        rows[0]["actual_size"] = float("nan")
        with self.assertRaisesRegex(ValueError, "Invalid"):
            evaluate_intervals(rows)


if __name__ == "__main__":
    unittest.main()
