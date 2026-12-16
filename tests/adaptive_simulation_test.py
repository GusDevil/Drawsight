import json
import tempfile
import unittest
from pathlib import Path

from work.pipeline.adaptive_simulation import compatible_model_identity, run_adaptive
from work.pipeline.simulation_capacity import PILES, SIZES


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
                "run_budget_seconds": 100,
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

    def test_resume_restarts_an_incomplete_seed_then_continues_without_a_seed_cap(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "data"
            prefixes = {model: model.lower() for model in PILES}
            (root / "ee_model/live").mkdir(parents=True)
            (root / "ee_model/live/hc_latest.json").write_text(
                json.dumps({"size_probs": {"1000": 0.5, "3500": 0.5}}), encoding="utf-8")
            failed = False

            def first_attempt(model, seed, remaining):
                nonlocal failed
                if model == "B" and not failed:
                    self.write_model(directory, prefixes, "A", seed)
                    failed = True
                    return False
                return True

            interrupted = run_adaptive(root, directory, prefixes, self.settings(), None, first_attempt)
            self.assertEqual(interrupted["status"], "worker_failed")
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


if __name__ == "__main__":
    unittest.main()
