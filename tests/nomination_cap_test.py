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
                run_spec = importlib.util.spec_from_file_location("nomination_test_run", work / "sandbox/src/run.py")
                runner = importlib.util.module_from_spec(run_spec)
                run_spec.loader.exec_module(runner)
                self.assertTrue(runner.PRM["cap_nomination_additional"])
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

    def test_snapshot_reconciles_high_scores_not_nomination_status(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir)
            prepare_isolated_copy(ROOT, root)
            work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("high_band_test_engine", work / "sandbox/src/engine.py")
                engine = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(engine)

                def make_pool(nominated):
                    pool = engine.Pool.__new__(engine.Pool)
                    pool.n = 2
                    pool.alive = np.ones(2, dtype=bool)
                    pool.nominated = np.array(nominated, dtype=bool)
                    pool.incan = np.zeros(2, dtype=bool)
                    pool.p = {"nom_in_boost": 1.0}
                    pool.nom_beta = 0.0
                    pool.rng = np.random.default_rng(7)
                    pool._apply_pending = lambda day: None
                    pool.potential_nomination_gain = lambda ids: np.full(len(ids), 600)
                    base = np.array([650, 400])
                    pool.score = lambda day, ids=None: (base + pool.nominated * 600)[pool.ids() if ids is None else ids]
                    pool.enter_band = lambda *args, **kwargs: self.fail("unexpected lower-band correction")
                    return pool

                pool = make_pool([False, True])
                pool.score = lambda day, ids=None: np.array([650, 400])[pool.ids() if ids is None else ids]
                actual = np.zeros(engine.NB)
                actual[engine.band_of(400)] = 1
                pool.snapshot(0, actual, None)
                np.testing.assert_array_equal(pool.alive, [False, True])
                np.testing.assert_array_equal(pool.bands(0), actual)

                pool = make_pool([False, True])
                pool.score = lambda day, ids=None: np.array([650, 400])[pool.ids() if ids is None else ids]
                pool.frozen = {0}
                pool.snapshot(0, actual, None)
                np.testing.assert_array_equal(pool.alive, [True, True])
                self.assertEqual(pool.bands(0)[-1], 1)

                pool = make_pool([False, False])
                actual = np.zeros(engine.NB)
                actual[-1] = 2
                pool.snapshot(0, actual, None)
                np.testing.assert_array_equal(pool.nominated, [False, True])
                np.testing.assert_array_equal(pool.bands(0), actual)


if __name__ == "__main__":
    unittest.main()
