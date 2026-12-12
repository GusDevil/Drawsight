import base64
import hashlib
import unittest
from unittest.mock import patch

from work.model_lab.research_references import check_references, discover, inspect_reference, validate_references


REFERENCE = {"id": "test", "repo": "example/project", "path": "docs/file.rst",
             "topic": "validation", "anchors": ["time series"]}


def getter(content, bad_hash=False):
    blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()

    def get(endpoint):
        if endpoint == "repos/example/project":
            return {"private": False, "full_name": "example/project"}
        if "/commits?" in endpoint:
            return [{"sha": "a" * 40}]
        return {"path": "docs/file.rst", "type": "file", "encoding": "base64",
                "sha": "b" * 40 if bad_hash else blob,
                "content": base64.b64encode(content).decode()}

    return get


class ResearchReferencesTests(unittest.TestCase):
    def test_pins_reference_and_checks_git_blob(self):
        row = inspect_reference(REFERENCE, getter(b"Time series validation"))
        self.assertIn("/blob/" + "a" * 40 + "/", row["url"])
        self.assertTrue(row["anchors_found"]["time series"])
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            inspect_reference(REFERENCE, getter(b"wrong", bad_hash=True))

    def test_changes_are_tracked_and_failures_preserve_previous_state(self):
        with patch("work.model_lab.research_references.REFERENCES", (REFERENCE,)):
            report, state = check_references({}, getter(b"Time series one"))
            self.assertEqual(report["sources"][0]["status"], "baseline")
            report, state = check_references(state, getter(b"Time series one"))
            self.assertEqual(report["sources"][0]["status"], "unchanged")
            report, state = check_references(state, getter(b"Time series two"))
            self.assertEqual(report["sources"][0]["status"], "changed")
            report, new_state = check_references(state, getter(b"tampered", bad_hash=True))
            self.assertEqual(report["sources"][0]["status"], "unavailable")
            self.assertEqual(state, new_state)

    def test_expanding_catalog_rejects_duplicate_or_unsafe_paths(self):
        expanded = [dict(REFERENCE, id=f"test{i}") for i in range(8)]
        self.assertEqual(len(validate_references(expanded)), 8)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_references([REFERENCE, REFERENCE])
        for invalid in ("../secret", "/etc/passwd"):
            with self.assertRaisesRegex(ValueError, "Invalid"):
                validate_references([dict(REFERENCE, path=invalid)])
        with self.assertRaisesRegex(ValueError, "public repository"):
            inspect_reference(REFERENCE, lambda _: {"private": True, "full_name": "example/project"})

    def test_discovery_paginates_and_marks_unverified_results(self):
        seen = []

        def get(endpoint):
            seen.append(endpoint)
            page = int(endpoint.rsplit("=", 1)[1])
            count = 100 if page == 1 else 1
            return {"total_count": 101, "items": [
                {"private": False, "full_name": f"example/project{page}-{i}",
                 "html_url": "https://github.com/example/project", "description": None,
                 "stargazers_count": 0} for i in range(count)
            ]}

        result = discover("forecast calibration", get)
        self.assertEqual(len(result["results"]), 101)
        self.assertFalse(result["incomplete"])
        self.assertEqual(len(seen), 2)
        self.assertIn("is%3Apublic", seen[0])
        self.assertIn("unverified", result["note"])

    def test_discovery_exposes_provider_limit_and_incomplete_searches(self):
        def get(endpoint):
            page = int(endpoint.rsplit("=", 1)[1])
            return {"total_count": 1200, "incomplete_results": page == 1, "items": [
                {"private": False, "full_name": f"example/r{page}-{i}",
                 "html_url": "https://github.com/example/project", "description": None,
                 "stargazers_count": 0} for i in range(100)
            ]}

        result = discover("pool forecast", get)
        self.assertEqual(len(result["results"]), 1000)
        self.assertTrue(result["provider_cap_reached"])
        self.assertTrue(result["incomplete"])


if __name__ == "__main__":
    unittest.main()
