"""Lowest-score model (work/pipeline/extreme_value.py): recovers a known Gumbel-for-minima process and orders its quantiles."""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "work/pipeline"))
import extreme_value as EV


class ExtremeValueTest(unittest.TestCase):
    def test_recovers_a_known_process_and_needs_12_rounds(self):
        rng = np.random.default_rng(5); a, b, s = 960.0, -38.0, 25.0          # location a + b ln N, scale s
        sizes = rng.integers(250, 2000, 24).astype(float)
        crs = a + b * np.log(sizes) + s * np.log(-np.log(rng.random(24)))    # Gumbel-for-minima draws
        lo, med, hi = EV.quantiles(crs, sizes, 800)
        self.assertLess(lo, med); self.assertLess(med, hi)
        self.assertAlmostEqual(med, a + b * math.log(800) + s * math.log(math.log(2)), delta=20)
        self.assertGreater(EV.quantiles(crs, sizes, 300, ps=(0.5,))[0], EV.quantiles(crs, sizes, 2000, ps=(0.5,))[0])   # bigger rounds go lower
        self.assertIsNone(EV.quantiles(crs[:11], sizes[:11], 800))


if __name__ == "__main__":
    unittest.main()
