import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from work.model_lab.rebuild_pool_walkforward import BANDS
from work.model_lab.snapshot_observations import add_observation, latest_snapshot, main


def row(day="January 1, 2026", count=10):
    result = {"drawDistributionAsOn": day, "dd18": str(count * len(BANDS))}
    result.update({field: str(count) for _, _, _, field in BANDS})
    return result


RECEIPT = {"prefix": "official-source-evidence/machine/123-1/", "manifest_sha256": "a" * 64}
OBSERVED = datetime.fromisoformat("2026-01-03T12:00:00+00:00")


class SnapshotObservationTests(unittest.TestCase):
    def test_records_new_and_revised_versions_but_not_unchanged(self):
        ledger = {"schema_version": 1, "observations": []}
        self.assertTrue(add_observation(ledger, [row()], OBSERVED, RECEIPT, "123", "1"))
        later = datetime.fromisoformat("2026-01-04T12:00:00+00:00")
        self.assertFalse(add_observation(ledger, [row()], later, RECEIPT, "123", "1"))
        self.assertTrue(add_observation(ledger, [row(count=11)], later, RECEIPT, "123", "1"))
        self.assertEqual(len(ledger["observations"]), 2)
        self.assertEqual(ledger["observations"][0]["observed_at"], OBSERVED.isoformat())
        self.assertNotEqual(ledger["observations"][0]["snapshot_sha256"],
                            ledger["observations"][1]["snapshot_sha256"])
        self.assertEqual(ledger["observations"][1]["archive_manifest_sha256"], "a" * 64)

    def test_rejects_conflicting_invalid_and_future_latest_without_fallback(self):
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            latest_snapshot([row(), row(count=11)], OBSERVED)
        bad = row("January 2, 2026")
        bad["dd18"] = "1"
        with self.assertRaisesRegex(ValueError, "do not sum"):
            latest_snapshot([row(), bad], OBSERVED)
        with self.assertRaisesRegex(ValueError, "after its observation"):
            latest_snapshot([row("January 4, 2026")], OBSERVED)
        with self.assertRaisesRegex(ValueError, "timezone"):
            latest_snapshot([row()], OBSERVED.replace(tzinfo=None))

    def test_rejects_regressions_and_mismatched_receipts(self):
        ledger = {"schema_version": 1, "observations": []}
        add_observation(ledger, [row()], OBSERVED, RECEIPT, "123", "1")
        with self.assertRaisesRegex(ValueError, "moved backwards"):
            add_observation(ledger, [row("December 31, 2025")],
                            datetime.fromisoformat("2026-01-04T12:00:00+00:00"), RECEIPT, "123", "1")
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            add_observation(ledger, [row()], OBSERVED, RECEIPT, "124", "1")
        self.assertEqual(len(ledger["observations"]), 1)

    def test_cli_restores_and_verifies_before_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            receipt = root / "receipt.json"
            receipt.write_text(json.dumps(RECEIPT), encoding="utf-8")
            ledger = root / "ledger.json"
            env = {name: "configured" for name in ("SOURCE_ARCHIVE_BUCKET", "SOURCE_ARCHIVE_ENDPOINT",
                   "SOURCE_ARCHIVE_REGION", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY")}
            args = ["snapshot_observations", "--receipt", str(receipt), "--run-id", "123", "--attempt", "1",
                    "--ledger", str(ledger)]
            with patch.dict(os.environ, env), patch.object(sys, "argv", args), \
                    patch("work.model_lab.snapshot_observations.s3_evidence_archive.restore") as restore, \
                    patch("work.model_lab.snapshot_observations.verify_source_snapshot",
                          return_value=(OBSERVED, [row()])) as verify:
                main()
            self.assertEqual(restore.call_args.args[4:], ("123", "1", "machine", "a" * 64))
            verify.assert_called_once()
            self.assertEqual(json.loads(ledger.read_text(encoding="utf-8"))["observations"][0]["as_of"], "2026-01-01")


if __name__ == "__main__":
    unittest.main()
