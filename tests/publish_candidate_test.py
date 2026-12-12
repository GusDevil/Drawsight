import copy
import hashlib
import json
import unittest

from work.model_lab.prospective_candidate import MODEL_ID
from work.model_lab.publish_candidate import public_report


class PublishCandidateTests(unittest.TestCase):
    def setUp(self):
        self.forecast = {
            "generated_at_utc": "2026-12-12T23:00:30+00:00",
            "types": {"CEC": {"next": {"rows": [
                {"size": 2000, "cutoff": 510, "low": 500, "high": 520}
            ]}}},
        }
        self.forecast_bytes = json.dumps(self.forecast).encode()
        self.candidate = {
            "schema_version": 1, "model_id": MODEL_ID,
            "generated_at": "2026-12-12T23:01:00+00:00",
            "site_generated_at": self.forecast["generated_at_utc"],
            "input_sha256": {"site_forecasts": hashlib.sha256(self.forecast_bytes).hexdigest()},
            "code_sha256": {"private": "do not publish"},
            "categories": {"CEC": {"challenger_method": "private", "by_size": [{
                "size": 2000, "baseline": 510, "baseline_low": 500, "baseline_high": 520,
                "challenger": 512, "challenger_low": 502, "challenger_high": 522,
            }]}},
        }

    def test_publishes_only_minimal_paired_values(self):
        result = public_report(self.candidate, self.forecast_bytes)
        self.assertEqual(result["categories"]["CEC"], [{"size": 2000, "cutoff": 512, "low": 502, "high": 522}])
        self.assertNotIn("private", json.dumps(result))

    def test_rejects_stale_forecasts_and_mismatched_baseline(self):
        with self.assertRaisesRegex(ValueError, "forecast bytes"):
            public_report(self.candidate, self.forecast_bytes + b" ")
        candidate = copy.deepcopy(self.candidate)
        candidate["categories"]["CEC"]["by_size"][0]["baseline"] = 511
        with self.assertRaisesRegex(ValueError, "baseline"):
            public_report(candidate, self.forecast_bytes)

    def test_rejects_invalid_range_and_preserves_missing_range(self):
        candidate = copy.deepcopy(self.candidate)
        pair = candidate["categories"]["CEC"]["by_size"][0]
        pair["challenger_low"] = None
        with self.assertRaisesRegex(ValueError, "cutoff"):
            public_report(candidate, self.forecast_bytes)
        pair["challenger_high"] = None
        self.assertIsNone(public_report(candidate, self.forecast_bytes)["categories"]["CEC"][0]["low"])

    def test_rejects_unpaired_sizes_and_earlier_generation(self):
        candidate = copy.deepcopy(self.candidate)
        candidate["categories"]["CEC"]["by_size"][0]["size"] = 3000
        with self.assertRaisesRegex(ValueError, "size or baseline"):
            public_report(candidate, self.forecast_bytes)
        candidate = copy.deepcopy(self.candidate)
        candidate["generated_at"] = "2026-12-12T23:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "generation time"):
            public_report(candidate, self.forecast_bytes)


if __name__ == "__main__":
    unittest.main()
