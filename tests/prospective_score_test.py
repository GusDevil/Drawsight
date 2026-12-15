import copy
import unittest
from datetime import date, datetime, timezone

from work.model_lab.prospective_candidate import MODEL_ID
from work.model_lab.prospective_score import score


class ProspectiveScoreTests(unittest.TestCase):
    def setUp(self):
        self.observed = datetime(2026, 12, 20, tzinfo=timezone.utc)
        self.start = date(2026, 12, 10)
        self.report = {
            "schema_version": 1, "model_id": MODEL_ID, "generated_at": "2026-12-11T12:00:00+00:00",
            "code_sha256": {"candidate": "a" * 64, "walk_forward_draws": "b" * 64, "typemap": "c" * 64},
            "forecast_archive": {"source_revision": "a" * 40},
            "categories": {"CEC": {"baseline_source": "sandbox", "by_size": [
                {"size": 2000, "baseline": 500, "baseline_low": 490, "baseline_high": 510,
                 "challenger": 495, "challenger_low": 485, "challenger_high": 505},
            ]}},
        }
        self.outcome = {
            "drawNumber": "100", "drawDate": "2026-12-12", "drawName": "Canadian Experience Class",
            "drawSize": "2,000", "drawCRS": "497",
        }

    def test_scores_latest_pre_day_forecast_and_retains_promotion_block(self):
        result = score([self.report], [self.outcome], self.observed, self.start)
        self.assertEqual(result["promotion_status"], "blocked")
        self.assertEqual(result["summary"]["CEC"]["paired_rounds"], 1)
        self.assertEqual(result["summary"]["CEC"]["baseline_mae"], 3)
        self.assertEqual(result["summary"]["CEC"]["challenger_mae"], 2)
        self.assertEqual(result["summary"]["CEC"]["challenger_interval_coverage"], 1)
        summary = result["summary"]["CEC"]
        self.assertEqual((summary["baseline_within_one"], summary["challenger_within_one"]), (0, 0))
        self.assertEqual((summary["baseline_within_five"], summary["challenger_within_five"]), (1, 1))
        self.assertEqual((summary["challenger_better"], summary["baseline_better"], summary["equal_absolute_error"]), (1, 0, 0))

    def test_within_one_and_paired_ties_include_boundaries(self):
        result = score([self.report], [{**self.outcome, "drawCRS": "496"}], self.observed, self.start)
        summary = result["summary"]["CEC"]
        self.assertEqual((summary["baseline_within_one"], summary["challenger_within_one"]), (0, 1))
        tied = copy.deepcopy(self.report)
        tied["categories"]["CEC"]["by_size"][0]["challenger"] = 494
        summary = score([tied], [{**self.outcome, "drawCRS": "497"}], self.observed, self.start)["summary"]["CEC"]
        self.assertEqual(summary["equal_absolute_error"], 1)
        self.assertEqual(summary["challenger_better"], 0)

    def test_does_not_use_same_day_or_fall_back_to_older_size(self):
        older = copy.deepcopy(self.report)
        older["generated_at"] = "2026-12-10T12:00:00+00:00"
        latest = copy.deepcopy(self.report)
        latest["categories"]["CEC"]["by_size"][0]["size"] = 3000
        same_day = copy.deepcopy(self.report)
        same_day["generated_at"] = "2026-12-12T00:00:00+00:00"
        result = score([older, latest, same_day], [self.outcome], self.observed, self.start)
        self.assertEqual(result["scored"], [])
        self.assertIn("actual size", result["excluded"][0]["reason"])
        latest["categories"] = {}
        result = score([older, latest, same_day], [self.outcome], self.observed, self.start)
        self.assertIn("does not include this category", result["excluded"][0]["reason"])

    def test_interpolates_only_inside_predeclared_grid_and_reports_widths(self):
        report = copy.deepcopy(self.report)
        category = report["categories"]["CEC"]
        category["size_policy"] = "log_interpolate_within_grid_v1"
        category["by_size"].append({"size": 8000, "baseline": 480, "baseline_low": 460,
                                    "baseline_high": 500, "challenger": 495,
                                    "challenger_low": 485, "challenger_high": 505})
        outcome = {**self.outcome, "drawSize": "4,000"}
        result = score([report], [outcome], self.observed, self.start)
        row = result["scored"][0]
        self.assertEqual(row["size_basis"], "interpolated")
        self.assertEqual(row["size_bounds"], [2000, 8000])
        self.assertEqual(row["baseline"], 490)
        self.assertEqual(result["summary"]["CEC"]["baseline_mean_interval_width"], 30)
        self.assertEqual(result["summary"]["CEC"]["challenger_mean_interval_width"], 20)
        for size in ("1,999", "8,001"):
            result = score([report], [{**outcome, "drawSize": size}], self.observed, self.start)
            self.assertEqual(result["scored"], [])
        del category["size_policy"]
        self.assertEqual(score([report], [outcome], self.observed, self.start)["scored"], [])

    def test_size_independent_policy_and_invalid_claims(self):
        report = copy.deepcopy(self.report)
        category = report["categories"]["CEC"]
        category["size_policy"] = "mean_last3_size_independent_v1"
        category["baseline_source"] = "mean_last3"
        result = score([report], [{**self.outcome, "drawSize": "7,000"}], self.observed, self.start)
        self.assertEqual(result["scored"][0]["size_basis"], "size_independent")
        category["baseline_source"] = "sandbox"
        with self.assertRaisesRegex(ValueError, "size-independent"):
            score([report], [self.outcome], self.observed, self.start)

    def test_interpolation_does_not_invent_missing_challenger_interval(self):
        report = copy.deepcopy(self.report)
        category = report["categories"]["CEC"]
        category["size_policy"] = "log_interpolate_within_grid_v1"
        category["by_size"].append({**category["by_size"][0], "size": 8000,
                                    "challenger_low": None, "challenger_high": None})
        result = score([report], [{**self.outcome, "drawSize": "4,000"}], self.observed, self.start)
        self.assertIsNone(result["scored"][0]["challenger_in_range"])
        self.assertIsNone(result["summary"]["CEC"]["challenger_mean_interval_width"])

    def test_excludes_ambiguous_same_day_category_rounds(self):
        second = {**self.outcome, "drawNumber": "101"}
        result = score([self.report], [self.outcome, second], self.observed, self.start)
        self.assertEqual(len(result["excluded"]), 2)
        self.assertEqual(result["summary"]["CEC"]["paired_rounds"], 0)

    def test_rejects_mixed_candidate_code_and_bad_intervals(self):
        changed = copy.deepcopy(self.report)
        changed["generated_at"] = "2026-12-10T12:00:00+00:00"
        changed["code_sha256"]["candidate"] = "d" * 64
        with self.assertRaisesRegex(ValueError, "code changed"):
            score([self.report, changed], [self.outcome], self.observed, self.start)
        report = copy.deepcopy(self.report)
        report["categories"]["CEC"]["by_size"][0]["challenger_low"] = None
        with self.assertRaisesRegex(ValueError, "Incomplete challenger interval"):
            score([report], [self.outcome], self.observed, self.start)

    def test_rejects_baseline_revision_changes_across_paired_rounds(self):
        later = copy.deepcopy(self.report)
        later["generated_at"] = "2026-12-17T12:00:00+00:00"
        later["forecast_archive"]["source_revision"] = "f" * 40
        outcome = {**self.outcome, "drawNumber": "101", "drawDate": "2026-12-18"}
        with self.assertRaisesRegex(ValueError, "Baseline model revision changed"):
            score([self.report, later], [self.outcome, outcome], self.observed, self.start)


if __name__ == "__main__":
    unittest.main()
