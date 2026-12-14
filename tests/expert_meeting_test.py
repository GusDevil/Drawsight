import copy
import unittest
from datetime import date, timedelta

from work.model_lab.expert_meeting import evaluate, model_forecasts, summarize, weights_for


def draws():
    return [
        {"round": str(i + 1), "date": date(2025, 1, 1) + timedelta(days=7 * i),
         "type": "CEC", "size": 1000 + (i % 3) * 100, "cutoff": 500 - i}
        for i in range(20)
    ]


class ExpertMeetingTests(unittest.TestCase):
    def test_current_or_future_result_cannot_change_predictions_or_weights(self):
        rows = draws()
        original, _ = evaluate(rows)
        changed = copy.deepcopy(rows)
        for row in changed[12:]:
            row["size"] += 50000
            row["cutoff"] += 300
        updated, _ = evaluate(changed)
        target = 11
        for field in ("experts", "weights", "committee", "assumed_size", "latest_input_date"):
            self.assertEqual(original[target][field], updated[target][field])

    def test_skill_weights_use_earlier_errors_and_abstain_when_insufficient(self):
        forecasts = {"last": 500.0, "flow": 490.0, "level": None}
        self.assertEqual(weights_for(forecasts, []), {"last": 1.0})
        past = [{"last": 20.0, "flow": 5.0, "level": None} for _ in range(5)]
        weights = weights_for(forecasts, past)
        self.assertGreater(weights["flow"], weights["last"])
        self.assertNotIn("level", weights)
        self.assertAlmostEqual(sum(weights.values()), 1)

    def test_model_uses_assumed_not_current_draw_size(self):
        rows = draws()
        past = rows[:10]
        result = model_forecasts(past, rows[10]["date"], past[-1]["size"])
        self.assertEqual(result["last"], past[-1]["cutoff"])
        self.assertEqual(set(result), {"last", "median4", "flow", "level"})
        with self.assertRaisesRegex(ValueError, "must precede"):
            model_forecasts(past, past[-1]["date"], past[-1]["size"])

    def test_first_draw_excluded_and_ambiguous_day_rejected(self):
        rows = draws()
        predictions, excluded = evaluate(rows)
        self.assertEqual(len(excluded), 1)
        self.assertEqual(len(predictions), 19)
        with self.assertRaisesRegex(ValueError, "publication order is unknown"):
            evaluate(rows + [dict(rows[-1], **{"round": "other"})])

    def test_one_point_counts_include_boundary_and_missing_experts(self):
        rows = [
            {"date": "2026-01-01", "type": "CEC", "actual_cutoff": 500,
             "experts": {"last": 501, "median4": 502, "flow": None, "level": None},
             "committee": 499},
            {"date": "2026-01-02", "type": "CEC", "actual_cutoff": 500,
             "experts": {"last": 502, "median4": 500, "flow": 500.5, "level": None},
             "committee": 501.01},
        ]
        summary = summarize(rows, "2026-01-01")["by_type"]["CEC"]
        self.assertEqual(summary["n"], 2)
        self.assertEqual(summary["within_one"], {"last": 1, "committee": 1})
        self.assertEqual(summary["experts"]["flow"]["n"], 1)
        self.assertEqual(summary["experts"]["flow"]["within_one"], 1)
        self.assertEqual(summary["experts"]["level"]["n"], 0)


if __name__ == "__main__":
    unittest.main()
