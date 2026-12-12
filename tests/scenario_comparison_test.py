import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from work.model_lab.scenario_comparison import compare, load_scenario
from work.model_lab.simulation_ensemble import PROXIES


class ScenarioComparisonTests(unittest.TestCase):
    def create_scenario(self, folder, count, seed=7, as_of="2026-12-12", history="a"):
        folder.mkdir()
        report = {"seed": seed, "as_of": as_of, "points_policy": "scenario",
                  "pool_total": count, "bands": {"0-500": count, "501-1200": 0}}
        manifest = {"seed": seed, "end": as_of, "points_policy": "scenario",
                    "input_sha256": {"ee_model/data/ircc_rounds.csv": history}}
        (folder / f"reconstruction_seed_{seed}.json").write_text(json.dumps(report))
        (folder / f"manifest_seed_{seed}.json").write_text(json.dumps(manifest))
        rows = [{"crs_estimate": 400, **{key: key == "cec_proxy" for key in PROXIES}}
                for _ in range(count)]
        pd.DataFrame(rows).to_csv(folder / f"synthetic_pool_{as_of}_seed_{seed}.csv.gz", index=False)
        return folder

    def test_paired_scenario_differences(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            a = load_scenario(self.create_scenario(root / "a", 2))
            b = load_scenario(self.create_scenario(root / "b", 3))
            report = compare({"a": a, "b": b}, "a")
            self.assertEqual(report["paired_seeds"], [7])
            self.assertEqual(report["scenarios"]["b"]["metrics"]["pool_total"]["paired_mean_difference_from_baseline"], 1)
            self.assertEqual(report["scenarios"]["b"]["metrics"]["proxy:cec_proxy"]["paired_differences"]["7"], 1)
            self.assertIn("not observed", report["limitations"][0])

    def test_rejects_mismatched_history_and_tampered_bands(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            a = load_scenario(self.create_scenario(root / "a", 2))
            folder = self.create_scenario(root / "b", 3, history="b")
            b = load_scenario(folder)
            with self.assertRaisesRegex(ValueError, "different horizon or round history"):
                compare({"a": a, "b": b}, "a")
            path = folder / "reconstruction_seed_7.json"
            data = json.loads(path.read_text())
            data["bands"]["0-500"] = 2
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "band mismatch"):
                load_scenario(folder)


if __name__ == "__main__":
    unittest.main()
