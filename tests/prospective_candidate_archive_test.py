import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from work.model_lab.prospective_candidate_archive import archive, restore


class CandidateArchiveTests(unittest.TestCase):
    def test_create_only_readback_restore_and_corruption(self):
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

        candidate = {"forecast_archive": {"manifest_sha256": "a" * 64}, "categories": {"CEC": {}}}
        with tempfile.TemporaryDirectory() as temp, patch(
                "work.model_lab.prospective_candidate_archive.run", return_value=candidate):
            root = Path(temp)
            result = archive(root, root, "a" * 64, "private-bucket", "https://objects.example.com", "auto",
                             "123", "1", "manual", execute)
            self.assertTrue(list(stored)[-1].endswith("manifest.json"))
            dest = root / "restored"
            restored = restore(dest, "private-bucket", "https://objects.example.com", "auto", "123", "1",
                               "manual", result["manifest_sha256"], execute)
            self.assertEqual(restored["candidate_sha256"], result["candidate_sha256"])
            self.assertEqual(json.loads((dest / "candidate.json").read_text()), candidate)
            with self.assertRaises(subprocess.CalledProcessError):
                archive(root, root, "a" * 64, "private-bucket", "https://objects.example.com", "auto",
                        "123", "1", "manual", execute)
            stored[result["prefix"] + "candidate.json"] = b"corrupted"
            with self.assertRaisesRegex(ValueError, "hash or size"):
                restore(root / "bad", "private-bucket", "https://objects.example.com", "auto", "123", "1",
                        "manual", result["manifest_sha256"], execute)
            self.assertFalse((root / "bad").exists())


if __name__ == "__main__":
    unittest.main()
