import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from work.model_lab.pool_replay import ROOT, prepare_isolated_copy


class NominationCapTests(unittest.TestCase):
    def test_scoring_caps_additional_points_only_when_enabled(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir)
            prepare_isolated_copy(ROOT, root)
            work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("nomination_test_engine", work / "sandbox/src/engine.py")
                engine = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(engine)
                pool = engine.Pool.__new__(engine.Pool)
                pool.p = {}
                pool.nominated = np.array([False, True])
                pool.cedu = np.array([30, 30])
                pool.sib = np.array([True, True])
                pool.frb = np.array([50, 50])
                ix = np.arange(2)
                np.testing.assert_array_equal(pool.nomination_gain(ix), [0, 600])
                pool.p["cap_nomination_additional"] = True
                np.testing.assert_array_equal(pool.potential_nomination_gain(ix), [505, 505])
                np.testing.assert_array_equal(pool.nomination_gain(ix), [0, 505])

                t = engine.day("2026-10-19")
                pool.birth = np.full(2, t - int(29 * 365.25))
                pool.incan = np.array([True, True])
                pool.cdn_start = np.full(2, t - 400)
                pool.cdn_static = np.zeros(2, dtype=int)
                pool.edu = np.full(2, 3)
                pool.clb = np.full((2, 4), 9)
                pool.frn = np.full(2, 3)
                pool.sp = np.zeros(2, dtype=bool)
                pool.sp_edu = np.zeros(2, dtype=int)
                pool.sp_clb = np.zeros((2, 4), dtype=int)
                pool.sp_cdn = np.zeros(2, dtype=int)
                pool.fr2 = np.zeros(2, dtype=int)
                pool.adj = np.zeros(2, dtype=int)
                score = pool.score(t, ix)
                self.assertEqual(score[1] - score[0], 505)
                pool.p["cap_nomination_additional"] = False
                score = pool.score(t, ix)
                self.assertEqual(score[1] - score[0], 600)

                pool.p["cap_nomination_additional"] = True
                pool.nominated[:] = False
                pool.created = np.zeros(2, dtype=int)
                pool.ids = lambda: np.array([0])
                pool.eligible = lambda day, kind, ids, cdn: pool.nominated[ids]

                def synthetic_score(day, ids, parts=False):
                    scores = np.full(len(ids), 250) + pool.nomination_gain(ids) + pool.adj[ids]
                    return (scores, np.zeros(len(ids), dtype=int)) if parts else scores

                pool.score = synthetic_score
                result = pool._exact(t, "PNP", 1, 755)
                self.assertEqual(result["on"], 1)
                self.assertEqual(result["created"], 0)
                self.assertTrue(pool.nominated[0])


if __name__ == "__main__":
    unittest.main()
