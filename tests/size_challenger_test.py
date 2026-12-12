import copy
import unittest
from datetime import date, timedelta

from work.model_lab.size_challenger import evaluate, summarize


def forecasts(kind, count):
    return [{
        "round": f"{kind}-{i}", "date": (date(2025, 1, 2) + timedelta(days=i)).isoformat(),
        "latest_input_date": (date(2025, 1, 1) + timedelta(days=i)).isoformat(),
        "type": kind, "size_experts": {"last": 1500}, "shared_size": 1100, "actual_size": 1000,
    } for i in range(count)]


class SizeChallengerTests(unittest.TestCase):
    def test_learns_correction_and_selects_only_from_earlier_category_errors(self):
        rows = evaluate(forecasts("CEC", 8) + forecasts("PNP", 2))
        cec = [row for row in rows if row["type"] == "CEC"]
        pnp = [row for row in rows if row["type"] == "PNP"]
        self.assertEqual(cec[0]["corrected"], 1100)
        self.assertEqual(cec[1]["corrected"], 1000)
        self.assertEqual(cec[5]["selected_method"], "last")
        self.assertEqual(cec[6]["selected_method"], "corrected")
        self.assertTrue(all(row["selected_method"] == "last" for row in pnp))
        self.assertEqual(summarize(rows, "2025-01-01")["by_type"]["CEC"]["corrected_selected"], 2)

    def test_current_and_future_outcomes_do_not_affect_prediction(self):
        rows = forecasts("CEC", 10)
        original = evaluate(rows)
        changed = copy.deepcopy(rows)
        for row in changed[6:]:
            row["actual_size"] += 5000
        result = evaluate(changed)
        for key in ("corrected", "selected", "selected_method", "selection_history"):
            self.assertEqual(original[6][key], result[6][key])

    def test_rejects_nonpast_and_same_day_same_category(self):
        rows = forecasts("CEC", 2)
        rows[0]["latest_input_date"] = rows[0]["date"]
        with self.assertRaisesRegex(ValueError, "Non-past"):
            evaluate(rows)
        rows = forecasts("CEC", 1)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            evaluate(rows + rows)


if __name__ == "__main__":
    unittest.main()
