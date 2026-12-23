import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from work.pipeline.scoring_comparability import comparable_forecasts, recent_source_bias


ROOT = Path(__file__).resolve().parents[1]


class ComparableForecastTests(unittest.TestCase):
    def test_only_exact_or_size_independent_unconditional_calls_are_comparable(self):
        rows = pd.DataFrame([
            {"size": 6000, "size_used": "6000.0", "scenario": None},
            {"size": 6000, "size_used": "any", "scenario": ""},
            {"size": 6000, "size_used": "5000", "scenario": None},
            {"size": 6000, "size_used": "6000", "scenario": "cec_first"},
            {"size": 6000, "size_used": None, "scenario": None},
        ])
        self.assertEqual(comparable_forecasts(rows).index.tolist(), [0, 1])

    def test_missing_comparison_columns_fail_explicitly(self):
        with self.assertRaisesRegex(ValueError, "missing comparison fields"):
            comparable_forecasts(pd.DataFrame([{"size": 1000}]))

    def test_bias_uses_only_same_source_comparable_rounds(self):
        rows = pd.DataFrame([
            {"round": 1, "type": "CEC", "source": "next_round", "error": 2, "size": 1000, "size_used": "1000", "scenario": ""},
            {"round": 2, "type": "CEC", "source": "next_round", "error": 4, "size": 1000, "size_used": "any", "scenario": ""},
            {"round": 3, "type": "CEC", "source": "next_round", "error": 6, "size": 1000, "size_used": "1000", "scenario": ""},
            {"round": 4, "type": "CEC", "source": "other", "error": 50, "size": 1000, "size_used": "1000", "scenario": ""},
            {"round": 5, "type": "CEC", "source": "next_round", "error": 50, "size": 2000, "size_used": "1000", "scenario": ""},
        ])
        self.assertEqual(recent_source_bias(rows, "CEC", "next_round"), 4)
        self.assertIsNone(recent_source_bias(rows, "CEC", "other"))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            recent_source_bias(pd.concat([rows, rows.iloc[[0]]]), "CEC", "next_round")

    def test_calibration_excludes_mismatched_and_hindsight_forecasts(self):
        with tempfile.TemporaryDirectory() as temp:
            live = Path(temp) / "ee_model/live"
            live.mkdir(parents=True)
            (live / "accuracy_all.csv").write_text(
                "round,type,source,size,size_used,scenario,actual,error,low,high,level\n"
                "1,Healthcare,hc_model,1000,1000,,500,2,490,510,0.8\n"
                "2,Healthcare,hc_model,2000,1000,,500,30,490,510,0.8\n"
                "3,Healthcare,hc_model,1000,1000,cec_first,500,40,490,510,0.8\n"
                "1,Healthcare,other,1000,any,,500,4,490,510,0.8\n"
            )
            result = subprocess.run(
                [sys.executable, "-I", str(ROOT / "work/ee_model/live/calibrate.py")],
                env={**os.environ, "EE_BASE": temp}, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            calibration = json.loads((live / "calibration.json").read_text())
            self.assertEqual(calibration["Healthcare"]["hc_model"]["n"], 1)
            self.assertEqual(calibration["Healthcare"]["other"]["n"], 1)
            self.assertNotIn("_all", calibration["Healthcare"])


    def test_calibration_measures_misses_against_the_spread_before_widening(self):
        with tempfile.TemporaryDirectory() as temp:
            live = Path(temp) / "ee_model/live"
            live.mkdir(parents=True)
            # 80% range 490-510 logged after a 1.5 widening: raw spread = 10 / 1.2816 / 1.5; every miss = 2 raw spreads
            sd_raw = 10 / 1.2815515655446004 / 1.5
            rows = [f"{i},Healthcare,hc_model,1000,1000,,500,{2 * sd_raw:.6f},490,510,0.8,1.5" for i in range(20)]
            (live / "accuracy_all.csv").write_text("round,type,source,size,size_used,scenario,actual,error,low,high,level,cal\n" + "\n".join(rows) + "\n")
            result = subprocess.run([sys.executable, "-I", str(ROOT / "work/ee_model/live/calibrate.py")],
                                    env={**os.environ, "EE_BASE": temp}, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            factor = json.loads((live / "calibration.json").read_text())["Healthcare"]["hc_model"]["factor"]
            self.assertAlmostEqual(factor, ((20 * 4 + 8) / 28) ** 0.5, places=3)   # 1.773, not the 1.247 of the old rule

if __name__ == "__main__":
    unittest.main()
