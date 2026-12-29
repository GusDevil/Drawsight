"""Failure alerts reach Ian's linked Telegram chat, at most once every 6 hours per workflow, and never without a linked chat."""
import sys, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import alerts  # noqa: E402

NOW = datetime(2026, 12, 29, 15, 0, tzinfo=timezone.utc)


class Store(dict):
    def __call__(self, name, data=None):
        if data is None: return self.get(name, {})
        self[name] = data; return data


class Calls(list):
    def __init__(self, updates=()): super().__init__(); self.updates = list(updates)
    def __call__(self, method, token, fields=None):
        self.append((method, fields)); return self.updates if method == 'getUpdates' else {'message_id': 1}


def start(chat, minutes_ago, kind='private', text='/start'):
    return {'message': {'chat': {'id': chat, 'type': kind}, 'text': text, 'date': int((NOW - timedelta(minutes=minutes_ago)).timestamp())}}


class Alerts(unittest.TestCase):
    def test_link_takes_the_newest_recent_private_start(self):
        store, calls = Store(), Calls([start(11, 50), start(22, 5), start(33, 2, kind='group'), start(44, 1, text='hello')])
        self.assertTrue(alerts.link('t', NOW, store, calls))
        self.assertEqual(store['alerts']['chat'], 22)
        self.assertEqual(calls[0][1]['allowed_updates'], ['channel_post', 'message'], 'remove_post still sees channel posts')
        self.assertEqual(calls[-1][1]['chat_id'], 22)
        self.assertFalse(alerts.link('t', NOW, Store(), Calls([start(11, 45)])), 'a /start older than 30 minutes is not used')

    def test_send_needs_a_linked_chat_and_waits_6_hours_per_workflow(self):
        calls = Calls()
        self.assertFalse(alerts.send('t', 'machine', 'u', 'schedule', NOW, NOW, Store(), calls)); self.assertEqual(calls, [])
        store = Store(alerts={'chat': 22})
        self.assertTrue(alerts.send('t', 'machine', 'https://github.com/x', 'schedule', NOW, NOW, store, calls))
        self.assertIn('the machine run failed', calls[-1][1]['text']); self.assertIn('10:00 AM Toronto', calls[-1][1]['text'])
        self.assertFalse(alerts.send('t', 'machine', 'u', 'schedule', NOW, NOW + timedelta(hours=5), store, calls))
        self.assertTrue(alerts.send('t', 'social', 'u', 'schedule', NOW, NOW + timedelta(hours=5), store, calls), 'another workflow still alerts')
        self.assertTrue(alerts.send('t', 'machine', 'u', 'schedule', NOW, NOW + timedelta(hours=7), store, calls))
        self.assertEqual(store['alerts']['chat'], 22, 'the linked chat is kept')

    def test_workflow_alerts_only_for_failures_on_main(self):
        wf = (Path(__file__).resolve().parent.parent / '.github/workflows/alerts.yml').read_text()
        self.assertIn("github.event.workflow_run.conclusion == 'failure' && github.event.workflow_run.head_branch == 'main'", wf)
        for name in ('machine', 'social', 'round-quick', 'Research cycle'): self.assertIn(name, wf.split('workflows:', 1)[1].split('\n', 1)[0])


if __name__ == '__main__':
    unittest.main()
