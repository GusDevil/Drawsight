import json
import re
import unittest
from datetime import datetime
from pathlib import Path

from tools.facebook_post import explainer_card, posted_today_from, queue_due
from tools.instagram_post import ig_caption
from work.model_lab.source_monitor import SOURCES

ROOT = Path(__file__).resolve().parent.parent
QUEUE = json.loads((ROOT / 'content/queue.json').read_text())


class QueueRules(unittest.TestCase):
    item = {'tag': 'Planned A', 'after': '2026-12-29', 'approved': True}

    def test_one_planned_post_on_weekday_mornings_only(self):
        q = [self.item, {**self.item, 'tag': 'Planned B'}]
        tue_9 = datetime(2026, 12, 29, 9, 30)
        self.assertEqual([i['tag'] for i in queue_due(q, '', False, tue_9)], ['Planned A'])
        self.assertEqual([i['tag'] for i in queue_due(q, 'Planned A was posted', False, tue_9)], ['Planned B'])
        self.assertEqual(queue_due(q, '', True, tue_9), [])                          # already one today
        self.assertEqual(queue_due(q, '', False, datetime(2026, 12, 29, 15)), [])     # afternoon
        self.assertEqual(queue_due(q, '', False, datetime(2026, 12, 28, 9)), [])      # Monday: outlook day
        self.assertEqual(queue_due(q, '', False, datetime(2027, 1, 2, 9)), [])        # Saturday
        self.assertEqual(queue_due([{**self.item, 'approved': False}], '', False, tue_9), [])
        self.assertEqual(queue_due([{**self.item, 'after': '2027-01-05'}], '', False, tue_9), [])

    def test_posted_today_reads_local_dates(self):
        now = datetime(2026, 12, 29, 12)
        posts = [{'message': 'Planned A\nmore', 'created_time': now.astimezone().isoformat()}]
        self.assertTrue(posted_today_from(posts, ['Planned A'], now))
        self.assertFalse(posted_today_from(posts, ['Planned B'], now))
        self.assertFalse(posted_today_from([{'message': 'Planned A', 'created_time': '2026-12-01T10:00:00+0000'}], ['Planned A'], now))


class QueueContent(unittest.TestCase):
    def test_every_item_is_complete_sourced_and_safe(self):
        ids = {s['id'] for s in SOURCES} | {'ircc_news'}
        tags = [i['tag'] for i in QUEUE]
        self.assertEqual(len(tags), len(set(tags)))
        for it in QUEUE:
            self.assertTrue(it['caption'].startswith(it['tag'] + '\n'), it['tag'])   # the tag is how repeats are prevented
            self.assertIn('not immigration advice', it['caption'])
            self.assertIn('in the first comment.', it['caption'])
            self.assertNotIn('first comment', ig_caption(it['caption']))
            self.assertTrue(set(it['sources']) <= ids and it['sources'], it['tag'])
            target, _, anchor = it['link'].partition('#')
            self.assertTrue((ROOT / 'site' / target).is_file(), it['tag'])
            if anchor: self.assertIn(f'id="{anchor}"', (ROOT / 'site' / target).read_text(), it['tag'])
            self.assertRegex(it['after'], r'^\d{4}-\d{2}-\d{2}$')
            self.assertTrue(explainer_card(it).startswith(b'\x89PNG'))


if __name__ == '__main__':
    unittest.main()
