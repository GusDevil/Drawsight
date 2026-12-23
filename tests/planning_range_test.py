"""95% planning ranges and score chances on the site: the margin rule and the exported fields."""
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

    def test_export_states_95_ranges_and_monotone_score_chances(self):
        with tempfile.TemporaryDirectory() as site:
            r = subprocess.run([sys.executable, str(WORK / "pipeline/export_site.py"), site], env={**os.environ, "EE_WORK": str(WORK)},
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            F = json.loads((Path(site) / "data/forecasts.json").read_text()); types = F["types"]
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


if __name__ == "__main__":
    unittest.main()
