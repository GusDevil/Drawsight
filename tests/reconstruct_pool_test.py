import unittest

from work.model_lab.reconstruct_pool import retime_snapshots


class ReconstructionTimingTests(unittest.TestCase):
    def test_moves_snapshot_before_publication_and_keeps_draw_order(self):
        events = [
            (1, "round", [10], ("CEC",)),
            (5, "round", [12], ("PNP",)),
            (5, "round", None, ("CEC",)),
        ]
        result = retime_snapshots(events, {5: 4}, 3)
        self.assertEqual([(r[0], r[3]) for r in result], [
            (1, "round"), (4, "snapshot"), (5, "round"), (5, "round"),
        ])
        self.assertEqual(result[1][4:], ([12], 5))
        self.assertIsNone(result[2][4])
        self.assertEqual(result[2][5], ("PNP",))
        self.assertEqual(result[3][5], ("CEC",))

    def test_same_day_snapshot_precedes_round_and_invalid_dates_fail(self):
        events = [(5, "round", [12], ("PNP",))]
        self.assertEqual([x[3] for x in retime_snapshots(events, {5: 5}, 3)], ["snapshot", "round"])
        with self.assertRaisesRegex(ValueError, "missing snapshot"):
            retime_snapshots(events, {}, 3)
        with self.assertRaisesRegex(ValueError, "follows publication"):
            retime_snapshots(events, {5: 6}, 3)


if __name__ == "__main__":
    unittest.main()
