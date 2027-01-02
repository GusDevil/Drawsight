import json
import unittest
from pathlib import Path
from unittest import mock

import tools.threads_post as th
from tools.facebook_post import round_post

ROOT = Path(__file__).resolve().parent.parent
LINK = 'https://expressentrydrawsight.com/whats-changed.html#crs-november-2026'


class Text(unittest.TestCase):
    def test_every_planned_post_and_round_fits_with_tag_and_link(self):
        captions = [i['caption'] for i in json.loads((ROOT / 'content/queue.json').read_text())]
        captions.append(round_post({'n': 999, 'date': '2026-12-20', 'name': 'Canadian Experience Class', 'size': 3000, 'cutoff': 520, 'type': 'CEC'}))
        for c in captions:
            text = th.thread_text(c, LINK)
            self.assertLessEqual(len(text), 500, c[:40])
            self.assertTrue(text.startswith(c.split('\n')[0]))
            self.assertIn(LINK, text); self.assertIn('not immigration advice', text.lower())
            self.assertLessEqual(text.count('https://'), 5)


class Publishing(unittest.TestCase):
    def test_waits_then_publishes(self):
        replies = iter([{'id': 'c1'}, {'status': 'IN_PROGRESS'}, {'status': 'FINISHED'}, {'id': 't1'}])
        with mock.patch.object(th, 'call', lambda *a, **k: next(replies)):
            self.assertEqual(th.publish('v1.0/u', 't', 'https://x/c.jpg', 'text', wait=0), 't1')

    def test_token_seed_and_weekly_refresh(self):
        from datetime import datetime, timedelta, timezone
        store, now = {}, datetime(2027, 1, 1, tzinfo=timezone.utc)
        fake_state = lambda name, data=None: store.setdefault(name, {}) if data is None else store.__setitem__(name, data) or data
        with mock.patch.object(th, 'state', fake_state), mock.patch.object(th, 'call', lambda *a, **k: {'access_token': 'fresh'}):
            self.assertEqual(th.current_token('seed-token', now), 'seed-token')                       # first run: seed
            self.assertEqual(th.current_token('seed-token', now + timedelta(days=2)), 'seed-token')    # too early
            self.assertEqual(th.current_token('seed-token', now + timedelta(days=8)), 'fresh')         # weekly refresh
            self.assertEqual(th.current_token('new-seed', now + timedelta(days=9)), 'new-seed')        # owner replaced it
        store.clear()
        with mock.patch.object(th, 'state', fake_state), mock.patch.object(th, 'call', lambda *a, **k: {'access_token': 'long-lived'}), \
             mock.patch.dict('os.environ', {'THREADS_APP_SECRET': 's'}):
            self.assertEqual(th.current_token('short-token', now), 'long-lived')                      # dashboard token swapped first
        def refuse(*a, **k): raise RuntimeError('Threads refused GET access_token: HTTP 400')
        store.clear()
        with mock.patch.object(th, 'state', fake_state), mock.patch.object(th, 'call', refuse), mock.patch.dict('os.environ', {'THREADS_APP_SECRET': 's'}):
            self.assertEqual(th.current_token('already-long', now), 'already-long')                   # already long-lived: kept


if __name__ == '__main__':
    unittest.main()
