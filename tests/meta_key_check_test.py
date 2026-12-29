"""The weekly Meta key check warns 30 days before data access ends, and at once when the key stops working."""
import sys, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
from meta_key_check import problem  # noqa: E402

NOW = datetime(2026, 12, 29, tzinfo=timezone.utc)
ts = lambda days: int((NOW + timedelta(days=days)).timestamp())


class MetaKey(unittest.TestCase):
    def test_warns_when_it_matters_only(self):
        self.assertEqual(problem({'is_valid': True, 'expires_at': 0, 'data_access_expires_at': ts(89)}, NOW), '')
        self.assertIn('data access ends on Jan 27, 2027', problem({'is_valid': True, 'expires_at': 0, 'data_access_expires_at': ts(29)}, NOW))
        self.assertIn('no longer works', problem({'is_valid': False}, NOW))
        self.assertIn('key ends', problem({'is_valid': True, 'expires_at': ts(3)}, NOW))


if __name__ == '__main__':
    unittest.main()
