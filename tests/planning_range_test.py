"""95% planning ranges and score chances on the site: the margin rule and the exported fields."""
import datetime
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

WORK = Path(__file__).resolve().parents[1] / "work"
sys.path.insert(0, str(WORK / "pipeline"))
import generated_methods as GM


class PlanningRangeTest(unittest.TestCase):
    def test_aci_at_95_is_wider_and_falls_back_to_the_largest_miss(self):
        rng = random.Random(3); e = [abs(rng.gauss(0, 5)) for _ in range(40)]
        self.assertEqual(GM.aci80(e), GM.aci(e, 0.8))
        self.assertGreaterEqual(GM.aci(e, 0.95), GM.aci(e, 0.8))
        self.assertEqual(GM.aci(e[:18], 0.95), max(e[:18]))      # under 19 misses the 95% rank does not exist

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as site:
            r = subprocess.run([sys.executable, str(WORK / "pipeline/export_site.py"), site], env={**os.environ, "EE_WORK": str(WORK)},
                               capture_output=True, text=True)
            cls.export_error = None if r.returncode == 0 else r.stderr
            cls.data = {n: json.loads((Path(site) / f"data/{n}.json").read_text()) for n in ("forecasts", "week", "pool")} if r.returncode == 0 else {}

    def test_export_states_95_ranges_and_monotone_score_chances(self):
        self.assertIsNone(self.export_error, self.export_error)
        F = self.data["forecasts"]; types = F["types"]
        for tp, v in types.items():   # a next-round date is never a day already gone (none at all beats a made-up one)
            d = (v.get("next") or {}).get("date")
            if d: self.assertGreaterEqual(d, F["made_at"][:10], tp)
        checked = 0
        for tp, v in types.items():
            n = v.get("next") or {}
            if not n.get("rows") or "range95" not in n: continue
            checked += 1
            for row in n["rows"]:
                self.assertLessEqual(row["low95"], row["low"]); self.assertGreaterEqual(row["high95"], row["high"])
            sc = n["score_chance"]; p = sc["p"]
            self.assertEqual(len(p), len(sc["scores"]))
            self.assertTrue(all(0 < x < 1 for x in p), tp)
            self.assertEqual(p, sorted(p), tp)
            self.assertIn("95%", n["range95"]["basis"]); self.assertTrue(n["miss_units"])
        # the simulation's burn-in calls (its replays start Apr 13 2025) stay out of the tail: CEC's own misses count from Jul 1 2025
        rows = json.loads((WORK / "pipeline/category_tests.json").read_text())["types"]["CEC"]["rows"]
        sim_after = [r for r in rows if isinstance(r.get("simulation"), (int, float)) and r["date"] >= "2025-07-01"]
        if types["CEC"].get("method_id") == "simulation" and len(sim_after) >= 19:
            self.assertEqual(types["CEC"]["next"]["range95"]["n"], len(sim_after))
        self.assertGreaterEqual(checked, 5)

    def test_stated_ranges_hold_their_share_of_past_misses(self):
        # chances come from past misses scaled to the 80% range: at least 80% of them at or inside it (the smallest such scale), and at
        # least 95% at or inside the 95% planning range (stats audit Dec 23: 84-90% and 98-100% before)
        self.assertIsNone(self.export_error, self.export_error)
        for tp, v in self.data["forecasts"]["types"].items():
            n = v.get("next") or {}
            if not n.get("miss_units") or "range95" not in n: continue
            a = [abs(u) for u in n["miss_units"]]; r = n["range95"]["ratio"]; share = lambda f: sum(map(f, a)) / len(a)
            self.assertGreaterEqual(share(lambda x: x <= 1 + 1e-9), 0.8, tp); self.assertLess(share(lambda x: x < 1 - 1e-3), 0.8, tp)
            self.assertGreaterEqual(share(lambda x: x <= r + 0.006), 0.95, tp); self.assertLess(share(lambda x: x < r - 0.006), 0.95, tp)

    def test_one_window_for_simulation_misses(self):
        CT = json.loads((WORK / "pipeline/category_tests.json").read_text())
        for tp, v in CT["types"].items():   # the 80% tests leave out the replays' burn-in, like the 95% tails
            self.assertFalse([r["round"] for r in v["rows"] if isinstance(r.get("simulation"), (int, float)) and r["date"] < CT["sim_from"]], tp)

    def test_week_values_keep_their_date_and_one_healthcare_chance(self):
        self.assertIsNone(self.export_error, self.export_error)
        W, H = self.data["week"], self.data["forecasts"]["healthcare"]
        by_week = {b["date"]: b for b in H.get("by_week") or []}
        weeks = [w for w in (W["this_week"], W["next_week"]) if w]
        for w in weeks:
            for e in w["expected"]:
                f = e.get("forecast") or {}
                if f.get("values_for"): self.assertNotEqual(f["values_for"], f["date"], e["type"])
                if e["type"] == "Healthcare" and f.get("rows") and not f.get("values_for") and f["date"] in by_week:
                    row = next((r for r in f["rows"] if r["size"] == 3500), None)   # the scenario dated that week, not a later one
                    if row: self.assertAlmostEqual(row["cutoff"], by_week[f["date"]]["cut3500"], places=1)
        # the forecasts table's chance the next healthcare round falls in a week is the week pages' chain
        pw = H.get("p_round_in_week") or {}; keys = [k for k in pw if k != "later"]; surv = 1.0
        shown = {w["monday"]: e["p_now"] for w in weeks for e in w["expected"] if e["type"] == "Healthcare"}
        checked = 0
        for k in keys:
            d = datetime.date.fromisoformat(k); mon = str(d - datetime.timedelta(days=d.weekday()))
            if mon not in shown: break   # later weeks: the healthcare model's own chances
            self.assertAlmostEqual(pw[k], round(surv * shown[mon], 3), places=3); surv *= 1 - shown[mon]; checked += 1
        self.assertGreaterEqual(checked, 1 if shown and keys else 0)

    def test_pool_fit_rows_name_irccs_snapshot_date(self):
        self.assertIsNone(self.export_error, self.export_error)
        fit = self.data["pool"].get("fit") or {}
        for r in fit.get("rows", []): self.assertLessEqual(r["asof"], r["date"])


if __name__ == "__main__":
    unittest.main()
