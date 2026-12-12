import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from work.model_lab.s3_evidence_archive import archive, restore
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
                    self.assertEqual(cmd[cmd.index("--if-none-match") + 1], "*")
                    if key in stored:
                        raise subprocess.CalledProcessError(1, cmd)
                    stored[key] = Path(cmd[cmd.index("--body") + 1]).read_bytes()
                else:
                    Path(cmd[-1]).write_bytes(stored[key])

            result = archive(root, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                             "machine", execute)
            self.assertEqual(result["reports_checked"], 1)
            self.assertEqual(result["files_verified"], 2)
            self.assertTrue(all(k.startswith("official-source-evidence/machine/123-1/") for k in stored))
            manifest_bytes = stored[result["prefix"] + "manifest.json"]
            self.assertEqual(result["manifest_sha256"], hashlib.sha256(manifest_bytes).hexdigest())
            manifest = json.loads(manifest_bytes)
            self.assertEqual(list(stored)[-1], result["prefix"] + "manifest.json")
            for entry in manifest["files"]:
                data = stored[result["prefix"] + entry["path"]]
                self.assertEqual((entry["bytes"], entry["sha256"]), (len(data), hashlib.sha256(data).hexdigest()))
            destination = root / "restored"
            restored = restore(destination, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                               "machine", result["manifest_sha256"], execute)
            self.assertEqual(restored["files_verified"], 2)
            for entry in manifest["files"]:
                self.assertEqual((destination / entry["path"]).read_bytes(), stored[result["prefix"] + entry["path"]])
            with self.assertRaisesRegex(ValueError, "destination"):
                restore(destination, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        "machine", result["manifest_sha256"], execute)
            key = result["prefix"] + manifest["files"][0]["path"]
            original = stored[key]
            stored[key] = b"corrupted"
            with self.assertRaisesRegex(ValueError, "hash or size mismatch"):
                restore(root / "corrupt", "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        "machine", result["manifest_sha256"], execute)
            self.assertFalse((root / "corrupt").exists())
            stored[key] = original
            with self.assertRaisesRegex(ValueError, "manifest hash mismatch"):
                restore(root / "bad-manifest", "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        "machine", "c" * 64, execute)
            self.assertFalse((root / "bad-manifest").exists())
            manifest["files"][0]["path"] = "../outside"
            malicious = json.dumps(manifest).encode()
            stored[result["prefix"] + "manifest.json"] = malicious
            with self.assertRaisesRegex(ValueError, "manifest entry"):
                restore(root / "bad-path", "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        "machine", hashlib.sha256(malicious).hexdigest(), execute)
            self.assertFalse((root / "bad-path").exists())
            with self.assertRaises(subprocess.CalledProcessError):
                archive(root, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        "machine", execute)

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
            self.assertTrue(any(b'"status": "unavailable"' in value for value in stored.values()))

    def test_rejects_insecure_endpoint(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self.evidence(Path(temp))
            with self.assertRaisesRegex(ValueError, "HTTPS"):
                archive(root, "private-bucket", "http://objects.example.com", "auto", "123", "1", "machine")


if __name__ == "__main__":
    unittest.main()
