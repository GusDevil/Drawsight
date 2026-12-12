import json
import tempfile
import unittest
from pathlib import Path

from work.model_lab.noc_eligibility import build_matrix, write_csv


class NocEligibilityTests(unittest.TestCase):
    def test_build_matrix_marks_only_supported_fields(self):
        root = Path(__file__).resolve().parents[1]
        rows = build_matrix(root)

        self.assertEqual(len(rows), 438)
        self.assertEqual(len({row["noc_2021"] for row in rows}), 438)
        self.assertEqual(sum(row["teer_0_to_3_screen"] for row in rows), 372)
        self.assertEqual(sum(row["listed_lmif_points_2026"] is not None for row in rows), 186)
        self.assertTrue(all(row["fst_occupation_eligibility"] == "unknown_not_in_local_source" for row in rows))
        self.assertTrue(all(row["noc_employment_requirements"] == "not_joined" for row in rows))
        self.assertTrue(all(row["age_education_joint_prior"] == "not_observed" for row in rows))

    def test_requirements_join_is_keyed_by_noc(self):
        root = Path(__file__).resolve().parents[1]
        rows = build_matrix(root, root / "work/model_lab/noc_2021_requirements.json")
        row = next(r for r in rows if r["noc_2021"] == "21211")
        self.assertTrue(json.loads(row["noc_employment_requirements"]))
        self.assertEqual(row["age_education_joint_prior"], "not_observed")

    def test_rejects_lmif_code_absent_from_noc_inventory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "work/pipeline").mkdir(parents=True)
            (root / "work/pipeline/noc_2021.json").write_text(json.dumps({
                "nocs": [{"code": "10010", "title": "Example", "teer": 0}],
            }), encoding="utf-8")
            (root / "work/pipeline/highwage_2026.json").write_text(json.dumps({
                "nocs": [{"code": "99999", "name": "Unmatched", "level": 20}],
            }), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "missing from NOC list"):
                build_matrix(root)

    def test_writes_machine_readable_csv(self):
        row = {
            "noc_2021": "10010",
            "title": "Example",
            "teer": 0,
            "teer_0_to_3_screen": True,
            "fst_occupation_eligibility": "unknown_not_in_local_source",
            "listed_lmif_points_2026": None,
            "noc_employment_requirements": "not_joined",
            "age_education_joint_prior": "not_observed",
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "matrix.csv"
            write_csv([row], output)
            content = output.read_text(encoding="utf-8")
            self.assertIn("noc_2021,title,teer", content)
            self.assertIn("unknown_not_in_local_source", content)


if __name__ == "__main__":
    unittest.main()
