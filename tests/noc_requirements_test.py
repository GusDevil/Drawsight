import gzip
import tempfile
import unittest
from pathlib import Path

from work.model_lab.noc_requirements import ROOT, build_extract, parse_requirements


class NocRequirementsTests(unittest.TestCase):
    def test_extract_covers_local_inventory_and_preserves_requirements(self):
        source = ROOT / "work/model_lab/sources/noc_2021_v1_elements_bcgov.csv.gz"
        result = build_extract(source, ROOT / "work/pipeline/noc_2021.json")
        rows = result["occupations"]
        self.assertEqual(len(rows), 516)
        self.assertEqual(sum(r["in_local_ee_noc_inventory"] for r in rows), 438)
        self.assertTrue(all(r["requirements"] for r in rows))
        data_scientist = next(r for r in rows if r["noc_2021"] == "21211")
        self.assertIn("usually required", " ".join(data_scientist["requirements"]))
        self.assertNotIn("eligibility", data_scientist)

    def test_rejects_bad_schema_and_conflicting_titles(self):
        with self.assertRaisesRegex(ValueError, "missing required columns"):
            parse_requirements("code,text\n12345,test\n")
        text = (
            "Code - NOC 2021 V1.0,Class title,Element Type Label English,Element Description English\n"
            "21211,First,Employment requirements,One\n"
            "21211,Second,Employment requirements,Two\n"
        )
        with self.assertRaisesRegex(ValueError, "Conflicting titles"):
            parse_requirements(text)

    def test_rejects_source_with_unexpected_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "source.csv.gz"
            path.write_bytes(gzip.compress(b"not the source"))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                build_extract(path, ROOT / "work/pipeline/noc_2021.json")


if __name__ == "__main__":
    unittest.main()
