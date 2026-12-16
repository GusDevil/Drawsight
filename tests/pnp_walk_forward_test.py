import copy
import unittest
from datetime import date, timedelta

from work.model_lab.pnp_walk_forward import evaluate, summarize


class PnpWalkForwardTests(unittest.TestCase):
    def setUp(self):
        self.rounds = [
            {"date": date(2026, 1, 1) + timedelta(days=14 * i), "round": str(i),
             "type": "PNP", "size": 500 + 50 * (i % 4), "cutoff": 700 + 3 * i}
            for i in range(12)
        ]

    def test_target_and_future_outcomes_do_not_affect_prediction(self):
        original = evaluate(self.rounds)
        changed = copy.deepcopy(self.rounds)
        changed[9]["size"] = 9000
        changed[9]["cutoff"] = 999
        changed[10]["cutoff"] = 1001
        revised = evaluate(changed)
        self.assertEqual(original[8]["candidate"], revised[8]["candidate"])
        self.assertEqual(original[8]["mean3"], revised[8]["mean3"])
        self.assertEqual(original[8]["tuned"], revised[8]["tuned"])
        self.assertEqual(original[8]["tuned_method"], revised[8]["tuned_method"])
        self.assertLess(original[8]["latest_input_date"], original[8]["date"])

    def test_tuning_is_past_only_after_validation_warmup(self):
        rounds = self.rounds + [
            {"date": date(2026, 1, 1) + timedelta(days=14 * i), "round": str(i),
             "type": "PNP", "size": 500 + 50 * (i % 4), "cutoff": 700 + 3 * i}
            for i in range(12, 25)
        ]
        original = evaluate(rounds)
        self.assertGreaterEqual(original[18]["tuning_validation_rounds"], 8)
        for index in range(1, len(rounds)):
            changed = copy.deepcopy(rounds)
            for row in changed[index:]:
                row["size"] = 9000
                row["cutoff"] = 200
            revised = evaluate(changed)
            self.assertEqual(original[index - 1]["tuned"], revised[index - 1]["tuned"])
            self.assertEqual(original[index - 1]["tuned_method"], revised[index - 1]["tuned_method"])
        self.assertEqual(original[0]["tuned_method"], "last")

    def test_same_day_is_rejected_and_metrics_are_paired(self):
        rows = evaluate(self.rounds)
        summary = summarize(rows, "2026-01-01", "2027-01-01")
        self.assertEqual(summary["n"], 11)
        self.assertEqual(summary["last"]["within_one"], 0)
        self.assertEqual(rows[0]["candidate"], rows[0]["mean3"])
        changed = copy.deepcopy(self.rounds)
        changed[2]["date"] = changed[1]["date"]
        with self.assertRaisesRegex(ValueError, "same-day"):
            evaluate(changed)


if __name__ == "__main__":
    unittest.main()
