import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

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


if __name__ == "__main__":
    unittest.main()
