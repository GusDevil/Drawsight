import hashlib
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from work.model_lab.rebuild_pool_walkforward import BANDS
from work.model_lab.snapshot_vintage_audit import ROUND_SOURCES, collect_observations, evaluate, extract_snapshots
from work.model_lab.source_monitor import save_observation


def feed(count=10):
    row = {"drawNumber": "1", "drawDate": "2026-01-03", "drawDistributionAsOn": "January 1, 2026",
           "dd18": str(count * len(BANDS))}
    row.update({field: str(count) for _, _, _, field in BANDS})
    return json.dumps({"rounds": [row]}).encode()


class SnapshotVintageAuditTests(unittest.TestCase):
    def test_only_matching_archive_before_target_supports_input(self):
        data = feed()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sha = hashlib.sha256(data).hexdigest()
            (root / "snapshots").mkdir()
            (root / "snapshots" / sha).write_bytes(data)
            source = {**ROUND_SOURCES["ircc_rounds_complete"], "status": "baseline", "sha256": sha,
                      "observed_at": "2026-01-02T23:59:59+00:00"}
            save_observation(root, {"sources": [source]})
            evidence, invalid = collect_observations(root)
            self.assertEqual(invalid, 0)
            local = [{"asof": date(2026, 1, 1), "bands": tuple([10] * len(BANDS))}]
            predictions = [{"target_asof": "2026-01-03", "input_asof": "2026-01-01",
                            "previous_input_asof": None}]
            self.assertTrue(evaluate(predictions, local, evidence)[0]["all_input_snapshots_archived"])
            evidence[0]["snapshots"]["2026-01-01"] = tuple([11] * len(BANDS))
            self.assertFalse(evaluate(predictions, local, evidence)[0]["all_input_snapshots_archived"])
            evidence[0]["snapshots"]["2026-01-01"] = local[0]["bands"]
            predictions[0]["target_asof"] = "2026-01-02"
            self.assertFalse(evaluate(predictions, local, evidence)[0]["all_input_snapshots_archived"])
            (root / "snapshots" / sha).write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                collect_observations(root)

    def test_unexpected_ircc_rounds_url_is_rejected(self):
        data = feed()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sha = hashlib.sha256(data).hexdigest()
            (root / "snapshots").mkdir()
            (root / "snapshots" / sha).write_bytes(data)
            source = {**ROUND_SOURCES["ircc_rounds_complete"], "status": "baseline", "sha256": sha,
                      "observed_at": "2026-01-02T00:00:00+00:00"}
            save_observation(root, {"sources": [source]})
            evidence, _ = collect_observations(root)
            self.assertEqual(len(evidence), 1)
            source["url"] = "https://example.com/feed.json"
            save_observation(root, {"sources": [source]})
            with self.assertRaisesRegex(ValueError, "Unexpected IRCC source URL"):
                collect_observations(root)

    def test_conflicting_versions_and_malformed_rows_do_not_certify_counts(self):
        payload = json.loads(feed())
        revised = json.loads(feed(11))["rounds"][0]
        payload["rounds"].append(revised)
        payload["rounds"].append({"drawDistributionAsOn": "not a date"})
        snapshots, invalid = extract_snapshots(json.dumps(payload).encode())
        self.assertNotIn("2026-01-01", snapshots)
        self.assertEqual(invalid, 1)


if __name__ == "__main__":
    unittest.main()
