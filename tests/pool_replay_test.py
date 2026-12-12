import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from work.model_lab.pool_replay import observe_snapshots, prepare_isolated_copy


class PoolReplayTests(unittest.TestCase):
    def test_isolated_copy_preserves_inputs_and_rewrites_only_sources(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "repo"
            destination = Path(temp_dir) / "isolated"
            code = root / "work/sandbox/src/engine.py"
            data = root / "work/sandbox/data/input.json"
            code.parent.mkdir(parents=True)
            data.parent.mkdir(parents=True)
            code.write_text("path = '/home/claude/work/input'\n", encoding="utf-8")
            data.write_text('{"path": "/home/claude/work/original"}\n', encoding="utf-8")
            with patch("work.model_lab.pool_replay.SOURCE_FILES", (
                "sandbox/src/engine.py", "sandbox/data/input.json",
            )), patch("work.model_lab.pool_replay.OPTIONAL_FILES", ()):
                manifest = prepare_isolated_copy(root, destination)
            target_code = destination / "work/sandbox/src/engine.py"
            target_data = destination / "work/sandbox/data/input.json"
            self.assertIn(str(destination / "work/input"), target_code.read_text(encoding="utf-8"))
            self.assertEqual(target_data.read_bytes(), data.read_bytes())
            self.assertEqual(
                manifest["sandbox/src/engine.py"],
                hashlib.sha256(code.read_bytes()).hexdigest(),
            )
            self.assertIn("/home/claude/work", code.read_text(encoding="utf-8"))

    def test_missing_required_input_is_an_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch("work.model_lab.pool_replay.SOURCE_FILES", ("missing.csv",)):
                with self.assertRaises(FileNotFoundError):
                    prepare_isolated_copy(Path(temp_dir), Path(temp_dir) / "isolated")

    def test_asof_observation_precedes_snapshot_reconciliation(self):
        class FakePool:
            def __init__(self):
                self.count = 0

            def advance(self, start, end):
                self.count += end - start

            def bands(self, day):
                return [self.count]

            def snapshot(self, day, actual, previous):
                self.count = actual
                return "reconciled"

        original_advance = FakePool.advance
        original_snapshot = FakePool.snapshot
        pool = FakePool()
        with observe_snapshots(FakePool, {3, 5}) as (asof, reconciled):
            pool.advance(0, 4)
            self.assertEqual(asof, {3: [3]})
            pool.advance(4, 6)
            self.assertEqual(asof[5], [5])
            self.assertEqual(pool.snapshot(6, 20, None), "reconciled")
            self.assertEqual(reconciled[6], [20])
            self.assertEqual(asof[5], [5])
        self.assertIs(FakePool.advance, original_advance)
        self.assertIs(FakePool.snapshot, original_snapshot)

    def test_observer_restores_methods_on_error(self):
        class FakePool:
            def advance(self, start, end):
                raise RuntimeError("advance failed")

            def snapshot(self, day, actual, previous):
                pass

        original = FakePool.advance
        with self.assertRaisesRegex(RuntimeError, "advance failed"):
            with observe_snapshots(FakePool, {1}):
                FakePool().advance(0, 2)
        self.assertIs(FakePool.advance, original)


if __name__ == "__main__":
    unittest.main()
