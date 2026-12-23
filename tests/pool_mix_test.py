import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from work.model_lab.pool_replay import ROOT, prepare_isolated_copy


class PoolMixTests(unittest.TestCase):
    def test_banded_mix_draws_by_score_range_and_falls_back_to_the_stream_mix(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root); work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("pool_mix_test_engine", work / "sandbox/src/engine.py")
                engine = importlib.util.module_from_spec(spec); spec.loader.exec_module(engine)
                pool = engine.Pool.__new__(engine.Pool)
                flat = {'in': np.array([0.5, 0.5]), 'ab': np.array([1.0, 0.0])}
                pool.base, pool.base_band = flat, {'in': {400: np.array([0.0, 1.0])}, 'ab': {}}
                groups = list(pool._mix_groups(np.array([True, True, False]), np.array([420, 520, 430])))
                got = {(inc, tuple(m)): tuple(w) for inc, m, w in groups}
                self.assertEqual(got[(True, (0,))], (0.0, 1.0))     # 401-450 uses its own range
                self.assertEqual(got[(True, (1,))], (0.5, 0.5))     # no 501-550 range: the stream's whole mix
                self.assertEqual(got[(False, (2,))], (1.0, 0.0))
                pool.base_band = None
                self.assertEqual(len(list(pool._mix_groups(np.array([True, True, False]), np.array([420, 520, 430])))), 2)

    def test_category_recon_reaches_the_published_counts(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root); work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("cat_recon_test_engine", work / "sandbox/src/engine.py")
                engine = importlib.util.module_from_spec(spec); spec.loader.exec_module(engine)
                pool = engine.Pool.__new__(engine.Pool)
                pool.rng = np.random.default_rng(1); pool.nominated = np.zeros(100, bool); pool.nominated[:5] = True
                member = {'Trades': np.zeros(100, bool), 'Healthcare': np.ones(100, bool)}
                pool.ids = lambda: np.arange(100)
                pool.score = lambda t, ix, parts: (np.arange(300, 400), np.zeros(100))
                pool.eligible = lambda t, k, ix, cdn: member[k][ix].copy()
                def relabel(t, k, ids, make): member[k][ids] = make
                pool._relabel = relabel
                log = pool.cat_recon(0, {'Trades': 30, 'Healthcare': 60})
                self.assertEqual(log['Trades'], (0, 30, 30)); self.assertEqual(log['Healthcare'], (100, 60, 60))
                self.assertTrue(member['Healthcare'][:5].all())          # nominees are never relabelled

    def test_nominee_round_call_is_the_lowest_nominee(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root); work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("pnp_all_test_engine", work / "sandbox/src/engine.py")
                engine = importlib.util.module_from_spec(spec); spec.loader.exec_module(engine)
                pool = engine.Pool.__new__(engine.Pool)
                pool.ids = lambda: np.arange(6); pool.created = np.arange(6)
                pool.score = lambda t, ix, parts=False: (np.array([1000, 950, 900, 820, 760, 500]), np.zeros(6))
                pool.eligible = lambda t, k, ix, cdn: np.array([True] * 5 + [False])
                pool.p = {}
                self.assertEqual(pool.predict(0, 'PNP', 3), 900)          # rank rule
                pool.p = {'pnp_all': True}
                self.assertEqual(pool.predict(0, 'PNP', 3), 760)          # IRCC invites every nominee
                self.assertEqual(pool.predict(0, 'CEC', 3), 900)          # other round types keep the rank rule

    def test_french_convert_flow_moves_non_nominees_up_and_keeps_totals(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root); work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("fr_convert_test_engine", work / "sandbox/src/engine.py")
                engine = importlib.util.module_from_spec(spec); spec.loader.exec_module(engine)
                pool = engine.Pool.__new__(engine.Pool)
                n = 8; base = np.array([300, 360, 380, 400, 420, 440, 500, 390]); bump = np.zeros(n, int)
                pool.alive = np.ones(n, bool); pool.ids = lambda: np.flatnonzero(pool.alive)
                pool.french = np.zeros(n, bool); pool.nominated = np.zeros(n, bool); pool.nominated[7] = True
                pool.incan = np.array([True, False] * 4)
                pool.score = lambda t, ix, parts=False: base[ix] + bump[ix]
                pool.nomination_gain = lambda ix: np.zeros(len(ix), int)
                class Lib:
                    def sample_score(self, cls, tgt, r): return tgt
                pool.lib = Lib(); pool.rng = np.random.default_rng(0)
                def tmpl(ix, cls, tm, t): pool.french[ix] = True
                def settle(t, ix, tgt): bump[ix] = tgt - base[ix]
                pool._tmpl, pool._settle = tmpl, settle
                pool.p = {'fr_convert': [1000, 350, 430, 50]}
                engine.Pool._fr_convert(pool, 10, 10)
                moved = np.flatnonzero(bump)
                self.assertEqual(set(moved), {1, 2, 3, 4})                     # 350-430, not the nominee at 390
                self.assertTrue((bump[moved] == 50).all() and pool.french[moved].all())
                self.assertEqual(int(pool.alive.sum()), n)                      # nobody added or removed
                pool.p = {}; bump[:] = 0; engine.Pool._fr_convert(pool, 10, 10)
                self.assertFalse(bump.any())                                    # off by default

    def test_pool_mix_file_covers_both_streams_and_the_pool(self):
        d = pd.read_csv(ROOT / "work/sandbox/data/noc_mix_pool_oct19.csv", dtype={"code": str})
        self.assertEqual(set(d.prog), {"CEC", "FSW"})
        self.assertGreater(d["T"].sum(), 220000)          # IRCC table, pool as of Oct 19 2026, without nominees
        self.assertTrue((d.band_lo % 50 == 0).all())


if __name__ == "__main__":
    unittest.main()
