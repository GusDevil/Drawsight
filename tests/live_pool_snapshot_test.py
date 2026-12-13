import json
import runpy
import sys
import tempfile
import types
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import pandas as pd

from work.model_lab.snapshot_observations import add_observation
from work.pipeline.live_pool_snapshot import FIELDS, select


ROOT = Path(__file__).resolve().parents[1]
NOW = datetime.fromisoformat("2026-01-05T12:00:00+00:00")
RECEIPT = {"prefix": "official-source-evidence/machine/123-1/", "manifest_sha256": "a" * 64}


def snapshot_row(day, count):
    row = {"drawDistributionAsOn": day, "dd18": count * len(FIELDS)}
    row.update({field: count for field in FIELDS})
    return row


class LivePoolSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.ledger = root / "ledger.json"
        self.history = root / "history.csv"
        self.rows = [
            {"round": 1, "date": "2025-12-29", "type": "CEC", "itas": 10, "crs": 500,
             "asof": "2025-12-28", **{field: 10 for field in FIELDS}},
            {"round": 2, "date": "2026-01-03", "type": "CEC", "itas": 10, "crs": 500,
             "asof": "2026-01-01", **{field: 20 for field in FIELDS}},
        ]
        pd.DataFrame(self.rows).to_csv(self.history, index=False)

    def record(self, day, count):
        ledger = {"schema_version": 1, "observations": []}
        add_observation(ledger, [snapshot_row(day, count)], NOW, RECEIPT, "123", "1")
        self.ledger.write_text(json.dumps(ledger), encoding="utf-8")

    def test_only_new_or_revised_latest_snapshot_is_selected(self):
        self.record("January 1, 2026", 20)
        self.assertIsNone(select(self.ledger, self.history, NOW))
        self.record("January 1, 2026", 21)
        self.assertEqual(select(self.ledger, self.history, NOW)["counts"], [21] * len(FIELDS))
        self.record("January 4, 2026", 30)
        self.assertEqual(select(self.ledger, self.history, NOW)["as_of"], "2026-01-04")
        self.record("December 31, 2025", 30)
        self.assertIsNone(select(self.ledger, self.history, NOW))

    def test_rejects_tampering_future_observations_and_unknown_same_day_order(self):
        self.record("January 4, 2026", 30)
        ledger = json.loads(self.ledger.read_text())
        ledger["observations"][0]["counts"][0] += 1
        self.ledger.write_text(json.dumps(ledger))
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            select(self.ledger, self.history, NOW)
        self.record("January 3, 2026", 30)
        with self.assertRaisesRegex(ValueError, "same day"):
            select(self.ledger, self.history, NOW)
        self.assertEqual(select(self.ledger, self.history, NOW, require_round_order=False)["counts"],
                         [30] * len(FIELDS))
        self.record("January 4, 2026", 30)
        with self.assertRaisesRegex(ValueError, "future"):
            select(self.ledger, self.history, datetime.fromisoformat("2026-01-05T11:00:00+00:00"))

    def test_live_snapshot_is_replayed_without_modifying_historical_events(self):
        engine = types.ModuleType("engine")
        engine.day = lambda value: (pd.Timestamp(value) - pd.Timestamp("2025-01-01")).days
        engine.BANDS = [(field,) for field in FIELDS]
        with mock.patch.dict(sys.modules, {"engine": engine}), mock.patch.object(sys, "path", sys.path.copy()):
            load_events = runpy.run_path(str(ROOT / "work/sandbox/src/run.py"))["load_events"]
        frame = pd.DataFrame(self.rows)
        frame["date"] = pd.to_datetime(frame["date"])
        frame["asof"] = pd.to_datetime(frame["asof"])
        with mock.patch.object(pd, "read_csv", return_value=frame):
            ordinary = load_events("2025-01-01")
            live = load_events("2025-01-01", live_snapshot={"as_of": "2026-01-01", "counts": [21] * len(FIELDS)})
        self.assertEqual([kind for _, kind, _, _ in ordinary], ["round", "round"])
        self.assertEqual([kind for _, kind, _, _ in live], ["round", "snap_only", "round"])
        self.assertEqual(live[1][2].tolist(), [21] * len(FIELDS))
        self.assertIsNone(live[2][2])
        self.assertEqual(ordinary[1][2].tolist(), [20] * len(FIELDS))


if __name__ == "__main__":
    unittest.main()
