import os, sys, unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import buffer


class Bank(unittest.TestCase):
    start = datetime(2027, 1, 5, 8)

    def test_days_until_a_day_falls_below_the_floor_live_posts_not_counted(self):
        posts = [(self.start + timedelta(days=d, hours=h), f'Guide {d}-{h}', None) for d in range(5) for h in range(6)]
        posts += [(self.start + timedelta(days=5, hours=h), f'Draw watch: {h}', None) for h in range(8)]   # data posts alone aren't the bank
        self.assertEqual(buffer.bank_days(posts, self.start, 14, 6), 5)
        posts += [(self.start + timedelta(days=5, hours=9), 'Guide 5', None)]
        self.assertEqual(buffer.bank_days(posts, self.start, 14, 6), 6)   # data posts count toward the floor

    def test_refill_asks_claude_under_two_weeks_and_alerts_without_the_token(self):
        with mock.patch.object(buffer.policy_watch, 'gh') as gh, mock.patch.object(buffer.policy_watch, 'alert') as alert, \
             mock.patch.object(buffer.policy_watch, 'repo', lambda: 'o/r'):
            self.assertEqual(buffer.refill(14), 'enough'); gh.assert_not_called()   # owner, Dec 30: refill under 14 days of scripts
            with mock.patch.dict(os.environ, {'CLAUDE_CODE_OAUTH_TOKEN_SET': 'yes'}):
                self.assertEqual(buffer.refill(5), 'asked')
            self.assertIn('writer.yml/dispatches', gh.call_args[0][1]); alert.assert_not_called()
            with mock.patch.dict(os.environ, {'CLAUDE_CODE_OAUTH_TOKEN_SET': ''}):
                self.assertEqual(buffer.refill(5), 'alert')
            self.assertIn('CLAUDE_CODE_OAUTH_TOKEN', alert.call_args[0][2])
            with mock.patch.dict(os.environ, {'CLAUDE_CODE_OAUTH_TOKEN_SET': 'yes'}):
                buffer.refill(2)
            self.assertEqual(alert.call_count, 2)   # under 3 days: the owner hears even while Claude is asked


if __name__ == '__main__': unittest.main()
