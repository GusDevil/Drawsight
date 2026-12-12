import copy
import unittest
from datetime import date

from work.model_lab.synthetic_evidence import compare_snapshots


class SyntheticEvidenceTests(unittest.TestCase):
    def test_distinguishes_before_error_from_forced_reconciliation(self):
        source = [{"asof": date(2026, 12, 6), "first_associated_round": date(2026, 12, 7),
                   "bands": (10, 20)}]
        snapshot = {
            "as_of": "2026-12-06", "actual_total": 30, "before_total": 30, "after_total": 30,
            "bands": [
                {"actual": 10, "before": 8, "after": 10, "remaining_error": 0},
                {"actual": 20, "before": 22, "after": 20, "remaining_error": 0},
            ],
        }
        result = compare_snapshots([{"seed": 7, "snapshots": [snapshot]}], source)
        row = result[0]["seed_results"][0]
        self.assertEqual(row["before_band_mae"], 2)
        self.assertEqual(row["after_band_mae"], 0)
        self.assertEqual(result[0]["first_associated_local_round"], "2026-12-07")

    def test_mismatched_facts_and_duplicate_snapshots_fail_closed(self):
        source = [{"asof": date(2026, 12, 6), "first_associated_round": date(2026, 12, 7),
                   "bands": (10,)}]
        snapshot = {"as_of": "2026-12-06", "actual_total": 10, "before_total": 9, "after_total": 10,
                    "bands": [{"actual": 10, "before": 9, "after": 10, "remaining_error": 0}]}
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            compare_snapshots([{"seed": 7, "snapshots": [snapshot, snapshot]}], source)
        changed = copy.deepcopy(snapshot)
        changed["bands"][0]["actual"] = 11
        with self.assertRaisesRegex(ValueError, "counts differ"):
            compare_snapshots([{"seed": 7, "snapshots": [changed]}], source)


if __name__ == "__main__":
    unittest.main()
