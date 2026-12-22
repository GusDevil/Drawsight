import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "work/pipeline"))
from generated_methods import aci80, conformal80  # noqa: E402


class AdaptiveMarginTest(unittest.TestCase):
    def test_without_adaptation_it_is_split_conformal(self):
        errs = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3]
        self.assertEqual(aci80(errs, gamma=0), conformal80(errs))

    def test_recent_misses_widen_and_recent_hits_narrow(self):
        calm = [2.0] * 12
        self.assertGreater(aci80(calm + [9.0, 9.5, 9.8]), conformal80(calm + [9.0, 9.5, 9.8]))   # three recent misses: wider
        self.assertLessEqual(aci80([9.0, 9.5, 9.8] + calm), conformal80([9.0, 9.5, 9.8] + calm))

    def test_few_misses_use_the_largest(self):
        self.assertEqual(aci80([1.0, 4.0, 2.0]), 4.0)


if __name__ == "__main__":
    unittest.main()
