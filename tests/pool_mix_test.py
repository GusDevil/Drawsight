import importlib.util
import json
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

    def test_arrival_category_weights_scale_each_list_and_keep_the_mix_normalized(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root); work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("pool_mix_test_engine_w", work / "sandbox/src/engine.py")
                engine = importlib.util.module_from_spec(spec); spec.loader.exec_module(engine)
                codes = ['7511', '3413', '9999']; code_i = {c: i for i, c in enumerate(codes)}
                base = {'in': np.array([0.2, 0.3, 0.5]), 'ab': np.array([0.1, 0.1, 0.8])}
                lists = {'Transport': ({'7511'}, False, 6), 'Healthcare': ({'3413', '0000'}, False, 6)}
                got = engine.cat_weighted(base, codes, code_i, {'Transport': 4.0, 'Healthcare': 0.5}, lists)
                for cls, w in base.items():
                    v = w * np.array([4.0, 0.5, 1.0]); np.testing.assert_allclose(got[cls], v / v.sum())
                self.assertIs(engine.cat_weighted(base, codes, code_i, None, lists), base)     # no weights: the mix is unchanged
                years = {'2023': 1, '2024': 2}
                self.assertEqual([engine.weights_year(years, y) for y in ('2016', '2023', '2024', '2026')], ['2023', '2023', '2024', '2024'])

    def test_arrival_weights_challenger_points_at_sourced_weights(self):
        ch = json.loads((ROOT / "work/sandbox/data/config_challengers.json").read_text())["challengers"]["arrival_w_yr"]
        self.assertEqual(ch, {"arrival_cat_w": "/home/claude/work/sandbox/data/arrival_cat_weights.json"})
        w = json.loads((ROOT / "work/sandbox/data/arrival_cat_weights.json").read_text())
        self.assertEqual(sorted(w["weights"]), ["2023", "2024"])
        for y, src in w["sources"].items():
            self.assertIn("canada.ca", src["url"]); self.assertEqual(set(w["weights"][y]), {"Healthcare", "STEM", "Trades", "Transport", "Agriculture"})
        for cfg in ("config_AF9", "config_BF9", "config_corner_worst9", "config_corner_best9"):   # off in every standing setup
            self.assertNotIn("arrival_cat_w", json.loads((ROOT / f"work/sandbox/data/{cfg}.json").read_text()))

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


    def test_nov3_factor_takes_work_experience_or_a_high_wage_offer_not_both(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root); work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("lmi_rule_test_engine", work / "sandbox/src/engine.py")
                engine = importlib.util.module_from_spec(spec); spec.loader.exec_module(engine)
                pool = engine.Pool.__new__(engine.Pool)
                # in Canada 1 yr listed 40 / same with a 70 offer / abroad offer 100 / abroad not listed / under 1 yr with offer / 5 yrs listed 70
                pool.incan = np.array([True, True, False, False, True, True]); pool.sp = np.zeros(6, bool); pool.nolm = np.zeros(6, bool)
                pool.tier = np.array([40, 70, 0]); pool.noc = np.array([0, 0, 1, 2, 1, 1])
                pool.offer = np.array([0, 70, 100, 0, 100, 0]); cdn = np.array([1, 1, 0, 0, 0, 5]); ix = np.arange(6)
                pool.p = {'lmi_rule': 'official'}
                self.assertEqual(pool.lmi_bonus(ix, cdn).tolist(), [40, 40, 100, 0, 100, 70])   # offer adds nothing over 1 yr + 40; max 80 + 70 = 150
                pool.p = {}
                self.assertEqual(pool.lmi_bonus(ix, cdn).tolist(), [40, 110, 100, 0, 100, 70])  # old rule: offer added on top

    def test_newcomer_occupation_is_drawn_at_the_score_before_the_nov3_points(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root); work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("arrival_base_test_engine", work / "sandbox/src/engine.py")
                engine = importlib.util.module_from_spec(spec); spec.loader.exec_module(engine)
                pool = engine.Pool.__new__(engine.Pool); n = 30000
                pool.p, pool.rng = {}, np.random.default_rng(1)
                pool.tier = np.array([0, 70]); pool.noc = np.zeros(n, int)
                pool.inflow_pre = np.ones(engine.NB) * (engine.BHI - engine.BLO + 1)      # flat: one arrival per point everywhere
                pool.class_probs = lambda x: np.ones((len(x), 4))
                pool.cdn_years = lambda t, ix: np.where(ix < n // 2, 1, 0)                # second half: no Canadian work, no points
                # before the points, the 70-point occupation is half the mix below 450 and absent above
                pool.pick_noc = lambda inc, x, t, fr: ((np.asarray(x) < 450) & (pool.rng.random(len(x)) < 0.5)).astype(int)
                pool._noc_before_points(np.arange(n), 'in', np.full(n, 500), engine.NOV3)
                got = pool.noc[: n // 2].mean()
                self.assertAlmostEqual(got, 0.5 / 1.5, delta=0.015)   # P(70-point occupation | 500) = f(430) * 0.5 / (f(430) * 0.5 + f(500) * 1)
                self.assertEqual(pool.noc[n // 2:].sum(), 0)          # no Canadian work: the draw at 500 stands

if __name__ == "__main__":
    unittest.main()
