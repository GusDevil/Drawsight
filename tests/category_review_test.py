import contextlib
import io
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from work.pipeline.category_review import review_categories


ROOT = Path(__file__).resolve().parents[1]


class CategoryReviewTests(unittest.TestCase):
    def test_category_results_use_only_complete_configured_replays(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            for directory in ("pipeline", "sandbox/data", "ee_model/data", "bt25", "bt3"):
                (work / directory).mkdir(parents=True)
            shutil.copy(ROOT / "work/pipeline/category_tests.py", work / "pipeline")
            shutil.copy(ROOT / "work/pipeline/category_replay.py", work / "pipeline")
            shutil.copy(ROOT / "work/pipeline/generated_methods.py", work / "pipeline")
            shutil.copy(ROOT / "work/pipeline/extreme_value.py", work / "pipeline")
            shutil.copy(ROOT / "work/pipeline/size_gap_eq.py", work / "pipeline")
            shutil.copy(ROOT / "work/pipeline/combos.py", work / "pipeline")
            shutil.copy(ROOT / "work/ee_model/data/ircc_rounds.csv", work / "ee_model/data")
            shutil.copy(ROOT / "work/bt3/hc_features_pool.csv", work / "bt3")
            for filename in ("bt2025_withdata.csv", "bt2026_withdata.csv"):
                shutil.copy(ROOT / "work/bt25" / filename, work / "bt25")
            for seed in (7, 11):
                replay = json.loads((ROOT / f"work/sandbox/data/catbt_s{seed}.json").read_text())
                for row in replay:
                    row["n_eligible"] = 100000
                (work / f"sandbox/data/catbt_s{seed}.json").write_text(json.dumps(replay))
            settings = work / "pipeline/simulation_settings.json"
            settings.write_text(json.dumps({"seeds": [7, 11]}))
            command = [sys.executable, "-I", str(work / "pipeline/category_tests.py")]
            env = dict(os.environ, EE_WORK=str(work))
            baseline = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(baseline.returncode, 0, baseline.stderr)
            report_path = work / "pipeline/category_tests.json"
            before = json.loads(report_path.read_text())
            replay = json.loads((work / "sandbox/data/catbt_s7.json").read_text())
            for row in replay:
                row["pred"] += 15
            (work / "sandbox/data/catbt_s13.json").write_text(json.dumps(replay))
            (work / "sandbox/data/catbt_s99.json").write_text(json.dumps(replay))
            settings.write_text(json.dumps({"seeds": [7, 11, 13]}))
            expanded = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(expanded.returncode, 0, expanded.stderr)
            after = json.loads(report_path.read_text())
            category = next(iter(after["types"]))
            original_row = next(row for row in before["types"][category]["rows"] if "simulation" in row)
            new_row = next(row for row in after["types"][category]["rows"] if row["round"] == original_row["round"])
            predictions = [
                next(row["pred"] for row in json.loads((work / f"sandbox/data/catbt_s{seed}.json").read_text())
                     if row["round"] == original_row["round"])
                for seed in (7, 11, 13)
            ]
            self.assertEqual(new_row["simulation"], round(sum(predictions) / 3 + 1, 1))
            self.assertNotEqual(new_row["simulation"], original_row["simulation"])
            path = work / "sandbox/data/catbt_s13.json"
            replay = json.loads(path.read_text())
            target = next(row for row in replay if row["round"] == original_row["round"])
            target["n_eligible"] = target["size"] - 1
            path.write_text(json.dumps(replay))
            infeasible = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(infeasible.returncode, 0, infeasible.stderr)
            report = json.loads(report_path.read_text())
            row = next(row for row in report["types"][category]["rows"] if row["round"] == target["round"])
            self.assertNotIn("simulation", row)
            self.assertIn(target["round"], report["excluded_infeasible_simulation_rounds"])
            target.pop("n_eligible")
            path.write_text(json.dumps(replay))
            saved = report_path.read_text()
            failed = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(report_path.read_text(), saved)

    def test_registry_change_cannot_claim_a_model_switch_without_routing_change(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pipeline = root / "pipeline"
            pipeline.mkdir()
            shutil.copy(ROOT / "work/pipeline/export_site.py", pipeline)
            shutil.copy(ROOT / "work/pipeline/live_pool_snapshot.py", pipeline)
            shutil.copy(ROOT / "work/pipeline/simulation_capacity.py", pipeline)
            shutil.copy(ROOT / "work/pipeline/method_selector.py", pipeline)
            shutil.copy(ROOT / "work/pipeline/size_model.py", pipeline)
            shutil.copy(ROOT / "work/pipeline/ircc_calendar.py", pipeline)
            shutil.copy(ROOT / "work/pipeline/generated_methods.py", pipeline)
            methods = json.loads((ROOT / "work/pipeline/category_methods.json").read_text())
            methods["CEC"] = "mean_last3"
            (pipeline / "category_methods.json").write_text(json.dumps(methods))
            live = root / "ee_model/live"
            live.mkdir(parents=True)
            (live / "config.json").write_text("{}")
            site = root / "site"
            (site / "data").mkdir(parents=True)
            output = site / "data/forecasts.json"
            output.write_text("unchanged")
            env = dict(os.environ, EE_WORK=str(root))
            result = subprocess.run([sys.executable, "-I", str(pipeline / "export_site.py"), str(site)],
                                    capture_output=True, text=True, env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("registry does not match implemented forecast routing", result.stderr)
            self.assertEqual(output.read_text(), "unchanged")

    def test_checks_small_category_and_reports_unavailable_categories(self):
        tests = {"types": {
            "STEM": {"methods": {"last_size_adj": {}, "simulation": {}}, "rows": [
                {"date": "2025-01-01", "actual": 500, "last_size_adj": 510, "simulation": 506},
                {"date": "2025-02-01", "actual": 500, "last_size_adj": 510, "simulation": 506},
                {"date": "2026-01-01", "actual": 500, "last_size_adj": 510, "simulation": 506},
            ]},
            "Trades": {"methods": {"simulation": {}, "ensemble": {}}, "rows": [
                {"date": "2026-01-01", "actual": 500, "simulation": 510, "ensemble": 506},
            ]},
        }}
        result = review_categories(tests, {"STEM": "last_size_adj", "Trades": "simulation",
                                           "Researchers": None, "Education": "last_size_adj"})
        self.assertEqual(result["checked"][0]["category"], "STEM")
        self.assertIn("STEM", result["flags"][0])
        trade = next(item for item in result["checked"] if item["category"] == "Trades")
        self.assertEqual(trade["comparisons"][0]["paired_rounds"], 1)
        self.assertFalse(trade["comparisons"][0]["eligible_for_review_rule"])
        reasons = {item["category"]: item["reason"] for item in result["skipped"]}
        self.assertIn("no active", reasons["Researchers"])
        self.assertIn("no retrospective", reasons["Education"])

    def test_does_not_flag_when_a_year_regresses_or_when_scores_are_invalid(self):
        tests = {"types": {"STEM": {
            "methods": {"last_size_adj": {}, "simulation": {}},
            "rows": [{"date": "2025-01-01", "actual": 500, "last_size_adj": 510, "simulation": 506},
                     {"date": "2025-02-01", "actual": 500, "last_size_adj": 510, "simulation": 506},
                     {"date": "2026-01-01", "actual": 500, "last_size_adj": 510, "simulation": 511}],
        }}}
        self.assertEqual(review_categories(tests, {"STEM": "last_size_adj"})["flags"], [])
        tests["types"]["STEM"]["rows"][-1]["simulation"] = float("nan")
        with self.assertRaisesRegex(ValueError, "Invalid category review score"):
            review_categories(tests, {"STEM": "last_size_adj"})

    def test_same_category_rounds_on_one_day_are_not_treated_as_independent(self):
        row = {"date": "2026-01-01", "actual": 500, "last_size_adj": 510, "simulation": 506}
        tests = {"types": {"STEM": {"methods": {"last_size_adj": {}, "simulation": {}}, "rows": [
            row, dict(row), {**row, "date": "2025-01-01"},
        ]}}}
        result = review_categories(tests, {"STEM": "last_size_adj"})
        self.assertEqual(result["checked"][0]["ambiguous_same_day_rounds"], 2)
        self.assertEqual(result["checked"][0]["comparisons"][0]["paired_rounds"], 1)

    def test_review_failure_is_reported_instead_of_claiming_success(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            pipeline, bt3, sandbox = work / "pipeline", work / "bt3", work / "sandbox"
            for path in (pipeline, bt3, sandbox / "data"):
                path.mkdir(parents=True)
            for name in ("self_review.py", "category_review.py", "category_methods.json", "simulation_settings.json"):
                shutil.copy(ROOT / "work/pipeline" / name, pipeline / name)
            (sandbox / "data/config_AF9.json").write_text("{}")
            (pipeline / "category_tests.json").write_text(json.dumps({"types": {}}))
            (pipeline / "innovate.json").write_text(json.dumps({"flags": []}))
            for name, value in {
                "iter1_level.json": {"production (v2+ rounds, size+gap+previous cutoff)": {"wf_common_mae": 1, "loo_mae": 1}},
                "iter2_size.json": {"same, half-life 2 years": {"group": 1, "exact": 1}},
                "iter3_timing.json": {"half current + half lognormal": {"brier": 1, "logloss": 1}},
            }.items():
                (bt3 / name).write_text(json.dumps(value))

            def execute(cmd, **kwargs):
                failed = "src/validate_mirror.py" in cmd
                return subprocess.CompletedProcess(cmd, 1 if failed else 0, "{}\n", "")

            with mock.patch.dict(os.environ, {"EE_WORK": str(work)}), \
                    mock.patch.object(sys, "path", [str(pipeline), *sys.path]), \
                    mock.patch("subprocess.run", side_effect=execute), \
                    contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as exc:
                    runpy.run_path(str(pipeline / "self_review.py"), run_name="__main__")
            self.assertEqual(exc.exception.code, 1)
            report = json.loads((pipeline / "self_review.json").read_text())
            self.assertFalse(report["complete"])
            self.assertIn("failed", report["ran"]["mirror check"])
            self.assertFalse(json.loads((pipeline / "machine_state.json").read_text())["method_review"]["ran_ok"])
            self.assertIn("Review incomplete", (pipeline / "changelog.jsonl").read_text())


if __name__ == "__main__":
    unittest.main()
