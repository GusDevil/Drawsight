import copy
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from work.model_lab.category_reliability import evaluate_intervals
from work.model_lab.integration_audit import audit_specialists, candidate_audit, index
from work.model_lab.research_advancement import evaluate
from work.model_lab.size_challenger import evaluate as evaluate_sizes


def candidates():
    common = {
        "canadian_education_points_estimate": 15, "french_bonus_points_estimate": 50,
        "sibling_estimate": True, "canadian_work_length_points": 70,
        "eligible_occupation_points_scenario": 20, "qualifying_job_offer_value_scenario": 140,
        "job_offer_points_scenario": 70, "occupation_points_scenario": 0,
    }
    return [
        {**common, "crs_estimate": 500, "nominated_estimate": False, "nomination_increment_points": 520},
        {**common, "crs_estimate": 900, "nominated_estimate": True, "nomination_increment_points": 520},
    ]


class IntegrationAuditTests(unittest.TestCase):
    def test_synthetic_candidate_invariants_and_policy_arithmetic(self):
        report = {"seed": 7, "pool_total": 2, "bands": {"0-500": 1, "501-1200": 1},
                  "as_of": "2026-12-12", "points_policy": "lmi_challenger"}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "candidates.csv.gz"
            data = candidates()
            pd.DataFrame(data).to_csv(path, index=False)
            self.assertEqual(candidate_audit(path, report)["synthetic_candidates_checked"], 2)
            data[1]["nomination_increment_points"] = 600
            pd.DataFrame(data).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "cap violated"):
                candidate_audit(path, report)
            data = candidates()
            data[0]["job_offer_points_scenario"] = 0
            pd.DataFrame(data).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "Work-or-offer"):
                candidate_audit(path, report)
            data = candidates()
            data[0]["crs_estimate"] = 1201
            pd.DataFrame(data).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "integer CRS range"):
                candidate_audit(path, report)

    def test_duplicate_draws_fail_closed(self):
        row = {"date": "2026-01-01", "type": "CEC", "round": "1"}
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            index([row, row])

    def test_specialist_outputs_are_bound_to_matching_forecasts(self):
        source = [{
            "round": "1", "date": "2026-01-02", "latest_input_date": "2026-01-01",
            "type": "CEC", "actual_size": 1100, "actual_cutoff": 510,
            "size_experts": {"last": 1000}, "shared_size": 1200,
            "cutoff": {"last_size": 500, "shared_size": 505},
        }]
        collaboration = {"input_sha256": "history", "predictions": source}
        advancement = {"input_sha256": "history", "collaboration_sha256": "ledger",
                       "predictions": evaluate(source)}
        reliability = {
            "input_sha256": "history", "collaboration_sha256": "ledger",
            "method": {"nominal_coverage": 0.9},
            "predictions": evaluate_intervals(advancement["predictions"]),
        }
        sizes = {"input_sha256": "history", "collaboration_sha256": "ledger",
                 "predictions": evaluate_sizes(source)}
        self.assertEqual(audit_specialists(collaboration, advancement, reliability, sizes, "ledger")
                         ["size_predictions_checked"], 1)
        changed = copy.deepcopy(sizes)
        changed["predictions"][0]["selected"] += 1
        with self.assertRaisesRegex(ValueError, "Size challenger ledger mismatch"):
            audit_specialists(collaboration, advancement, reliability, changed, "ledger")
        changed = copy.deepcopy(reliability)
        changed["collaboration_sha256"] = "different"
        with self.assertRaisesRegex(ValueError, "collaboration mismatch"):
            audit_specialists(collaboration, advancement, changed, sizes, "ledger")


if __name__ == "__main__":
    unittest.main()
