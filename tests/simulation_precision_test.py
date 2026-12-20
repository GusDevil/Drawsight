import json
import tempfile
import unittest
from pathlib import Path

from work.pipeline.simulation_capacity import PILES, SIZES, validate_healthcare
from work.pipeline.simulation_precision import (
    precision_from_directory, precision_from_vectors, seed_metrics, summarize, validate_settings,
)


def simulation(seed, offset=0):
    sizes = {}
    for size in SIZES:
        sizes[str(size)] = {"cutoff": 500 - size // 1000 + seed * offset,
                            "rank": 3000, "invited": True}
    return {
        "by_date": {"2027-01-01": {
            **sizes, "n_eligible": 6000, "hc_above_491": 1000,
            "n_eq": {str(score): 100 for score in range(480, 501)},
        }},
        "other": {"2027-01-01_CEC": {
            "kind": "CEC", "n_eligible": 6000, "by_size": {"3000": 500 + seed * offset},
        }},
    }


class SimulationPrecisionTests(unittest.TestCase):
    def test_cached_results_with_category_errors_are_rejected(self):
        result = simulation(0)
        validate_healthcare(result)
        result["other_err"] = {"STEM": "invalid eligibility"}
        with self.assertRaisesRegex(ValueError, "category forecast errors.*STEM"):
            validate_healthcare(result)

    def test_seed_metrics_cover_published_cutoffs_probabilities_and_shared_categories(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            prefixes = {key: key.lower() for key in ("A", "B", "worst", "best")}
            for seed in range(5):
                for model, piles in PILES.items():
                    for pile in piles:
                        for scenario in ("cec", "nocec"):
                            path = directory / f"{prefixes[model]}_s{seed}_p{pile}_{scenario}.json"
                            path.write_text(json.dumps(simulation(seed)), encoding="utf-8")
            metrics = seed_metrics(directory, prefixes, 0, {1000: 0.5, 3500: 0.5})
            self.assertEqual(metrics["cutoff:A:0:cec:2027-01-01:3500"], 497)
            self.assertIn("probability:A:0:cec:2027-01-01:491", metrics)
            self.assertEqual(metrics["category_cutoff:A:0:2027-01-01_CEC:3000"], 500)

    def test_cached_precision_report_matches_directory_report(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            prefixes = {key: key.lower() for key in ("A", "B", "worst", "best")}
            seeds = list(range(5))
            for seed in seeds:
                for model, piles in PILES.items():
                    for pile in piles:
                        for scenario in ("cec", "nocec"):
                            path = directory / f"{prefixes[model]}_s{seed}_p{pile}_{scenario}.json"
                            path.write_text(json.dumps(simulation(seed, 0.1)), encoding="utf-8")
            vectors = [
                seed_metrics(directory, prefixes, seed, {1000: 0.5, 3500: 0.5})
                for seed in seeds
            ]
            cached = precision_from_vectors(vectors, seeds, prefixes, 1, 0.01, 0, 5)
            from_directory = precision_from_directory(
                directory, prefixes, seeds, {1000: 0.5, 3500: 0.5}, 1, 0.01, 0, 5,
            )
            self.assertEqual(cached, from_directory)

    def test_mcse_requires_all_common_metrics_and_never_treats_zero_as_proof(self):
        vectors = [
            {"cutoff:one": value, "probability:zero": 0, "category:partial": value}
            for value in (500, 500.1, 499.9, 500, 500)
        ]
        vectors[0].pop("category:partial")
        result = summarize(vectors, 1, 0.01, 0, 5)
        self.assertEqual(result["status"], "sampled_mcse_target_met_with_unresolved_zeros")
        self.assertEqual(result["metrics_not_common_to_all_seeds"], ["category:partial"])
        self.assertEqual(result["zero_in_all_seeds"], ["probability:zero"])
        unstable = [{"cutoff:one": value} for value in (400, 600, 400, 600, 400)]
        self.assertEqual(summarize(unstable, 1, 0.01, 0, 5)["status"], "continue_sampling")
        self.assertEqual(summarize(unstable[:4], 1, 0.01, 0, 5)["status"], "insufficient_seeds")

    def test_category_precision_requires_all_published_comparison_components(self):
        groups = ("2027-01-07_SeniorManagers:500", "2027-01-07_CEC:3000")
        vectors = []
        for seed in range(5):
            vector = {"cutoff:healthcare": 500}
            for group in groups:
                for model in ("A", "B"):
                    for pile in PILES[model]:
                        vector[f"category_cutoff:{model}:{pile}:{group}"] = (
                            300 + 100 * (seed % 2) if group == groups[0] else 500
                        )
            vectors.append(vector)
        missing = f"category_cutoff:A:0:{groups[0]}"
        vectors[0].pop(missing)
        result = summarize(vectors, 1, 0.01, 0, 5)
        self.assertEqual(result["status"], "sampled_mcse_target_met")
        self.assertEqual(result["category_comparisons_not_publishable"], [groups[0]])
        self.assertNotIn(f"category_cutoff:B:0:{groups[0]}", result["metrics"])
        self.assertIn(missing, result["metrics_not_common_to_all_seeds"])
        self.assertNotIn(f"category_cutoff:B:0:{groups[0]}",
                         result["metrics_not_common_to_all_seeds"])
        self.assertIn(f"category_cutoff:B:0:{groups[1]}", result["metrics"])

        vectors[0][missing] = 300
        result = summarize(vectors, 1, 0.01, 0, 5)
        self.assertEqual(result["category_comparisons_not_publishable"], [])
        self.assertEqual(result["status"], "continue_sampling")

    def test_adaptive_settings_reject_missing_or_invalid_precision(self):
        base = {"seeds": [7, 11], "adaptive": {
            "minimum_seeds": 5, "cutoff_mcse_points": 1, "probability_mcse": 0.01,
            "relative_mcse": 0, "run_budget_seconds": 5400,
        }}
        self.assertEqual(validate_settings(base)[0], [7, 11])
        for change in (
            {"minimum_seeds": 2}, {"cutoff_mcse_points": 0},
            {"probability_mcse": float("nan")}, {"relative_mcse": -0.1},
            {"run_budget_seconds": True}, {"minimum_worker_budget_seconds": 0},
            {"minimum_worker_budget_seconds": 5401},
            {"fixed_seeds": True}, {"fixed_seeds": "yes"},
        ):
            settings = json.loads(json.dumps(base))
            settings["adaptive"].update(change)
            with self.assertRaises(ValueError):
                validate_settings(settings)
        with self.assertRaisesRegex(ValueError, "seeds"):
            validate_settings({**base, "seeds": [7, 7]})


if __name__ == "__main__":
    unittest.main()
