import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from work.model_lab.candidate_age_evidence import analyze, summarize_age_csv
from work.model_lab.source_monitor import SOURCES


HEADER = b"EN_YEAR\tEN_PROVINCE_TERRITORY\tEN_INVITATION_CATEGORY\tEN_AGE\tTOTAL\n"


class CandidateAgeEvidenceTests(unittest.TestCase):
    def test_suppressed_cells_remain_separate_from_published_counts(self):
        data = HEADER + (
            b"2025\tOntario\tCEC\t19 to 29 years old\t100\n"
            b"2025\tAlberta\tCEC\t19 to 29 years old\t--\n"
            b"2025\tYukon\tCEC\t30 to 39 years old\t--\n"
        )
        groups = summarize_age_csv(data)
        self.assertEqual(groups[0]["published_numeric_sum"], 100)
        self.assertEqual(groups[0]["suppressed_cells"], 1)
        self.assertEqual(groups[0]["reported_cells"], 2)
        self.assertEqual(groups[1]["suppressed_cells"], 1)
        self.assertIsNone(groups[1]["published_numeric_sum"])

    def test_rejects_duplicate_cells_and_unrounded_counts(self):
        row = b"2025\tOntario\tCEC\t19 to 29 years old\t100\n"
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            summarize_age_csv(HEADER + row + row)
        with self.assertRaisesRegex(ValueError, "unrounded"):
            summarize_age_csv(HEADER + b"2025\tOntario\tCEC\t19 to 29 years old\t101\n")

    def test_analysis_requires_matching_captured_sources_and_expected_hash(self):
        data = HEADER + b"2025\tOntario\tCEC\t19 to 29 years old\t100\n"
        metadata = b'{"success":true,"result":{"id":"593e9165-c6ce-4f9b-b519-03d315f92cd4"}}'
        sources = {source["id"]: source for source in SOURCES}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "snapshots").mkdir()
            (root / "observations").mkdir()
            rows = []
            for source_id, content in (("ircc_candidates_age_csv", data), ("ircc_candidates_catalog", metadata)):
                digest = hashlib.sha256(content).hexdigest()
                (root / "snapshots" / digest).write_bytes(content)
                rows.append({**sources[source_id], "status": "baseline", "sha256": digest,
                             "observed_at": "2026-12-12T20:00:00+00:00"})
            (root / "observations" / ("a" * 32 + ".json")).write_text(json.dumps({"sources": rows}))
            result = analyze(root, hashlib.sha256(data).hexdigest())
            self.assertEqual(result["groups"][0]["published_numeric_sum"], 100)
            with self.assertRaisesRegex(ValueError, "independently supplied"):
                analyze(root, "b" * 64)


if __name__ == "__main__":
    unittest.main()
