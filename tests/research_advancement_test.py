import copy
import unittest
from datetime import date, timedelta

from work.model_lab.research_advancement import audit_past_only, evaluate, summarize, validate_ledger


def rows():
    return [{
        "round": str(i), "date": (date(2025, 1, 2) + timedelta(days=7 * i)).isoformat(),
        "latest_input_date": (date(2025, 1, 1) + timedelta(days=7 * i)).isoformat(),
        "type": "CEC", "actual_size": 1000, "actual_cutoff": 500,
        "size_experts": {"last": 1200}, "shared_size": 1050,
        "cutoff": {"last_size": 520, "shared_size": 502},
    } for i in range(12)]


class ResearchAdvancementTests(unittest.TestCase):
    def test_switch_requires_past_cutoff_and_size_improvement(self):
        values = rows()
        predictions = evaluate(values)
        self.assertEqual(predictions[4]["method"], "last_size")
        self.assertEqual(predictions[5]["method"], "shared_size")
        self.assertEqual(predictions[5]["selected_size"], 1050)
        self.assertEqual(predictions[5]["selected_cutoff"], 502)
        worse_size = copy.deepcopy(values)
        for row in worse_size:
            row["shared_size"] = 2000
        self.assertTrue(all(r["method"] == "last_size" for r in evaluate(worse_size)))

    def test_current_and_future_outcomes_are_not_selection_inputs(self):
        values = rows()
        predictions = evaluate(values)
        self.assertEqual(audit_past_only(values, predictions), len(values))
        changed = copy.deepcopy(values)
        for row in changed[7:]:
            row["actual_size"] += 50000
            row["actual_cutoff"] += 200
        updated = evaluate(changed)
        for key in ("method", "selected_size", "selected_cutoff", "prior_comparisons"):
            self.assertEqual(predictions[7][key], updated[7][key])

    def test_nonpast_inputs_and_same_day_duplicates_are_rejected(self):
        values = rows()
        bad = copy.deepcopy(values)
        bad[0]["latest_input_date"] = bad[0]["date"]
        with self.assertRaisesRegex(ValueError, "Non-past"):
            evaluate(bad)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            evaluate(values + [dict(values[-1], **{"round": "duplicate"})])

    def test_summary_reports_tail_errors_on_same_sample(self):
        result = summarize(evaluate(rows()), "2025-01-01")["overall"]
        self.assertEqual(result["n"], 12)
        self.assertEqual(result["last_cutoff_max_error"], 20)
        self.assertEqual(result["selected_size_max_error"], 200)

    def test_ledger_must_match_previous_draw_and_cannot_omit_targets(self):
        from datetime import date

        history = [
            {"round": str(i), "date": date(2025, 1, i + 1), "type": "CEC",
             "size": 1000 + i, "cutoff": 500 + i}
            for i in range(3)
        ]
        ledger = [{
            "round": row["round"], "date": row["date"].isoformat(), "type": "CEC",
            "actual_size": row["size"], "actual_cutoff": row["cutoff"],
            "latest_input_date": history[i - 1]["date"].isoformat(),
            "size_experts": {"last": history[i - 1]["size"]},
        } for i, row in enumerate(history) if i]
        validate_ledger(ledger, history)
        with self.assertRaisesRegex(ValueError, "omits"):
            validate_ledger(ledger[:-1], history)
        ledger[0]["size_experts"]["last"] += 1
        with self.assertRaisesRegex(ValueError, "do not match"):
            validate_ledger(ledger, history)


if __name__ == "__main__":
    unittest.main()
