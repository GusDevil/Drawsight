"""work/PROVENANCE.md must list every live simulation setting, every simulation input file and every main-model setting, and
the checks it reports must still hold."""
import ast
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"


def listed():
    return set(re.findall(r"^\| `([^`]+)`", (WORK / "PROVENANCE.md").read_text(), re.M))


def assigned(path, name):
    """keys of `name = dict(...)` or the strings of `name = (...)` in a source file, without importing it"""
    for node in ast.walk(ast.parse(Path(path).read_text())):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            if isinstance(node.value, ast.Call):
                return {k.arg for k in node.value.keywords}
            return set(ast.literal_eval(node.value))
    raise AssertionError(f"{name} not found in {path}")


class ProvenanceTests(unittest.TestCase):
    def test_every_live_setting_is_listed(self):
        keys = assigned(WORK / "sandbox/src/final_bt.py", "FINAL") | assigned(WORK / "sandbox/src/run.py", "PRM")
        for config in ("config_AF9", "config_BF9", "config_corner_worst9", "config_corner_best9"):
            keys |= set(json.loads((WORK / f"sandbox/data/{config}.json").read_text()))
        self.assertEqual(sorted(keys - listed()), [])

    def test_corners_are_their_base_setup_plus_corner_settings(self):
        load = lambda name: json.loads((WORK / f"sandbox/data/{name}.json").read_text())
        corner = {"phys_new_factor", "hc_shift", "phys_relabel", "learn_inflow_post", "lmi_rule", "arrival_base"}
        for name, base in (("config_corner_worst9", "config_BF9"), ("config_corner_best9", "config_AF9")):
            with self.subTest(name=name):
                strip = lambda d: {k: v for k, v in d.items() if k not in corner}
                self.assertEqual(strip(load(name)), strip(load(base)))

    def test_every_simulation_input_and_main_model_input_is_listed(self):
        inputs = assigned(WORK / "pipeline/adaptive_simulation.py", "INPUTS")
        files = {p for p in inputs if not p.endswith(".py") or p.startswith(("hw/", "recon/"))}   # data, lists and the CRS grid
        files |= {"ee_model/live/hc_rule_effect.json", "ee_model/live/err90.json", "ee_model/live/config.json"}
        self.assertEqual(sorted(files - listed()), [])

    def test_every_main_model_setting_is_listed(self):
        config = json.loads((WORK / "ee_model/live/config.json").read_text())
        self.assertEqual(sorted(set(config) - listed()), [])

    def test_healthcare_invitee_bands_rebuild_from_ircc_rounds(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp); (temp / "ee_model/data").mkdir(parents=True); (temp / "recon").mkdir()
            rounds = pd.read_csv(WORK / "ee_model/data/ircc_rounds.csv")
            rounds[pd.to_datetime(rounds.date) <= "2026-11-30"].to_csv(temp / "ee_model/data/ircc_rounds.csv", index=False)
            subprocess.run([sys.executable, str(WORK / "recon/hc_invitee_bands.py")], cwd=temp, check=True, capture_output=True)
            self.assertEqual(json.loads((temp / "recon/hc_invitee_bands.json").read_text()),
                             json.loads((WORK / "recon/hc_invitee_bands.json").read_text()))

    def test_tie_break_lags_match_ircc_feed(self):
        # IRCC rounds feed (canada.ca ee_rounds_123_en.json), field drawCutOff, read Dec 23 2026: healthcare rounds May 2025 - Sep 2026
        feed = [("2025-05-02", "2024-07-21"), ("2025-06-04", "2025-03-31"), ("2025-07-22", "2025-03-13"), ("2025-08-19", "2025-04-23"),
                ("2025-10-15", "2025-05-12"), ("2025-11-14", "2024-12-02"), ("2025-12-11", "2025-11-26"), ("2026-02-20", "2025-12-09"),
                ("2026-06-25", "2026-05-21"), ("2026-09-04", "2026-05-26")]
        rounds = pd.read_csv(WORK / "ee_model/data/ircc_rounds.csv")
        healthcare = rounds[(rounds.type == "Healthcare") & (rounds.date >= "2025-05-01") & (rounds.date <= "2026-09-30")]
        self.assertEqual([d for d, _ in feed], healthcare.date.tolist())
        lags = [(date.fromisoformat(r) - date.fromisoformat(t)).days for r, t in feed]
        self.assertEqual(lags, json.loads((WORK / "ee_model/live/config.json").read_text())["hc_tiebreak_lag_days"])

    def test_oct19_targets_use_the_official_lists(self):
        spec = importlib.util.spec_from_file_location("make_occ_targets", WORK / "sandbox/src/make_occ_targets.py")
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        lists = json.loads((WORK / "sandbox/data/category_lists_official.json").read_text())["lists"]
        codes = lambda key: str(lists[key]["noc2021"]).split()
        self.assertTrue(all(module.category(c) == "PHYS" for c in codes("PHYS")))
        self.assertTrue(all(module.category(c) == "HC" for c in set(codes("HC_2026")) - set(codes("PHYS"))))
        self.assertTrue(all(module.category(c) == "TRADES" for c in codes("TRADES_2026")))
        self.assertEqual(module.category("33109"), "OTHER")      # not on IRCC's 2026 healthcare list
        table = os.environ.get("DRAWSIGHT_RTS43447_XLSX")      # IRCC's table is not public: rebuilt only where it is available
        if table and Path(table).exists():
            with tempfile.TemporaryDirectory() as temp:
                out = Path(temp) / "targets.json"
                subprocess.run([sys.executable, str(WORK / "sandbox/src/make_occ_targets.py"), table, str(out)], check=True)
                self.assertEqual(json.loads(out.read_text()), json.loads((WORK / "sandbox/data/occ_targets_oct19_cat2.json").read_text()))

    def test_schedule_sizes_come_from_ircc_rounds(self):
        import types
        from unittest import mock
        import runpy
        engine = types.ModuleType("engine"); engine.day = lambda value: value
        with mock.patch.dict(sys.modules, {"engine": engine, "run": types.ModuleType("run")}), mock.patch.object(sys, "path", sys.path.copy()):
            recent = runpy.run_path(str(WORK / "sandbox/src/forecast.py"))["recent_sizes"]
        rounds = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-21", "2026-02-10", "2026-03-02", "2026-03-03", "2026-03-17", "2025-01-01"]),
                               "type": ["French", "French", "French", "French", "CEC", "CEC", "CEC"],
                               "itas": [4000, 5000, 6000, 5000, 2000, 3000, 9000]})
        self.assertEqual(recent(rounds, rounds.date.max()), (20, 5000, 2500))   # the Jan 2025 CEC round is outside the 12 months


if __name__ == "__main__":
    unittest.main()
