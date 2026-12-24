"""pnp_floor_learn: after the reform, the nominees the exact mirror adds at a PNP round are learned as nomination inflow; off by default."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np   # imported before patch.dict(sys.modules), which cannot reload numpy

from work.model_lab.pool_replay import ROOT, prepare_isolated_copy


class PnpFloorTests(unittest.TestCase):
    def test_round_shortfall_becomes_nomination_rate_after_the_reform_only(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root); work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("pnp_floor_test_engine", work / "sandbox/src/engine.py")
                engine = importlib.util.module_from_spec(spec); spec.loader.exec_module(engine)
            fix = dict(on=100, created=20, off=10, adjusted=0)            # net 110 nominees added by the exact mirror
            pool = engine.Pool.__new__(engine.Pool)
            pool.p = dict(nom_rate=30.0); pool._pnp_t = engine.NOV3 + 6
            pool._learn_pnp_floor(engine.NOV3 + 20, fix)                  # setting off: nothing learned
            self.assertEqual(pool.p["nom_rate"], 30.0); self.assertEqual(pool._pnp_t, engine.NOV3 + 20)
            pool.p["pnp_floor_learn"] = 0.4; pool._pnp_t = engine.NOV3 - 30
            pool._learn_pnp_floor(engine.NOV3 - 16, fix)                  # before the reform: nothing learned
            self.assertEqual(pool.p["nom_rate"], 30.0)
            pool._learn_pnp_floor(engine.NOV3 + 12, fix)                  # 28 days after the previous PNP round
            self.assertAlmostEqual(pool.p["nom_rate"], 30.0 + 0.4 * 110 / 28)
            pool._learn_pnp_floor(engine.NOV3 + 14, dict(on=0, created=0, off=1000, adjusted=0))   # 2 days apart counts as 7; rate stays >= 0
            self.assertEqual(pool.p["nom_rate"], 0.0)


    def test_surplus_removal_takes_non_nominees_first_after_the_reform_only(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root); work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("pnp_floor_test_engine2", work / "sandbox/src/engine.py")
                engine = importlib.util.module_from_spec(spec); spec.loader.exec_module(engine)
            pool = engine.Pool.__new__(engine.Pool)
            pool.nominated = np.array([True, False, True, False, False]); high = np.arange(5)
            pool.p = dict(pnp_floor_learn=0.4)
            self.assertEqual(pool._surplus_high(engine.NOV3 + 5, high, 2).tolist(), [1, 3, 4])    # non-nominees only
            self.assertEqual(pool._surplus_high(engine.NOV3 + 5, high, 4).tolist(), [0, 1, 2, 3, 4])   # too few: anyone
            self.assertEqual(pool._surplus_high(engine.NOV3 - 5, high, 2).tolist(), [0, 1, 2, 3, 4])   # before the reform
            pool.p = {}
            self.assertEqual(pool._surplus_high(engine.NOV3 + 5, high, 2).tolist(), [0, 1, 2, 3, 4])   # setting off


if __name__ == "__main__":
    unittest.main()
