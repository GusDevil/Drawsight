"""The category-eligibility check: IRCC's figures, the recorder (reads the pool only) and the scoring in pipeline/pool_fit.py."""
import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from work.pipeline import pool_fit

WORK = Path(__file__).resolve().parents[1] / "work"
ITAS = json.loads((WORK / "pipeline/ircc_category_itas.json").read_text())


class FakePool:
    cats = ["Healthcare", "STEM", "Physicians"]

    def __init__(self):
        self._inv = np.array([0, 1, 2, 3])
        self.nominated = np.array([False, False, False, True])   # 3 was a PNP invitation
        self.hc = np.array([True, False, True, True]); self.stem = np.array([True, True, False, False]); self.fr = np.array([False, False, True, False])

    def score(self, d, ix, parts=False):
        return np.full(len(ix), 480), np.ones(len(ix), int)

    def eligible(self, d, kind, ix, cdn):
        return {"Healthcare": self.hc, "STEM": self.stem, "French": self.fr}.get(kind, np.zeros(4, bool))[ix]


class CategorySharesTests(unittest.TestCase):
    def test_ircc_figures_add_up_and_name_their_source(self):
        self.assertTrue(ITAS["source"]["url"].startswith("https://www.canada.ca/"))
        self.assertIn("All values exclude Provincial Nominee Program ITAs.", ITAS["source"]["quotes"])
        for year, row in ITAS["itas"].items():
            counts = [v for k, v in row.items() if k != "Total" and v is not None]
            self.assertLessEqual(row["Total"], sum(counts), year)    # a candidate can count in several categories
            self.assertGreaterEqual(row["Total"], max(counts), year)

    def test_ircc_2025_other_round_shares(self):
        rounds = pd.read_csv(WORK / "ee_model/data/ircc_rounds.csv", parse_dates=["date"])
        replay = {"2025": dict(first="2025-01-08", last="2025-12-17", rounds={"CEC": dict(n=10, union=1, eligible={"Healthcare": 1})})}
        got = pool_fit.category_shares([replay], ITAS["itas"], rounds)["2025"]
        # healthcare: (19,200 - 14,500 invited in healthcare rounds) / (103,100 non-PNP - 14,500), the 5.3% IRCC spill-over
        self.assertAlmostEqual(got["other_rounds"]["Healthcare"]["ircc"], 0.053, places=3)
        self.assertAlmostEqual(got["other_rounds"]["French"]["ircc"], 0.049, places=3)
        self.assertAlmostEqual(got["union"]["ircc"], 73586 / 103100, places=4)
        self.assertNotIn("Transport", got["other_rounds"])          # not a category in 2025
        self.assertFalse(got["partial"])

    def test_scoring_counts_other_rounds_only_and_flags_a_partial_year(self):
        rounds = pd.DataFrame(dict(date=pd.to_datetime(["2025-05-01", "2025-06-01", "2025-07-01"]), type=["CEC", "Healthcare", "PNP"], itas=[900, 100, 50]))
        itas = {"2025": {"Healthcare": 190, "French": None, "Total": 190}}
        rep = {"2025": dict(first="2025-04-14", last="2025-12-17", rounds={
            "CEC": dict(n=900, union=90, eligible={"Healthcare": 90}), "Healthcare": dict(n=100, union=100, eligible={"Healthcare": 100}),
            "PNP": dict(n=0, union=0, eligible={})})}
        got = pool_fit.category_shares([rep, rep], itas, rounds)["2025"]
        self.assertEqual(got["other_rounds"]["Healthcare"], dict(sim=0.1, ircc=0.1, ratio=1.0))   # 90 of the 900 CEC invitations
        self.assertEqual(got["union"], dict(sim=0.19, ircc=0.19))
        self.assertTrue(got["partial"]); self.assertEqual(got["invitations"], 1000)
        self.assertEqual(pool_fit.category_shares([rep, {}], itas, rounds), {})   # every replay must cover the year

    def test_recorder_counts_like_ircc_and_leaves_the_pool_alone(self):
        fake = {"engine": types.SimpleNamespace(D0=pd.Timestamp("2024-01-01")),
                "tables": types.SimpleNamespace(cat_sets=lambda dt: {"Healthcare": 0, "STEM": 0, "Agriculture": 0})}
        with patch.dict(sys.modules, fake):
            spec = importlib.util.spec_from_file_location("catshare_under_test", WORK / "sandbox/src/catshare.py")
            catshare = importlib.util.module_from_spec(spec); spec.loader.exec_module(catshare)
        shares, hook = catshare.recorder()
        P = FakePool(); before = {k: v.copy() for k, v in vars(P).items()}
        hook(P, 500, dict(kind="CEC"))   # day 500 = 2025-05-15
        got = shares["2025"]["rounds"]["CEC"]
        self.assertEqual(got, dict(n=3, union=3, eligible={"Healthcare": 2, "STEM": 2, "French": 1}))   # the PNP invitation is left out
        self.assertEqual(shares["2025"]["first"], "2025-05-15")
        for k, v in vars(P).items():
            np.testing.assert_array_equal(v, before[k])


if __name__ == "__main__":
    unittest.main()
