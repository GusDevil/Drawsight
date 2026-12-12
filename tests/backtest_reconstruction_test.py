import copy
import unittest

from work.model_lab.backtest_reconstruction import compare


class ReconstructionBacktestTests(unittest.TestCase):
    def setUp(self):
        self.history = [
            {"round": "1", "date": "2026-01-01", "type": "CEC", "itas": "100.0", "crs": "500.0"},
            {"round": "2", "date": "2026-01-02", "type": "CEC", "itas": "150.0", "crs": "490.0"},
            {"round": "3", "date": "2026-01-02", "type": "CEC", "itas": "300.0", "crs": "450.0"},
        ]
        self.replays = [
            {"seed": 3, "rounds": [{"round": 2, "date": "2026-01-02", "type": "CEC", "size": 150,
                                    "actual_cutoff": 490, "retrospective_implied_cutoff": 480}]},
            {"seed": 7, "rounds": [{"round": 2, "date": "2026-01-02", "type": "CEC", "size": 150,
                                    "actual_cutoff": 490, "retrospective_implied_cutoff": 505}]},
        ]

    def test_strictly_prior_baseline_and_mean_absolute_seed_error(self):
        result = compare(self.replays, self.history)
        row = result["rounds"][0]
        self.assertEqual(row["previous_same_type_round"], "1")
        self.assertEqual(row["size_baseline_error"], -50)
        self.assertEqual(row["cutoff_baseline_error"], 10)
        self.assertEqual(result["overall"]["replay_cutoff_mae"], 12.5)

    def test_mismatched_round_or_seed_is_rejected(self):
        replays = copy.deepcopy(self.replays)
        replays[1]["rounds"][0]["size"] = 149
        with self.assertRaisesRegex(ValueError, "differs across seeds"):
            compare(replays, self.history)
        replays = copy.deepcopy(self.replays)
        replays[1]["seed"] = 3
        with self.assertRaisesRegex(ValueError, "unique seeds"):
            compare(replays, self.history)

    def test_ambiguous_prior_same_day_is_rejected(self):
        history = copy.deepcopy(self.history)
        history.append({"round": "1b", "date": "2026-01-01", "type": "CEC", "itas": "200", "crs": "510"})
        with self.assertRaisesRegex(ValueError, "Ambiguous latest"):
            compare(self.replays, history)

    def test_duplicate_round_number_different_types_are_preserved(self):
        history = copy.deepcopy(self.history)
        history.append({"round": "1", "date": "2026-01-01", "type": "PNP", "itas": "200", "crs": "700"})
        self.assertEqual(compare(self.replays, history)["rounds"][0]["size_baseline"], 100)


if __name__ == "__main__":
    unittest.main()
