import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "work/pipeline"))
from pool_fit import fit  # noqa: E402


def snaps(dates, actual, pred):
    return [dict(date=d, actual=a, pred=p) for d, a, p in zip(dates, actual, pred)]


class PoolFitTest(unittest.TestCase):
    dates = ["2025-06-01", "2025-07-14", "2025-07-28"]
    base = [1000.0] * 15

    def test_exact_pool_scores_full_match_and_zero_points(self):
        result = fit({7: snaps(self.dates, [self.base] * 3, [self.base] * 3)})
        self.assertEqual(result["all"]["snapshots"], 2)   # the first snapshot and those before the window are not scored
        self.assertEqual(result["all"]["match_pct"], 100.0)
        self.assertEqual(result["all"]["points"]["491"]["median"], 0.0)

    def test_error_above_an_edge_is_converted_at_irccs_density_below_it(self):
        off = list(self.base); off[12] += 100                 # +100 people in 491-500; 1,000 in 481-490 = 100 per point
        result = fit({7: snaps(self.dates, [self.base] * 3, [self.base, off, off]),
                      11: snaps(self.dates, [self.base] * 3, [self.base, off, off])})
        self.assertEqual(result["rows"][0]["points"]["491"], 1.0)
        self.assertEqual(result["rows"][0]["points"]["501"], 0.0)
        self.assertEqual(result["rows"][0]["band_error"][12], 100)

    def test_seeds_must_replay_the_same_snapshots(self):
        with self.assertRaises(ValueError):
            fit({7: snaps(self.dates, [self.base] * 3, [self.base] * 3),
                 11: snaps(self.dates[:2], [self.base] * 2, [self.base] * 2)})


if __name__ == "__main__":
    unittest.main()
