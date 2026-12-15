import importlib.util
import unittest
from datetime import datetime, timezone
from pathlib import Path


path = Path(__file__).resolve().parents[1] / ".github/scripts/check_published_health.py"
spec = importlib.util.spec_from_file_location("check_published_health", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PublishedHealthTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 15, 5, 0, tzinfo=timezone.utc)
        self.meta = {"status": "ok", "fetch_failures": 0,
                     "last_check": "2026-12-15T00:00", "last_feed_ok": "2026-12-14T23:45"}
        self.forecasts = {"healthcare": {"by_week": [{}]},
                          "types": {"Healthcare": {"next": {"rows": [{}]}}}}

    def test_recent_direct_feed_and_machine_pass(self):
        self.assertEqual(module.validate(self.meta, self.forecasts, self.now), (1, 1))

    def test_fresh_machine_does_not_hide_stale_direct_feed(self):
        self.meta["last_feed_ok"] = "2026-12-12T00:00"
        with self.assertRaisesRegex(ValueError, "last_feed_ok is stale"):
            module.validate(self.meta, self.forecasts, self.now)

    def test_unknown_or_failing_feed_and_future_timestamp_fail(self):
        for value in (None, 1, True):
            with self.subTest(value=value):
                self.meta["fetch_failures"] = value
                with self.assertRaisesRegex(ValueError, "direct-feed"):
                    module.validate(self.meta, self.forecasts, self.now)
        self.meta["fetch_failures"] = 0
        self.meta["last_feed_ok"] = "2026-12-15T06:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "future-dated"):
            module.validate(self.meta, self.forecasts, self.now)


if __name__ == "__main__":
    unittest.main()
