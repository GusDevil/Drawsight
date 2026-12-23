import os
import runpy
import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


class ForecastScheduleTests(unittest.TestCase):
    def setUp(self):
        engine = types.ModuleType("engine")
        engine.day = lambda value: value
        with mock.patch.dict(sys.modules, {"engine": engine, "run": types.ModuleType("run")}), \
             mock.patch.object(sys, "path", sys.path.copy()):
            module = runpy.run_path(str(ROOT / "work/sandbox/src/forecast.py"))
        self.schedule = module["schedule_auto"]
        self.supported_cutoff = module["supported_cutoff"]
        self.supported_scenarios = module["supported_scenarios"]
        self.cutoffs_for_scores = module["cutoffs_for_scores"]
        self.forecast_one = module["one"]

    def test_forecast_does_not_return_a_cutoff_for_an_undersized_pool(self):
        pool = mock.Mock()
        pool.predict.return_value = 500
        self.assertEqual(self.supported_cutoff(pool, 1, "CEC", 100, 100), 500)
        with self.assertRaisesRegex(ValueError, "requested 101 invitations.*100"):
            self.supported_cutoff(pool, 1, "CEC", 101, 100)
        with self.assertRaisesRegex(ValueError, "only 0 simulated"):
            self.supported_cutoff(pool, 1, "PNP", 1, 0)
        pool.predict.assert_called_once_with(1, "CEC", 100)

    def test_scenario_grid_omits_infeasible_sizes_but_requires_scheduled_draw(self):
        pool = mock.Mock()
        scores = np.arange(2500)
        pool.ids.return_value = np.arange(2500)
        pool.score.return_value = (scores, scores)
        pool.eligible.return_value = np.ones(2500, dtype=bool)
        result = self.supported_scenarios(pool, 1, "French", 2000, [1000, 2000, 3000], 2500)
        self.assertEqual(result, {"1000": 1500, "2000": 500})
        with self.assertRaisesRegex(ValueError, "requested 3000 invitations"):
            self.supported_scenarios(pool, 1, "French", 3000, [1000, 2000], 2500)

    def test_batch_cutoffs_match_individual_rankings_with_ties(self):
        scores = np.array([510, 480, 500, 510, 490, 500])
        sizes = [1, 2, 3, 5, 6]
        self.assertEqual(self.cutoffs_for_scores(scores, sizes),
                         {"1": 510, "2": 510, "3": 500, "5": 490, "6": 480})
        self.assertEqual(self.cutoffs_for_scores(np.array([]), []), {})

    def test_batch_cutoffs_match_existing_tie_break_order(self):
        rng = np.random.default_rng(42)
        for count in (1, 2, 17, 100):
            scores = rng.integers(400, 420, size=count)
            created = rng.integers(1, 100, size=count)
            ranked = np.lexsort((created, -scores))
            sizes = list(range(1, count + 1))
            expected = {str(size): int(scores[ranked[size - 1]]) for size in sizes}
            self.assertEqual(self.cutoffs_for_scores(scores, sizes), expected)

    def test_scenario_cutoffs_exclude_ineligible_candidates(self):
        pool = mock.Mock()
        scores = np.array([600, 510, 500, 490, 480])
        pool.ids.return_value = np.arange(len(scores))
        pool.score.return_value = (scores, scores)
        pool.eligible.return_value = np.array([False, True, True, True, True])
        self.assertEqual(
            self.supported_scenarios(pool, 1, "CEC", 3, [1, 3, 5], 4),
            {"1": 510, "3": 490},
        )

    def test_healthcare_records_eligible_count_at_forecast_time(self):
        pool = mock.Mock()
        pool._t_last = 0
        pool.add_person.return_value = 1
        pool.ids.return_value = np.arange(5001)
        scores = np.full(5001, 500)
        pool.score.side_effect = lambda day, ids, parts=False: (
            (scores, scores) if parts else np.array([500])
        )
        pool.eligible.return_value = np.ones(5001, dtype=bool)
        pool.rank_of.return_value = (1, scores)
        pool.predict.return_value = 500
        namespace = self.forecast_one.__globals__
        engine = types.SimpleNamespace(day=lambda _: 0, D0=pd.Timestamp("2026-01-01"))
        with mock.patch.dict(namespace, {"E": engine, "RN": types.SimpleNamespace(run=lambda *a, **k: (pool, None, None)),
                                         "schedule": lambda _: [(1, "HC?", None)]}), \
             mock.patch.object(pd, "read_csv", return_value=pd.DataFrame({"date": ["2026-01-01"]})):
            result = self.forecast_one({}, 7)
        self.assertEqual(result["by_date"]["2026-01-02"]["n_eligible"], 5001)
        pool.add_person.assert_not_called()   # no individual profile is added to the pool
        self.assertFalse([k for k in result if k.endswith("_score_now")])

    def test_category_forecast_failure_fails_the_worker(self):
        pool = mock.Mock()
        pool._t_last = 0
        pool.add_person.return_value = 1
        pool.ids.return_value = np.arange(2)
        pool.score.side_effect = lambda day, ids, parts=False: (
            (np.array([460, 500]), np.array([0, 0])) if parts else np.array([500])
        )

        def eligible(day, kind, ids, cdn):
            if kind == "STEM":
                raise ValueError("invalid eligibility")
            return np.ones(len(ids), dtype=bool)

        pool.eligible.side_effect = eligible
        namespace = self.forecast_one.__globals__
        engine = types.SimpleNamespace(day=lambda _: 0, D0=pd.Timestamp("2026-01-01"))
        with mock.patch.dict(namespace, {"E": engine, "RN": types.SimpleNamespace(run=lambda *a, **k: (pool, None, None)),
                                         "schedule": lambda _: [(1, "HC?", None)]}), \
             mock.patch.object(pd, "read_csv", return_value=pd.DataFrame({"date": ["2026-01-01"]})):
            with self.assertRaisesRegex(RuntimeError, "STEM on 2026-01-02") as error:
                self.forecast_one({}, 7)
        self.assertIsInstance(error.exception.__cause__, ValueError)

    def test_worker_failures_fail_the_simulation_batch(self):
        final = types.ModuleType("final_bt")
        final.FINAL = {}
        with mock.patch.dict(sys.modules, {"final_bt": final}), \
             mock.patch.object(sys, "argv", ["run_fc.py", "test", "{}", "1", "[0]", "[7]"]), \
             mock.patch("builtins.open", mock.mock_open()), \
             mock.patch("subprocess.run", side_effect=subprocess.CalledProcessError(
                 1, "forecast", stderr="insufficient eligible candidates")) as run:
            with self.assertRaisesRegex(RuntimeError, "insufficient eligible candidates"):
                runpy.run_path(str(ROOT / "work/sandbox/src/run_fc.py"))
        self.assertTrue(run.call_args.kwargs["check"])

    def events(self, rows, today, cec=True):
        frame = pd.DataFrame(rows)
        frame["date"] = pd.to_datetime(frame["date"])
        with mock.patch.object(pd, "read_csv", return_value=frame):
            return self.schedule(cec, today=today)

    def test_schedule_rolls_forward_after_a_week_without_a_draw(self):
        events = self.events([
            {"date": "2026-11-25", "type": "French"},
            {"date": "2026-12-09", "type": "CEC"},
        ], "2026-12-22")
        self.assertTrue(all(date >= "2026-12-22" for date, _, _ in events))
        # Christmas week has only Tue and Wed open, so PNP and CEC drop out
        self.assertEqual(next((date, kind) for date, kind, _ in events if kind != "French"),
                         ("2026-12-22", "Physicians"))
        self.assertNotIn(("2026-12-19", "French", 5000), events)

    def test_dates_avoid_weekends_and_holidays(self):
        events = self.events([
            {"date": "2026-11-25", "type": "French"},
            {"date": "2026-12-09", "type": "CEC"},
        ], "2026-12-14")
        dates = [(date, kind) for date, kind, _ in events]
        self.assertIn(("2026-12-21", "PNP"), dates)
        self.assertIn(("2026-12-23", "French"), dates)
        self.assertNotIn("2026-12-24", [date for date, _ in dates])
        self.assertTrue(all(pd.Timestamp(date).weekday() < 5 for date, _ in dates))

    def test_in_progress_week_uses_remaining_day(self):
        events = self.events([
            {"date": "2026-11-25", "type": "French"},
            {"date": "2026-12-09", "type": "CEC"},
        ], "2026-12-11")
        this_week = [(date, kind) for date, kind, _ in events if date <= "2026-12-11"]
        self.assertEqual(this_week, [("2026-12-11", "HC?")])

    def test_pipeline_date_is_shared_with_forecast_workers(self):
        frame = pd.DataFrame([
            {"date": "2026-11-25", "type": "French"},
            {"date": "2026-12-09", "type": "CEC"},
        ])
        frame["date"] = pd.to_datetime(frame["date"])
        with mock.patch.object(pd, "read_csv", return_value=frame), \
             mock.patch.dict(os.environ, {"DRAWSIGHT_SCHEDULE_AS_OF": "2026-12-22"}):
            events = self.schedule()
        self.assertTrue(all(date >= "2026-12-22" for date, _, _ in events))

    def test_completed_healthcare_week_is_not_repeated(self):
        events = self.events([
            {"date": "2026-11-25", "type": "French"},
            {"date": "2026-12-10", "type": "Healthcare"},
        ], "2026-12-11", cec=False)
        healthcare = [date for date, kind, _ in events if kind == "HC?"]
        self.assertEqual(healthcare[0], "2026-12-23")  # Dec 24 is in the Christmas break
        self.assertFalse(any(kind == "CEC" for _, kind, _ in events))


if __name__ == "__main__":
    unittest.main()
