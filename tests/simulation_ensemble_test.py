import json
import tempfile
import unittest
from pathlib import Path

from work.model_lab.simulation_ensemble import summarize, verify_existing_sources
from work.model_lab.category_ensemble import digest, seeds_in, summarize_replays, verify_replays


class SimulationEnsembleTests(unittest.TestCase):
    def test_seed_precision_is_not_model_accuracy(self):
        samples = [{"total": 1000, "rare": 0} for _ in range(5)]
        result = summarize(samples, absolute=10, relative=0.01, minimum=5)
        self.assertEqual(result["status"], "sampled_mcse_target_met_with_unresolved_zeros")
        self.assertEqual(result["metrics"]["total"]["mcse"], 0)
        self.assertEqual(result["zero_in_all_seeds"], ["rare"])
        self.assertTrue(any("factual accuracy" in warning for warning in result["limitations"]))
        self.assertEqual(summarize([{"total": 1000}] * 5, 10, 0.01, 5)["status"],
                         "sampled_mcse_target_met")
        self.assertEqual(summarize([{"rare": 0}] * 5, 10, 0.01, 5)["status"], "all_metrics_unobserved")

    def test_unstable_or_insufficient_seeds_keep_sampling(self):
        self.assertEqual(summarize([{"n": 1}, {"n": 100}], 1, None, 5)["status"], "insufficient_seeds")
        values = [{"n": value} for value in (1, 100, 1, 100, 1)]
        self.assertEqual(summarize(values, 1, None, 5)["status"], "continue_sampling")
        self.assertEqual(summarize(values, None, None, 5)["status"], "threshold_not_specified")
        with self.assertRaisesRegex(ValueError, "different metrics"):
            summarize([{"n": 1}, {"x": 1}], 1, None, 2)

    def test_manifest_cannot_escape_repository(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "manifest_seed_1.json"
            path.write_text(json.dumps({
                "end": "2026-12-12", "points_policy": "lmi_challenger",
                "input_sha256": {"../../etc/passwd": "bad"},
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Invalid manifest"):
                verify_existing_sources(Path(temp), "2026-12-12")

    def test_category_precision_excludes_unpaired_infeasible_rounds(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for seed in range(5):
                rows = [
                    {"round": 1, "date": "2026-01-01", "kind": "CEC", "size": 2,
                     "n_eligible": 3, "pred": 500 + seed, "actual": 502},
                    {"round": 2, "date": "2026-01-02", "kind": "PNP", "size": 2,
                     "n_eligible": 1 if seed == 2 else 3, "pred": 700, "actual": 701},
                ]
                path = folder / f"catbt_s{seed}.json"
                path.write_text(json.dumps(rows), encoding="utf-8")
                (folder / f"seed_{seed}.sha256").write_text(digest(path), encoding="ascii")
            seeds = seeds_in(folder)
            verify_replays(folder, seeds, 0)
            result = summarize_replays(folder, seeds, tolerance=1, minimum=5)
            self.assertEqual(result["status"], "sampled_mcse_target_met_with_unresolved_categories")
            self.assertEqual(result["excluded_infeasible_rounds"], [2])
            self.assertEqual(result["categories_without_feasible_rounds"], ["PNP"])
            self.assertEqual(set(result["metrics"]), {"1"})
            self.assertEqual(summarize_replays(folder, seeds[:4], 1, 5)["status"], "insufficient_seeds")
            with self.assertRaisesRegex(ValueError, "contiguous"):
                verify_replays(folder, [0, 2], 0)
            (folder / "catbt_s0.json").write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "checksum"):
                verify_replays(folder, seeds, 0)


if __name__ == "__main__":
    unittest.main()
