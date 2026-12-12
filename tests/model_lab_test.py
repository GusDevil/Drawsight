import json
import tempfile
import unittest
from pathlib import Path

from work.model_lab.audit import build_audit


class ModelLabAuditTests(unittest.TestCase):
    def test_build_audit_reports_sample_sizes_without_promoting(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            rounds_path = root / "work/ee_model/data/ircc_rounds.csv"
            rounds_path.parent.mkdir(parents=True)
            rounds_path.write_text(
                "round,date,type,itas,crs\n"
                "1,2025-01-01,CEC,100,500\n"
                "2,2026-01-01,CEC,200,510\n",
                encoding="utf-8",
            )
            (root / "site/data").mkdir(parents=True)
            (root / "site/data/forecasts.json").write_text(json.dumps({
                "made_at": "2026-01-02",
                "types": {"CEC": {
                    "method_id": "simulation",
                    "method": "Pool simulation",
                    "tests": {
                        "n_rounds": 2,
                        "common_n": 2,
                        "common_mae": {"simulation": 1.5},
                        "methods": {"simulation": {"n": 2, "mae": 1.5, "bias": 0.5}},
                        "by_year": {"2025": {"simulation": 1.0}},
                    },
                }},
            }), encoding="utf-8")
            (root / "site/data/scorecard.json").write_text(json.dumps({
                "live": [{"round": 2, "date": "2026-01-01", "type": "CEC", "forecast": 510}],
            }), encoding="utf-8")

            result = build_audit(root)
            cec = result["types"]["CEC"]
            self.assertEqual(result["ircc_round_count"], 2)
            self.assertEqual(cec["round_count_since_2025"], 2)
            self.assertEqual(cec["common_rounds"], 2)
            self.assertEqual(cec["selected_method_common_mae"], 1.5)
            self.assertEqual(cec["latest_scored_live_call"]["round"], 2)
            self.assertIn("not a model ranking", result["scope_note"])

    def test_build_audit_rejects_missing_round_columns(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            rounds_path = root / "work/ee_model/data"
            rounds_path.mkdir(parents=True)
            (rounds_path / "ircc_rounds.csv").write_text("round,date,type\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing required columns"):
                build_audit(root)


if __name__ == "__main__":
    unittest.main()
