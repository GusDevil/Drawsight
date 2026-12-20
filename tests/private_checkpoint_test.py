import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from work.pipeline.private_checkpoint import KEY, create, main, restore


class PrivateCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.destination = self.root / "destination"
        for root in (self.source, self.destination):
            (root / "pipeline").mkdir(parents=True)
            (root / "sandbox/data").mkdir(parents=True)
        self.pending = {
            "prefix": "r46120261220005524847514",
            "input_identity": {"schedule_as_of": "2026-12-19", "inputs_sha256": {"x": "y"}},
        }
        (self.source / "pipeline/machine_state.json").write_text(json.dumps({
            "pending_simulation": self.pending,
        }))
        (self.destination / "pipeline/machine_state.json").write_text('{"last_round_seen":461}')
        self.name = self.pending["prefix"] + "A_s7_p0_cec.json"
        (self.source / "sandbox/data" / self.name).write_text('{"by_date":{}}')
        self.archive = self.root / "checkpoint.zip"

    def test_round_trip_preserves_outputs_and_requires_replay_validation(self):
        self.assertTrue(create(self.source, self.archive))
        restore(self.destination, self.archive)
        self.assertEqual((self.destination / "sandbox/data" / self.name).read_text(), '{"by_date":{}}')
        state = json.loads((self.destination / "pipeline/machine_state.json").read_text())
        self.assertEqual(state["pending_simulation"], self.pending)
        self.assertEqual(state["last_round_seen"], 461)
        self.assertTrue(state["pending_category_replays"])
        self.assertTrue(state["pending_rebuild"])
        self.assertEqual(state["status"], "review")

    def test_rejects_traversal_and_conflicting_outputs(self):
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr("pending.json", json.dumps(self.pending))
            archive.writestr("../outside", "bad")
        with self.assertRaises(ValueError):
            restore(self.destination, self.archive)
        create(self.source, self.archive)
        (self.destination / "sandbox/data" / self.name).write_text("different")
        with self.assertRaises(ValueError):
            restore(self.destination, self.archive)
        self.assertEqual((self.destination / "sandbox/data" / self.name).read_text(), "different")

    def test_no_pending_batch_is_not_saved(self):
        (self.source / "pipeline/machine_state.json").write_text("{}")
        self.assertFalse(create(self.source, self.archive))
        self.assertFalse(self.archive.exists())

    def test_private_archive_save_restore_and_clear(self):
        stored = {}

        def fake_aws(command, **kwargs):
            operation = command[2]
            if operation == "put-object":
                stored["bytes"] = Path(command[command.index("--body") + 1]).read_bytes()
                stored["sha256"] = command[command.index("--metadata") + 1].split("=", 1)[1]
                output = {}
            elif operation == "list-objects-v2":
                output = {"Contents": [{"Key": KEY}]} if stored else {}
            elif operation == "get-object":
                destination = command[command.index("--key") + 2]
                Path(destination).write_bytes(stored["bytes"])
                output = {"Metadata": {"sha256": stored["sha256"]}}
            elif operation == "delete-object":
                stored.clear()
                output = {}
            else:
                self.fail(f"Unexpected operation {operation}")
            return subprocess.CompletedProcess(command, 0, json.dumps(output), "")

        env = {"SOURCE_ARCHIVE_BUCKET": "private-bucket", "SOURCE_ARCHIVE_ENDPOINT": "https://s3.example.test",
               "SOURCE_ARCHIVE_REGION": "us-east-1"}
        with mock.patch.dict(os.environ, env), mock.patch("subprocess.run", side_effect=fake_aws):
            for action, work in (("save", self.source), ("restore", self.destination), ("clear", self.destination)):
                with mock.patch.object(sys, "argv", ["checkpoint", action, "--work", str(work)]):
                    main()
        state = json.loads((self.destination / "pipeline/machine_state.json").read_text())
        self.assertEqual(state["pending_simulation"], self.pending)
        self.assertFalse(stored)


if __name__ == "__main__":
    unittest.main()
