import base64
import copy
import hashlib
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from work.model_lab.prospective_candidate import MODEL_ID
from work.model_lab import prospective_preregistration, prospective_score
from work.model_lab.prospective_preregistration import evaluate, verify_reviewed_protocol


class ProspectivePreregistrationTests(unittest.TestCase):
    def setUp(self):
        self.protocol = {
            "schema_version": 1,
            "repository": "GusDevil/Drawsight",
            "evaluation_id": "cec-forward-test-2027",
            "category": "CEC",
            "window_start": "2027-01-01",
            "window_end": "2028-01-01",
            "baseline": {"id": "production", "revision": "a" * 40},
            "candidate": {
                "model_id": MODEL_ID,
                "code_sha256": {"candidate": "b" * 64, "walk_forward_draws": "c" * 64, "typemap": "d" * 64},
            },
            "evaluation_code": {
                "revision": "5" * 40,
                "scorer_sha256": hashlib.sha256(Path(prospective_score.__file__).read_bytes()).hexdigest(),
                "gate_sha256": hashlib.sha256(Path(prospective_preregistration.__file__).read_bytes()).hexdigest(),
            },
            "thresholds": {
                "minimum_paired_rounds": 30,
                "minimum_pair_rate": 0.9,
                "minimum_mae_improvement": 0.05,
                "maximum_coverage_drop": 0.02,
            },
        }
        self.protocol_bytes = (json.dumps(self.protocol, indent=2) + "\n").encode()
        self.head_sha = "1" * 40
        self.merge_sha = "2" * 40
        self.pr = {
            "state": "closed", "merged": True, "merged_at": "2026-12-20T12:00:00Z",
            "merge_commit_sha": self.merge_sha,
            "user": {"login": "author"},
            "head": {"sha": self.head_sha},
            "base": {"repo": {"full_name": "GusDevil/Drawsight"}, "ref": "main"},
        }
        self.reviews = [[{
            "state": "APPROVED", "commit_id": self.head_sha, "submitted_at": "2026-12-19T12:00:00Z",
            "user": {"login": "reviewer", "type": "User"},
        }]]

    def verify(self, path, pr=None, reviews=None, content=None):
        def fetch(endpoint, paginate=False):
            if endpoint.endswith("/pulls/7"):
                return pr if pr is not None else self.pr
            if endpoint.endswith("/pulls/7/reviews"):
                return self.reviews if reviews is None else reviews
            if endpoint.endswith(f"/compare/{self.merge_sha}...main"):
                return {"status": "identical"}
            if "/contents/" in endpoint:
                if "/contents/docs/model-evaluations/" in endpoint:
                    body = self.protocol_bytes if content is None else content
                elif endpoint.startswith("repos/GusDevil/Drawsight/contents/work/model_lab/prospective_score.py?"):
                    body = Path(prospective_score.__file__).read_bytes()
                elif endpoint.startswith(
                        "repos/GusDevil/Drawsight/contents/work/model_lab/prospective_preregistration.py?"):
                    body = Path(prospective_preregistration.__file__).read_bytes()
                else:
                    raise AssertionError(endpoint)
                return {"encoding": "base64", "content": base64.b64encode(body).decode()}
            raise AssertionError(endpoint)
        return verify_reviewed_protocol(path, "7", fetch)

    def test_requires_exact_reviewed_bytes_and_distinct_human_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "protocol.json"
            path.parent.mkdir(exist_ok=True)
            # The verifier intentionally accepts only repository protocol paths.
            repo = Path(temp) / "docs/model-evaluations"
            repo.mkdir(parents=True)
            path = repo / "cec-2027.json"
            path.write_bytes(self.protocol_bytes)
            with self.assertRaisesRegex(ValueError, "under docs/model-evaluations"):
                self.verify(path)

    def test_verifies_merged_and_reviewed_protocol_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "docs/model-evaluations"
            repo.mkdir(parents=True)
            path = repo / "cec-2027.json"
            path.write_bytes(self.protocol_bytes)
            # Run from a repo-relative path to satisfy the protocol-path contract.
            original = Path.cwd()
            try:
                import os
                os.chdir(temp)
                verified = self.verify(Path("docs/model-evaluations/cec-2027.json"))
            finally:
                os.chdir(original)
        self.assertEqual(verified["protocol_sha256"], hashlib.sha256(self.protocol_bytes).hexdigest())
        self.assertTrue(verified["reviewed_before_window"])

    def test_rejects_self_approval_stale_review_and_unmerged_protocol(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "docs/model-evaluations"
            repo.mkdir(parents=True)
            (repo / "cec-2027.json").write_bytes(self.protocol_bytes)
            original = Path.cwd()
            try:
                import os
                os.chdir(temp)
                path = Path("docs/model-evaluations/cec-2027.json")
                self.reviews = [[{**self.reviews[0][0], "user": {"login": "author", "type": "User"}}]]
                with self.assertRaisesRegex(ValueError, "No independent human approval"):
                    self.verify(path)
                self.reviews = [[{**self.reviews[0][0], "user": {"login": "reviewer", "type": "User"},
                                  "commit_id": "3" * 40}]]
                with self.assertRaisesRegex(ValueError, "No independent human approval"):
                    self.verify(path)
                self.reviews = [[{**self.reviews[0][0], "commit_id": self.head_sha}]]
                with self.assertRaisesRegex(ValueError, "not merged"):
                    self.verify(path, pr={**self.pr, "merged": False})
            finally:
                os.chdir(original)

    def test_protocol_requires_future_window_frozen_hashes_and_strict_thresholds(self):
        from work.model_lab.prospective_preregistration import validate_protocol
        bad = copy.deepcopy(self.protocol)
        bad["window_end"] = "2027-06-01"
        with self.assertRaisesRegex(ValueError, "at least"):
            validate_protocol(bad)
        bad = copy.deepcopy(self.protocol)
        bad["thresholds"]["minimum_paired_rounds"] = 10
        with self.assertRaisesRegex(ValueError, "weaker"):
            validate_protocol(bad)
        bad = copy.deepcopy(self.protocol)
        bad["candidate"]["code_sha256"]["candidate"] = "x" * 64
        with self.assertRaisesRegex(ValueError, "candidate identity"):
            validate_protocol(bad)

    def test_later_changes_requested_supersedes_earlier_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "docs/model-evaluations"
            repo.mkdir(parents=True)
            (repo / "cec-2027.json").write_bytes(self.protocol_bytes)
            original = Path.cwd()
            try:
                import os
                os.chdir(temp)
                path = Path("docs/model-evaluations/cec-2027.json")
                approved = self.reviews[0][0]
                changes = {**approved, "state": "CHANGES_REQUESTED", "submitted_at": "2026-12-19T13:00:00Z"}
                with self.assertRaisesRegex(ValueError, "No independent human approval"):
                    self.verify(path, reviews=[[changes, approved]])
                reapproved = {**approved, "submitted_at": "2026-12-19T14:00:00Z"}
                self.assertTrue(self.verify(path, reviews=[[reapproved, changes, approved]])["reviewed_before_window"])
                with self.assertRaisesRegex(ValueError, "No independent human approval"):
                    self.verify(path, reviews=[[approved, {**changes, "submitted_at": approved["submitted_at"]}]])
            finally:
                os.chdir(original)

    def test_evaluation_requires_baseline_and_candidate_identity_and_blocks_shortfalls(self):
        score = {
            "model_id": MODEL_ID,
            "scorer_sha256": self.protocol["evaluation_code"]["scorer_sha256"],
            "official_observed_at": "2028-01-02T00:00:00+00:00",
            "scored": [{
                "round": str(index + 1),
                "type": "CEC", "date": date(2027, 2, 1).isoformat(), "baseline_revision": "a" * 40,
                "candidate_code_sha256": self.protocol["candidate"]["code_sha256"],
                "baseline_error": 10, "challenger_error": 0,
                "baseline_in_range": True, "challenger_in_range": True,
            } for index in range(30)],
            "excluded": [],
            "summary": {"CEC": {
                "baseline_mae": 1, "challenger_mae": 1, "baseline_interval_coverage": 0,
                "challenger_interval_coverage": 0, "challenger_interval_count": 0,
            }},
        }
        verified = {"protocol": self.protocol, "protocol_sha256": "e" * 64, "pull_request": 7}
        report = evaluate(score, verified)
        self.assertEqual(report["status"], "eligible_for_independent_review")
        self.assertEqual(report["promotion_status"], "blocked")
        outside = copy.deepcopy(score["scored"][0])
        outside.update({"round": "outside", "date": "2026-12-31", "baseline_error": 1000, "challenger_error": 0})
        score["scored"].append(outside)
        report = evaluate(score, verified)
        self.assertEqual(report["paired_rounds"], 30)
        self.assertEqual(report["baseline_mae"], 10)
        altered = copy.deepcopy(score)
        altered["scored"][0]["baseline_revision"] = "f" * 40
        self.assertIn("frozen protocol", evaluate(altered, verified)["reasons"][0])
        altered = copy.deepcopy(score)
        altered["summary"]["CEC"]["challenger_mae"] = 99
        self.assertEqual(evaluate(altered, verified)["status"], "eligible_for_independent_review")
        altered = copy.deepcopy(score)
        altered["scored"][0]["challenger_in_range"] = False
        self.assertIn("coverage", evaluate(altered, verified)["reasons"][0])
        altered = copy.deepcopy(score)
        altered["scored"][0]["round"] = altered["scored"][1]["round"]
        self.assertIn("round identities", evaluate(altered, verified)["reasons"][0])
        altered = copy.deepcopy(score)
        altered["official_observed_at"] = "2027-12-31T23:59:59+00:00"
        self.assertIn("full window has closed", evaluate(altered, verified)["reasons"][0])


if __name__ == "__main__":
    unittest.main()
