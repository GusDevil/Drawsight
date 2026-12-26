import sys, unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from heartbeat_status import problems

NOW = datetime(2026, 12, 26, 14, 0, tzinfo=timezone.utc)


class HeartbeatStatusTests(unittest.TestCase):
    def test_each_cause_is_named(self):
        self.assertIn('never recorded', problems({}, NOW)[0])
        self.assertIn('stopped', problems({'at': '2026-12-26T12:00:00.000Z', 'key': True}, NOW)[0])
        self.assertIn('no GH_DISPATCH_TOKEN', problems({'at': '2026-12-26T13:30:00.000Z', 'key': False}, NOW)[0])
        bad = {'at': '2026-12-26T13:30:00.000Z', 'key': True, 'checks': [{'file': 'social.yml', 'read': 403}]}
        self.assertIn('HTTP 403', problems(bad, NOW)[0])

    def test_a_healthy_tick_is_quiet(self):
        ok = {'at': '2026-12-26T13:30:00.000Z', 'key': True, 'checks': [{'file': 'social.yml', 'read': 200, 'start': 204}]}
        self.assertEqual(problems(ok, NOW), [])


if __name__ == '__main__':
    unittest.main()
