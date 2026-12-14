import copy
import unittest
from datetime import date, timedelta

from work.model_lab.walk_forward_draws import calibrated_radius, metric, walk_forward


def draws():
    return [
        {"round": str(i + 1), "date": date(2025, 1, 1) + timedelta(days=i),
         "type": "CEC", "size": 1000 + i * 10, "cutoff": 500 - i}
        for i in range(20)
    ]


class WalkForwardDrawTests(unittest.TestCase):
    def test_future_and_current_outcomes_do_not_affect_prediction(self):
        rows = draws()
        predictions, _ = walk_forward(rows)
        changed = copy.deepcopy(rows)
        for row in changed[12:]:
            row["size"] += 50000
            row["cutoff"] += 1000
        other, _ = walk_forward(changed)
        for field in ("size", "cutoff"):
            for key in ("last", "adaptive", "selected_method", "interval"):
                self.assertEqual(predictions[11][field][key], other[11][field][key])

    def test_first_draw_excluded_and_training_is_strictly_prior(self):
        predictions, excluded = walk_forward(draws())
        self.assertEqual(len(excluded), 1)
        self.assertEqual(predictions[0]["latest_input_date"], "2025-01-01")
        self.assertEqual(predictions[0]["size"]["last"], 1000)
        self.assertEqual(predictions[0]["size"]["selected_method"], "last")
        self.assertEqual(predictions[0]["size"]["selection_sample"], 0)
        self.assertLess(predictions[-1]["latest_input_date"], predictions[-1]["date"])

    def test_interval_unavailable_for_small_sample(self):
        self.assertIsNone(calibrated_radius(list(range(9))))
        self.assertEqual(calibrated_radius(list(range(10))), 8)

    def test_cutoff_metrics_include_one_point_hits(self):
        predictions, _ = walk_forward(draws())
        summary = metric(predictions, "cutoff")
        self.assertEqual(summary["n"], 19)
        self.assertEqual(summary["within_one"]["last"], 19)
        self.assertEqual(summary["within_one"]["candidates"]["last"], 19)
        self.assertNotIn("within_one", metric(predictions, "size"))

    def test_same_day_same_type_fails_closed(self):
        rows = draws()
        duplicate = dict(rows[-1], **{"round": "other"})
        with self.assertRaisesRegex(ValueError, "publication order is unknown"):
            walk_forward(rows + [duplicate])


if __name__ == "__main__":
    unittest.main()
