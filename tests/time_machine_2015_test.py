import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from work.model_lab.pool_replay import ROOT, prepare_isolated_copy


def load(root, name):
    work = root / "work"
    spec = importlib.util.spec_from_file_location(f"tm2015_{name}", work / f"sandbox/src/{name}.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


class TimeMachine2015Tests(unittest.TestCase):
    def test_rule_points_follow_the_rules_in_force_on_each_date(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root)
            with patch.object(sys, "path", [str(root / "work/sandbox/src"), *sys.path]):
                E = load(root, "engine")
                pool = E.Pool.__new__(E.Pool)
                pool.offer = np.array([0, 50, 200]); pool.frb = np.array([25, 50, 0]); pool.sib = np.array([True, False, True])
                pool.cedu = np.array([30, 0, 15]); ix = np.arange(3)
                self.assertEqual(pool.rule_pts(E.day('2016-06-01'), ix).tolist(), [-25 - 15 - 30, 50 - 50, 200 - 15 - 15])
                self.assertEqual(pool.rule_pts(E.day('2018-06-01'), ix).tolist(), [-10, 50 - 20, 200])   # French 15/30 in 2017-20
                self.assertEqual(pool.rule_pts(E.day('2021-06-01'), ix).tolist(), [0, 50, 200])
                pool.ids = lambda: ix; pool.rule_change(E.MAR25)
                self.assertEqual(pool.offer.tolist(), [0, 0, 0])                                         # job-offer points removed

    def test_official_tables_map_to_engine_bands_and_keep_their_totals(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root)
            with patch.object(sys, "path", [str(root / "work/sandbox/src"), *sys.path]):
                run = load(root, "run")
                snaps = json.loads((ROOT / "work/sandbox/data/official_pool_2015_2021.json").read_text())["snapshots"]
                for s in snaps:
                    g = run.official_groups(s)
                    self.assertEqual(sum(n for _, n in g), s["total"], s["date"])
                    self.assertEqual(sorted(b for bs, _ in g for b in bs), list(range(run.E.NB)))       # every engine band, once
                jan16 = {tuple(b): n for b, n in run.official_groups(next(s for s in snaps if s["date"] == "2016-01-03"))}
                self.assertEqual(jan16[(3,)], 3125)                 # 400-409 printed -> engine 401-410
                self.assertEqual(jan16[(8, 9, 10, 11, 12)], 1613)   # 450-499 has no sub-bands: one group
                v = run.expand([([8, 9], 100), ([14], 7)], np.array([0] * 8 + [30, 10] + [0] * 5))
                self.assertEqual((v[8], v[9], v[14]), (75, 25, 7))

    def test_official_arrivals_use_irccs_yearly_counts(self):
        D = json.loads((ROOT / "work/sandbox/data/official_pool_2015_2021.json").read_text())
        self.assertEqual(D["eligible_profiles"]["2018"], 195670); self.assertEqual(D["eligible_profiles"]["2021"], 326257)
        self.assertEqual(D["french_profiles"]["2019"], 9356)
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root)
            with patch.object(sys, "path", [str(root / "work/sandbox/src"), *sys.path]):
                E = load(root, "engine"); run = load(root, "run")
                offer = {2017: (9173, 162409), 2018: (9694, 195670), 2019: (12841, 239115), 2020: (18091, 266658), 2021: (20927, 326257), 2023: (30751, 343875)}
                for y, (k, n) in offer.items():
                    self.assertAlmostEqual(E.Pool.AE_SHARE[y], k / n, delta=0.0006, msg=y)          # IRCC's profiles with job-offer points
                ita = pd.DataFrame({"EN_YEAR": ["2018", "2018"], "EN_ITA_SCORE": ["451-500", "601-1200"], "T": [100, 10]})
                rounds = pd.DataFrame({"date": pd.to_datetime(["2018-05-01"]), "itas": [220]})
                with patch.object(run, "open", create=True, new=lambda *a, **k: io.StringIO("")), \
                        patch.object(run.json, "load", return_value=D), patch.object(run.pd, "read_pickle", return_value=ita), \
                        patch.object(run.pd, "read_csv", return_value=rounds):
                    out = run.official_inflow()
                self.assertEqual(sorted(out), [str(y) for y in range(2015, 2022)])
                total, w, nom, fr = out["2018"]
                self.assertEqual(total, 195670); self.assertEqual(len(w), run.E.NB - 1); self.assertAlmostEqual(sum(w), 1.0)
                self.assertAlmostEqual(fr, 7180 / 195670); self.assertAlmostEqual(out["2017"][3], 2437 / (162409 * 209 / 365))
                self.assertIsNone(out["2015"][3]); self.assertEqual(out["2020"][2], 14209)     # nominee invitations, Year-End Report

    def test_round_page_tables_before_2022_reconcile_only_the_ranges_they_print(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root)
            with patch.object(sys, "path", [str(root / "work/sandbox/src"), *sys.path]):
                run = load(root, "run"); name = [b[0] for b in run.E.BANDS]
                old = pd.Series({"dd1": 317, "r451_600": 2596, "dd10": 1092, "dd11": 7829, "dd12": 5832, "dd13": 6423, "dd14": 6816,
                                 "dd15": 33594, "dd16": 19473, "dd17": 3298, "dd2": np.nan, "dd4": np.nan})
                g = run.round_table_groups(old)
                self.assertEqual(sorted(b for bs, _ in g for b in bs), list(range(run.E.NB)))      # every engine band, once
                self.assertIn(([name.index(c) for c in ("dd8", "dd7", "dd6", "dd5", "dd4", "dd2")], 2596.0), g)   # 451-600 as one range
                new = pd.Series({c: 10 for c in name}); self.assertEqual(len(run.round_table_groups(new)), run.E.NB)
                rounds = pd.DataFrame({"round": [92, 93], "date": pd.to_datetime(["2018-06-13", "2018-06-25"]), "asof": pd.NaT,
                                       "type": "General", "itas": 3750, "crs": [451, 442], **{c: 0 for c in name}})
                rt = pd.DataFrame({"round": [92, 93], "asof": pd.to_datetime(["2018-06-08", "2018-06-20"]), **{c: [5, 6] for c in name}})
                with patch.object(run.pd, "read_csv", side_effect=lambda f, **k: rt if "round_tables" in str(f) else rounds.copy()), \
                        patch.object(run, "open", create=True, new=lambda *a, **k: io.StringIO("")), \
                        patch.object(run.json, "load", return_value={"snapshots": []}):
                    plain = run.load_events("2018-01-01", "2018-12-31")
                    with_rt = run.load_events("2018-01-01", "2018-12-31", round_tables="pre2022_round_tables.csv")
                self.assertEqual([e[2] for e in plain], [None, None])                               # off by default
                self.assertEqual([len(e[2]) for e in with_rt], [run.E.NB, run.E.NB])                 # tables attached to their rounds

    def test_a_later_category_count_sets_that_categorys_arrival_rate(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root)
            with patch.object(sys, "path", [str(root / "work/sandbox/src"), *sys.path]):
                E = load(root, "engine")
                pool = E.Pool.__new__(E.Pool); pool.p = {'cat_learn': True}
                pool.rng = np.random.default_rng(1); pool.nominated = np.zeros(1000, bool)
                member = {'Trades': np.zeros(1000, bool), 'STEM': np.zeros(1000, bool)}
                member['Trades'][:100] = True; member['STEM'][100:400] = True
                pool.ids = lambda: np.arange(1000); pool.score = lambda t, ix, parts: (np.full(1000, 450), np.zeros(1000))
                pool.eligible = lambda t, k, ix, cdn: member[k][ix].copy()
                def relabel(t, k, ids, make): member[k][ids] = make
                pool._relabel = relabel
                pool.cat_recon(0, {'Trades': 100, 'STEM': 300})
                self.assertEqual(pool.cat_mult, {})                       # the first count only sets the level
                member['Trades'][:50] = False                              # trades arrivals came in at half the needed rate
                pool.cat_recon(1, {'Trades': 100, 'STEM': 100})            # STEM: 300 held vs 100 counted -> clipped to 1/3
                self.assertEqual(pool.cat_mult, {'Trades': 2.0, 'STEM': 1 / 3})
                self.assertEqual(int(member['Trades'].sum()), 100)         # and the count itself is still met
                pool.p = {}; pool.cat_mult = {}; pool.cat_recon(2, {'Trades': 300})
                self.assertEqual(pool.cat_mult, {})                       # off by default

    def test_french_converters_can_be_drawn_from_abroad_only(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root)
            with patch.object(sys, "path", [str(root / "work/sandbox/src"), *sys.path]):
                E = load(root, "engine")
                pool = E.Pool.__new__(E.Pool); n = 200; pool.ids = lambda: np.arange(n); pool.rng = np.random.default_rng(3)
                pool.french = np.zeros(n, bool); pool.nominated = np.zeros(n, bool); pool.incan = np.arange(n) < 150; pool.noc = np.zeros(n, int)
                pool.catmask = {('Healthcare', '2026'): np.array([False])}
                pool.score = lambda t, ix: np.full(len(ix), 400); pool.nomination_gain = lambda ix: np.zeros(len(ix))
                got = []; pool._tmpl = lambda ix, cls, tm, t: got.append((cls, ix.copy())); pool._settle = lambda t, ix, target: None
                pool.lib = type('L', (), {'sample_score': staticmethod(lambda cls, x, r: x)})()
                pool.p = {'fr_convert': [10, 350, 430, 50], 'fr_convert_in': 0.0}
                pool._fr_convert(E.day('2026-12-01'), 3)
                self.assertTrue(got and all(cls == 'ab_fr' for cls, _ in got))       # only candidates abroad add French
                pool.p['fr_convert_in'] = 1.0; got.clear(); pool._fr_convert(E.day('2026-12-01'), 30)
                self.assertIn('in_fr', [cls for cls, _ in got])                         # default: both streams, the draw as before

    def test_oct19_count_sets_arrival_rates_from_the_models_own_count(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root)
            with patch.object(sys, "path", [str(root / "work/sandbox/src"), *sys.path]):
                E = load(root, "engine")
                pool = E.Pool.__new__(E.Pool); pool.ids = lambda: np.arange(12)
                # blocks 0-3 CEC (in Canada, 1+ year), 4-9 abroad, 10-11 nominees (not counted); occupation 0 = trades, 1 = STEM, 2 = other
                pool.noc = np.array([0, 2, 2, 2, 1, 1, 1, 2, 2, 2, 0, 0]); pool.nominated = np.zeros(12, bool); pool.nominated[[10, 11]] = True
                pool.incan = np.arange(12) < 4; pool.score = lambda t, ix, parts: (np.full(len(ix), 450), np.ones(len(ix)))
                pool.nomination_gain = lambda ix: np.zeros(len(ix))
                pool.catmask = {('Trades', '2026'): np.array([True, False, False]), ('STEM', '2026'): np.array([False, True, False])}
                T = {'edges': [0, 2001], 'ranges': [{'CEC': {'n': 8}, 'FSW': {'n': 2}}]}   # IRCC: 8 CEC, 2 abroad
                pool._occ_learn({'Trades': 4, 'STEM': 3}, T, 0)
                # trades: 1/4 of CEC x 8 + 0 abroad = 2 held vs 4 -> x2; STEM: 0 of CEC + 3/6 of abroad x 2 = 1 vs 3 -> x3
                self.assertEqual(pool.cat_mult, {'Trades': 2.0, 'STEM': 3.0})
                pool._occ_learn({'STEM': 30}, T, 0)
                self.assertEqual(pool.cat_mult['STEM'], 9.0)              # a second count compounds; each step capped at x3
                pool.noc[7] = 0; T2 = {'edges': [0, 2001], 'ranges': [{'CEC': {'n': 8}, 'FSW': {'n': 12}}]}
                pool.cat_mult = {}; pool._occ_learn({'Trades': [4, 6]}, T2, 0)   # per stream [CEC, abroad]: CEC 1/4 x 8 = 2 vs 4; abroad 1/6 x 12 = 2 vs 6
                self.assertEqual(pool.cat_mult, {('Trades', 'in'): 2.0, ('Trades', 'ab'): 3.0})


if __name__ == "__main__":
    unittest.main()
