import json
import tempfile
import unittest
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from unittest.mock import patch

from work.pipeline.adaptive_simulation import (
    INPUTS, compatible_model_identity, compatible_pending_identity, input_identity,
    precision_outputs_match_standing, run_adaptive,
    simulation_output_hashes,
)
from work.pipeline.simulation_capacity import PILES, SIZES
from work.pipeline.simulation_precision import precision_from_directory


def result():
    scenario = {
        str(size): {"cutoff": 500 - size // 1000, "rank": 3000, "invited": True}
        for size in SIZES
    }
    scenario.update(
        n_eligible=6000, hc_above_491=1000,
        n_eq={str(score): 100 for score in range(480, 501)},
    )
    return {
        "by_date": {"2027-01-01": scenario},
        "other": {"2027-01-01_CEC": {"n_eligible": 6000, "by_size": {"3000": 500}}},
    }


class AdaptiveSimulationTests(unittest.TestCase):
    def settings(self):
        return {
            "seeds": [7, 11],
            "adaptive": {
                "minimum_seeds": 5, "cutoff_mcse_points": 1,
                "probability_mcse": 0.01, "relative_mcse": 0,
                "run_budget_seconds": 100, "minimum_worker_budget_seconds": 10,
            },
        }

    def test_schedule_day_changes_only_invalidate_partial_not_completed_model_precision(self):
        baseline = {"inputs_sha256": {"engine.py": "a"}, "schedule_as_of": "2026-12-16"}
        next_day = {**baseline, "schedule_as_of": "2026-12-17"}
        changed_model = {"inputs_sha256": {"engine.py": "b"}, "schedule_as_of": "2026-12-16"}
        self.assertTrue(compatible_model_identity(baseline, next_day))
        self.assertFalse(compatible_model_identity(baseline, changed_model))
        self.assertFalse(compatible_model_identity(
            {key: value for key, value in baseline.items() if key != "schedule_as_of"}, baseline))
        self.assertFalse(compatible_model_identity(
            {**baseline, "schedule_as_of": "2026-2-16"}, next_day))
        self.assertFalse(compatible_model_identity(baseline, {"schedule_as_of": "2026-12-16"}))

    def test_pending_seeds_require_matching_inputs_and_both_schedules(self):
        baseline = {"inputs_sha256": {"engine.py": "a"}, "schedule_as_of": "2026-12-16"}
        next_day = {**baseline, "schedule_as_of": "2026-12-17"}
        matching = lambda cec, today: [("event", cec)]
        self.assertTrue(compatible_pending_identity(baseline, next_day, matching))
        self.assertTrue(compatible_pending_identity(baseline, baseline, matching))
        self.assertFalse(compatible_pending_identity(next_day, baseline, matching))
        self.assertFalse(compatible_pending_identity(
            baseline, {**next_day, "inputs_sha256": {"engine.py": "b"}}, matching))
        self.assertFalse(compatible_pending_identity(
            baseline, next_day, lambda cec, today: [today] if cec else []))
        self.assertFalse(compatible_pending_identity(
            baseline, next_day, lambda cec, today: [] if cec else [today]))
        self.assertFalse(compatible_pending_identity(
            baseline, {**next_day, "schedule_as_of": "invalid"}, matching))

    def test_calendar_changes_invalidate_simulation_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in INPUTS:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("original", encoding="utf-8")
            live = root / "ee_model/live"
            live.mkdir(parents=True, exist_ok=True)
            for name in ("hc_latest.json", "weekcall_latest.json"):
                (live / name).write_text("{}", encoding="utf-8")
            original = input_identity(root, {}, None, "2026-12-16")
            def version_without_optional_tzdata(name):
                if name == "tzdata":
                    raise PackageNotFoundError(name)
                return "installed"

            with patch(
                "work.pipeline.adaptive_simulation.version",
                side_effect=version_without_optional_tzdata,
            ):
                without_tzdata = input_identity(root, {}, None, "2026-12-16")
            self.assertIsNone(without_tzdata["runtime"]["tzdata"])
            (root / "pipeline/ircc_calendar.py").write_text("changed", encoding="utf-8")
            changed = input_identity(root, {}, None, "2026-12-16")
            self.assertFalse(compatible_pending_identity(original, changed, lambda *a, **k: []))
            (root / "pipeline/ircc_calendar.py").write_text("original", encoding="utf-8")
            with patch("work.pipeline.adaptive_simulation.version", return_value="changed"):
                changed_runtime = input_identity(root, {}, None, "2026-12-16")
            self.assertFalse(compatible_pending_identity(original, changed_runtime, lambda *a, **k: []))

    def test_precision_output_hashes_reject_path_traversal_prefixes(self):
        prefixes = {model: model for model in PILES}
        prefixes["A"] = "../outside"
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "prefix"):
                simulation_output_hashes(temp, prefixes, [7])

    def test_precision_report_cannot_cover_unhashed_alternate_runs(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            prefixes = {model: model.lower() for model in PILES}
            for model in PILES:
                self.write_model(directory, prefixes, model, 7)
            standing = {**prefixes, "seeds": [7], "alt": {"A": "legacy"}}
            report = {
                "prefixes": prefixes, "seeds": [7],
                "simulation_outputs_sha256": simulation_output_hashes(directory, prefixes, [7]),
            }
            self.assertFalse(precision_outputs_match_standing(report, standing, directory))

    def write_model(self, directory, prefixes, model, seed):
        for pile in PILES[model]:
            for scenario in ("cec", "nocec"):
                path = directory / f"{prefixes[model]}_s{seed}_p{pile}_{scenario}.json"
                path.write_text(json.dumps(result()), encoding="utf-8")

    def test_seed_allocation_grows_past_initial_seeds_until_precision_target_is_met(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "data"
            prefixes = {model: model.lower() for model in PILES}
            (root / "ee_model/live").mkdir(parents=True)
            (root / "ee_model/live/hc_latest.json").write_text(
                json.dumps({"size_probs": {"1000": 0.5, "3500": 0.5}}), encoding="utf-8")
            calls = []

            def run_worker(model, seed, remaining):
                calls.append((model, seed))
                self.write_model(directory, prefixes, model, seed)
                return True

            outcome = run_adaptive(
                root, directory, prefixes, self.settings(), None, run_worker,
            )
            self.assertEqual(outcome["status"], "complete")
            self.assertEqual(outcome["seeds"], [7, 11, 12, 13, 14])
            self.assertEqual(len(calls), 5 * len(PILES))
            self.assertEqual(outcome["precision"]["status"], "sampled_mcse_target_met")

    def test_adaptive_precision_metrics_are_loaded_once_per_completed_seed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "data"
            prefixes = {model: model.lower() for model in PILES}
            (root / "ee_model/live").mkdir(parents=True)
            (root / "ee_model/live/hc_latest.json").write_text(
                json.dumps({"size_probs": {"1000": 0.5, "3500": 0.5}}), encoding="utf-8")
            loaded_seeds = []

            def run_worker(model, seed, remaining):
                self.write_model(directory, prefixes, model, seed)
                return True

            from work.pipeline import adaptive_simulation

            original_seed_metrics = adaptive_simulation.seed_metrics

            def record_seed_metrics(*args, **kwargs):
                loaded_seeds.append(args[2])
                return original_seed_metrics(*args, **kwargs)

            with patch.object(adaptive_simulation, "seed_metrics", side_effect=record_seed_metrics):
                outcome = run_adaptive(
                    root, directory, prefixes, self.settings(), None, run_worker,
                )

            self.assertEqual(loaded_seeds, [7, 11, 12, 13, 14])
            self.assertEqual(
                outcome["precision"],
                precision_from_directory(
                    directory, prefixes, outcome["seeds"],
                    {1000: 0.5, 3500: 0.5}, 1, 0.01, 0, 5,
                ),
            )

    def test_fixed_seeds_stop_without_publishing_when_precision_is_not_met(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "data"
            prefixes = {model: model.lower() for model in PILES}
            (root / "ee_model/live").mkdir(parents=True)
            (root / "ee_model/live/hc_latest.json").write_text(
                json.dumps({"size_probs": {"1000": 0.5, "3500": 0.5}}), encoding="utf-8")
            settings = self.settings()
            settings["seeds"] = [7, 11, 12, 13, 14]
            settings["adaptive"]["fixed_seeds"] = True
            calls = []

            def run_worker(model, seed, remaining):
                calls.append((model, seed))
                self.write_model(directory, prefixes, model, seed)
                return True

            with patch("work.pipeline.adaptive_simulation.seed_metrics",
                       side_effect=lambda directory, prefixes, seed, probabilities:
                       {"cutoff:test": seed * 10}):
                outcome = run_adaptive(root, directory, prefixes, settings, None, run_worker)

            self.assertEqual(outcome["status"], "precision_not_met")
            self.assertEqual(outcome["precision"]["status"], "continue_sampling")
            self.assertEqual(outcome["seeds"], settings["seeds"])
            self.assertEqual(len(calls), 5 * len(PILES))

    def test_fixed_seeds_ignore_unconfigured_cached_results(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "data"
            directory.mkdir()
            prefixes = {model: model.lower() for model in PILES}
            (root / "ee_model/live").mkdir(parents=True)
            (root / "ee_model/live/hc_latest.json").write_text(
                json.dumps({"size_probs": {"1000": 0.5, "3500": 0.5}}), encoding="utf-8")
            settings = self.settings()
            settings["seeds"] = [7, 11, 12, 13, 14]
            settings["adaptive"]["fixed_seeds"] = True
            for seed in (*settings["seeds"], 15):
                for model in PILES:
                    self.write_model(directory, prefixes, model, seed)
            outcome = run_adaptive(root, directory, prefixes, settings, None,
                                   lambda *args: self.fail("Unexpected worker"))
            self.assertEqual(outcome["status"], "complete")
            self.assertEqual(outcome["seeds"], settings["seeds"])

    def test_worker_failure_is_retried_once_and_can_complete(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "data"
            prefixes = {model: model.lower() for model in PILES}
            (root / "ee_model/live").mkdir(parents=True)
            (root / "ee_model/live/hc_latest.json").write_text(
                json.dumps({"size_probs": {"1000": 0.5, "3500": 0.5}}), encoding="utf-8")
            attempts = {}

            def flaky_worker(model, seed, remaining):
                key = (model, seed)
                attempts[key] = attempts.get(key, 0) + 1
                if key == ("B", 7) and attempts[key] == 1:
                    return False
                self.write_model(directory, prefixes, model, seed)
                return True

            outcome = run_adaptive(
                root, directory, prefixes, self.settings(), None, flaky_worker,
            )

            self.assertEqual(outcome["status"], "complete")
            self.assertEqual(attempts[("B", 7)], 2)

    def test_resume_restarts_an_incomplete_seed_then_continues_without_a_seed_cap(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "data"
            prefixes = {model: model.lower() for model in PILES}
            (root / "ee_model/live").mkdir(parents=True)
            (root / "ee_model/live/hc_latest.json").write_text(
                json.dumps({"size_probs": {"1000": 0.5, "3500": 0.5}}), encoding="utf-8")
            failed = 0

            def first_attempt(model, seed, remaining):
                nonlocal failed
                if model == "B":
                    failed += 1
                    if failed == 1:
                        self.write_model(directory, prefixes, "A", seed)
                    return False
                return True

            interrupted = run_adaptive(root, directory, prefixes, self.settings(), None, first_attempt)
            self.assertEqual(interrupted["status"], "worker_failed")
            self.assertEqual(failed, 2)
            calls = []

            def retry(model, seed, remaining):
                calls.append((model, seed))
                self.write_model(directory, prefixes, model, seed)
                return True

            resumed = run_adaptive(root, directory, prefixes, self.settings(), None, retry)
            self.assertEqual(resumed["status"], "complete")
            self.assertEqual(resumed["seeds"], [7, 11, 12, 13, 14])
            self.assertNotIn(("A", 7), calls)
            self.assertIn(("B", 7), calls)

    def test_resume_includes_all_contiguous_complete_saved_seeds(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "data"
            directory.mkdir()
            prefixes = {model: model.lower() for model in PILES}
            (root / "ee_model/live").mkdir(parents=True)
            (root / "ee_model/live/hc_latest.json").write_text(
                json.dumps({"size_probs": {"1000": 0.5, "3500": 0.5}}), encoding="utf-8")
            for seed in (7, 11, 12, 13, 14, 15):
                for model in PILES:
                    self.write_model(directory, prefixes, model, seed)

            def unexpected_worker(model, seed, remaining):
                self.fail(f"Completed seed {seed} should not rerun")

            outcome = run_adaptive(root, directory, prefixes, self.settings(), None, unexpected_worker)
            self.assertEqual(outcome["status"], "complete")
            self.assertEqual(outcome["seeds"], [7, 11, 12, 13, 14, 15])

    def test_missing_configured_seed_is_run_even_when_other_seeds_meet_precision(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "data"
            directory.mkdir()
            prefixes = {model: model.lower() for model in PILES}
            (root / "ee_model/live").mkdir(parents=True)
            (root / "ee_model/live/hc_latest.json").write_text(
                json.dumps({"size_probs": {"1000": 0.5, "3500": 0.5}}), encoding="utf-8")
            for seed in (7, 11, 12, 13, 14):
                for model in PILES:
                    self.write_model(directory, prefixes, model, seed)
            settings = self.settings()
            settings["seeds"] = [7, 11, 12, 13, 14, 15]
            calls = []

            def run_worker(model, seed, remaining):
                calls.append((model, seed))
                self.write_model(directory, prefixes, model, seed)
                return True

            outcome = run_adaptive(root, directory, prefixes, settings, None, run_worker)
            self.assertEqual(outcome["status"], "complete")
            self.assertEqual(outcome["seeds"], settings["seeds"])
            self.assertEqual(calls, [(model, 15) for model in ("A", "B", "worst", "best")])

    def test_resume_finds_later_saved_seeds_after_repairing_initial_seed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "data"
            directory.mkdir()
            prefixes = {model: model.lower() for model in PILES}
            (root / "ee_model/live").mkdir(parents=True)
            (root / "ee_model/live/hc_latest.json").write_text(
                json.dumps({"size_probs": {"1000": 0.5, "3500": 0.5}}), encoding="utf-8")
            for seed in (7, 12, 13, 14, 15):
                for model in PILES:
                    self.write_model(directory, prefixes, model, seed)
            calls = []

            def run_worker(model, seed, remaining):
                calls.append((model, seed))
                self.write_model(directory, prefixes, model, seed)
                return True

            outcome = run_adaptive(root, directory, prefixes, self.settings(), None, run_worker)
            self.assertEqual(outcome["status"], "complete")
            self.assertEqual(outcome["seeds"], [7, 11, 12, 13, 14, 15])
            self.assertEqual(calls, [(model, 11) for model in ("A", "B", "worst", "best")])

    def test_worker_timeout_at_run_budget_is_reported_as_budget_exhausted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "data"
            prefixes = {model: model.lower() for model in PILES}
            (root / "ee_model/live").mkdir(parents=True)
            (root / "ee_model/live/hc_latest.json").write_text(
                json.dumps({"size_probs": {"1000": 0.5, "3500": 0.5}}), encoding="utf-8")
            now = [0]
            calls = []

            def monotonic():
                return now[0]

            def time_limited_worker(model, seed, remaining):
                calls.append((model, seed, remaining))
                now[0] = 95
                return False

            with patch("work.pipeline.adaptive_simulation.time.monotonic", side_effect=monotonic):
                outcome = run_adaptive(
                    root, directory, prefixes, self.settings(), None, time_limited_worker,
                )

            self.assertEqual(outcome["status"], "budget_exhausted")
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][2], 100)


if __name__ == "__main__":
    unittest.main()
