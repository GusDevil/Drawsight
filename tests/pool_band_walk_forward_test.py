import copy
import unittest
from datetime import date, timedelta

from work.model_lab.pool_band_walk_forward import evaluate, summarize
from work.model_lab.rebuild_pool_walkforward import BANDS


def snapshots():
    start = date(2025, 1, 1)
    return [
        {"asof": start + timedelta(days=14 * i),
         "first_associated_round": start + timedelta(days=14 * i + 2),
         "bands": tuple(1000 + 100 * i for _ in BANDS)}
        for i in range(12)
    ]


class PoolBandWalkForwardTests(unittest.TestCase):
    def test_outcome_and_future_snapshots_do_not_change_target_forecast(self):
        data = snapshots()
        original, _ = evaluate(data)
        changed = copy.deepcopy(data)
        for row in changed[9:]:
            row["bands"] = tuple(value + 10000 for value in row["bands"])
        updated, _ = evaluate(changed)
        target = data[9]["asof"].isoformat()
        a = next(r for r in original if r["target_asof"] == target)
        b = next(r for r in updated if r["target_asof"] == target)
        for left, right in zip(a["bands"], b["bands"]):
            for key in ("last", "trend", "selected", "method", "prior_comparisons"):
                self.assertEqual(left[key], right[key])
        self.assertEqual(a["bands"][0]["method"], "trend")

    def test_snapshot_associated_on_target_date_is_unavailable(self):
        data = snapshots()
        data[4]["first_associated_round"] = data[5]["asof"]
        rows, _ = evaluate(data)
        target = next(r for r in rows if r["target_asof"] == data[5]["asof"].isoformat())
        self.assertEqual(target["input_asof"], data[3]["asof"].isoformat())
        self.assertLess(target["input_first_associated_round"], target["target_asof"])

    def test_error_metrics_use_same_snapshots_and_sum_bands(self):
        rows, excluded = evaluate(snapshots())
        result = summarize(rows, "2025-01-01")
        self.assertEqual(len(excluded), 1)
        self.assertEqual(result["snapshots"], 11)
        self.assertEqual(result["mean_band_mae"]["last"], 100)
        self.assertEqual(result["total_pool_mae"]["last"], 100 * len(BANDS))
        first_band = result["by_band"][BANDS[0][0]]
        self.assertEqual(first_band["mae"]["last"], 100)
        self.assertEqual(first_band["bias"]["last"], -100)
        self.assertEqual(first_band["n"], 11)
        self.assertLess(result["mean_band_mae"]["selected"], result["mean_band_mae"]["last"])


if __name__ == "__main__":
    unittest.main()
