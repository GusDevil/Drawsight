import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
import meta_cleanup as mc  # noqa: E402


class Pick(unittest.TestCase):
    def test_only_real_zeros_go_and_missing_data_is_kept(self):
        rows = [{'id': 'zero', 'views': 0, 'engagement': 0, 'pinned': False},
                {'id': 'seen', 'views': 3, 'engagement': 0, 'pinned': False},
                {'id': 'liked', 'views': 0, 'engagement': 1, 'pinned': False},
                {'id': 'pinned', 'views': 0, 'engagement': 0, 'pinned': True},
                {'id': 'new', 'views': 'skip', 'engagement': 0, 'pinned': False},
                {'id': 'unknown', 'views': None, 'engagement': 0, 'pinned': False}]
        cut, missing = mc.pick(rows)
        self.assertEqual([r['id'] for r in cut], ['zero'])
        self.assertEqual([r['id'] for r in missing], ['unknown'])

    def test_six_hours(self):
        from datetime import datetime, timezone
        now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        self.assertTrue(mc.old_enough('2026-12-30T06:00:00+0000', now))
        self.assertFalse(mc.old_enough('2026-12-30T06:30:00+0000', now))


if __name__ == '__main__':
    unittest.main()
