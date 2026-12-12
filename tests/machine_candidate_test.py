import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from work.model_lab.machine_candidate import build


class MachineCandidateTests(unittest.TestCase):
    def setUp(self):
        self.forecast = {"prefix": "prospective-forecast-evidence/machine/123-1/", "manifest_sha256": "a" * 64}
        self.source = {"prefix": "official-source-evidence/machine/123-1/", "manifest_sha256": "b" * 64}
        self.now = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)

    def run_build(self, latest, linked=None):
        def restore_forecast(destination, *args):
            destination.mkdir()
            (destination / "manifest.json").write_text(json.dumps({
                "official_evidence_manifest_sha256": linked or "b" * 64
            }))
            path = destination / "work/ee_model/data/ircc_rounds.csv"
            path.parent.mkdir(parents=True)
            path.write_text(f"round,date,type,itas,crs\n1,{latest},CEC,500,500\n")

        def restore_source(destination, *args):
            destination.mkdir()

        with patch("work.model_lab.machine_candidate.frozen_forecast_archive.restore", side_effect=restore_forecast), \
             patch("work.model_lab.machine_candidate.s3_evidence_archive.restore", side_effect=restore_source), \
             patch("work.model_lab.machine_candidate.prospective_candidate_archive.archive",
                   return_value={"prefix": "candidate/", "manifest_sha256": "c" * 64}) as archive:
            result = build(self.forecast, self.source, "bucket", "https://example.com", "auto", "123", "1",
                           now=self.now)
            return result, archive.call_count

    def test_archives_only_with_prior_day_inputs(self):
        result, calls = self.run_build("2026-12-11")
        self.assertEqual(result["status"], "archived")
        self.assertEqual(result["manifest_sha256"], "c" * 64)
        self.assertEqual(calls, 1)

    def test_same_day_is_deferred_without_archiving(self):
        result, calls = self.run_build("2026-12-12")
        self.assertEqual(result["status"], "deferred")
        self.assertEqual(calls, 0)

    def test_unlinked_source_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "not linked"):
            self.run_build("2026-12-11", linked="d" * 64)

    def test_wrong_receipt_identity_is_rejected(self):
        self.source["prefix"] = "official-source-evidence/machine/999-1/"
        with self.assertRaisesRegex(ValueError, "receipts"):
            build(self.forecast, self.source, "bucket", "https://example.com", "auto", "123", "1",
                  now=self.now)


if __name__ == "__main__":
    unittest.main()
