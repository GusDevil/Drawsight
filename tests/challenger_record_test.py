import copy
import unittest
from datetime import datetime, timezone

from work.model_lab.challenger_record import add_entry, score_rounds
from work.model_lab.prospective_candidate import MODEL_ID


class ChallengerRecordTests(unittest.TestCase):
    def setUp(self):
        self.observed = datetime(2026, 12, 11, 14, tzinfo=timezone.utc)
        self.receipt = {"status": "archived", "run_id": "1", "attempt": "1",
                        "prefix": "prospective-candidate-evidence/machine/1-1/",
                        "manifest_sha256": "a" * 64, "candidate_sha256": "b" * 64}
        self.candidate = {
            "schema_version": 1, "model_id": MODEL_ID, "generated_at": "2026-12-11T12:00:00+00:00",
            "site_generated_at": "2026-12-11T11:00:00+00:00",
            "code_sha256": {"candidate": "a" * 64, "walk_forward_draws": "b" * 64, "typemap": "c" * 64},
            "forecast_archive": {"source_revision": "a" * 40},
            "categories": {"CEC": {"baseline_source": "sandbox", "by_size": [
                {"size": 2000, "baseline": 500, "baseline_low": 490, "baseline_high": 510,
                 "challenger": 495, "challenger_low": 485, "challenger_high": 505}]}},
        }
        self.manifest = {"recorded_at": "2026-12-11T13:00:00+00:00"}
        self.public = {"schema_version": 1, "generated_at": self.candidate["generated_at"],
                       "site_generated_at": self.candidate["site_generated_at"],
                       "categories": {"CEC": [{"size": 2000, "cutoff": 495, "low": 485, "high": 505}]}}
        self.outcome = {"drawNumber": "100", "drawDate": "2026-12-12", "drawName": "Canadian Experience Class",
                        "drawSize": "2,000", "drawCRS": "497"}
        self.index = add_entry({"schema_version": 1, "entries": []}, self.receipt, self.public,
                               self.load, self.observed)

    def load(self, receipt):
        return self.candidate, self.manifest

    def result(self, rounds):
        return score_rounds(self.index, rounds, datetime(2026, 12, 20, tzinfo=timezone.utc), self.load)["rounds"]

    def test_scored_miss_and_same_day_exclusion(self):
        results = self.result([self.outcome, {**self.outcome, "drawNumber": "99", "drawDate": "2026-12-11"}])
        self.assertEqual(results[0]["status"], "excluded")
        self.assertEqual(results[1]["challenger_error"], -2)
        self.assertTrue(results[1]["challenger_in_range"])

    def test_latest_observed_candidate_without_size_does_not_fall_back(self):
        index = copy.deepcopy(self.index)
        new_receipt = {**self.receipt, "run_id": "2", "prefix": "prospective-candidate-evidence/machine/2-1/"}
        candidate = copy.deepcopy(self.candidate)
        candidate["generated_at"] = "2026-12-11T15:00:00+00:00"
        candidate["categories"]["CEC"]["by_size"][0]["size"] = 3000
        manifest = {"recorded_at": "2026-12-11T16:00:00+00:00"}
        public = {**self.public, "generated_at": candidate["generated_at"],
                  "categories": {"CEC": [{"size": 3000, "cutoff": 495, "low": 485, "high": 505}]}}
        load = lambda receipt: (candidate, manifest) if receipt["run_id"] == "2" else self.load(receipt)
        add_entry(index, new_receipt, public, load, datetime(2026, 12, 11, 17, tzinfo=timezone.utc))
        result = score_rounds(index, [self.outcome], datetime(2026, 12, 20, tzinfo=timezone.utc), load)
        self.assertIn("actual size", result["rounds"][0]["reason"])

    def test_ambiguous_rounds_and_revised_actual(self):
        second = {**self.outcome, "drawNumber": "101"}
        self.assertTrue(all(r["status"] == "excluded" for r in self.result([self.outcome, second])))
        self.assertEqual(self.result([{**self.outcome, "drawCRS": "500"}])[0]["challenger_error"], -5)

    def test_public_record_labels_interpolation_and_keeps_bounds(self):
        category = self.candidate["categories"]["CEC"]
        category["size_policy"] = "log_interpolate_within_grid_v1"
        category["by_size"].append({**category["by_size"][0], "size": 8000,
                                    "baseline": 480, "baseline_low": 470, "baseline_high": 490})
        row = self.result([{**self.outcome, "drawSize": "4,000"}])[0]
        self.assertEqual(row["status"], "scored")
        self.assertEqual(row["size_basis"], "interpolated")
        self.assertEqual(row["size_bounds"], [2000, 8000])
        self.assertEqual(row["challenger_low"], 485)

    def test_rejects_mismatched_public_values_and_index_timing(self):
        public = copy.deepcopy(self.public)
        public["categories"]["CEC"][0]["cutoff"] = 400
        with self.assertRaisesRegex(ValueError, "values"):
            add_entry({"schema_version": 1, "entries": []}, self.receipt, public, self.load, self.observed)
        index = copy.deepcopy(self.index)
        index["entries"][0]["archived_at"] = "2026-12-10T00:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "timing"):
            score_rounds(index, [self.outcome], self.observed, self.load)


if __name__ == "__main__":
    unittest.main()
