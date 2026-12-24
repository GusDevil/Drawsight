"""Coherence check: the replay's whole-point counts (forecast.py counts_near) and the scoring in pipeline/coherence.py."""
import json
import math
import runpy
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from work.pipeline import coherence as COH

ROOT = Path(__file__).resolve().parents[1]


def forecast_module():
    engine = types.ModuleType("engine"); engine.day = lambda value: value
    with mock.patch.dict(sys.modules, {"engine": engine, "run": types.ModuleType("run")}), mock.patch.object(sys, "path", sys.path.copy()):
        return runpy.run_path(str(ROOT / "work/sandbox/src/forecast.py"))


class CountsNear(unittest.TestCase):
    def test_counts_at_or_above_each_point_around_the_cutoffs(self):
        m = forecast_module()
        scores = np.array([500, 500, 499, 497, 490])
        bs = m["cutoffs_for_scores"](scores, [2, 4])            # {'2': 500, '4': 497}
        c = m["counts_near"](scores, bs, w=2)
        self.assertEqual(c["lo"], 495)
        self.assertEqual(c["n"], [4, 4, 4, 3, 3, 2, 0, 0])   # scores 495 .. 502
        self.assertIsNone(m["counts_near"](np.array([]), bs))


class CountAt(unittest.TestCase):
    entry = {"by_size": {"2": 500, "4": 497}, "n_eligible": 5, "counts": {"lo": 495, "n": [4, 4, 4, 3, 3, 2, 0, 0]}}

    def test_whole_point_and_between_points(self):
        n, band, approx = COH.count_at(self.entry, 499)
        self.assertEqual((n, band, approx), (3, 1, False))   # 3 at or above 499; 1 candidate exactly at 499
        n, _, _ = COH.count_at(self.entry, 499.5)
        self.assertAlmostEqual(n, 2.5)

    def test_falls_back_to_the_log_size_curve(self):
        n, _, approx = COH.count_at({"by_size": {"1000": 520, "2000": 510}}, 515)
        self.assertTrue(approx)
        self.assertAlmostEqual(n, math.sqrt(2) * 1000)

    def test_curve_count_never_exceeds_the_eligible_pool(self):
        n, _, _ = COH.count_at({"by_size": {"100": 520, "200": 510}, "n_eligible": 250}, 400)
        self.assertEqual(n, 250)


class Check(unittest.TestCase):
    def test_gap_is_zero_where_the_published_cutoff_is_the_simulations_own(self):
        with tempfile.TemporaryDirectory() as sb:
            scores = np.arange(400, 600)                         # one candidate per point
            hc = {str(z): {"cutoff": int(np.sort(scores)[-z])} for z in (50, 100)}
            m = forecast_module()
            hc["counts"] = m["counts_near"](scores, {k: v["cutoff"] for k, v in hc.items()})
            other = {"2027-01-05_CEC": {"kind": "CEC", "by_size": {"50": 550, "100": 500}, "n_eligible": 200,
                                         "counts": m["counts_near"](scores, {"50": 550, "100": 500})}}
            for k in ("A", "B", "worst", "best"):
                for s in (7,):
                    for p in ("0", "0.17"):
                        for c in ("cec", "nocec"):
                            Path(f"{sb}/{k}_s{s}_p{p}_{c}.json").write_text(json.dumps({"by_date": {"2027-01-07": hc}, "other": other}))
            sc = {"dates": ["2027-01-07"], "pcf": {"2027-01-07": 0.5},
                  "final": {"2027-01-07": {"by_size": {"100": 501.0, "50": 551.0}, "cut3500_worst": 600, "cut3500_best": 450}}}
            fc = {"CEC": {"next": {"date": "2027-01-05", "typical_size": 100, "rows": [{"size": 100, "cutoff": 501}, {"size": 50, "cutoff": 551}]}},
                  "PNP": {"next": {"date": "2027-01-04", "rows": [{"size": 500, "cutoff": 700}]}}}
            out = COH.check(fc, sc, {"A": "A", "B": "B", "worst": "worst", "best": "best", "seeds": [7]}, sb)
        by = {(r["type"], r["size"], r["what"]): r for r in out["rows"]}
        self.assertEqual(by[("Healthcare", 100, "published")]["gap"], 0)     # 501 published = 500 simulated + 1 bias
        self.assertEqual(by[("Healthcare", 50, "published")]["gap"], 0)
        self.assertEqual(by[("CEC", 100, "published")]["gap"], 0)
        self.assertTrue(by[("CEC", 100, "published")]["headline"])
        self.assertFalse(by[("CEC", 50, "published")]["headline"])
        self.assertIn("PNP", out["missing"])                                # no simulated nominee pool in these files
        self.assertFalse(by[("Healthcare", 100, "published")]["approx"])


if __name__ == "__main__":
    unittest.main()
