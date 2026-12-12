import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from work.model_lab.source_evidence_import import import_evidence
from work.model_lab.source_monitor import SOURCES, check_sources, save_observation


class SourceEvidenceImportTests(unittest.TestCase):
    def test_imports_and_deduplicates_verified_bytes(self):
        source = next(s for s in SOURCES if s["id"] == "ircc_rounds_complete")
        data = b'{"rounds":[{"drawNumber":"1","drawDate":"2026-01-01"}]}'
        sha = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            artifact, state = root / "artifact", root / "state"
            (artifact / "snapshots").mkdir(parents=True)
            blob = artifact / "snapshots" / sha
            blob.write_bytes(data)
            save_observation(artifact, {"sources": [{**source, "status": "baseline", "sha256": sha,
                                                    "observed_at": "2026-01-02T00:00:00+00:00"}]})
            self.assertEqual(import_evidence(artifact, state),
                             {"reports_checked": 1, "files_added": 2, "baselines_restored": 0})
            self.assertEqual(import_evidence(artifact, state)["files_added"], 0)
            self.assertEqual((state / "snapshots" / sha).read_bytes(), data)
            self.assertEqual(import_evidence(artifact, state, restore_monitor_state=True)["baselines_restored"], 1)
            baseline = json.loads((state / "last_successful.json").read_text(encoding="utf-8"))
            newer = b'{"rounds":[{"drawNumber":"2","drawDate":"2026-01-03"}]}'
            rows, _, _ = check_sources([source], baseline, "now", lambda _: newer,
                                       lambda digest: (state / "snapshots" / digest).read_bytes())
            self.assertEqual(rows[0]["status"], "changed")
            self.assertEqual(rows[0]["rounds"]["added_rounds"], ["2"])
            self.assertEqual(import_evidence(artifact, state, restore_monitor_state=True)["baselines_restored"], 0)
            blob.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                import_evidence(artifact, state)

    def test_rejects_unrecognized_source_and_directory_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            artifact, state = root / "artifact", root / "state"
            source = dict(SOURCES[0], url="https://example.com/feed")
            save_observation(artifact, {"sources": [{**source, "status": "unavailable"}]})
            with self.assertRaisesRegex(ValueError, "Unrecognized"):
                import_evidence(artifact, state)
            (artifact / "snapshots").symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symbolic link"):
                import_evidence(artifact, state)

    def test_conflicting_same_time_observations_are_rejected(self):
        source = SOURCES[0]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "snapshots").mkdir()
            for number in (1, 2):
                data = json.dumps({"rounds": [{"drawNumber": str(number), "drawDate": "2026-01-01"}]}).encode()
                sha = hashlib.sha256(data).hexdigest()
                (root / "snapshots" / sha).write_bytes(data)
                save_observation(root, {"sources": [{**source, "status": "baseline", "sha256": sha,
                                                     "observed_at": "2026-01-02T00:00:00+00:00"}]})
            with self.assertRaisesRegex(ValueError, "Conflicting source observations"):
                import_evidence(root, root / "state")


if __name__ == "__main__":
    unittest.main()
