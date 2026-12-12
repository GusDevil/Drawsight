import tempfile
import unittest
from pathlib import Path

from work.model_lab.s3_evidence_archive import archive
from work.model_lab.source_monitor import SOURCES, check_sources, save_observation


class EvidenceArchiveTests(unittest.TestCase):
    def evidence(self, root):
        source = next(s for s in SOURCES if s["id"] == "ircc_rounds_complete")
        raw = b'{"rounds":[{"drawNumber":"1","drawDate":"2026-01-01"}]}'
        rows, _, blobs = check_sources([source], {}, "2026-01-02T00:00:00+00:00", lambda _: raw)
        (root / "snapshots").mkdir()
        for digest, value in blobs.items():
            (root / "snapshots" / digest).write_bytes(value)
        save_observation(root, {"sources": rows})
        return root

    def test_archives_and_reads_back_validated_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self.evidence(Path(temp))
            stored = {}

            def execute(cmd, **kwargs):
                key = cmd[cmd.index("--key") + 1]
                if cmd[2] == "put-object":
                    stored[key] = Path(cmd[cmd.index("--body") + 1]).read_bytes()
                else:
                    Path(cmd[-1]).write_bytes(stored[key])

            result = archive(root, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                             "machine", execute)
            self.assertEqual(result["reports_checked"], 1)
            self.assertEqual(result["files_verified"], 2)
            self.assertTrue(all(k.startswith("official-source-evidence/machine/123-1/") for k in stored))

    def test_detects_corrupt_readback(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self.evidence(Path(temp))

            def execute(cmd, **kwargs):
                if cmd[2] == "get-object":
                    Path(cmd[-1]).write_bytes(b"corrupted")

            with self.assertRaisesRegex(ValueError, "read-back"):
                archive(root, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        "research", execute)

    def test_archives_unavailable_observation_without_snapshots(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = next(s for s in SOURCES if s["id"] == "ircc_rounds_complete")

            def unavailable(_):
                raise OSError("unavailable")

            rows, _, _ = check_sources([source], {}, "2026-01-02T00:00:00+00:00", unavailable)
            save_observation(root, {"sources": rows})
            stored = {}

            def execute(cmd, **kwargs):
                key = cmd[cmd.index("--key") + 1]
                if cmd[2] == "put-object":
                    stored[key] = Path(cmd[cmd.index("--body") + 1]).read_bytes()
                else:
                    Path(cmd[-1]).write_bytes(stored[key])

            result = archive(root, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                             "research", execute)
            self.assertEqual(result["files_verified"], 1)
            self.assertIn(b'"status": "unavailable"', next(iter(stored.values())))

    def test_rejects_insecure_endpoint(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self.evidence(Path(temp))
            with self.assertRaisesRegex(ValueError, "HTTPS"):
                archive(root, "private-bucket", "http://objects.example.com", "auto", "123", "1", "machine")


if __name__ == "__main__":
    unittest.main()
