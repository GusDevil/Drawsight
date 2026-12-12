import copy
import unittest

from work.model_lab.compare_replays import compare


def replay(seed, prediction):
    return {
        "seed": seed,
        "pool_total": 10,
        "bands": {"0-300": 10},
        "snapshot_diagnostics": [{
            "snapshot_as_of": "2026-10-25",
            "actual_total": 10,
            "asof_predicted_total": 12,
            "asof_mean_absolute_band_error": 2,
            "post_reconciliation_mean_absolute_band_error": 0,
            "bands": [{"band": "0-300", "actual": 10, "asof_predicted": 12}],
        }],
        "rounds": [{"round": 2, "date": "2026-10-26", "type": "PNP", "actual": 700, "predicted": prediction}],
    }


class CompareReplaysTests(unittest.TestCase):
    def setUp(self):
        self.rows = {"baseline": [replay(3, 710), replay(7, 720)],
                     "post_inflow": [replay(3, 705), replay(7, 715)]}
        self.history = [
            {"round": "1", "date": "2026-10-12", "type": "PNP", "crs": "690"},
            {"round": "2", "date": "2026-10-26", "type": "PNP", "crs": "700"},
            {"round": "3", "date": "2026-11-09", "type": "PNP", "crs": "999"},
        ]

    def test_paired_metrics_and_previous_cutoff(self):
        result = compare(self.rows, self.history)
        self.assertEqual(result["scenarios"]["baseline"]["rounds_by_type"]["PNP"]["mean_absolute_error"], 15)
        self.assertEqual(result["scenarios"]["post_inflow"]["rounds_by_type"]["PNP"]["mean_absolute_error"], 10)
        self.assertEqual(result["previous_pnp_cutoff"]["mean_absolute_error"], 10)
        self.assertEqual(result["seeds"], [3, 7])

    def test_rejects_mismatched_seeds_or_outcomes(self):
        rows = copy.deepcopy(self.rows)
        rows["baseline"][0]["seed"] = 99
        with self.assertRaisesRegex(ValueError, "same seeds"):
            compare(rows, self.history)
        rows = copy.deepcopy(self.rows)
        rows["post_inflow"][0]["snapshot_diagnostics"][0]["bands"][0]["actual"] = 11
        with self.assertRaisesRegex(ValueError, "outcomes do not match"):
            compare(rows, self.history)

    def test_rejects_inconsistent_band_totals(self):
        rows = copy.deepcopy(self.rows)
        rows["baseline"][0]["snapshot_diagnostics"][0]["asof_predicted_total"] = 13
        with self.assertRaisesRegex(ValueError, "predicted total"):
            compare(rows, self.history)


if __name__ == "__main__":
    unittest.main()
