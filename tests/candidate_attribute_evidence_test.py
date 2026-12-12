import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from work.model_lab.candidate_attribute_evidence import ATTRIBUTE_SOURCES, analyze, summarize_csv


EDU = ATTRIBUTE_SOURCES["ircc_candidates_canadian_education_csv"]
OCC = ATTRIBUTE_SOURCES["ircc_candidates_occupation_fst_csv"]
HEADER = b"EN_YEAR\tEN_PROVINCE_TERRITORY\tEN_INVITATION_CATEGORY\tEN_CANADIAN_EDUCATION_LEVEL\tTOTAL\n"


class CandidateAttributeEvidenceTests(unittest.TestCase):
    def test_bounds_and_reported_regions_preserve_suppression(self):
        data = HEADER + (
            b"2025\tOntario\tCEC\tBachelor\t100\n"
            b"2025\tAlberta\tCEC\tBachelor\t--\n"
            b"2025\tYukon\tCEC\tMaster\t--\n"
        )
        bachelor, master = summarize_csv(data, EDU)
        self.assertEqual((bachelor["reported_lower"], bachelor["reported_upper"]), (98, 107))
        self.assertEqual((bachelor["numeric_cells"], bachelor["suppressed_cells"]), (1, 1))
        self.assertEqual(bachelor["published_numeric_sum"], 100)
        self.assertEqual(bachelor["regions"], ["Alberta", "Ontario"])
        self.assertIsNone(master["published_numeric_sum"])
        self.assertEqual((master["reported_lower"], master["reported_upper"]), (0, 5))

    def test_rejects_duplicate_unrounded_and_missing_category(self):
        row = b"2025\tOntario\tCEC\tBachelor\t100\n"
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            summarize_csv(HEADER + row + row, EDU)
        with self.assertRaisesRegex(ValueError, "unrounded"):
            summarize_csv(HEADER + b"2025\tOntario\tCEC\tBachelor\t101\n", EDU)
        with self.assertRaisesRegex(ValueError, "Missing invitation category"):
            summarize_csv(HEADER + b"2025\tOntario\t\tBachelor\t100\n", EDU)
        with self.assertRaisesRegex(ValueError, "Missing invitation category"):
            summarize_csv(b"EN_YEAR\tEN_PROVINCE_TERRITORY\tEN_CANADIAN_EDUCATION_LEVEL\tTOTAL\n"
                          b"2025\tOntario\tBachelor\t100\n", EDU)

    def test_occupation_does_not_invent_category(self):
        data = (b"EN_YEAR\tEN_PROVINCE_TERRITORY\tEN_OCCUPATION\tTOTAL\n"
                b"2024\tOntario\t0001 - Other\t--\n")
        group = summarize_csv(data, OCC)[0]
        self.assertIsNone(group["invitation_category"])
        self.assertEqual(group["attribute_value"], "0001 - Other")

    def test_requires_matching_verified_capture(self):
        data = HEADER + b"2025\tOntario\tCEC\tBachelor\t100\n"
        digest = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "snapshots").mkdir()
            (root / "observations").mkdir()
            (root / "snapshots" / digest).write_bytes(data)
            row = {**EDU, "status": "baseline", "sha256": digest,
                   "observed_at": "2026-12-12T20:00:00+00:00"}
            (root / "observations" / ("a" * 32 + ".json")).write_text(json.dumps({"sources": [row]}))
            result = analyze(root, EDU["id"], digest)
            self.assertEqual(result["source"]["sha256"], digest)
            self.assertEqual(result["groups"][0]["published_numeric_sum"], 100)
            with self.assertRaisesRegex(ValueError, "independently supplied"):
                analyze(root, EDU["id"], "b" * 64)
            (root / "snapshots" / digest).write_bytes(data + b"\n")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                analyze(root, EDU["id"], digest)


if __name__ == "__main__":
    unittest.main()
