import copy
import unittest
from datetime import date, timedelta

from work.model_lab.sandbox_blind_walk_forward import size_assumptions, summarize


def draws():
    return [
        {"round": str(i + 1), "date": date(2026, 1, 1) + timedelta(days=i),
         "type": "CEC", "size": 1000 + i * 100, "cutoff": 500 - i}
        for i in range(6)
    ]


class SandboxBlindWalkForwardTests(unittest.TestCase):
    def test_sizes_use_strictly_earlier_draws(self):
        rows = draws()
        original = size_assumptions(rows)
        changed = copy.deepcopy(rows)
        for row in changed[4:]:
            row["size"] += 50000
            row["cutoff"] += 300
        key = ("2026-01-05", "CEC")
        self.assertEqual(original[key], size_assumptions(changed)[key])
        self.assertEqual(original[key]["last_size"], 1300)
        self.assertEqual(original[key]["median3_size"], 1200)
        self.assertEqual(original[key]["mean3_size"], 1200)
        self.assertEqual(original[key]["previous_date"], "2026-01-04")
        self.assertIsNone(original[("2026-01-01", "CEC")])

    def test_same_category_same_day_is_rejected(self):
        rows = draws()
        with self.assertRaisesRegex(ValueError, "publication order is unknown"):
            size_assumptions(rows + [dict(rows[-1], **{"round": "other"})])

    def test_summary_separates_known_size_diagnostic(self):
        rows = [
            {"date": "2026-01-01", "type": "CEC", "actual_cutoff": 500,
             "actual_size": 1000, "eligible_count": 1000, "known_size": 500,
             "sizes": {"last_cutoff": 502, "last_size": 1000, "median3_size": 1000, "mean3_size": 1000},
             "blind": {"last": 501, "median3": 502, "mean3": 498}},
            {"date": "2026-01-02", "type": "CEC", "actual_cutoff": 500,
             "actual_size": 1000, "eligible_count": 1000, "known_size": 499,
             "sizes": {"last_cutoff": 500, "last_size": 1000, "median3_size": 1000, "mean3_size": 1000},
             "blind": {"last": 502, "median3": 500, "mean3": 501}},
        ]
        result = summarize(rows, "2026-01-01")["by_type"]["CEC"]
        self.assertEqual(result["n"], 2)
        self.assertEqual(result["last"]["within_one"], 1)
        self.assertEqual(result["median3"]["exact"], 1)
        self.assertEqual(result["known_size_diagnostic"]["within_one"], 2)
        self.assertEqual(result["previous_cutoff"]["mae"], 1)
        rows[1]["eligible_count"] = 999
        result = summarize(rows, "2026-01-01")
        self.assertEqual(result["overall"]["n"], 1)
        self.assertEqual(result["excluded_insufficient_eligible"], 1)
        self.assertEqual(result["excluded_insufficient_eligible_by_type"]["CEC"], 1)


if __name__ == "__main__":
    unittest.main()
