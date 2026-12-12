import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from work.model_lab.frozen_forecast_archive import FILES, archive, restore


class FrozenForecastArchiveTests(unittest.TestCase):
    def inputs(self, root):
        for name in FILES:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("fixture: " + name).encode())

    def test_archives_inputs_once_and_verifies_manifest_last(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.inputs(root)
            objects = {}
            writes = []

            def execute(cmd, **kwargs):
                key = cmd[cmd.index("--key") + 1]
                if cmd[2] == "put-object":
                    self.assertEqual(cmd[cmd.index("--if-none-match") + 1], "*")
                    if key in objects:
                        raise subprocess.CalledProcessError(1, cmd)
                    objects[key] = Path(cmd[cmd.index("--body") + 1]).read_bytes()
                    writes.append(key)
                else:
                    Path(cmd[-1]).write_bytes(objects[key])

            receipt = {"prefix": "official-source-evidence/machine/123-1/", "manifest_sha256": "b" * 64}
            result = archive(root, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                             "a" * 40, execute, official_receipt=receipt)
            self.assertEqual(result["files_verified"], len(FILES))
            self.assertTrue(writes[-1].endswith("/manifest.json"))
            manifest = json.loads(objects[writes[-1]])
            self.assertEqual(manifest["official_evidence_prefix"], "official-source-evidence/machine/123-1/")
            self.assertEqual(manifest["official_evidence_manifest_sha256"], "b" * 64)
            for entry in manifest["files"]:
                body = objects[result["prefix"] + entry["path"]]
                self.assertEqual(entry["sha256"], hashlib.sha256(body).hexdigest())
            destination = root / "restored"
            restore(destination, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                    result["manifest_sha256"], execute)
            for name in FILES:
                self.assertEqual((destination / name).read_bytes(), (root / name).read_bytes())
            with self.assertRaises(subprocess.CalledProcessError):
                archive(root, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        "a" * 40, execute)
            with self.assertRaisesRegex(ValueError, "already exists"):
                restore(destination, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        result["manifest_sha256"], execute)
            manifest_key = result["prefix"] + "manifest.json"
            original_manifest = objects[manifest_key]
            objects[manifest_key] = b"corrupted"
            manifest_destination = root / "bad-manifest"
            with self.assertRaisesRegex(ValueError, "manifest hash mismatch"):
                restore(manifest_destination, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        result["manifest_sha256"], execute)
            self.assertFalse(manifest_destination.exists())
            objects[manifest_key] = original_manifest
            objects[result["prefix"] + FILES[0]] = b"corrupted"
            missing_destination = root / "corrupt-restore"
            with self.assertRaisesRegex(ValueError, "hash or size mismatch"):
                restore(missing_destination, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        result["manifest_sha256"], execute)
            self.assertFalse(missing_destination.exists())

    def test_fails_before_upload_when_an_input_is_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.inputs(root)
            (root / FILES[-1]).unlink()
            with self.assertRaises(FileNotFoundError):
                archive(root, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        "a" * 40, lambda *args, **kwargs: self.fail("unexpected upload"))

    def test_corrupt_readback_does_not_write_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.inputs(root)
            writes = []

            def execute(cmd, **kwargs):
                if cmd[2] == "put-object":
                    writes.append(cmd[cmd.index("--key") + 1])
                else:
                    Path(cmd[-1]).write_bytes(b"corrupted")

            with self.assertRaisesRegex(ValueError, "read-back"):
                archive(root, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        "a" * 40, execute)
            self.assertFalse(any(key.endswith("/manifest.json") for key in writes))

    def test_rejects_symlink_and_invalid_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.inputs(root)
            path = root / FILES[0]
            path.unlink()
            path.symlink_to(root / FILES[1])
            with self.assertRaisesRegex(ValueError, "symbolic link"):
                archive(root, "private-bucket", "https://objects.example.com", "auto", "123", "1", "a" * 40)
            with self.assertRaisesRegex(ValueError, "run identity"):
                archive(root, "private-bucket", "https://objects.example.com", "auto", "../123", "1", "a" * 40)

    def test_rejects_wrong_official_receipt_before_upload(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.inputs(root)
            for receipt in (
                {"prefix": "official-source-evidence/machine/other/", "manifest_sha256": "b" * 64},
                {"prefix": "official-source-evidence/machine/123-1/", "manifest_sha256": "invalid"},
            ):
                with self.assertRaisesRegex(ValueError, "official evidence receipt"):
                    archive(root, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                            "a" * 40, lambda *args, **kwargs: self.fail("unexpected upload"),
                            official_receipt=receipt)


if __name__ == "__main__":
    unittest.main()
