import json
import re
import unittest
from datetime import datetime
from pathlib import Path

from tools.facebook_post import DEMAND_TOPICS, explainer_card, posted_today_from, queue_due, topics_of
from tools.instagram_post import ig_caption
from work.model_lab.source_monitor import SOURCES

ROOT = Path(__file__).resolve().parent.parent
QUEUE = json.loads((ROOT / 'content/queue.json').read_text())


class QueueRules(unittest.TestCase):
    item = {'tag': 'Planned A', 'label': 'Guide', 'after': '2026-12-29', 'approved': True}

    def entry(self, tag, when):
        return {'message': f'{tag}\nmore', 'created_time': when.astimezone().isoformat()}

    def test_daily_windows_and_cap(self):
        q = [self.item, {**self.item, 'tag': 'Planned B', 'label': 'Myth or fact'}]
        tue_9 = datetime(2026, 12, 29, 9, 30)
        self.assertEqual([i['tag'] for i in queue_due(q, '', [], tue_9)], ['Planned A'])
        self.assertEqual(queue_due(q, '', [self.entry('Planned A', tue_9)], datetime(2026, 12, 29, 10)), [])  # one in the morning
        self.assertEqual(queue_due(q, '', [self.entry('Planned A', tue_9)], datetime(2026, 12, 29, 18)), [])  # cap 1: no evening post
        self.assertEqual(queue_due(q, '', [], datetime(2026, 12, 29, 14)), [])                                 # between windows
        self.assertEqual(queue_due(q, '', [], datetime(2027, 1, 2, 9))[0]['tag'], 'Planned A')                # weekends post too
        self.assertEqual(queue_due(q, '', [], datetime(2027, 1, 4, 9)), [])                                    # Monday morning: outlook
        self.assertEqual(queue_due(q, '', [], datetime(2027, 1, 4, 18))[0]['tag'], 'Planned A')               # Monday evening
        self.assertEqual(queue_due([{**self.item, 'approved': False}], '', [], tue_9), [])
        self.assertEqual(queue_due([{**self.item, 'after': '2027-01-05'}], '', [], tue_9), [])

    def test_second_slot_opens_with_a_full_queue(self):
        q = [{**self.item, 'tag': f'Planned {i}'} for i in range(11)]
        tue_9 = datetime(2026, 12, 29, 9)
        self.assertEqual(len(queue_due(q, 'Planned 0', [self.entry('Planned 0', tue_9)], datetime(2026, 12, 29, 18))), 1)

    def test_variety_and_priority(self):
        q = [{**self.item, 'tag': 'Guide 2'}, {**self.item, 'tag': 'Myth 1', 'label': 'Myth or fact'},
             {**self.item, 'tag': 'Urgent', 'label': 'Guide', 'priority': 5}]
        yesterday = [self.entry('Planned A', datetime(2026, 12, 28, 18))]
        q_with_prev = q + [self.item]
        # yesterday was a Guide: the urgent guide still wins on priority (5-1.5 > 3), otherwise the myth beats the plain guide
        self.assertEqual(queue_due(q_with_prev, 'Planned A', yesterday, datetime(2026, 12, 29, 9))[0]['tag'], 'Urgent')
        self.assertEqual(queue_due(q_with_prev[:2] + [self.item], 'Planned A', yesterday, datetime(2026, 12, 29, 9))[0]['tag'], 'Myth 1')

    def test_demand_boosts_what_people_ask_about(self):
        q = [{**self.item, 'tag': 'CRS guide', 'topics': ['crs']}, {**self.item, 'tag': 'Funds guide', 'topics': ['funds']}]
        tue_9 = datetime(2026, 12, 29, 9)
        self.assertEqual(queue_due(q, '', [], tue_9)[0]['tag'], 'CRS guide')                              # queue order
        self.assertEqual(queue_due(q, '', [], tue_9, demand={'funds': 3})[0]['tag'], 'Funds guide')       # people are asking
        self.assertEqual(topics_of('How much money do I need in the bank?'), ['funds'])
        self.assertIn('timing', topics_of('When is the next draw?'))
        self.assertEqual(topics_of('hello'), ['general'])

    def test_platform_routing(self):
        q = [{**self.item, 'platforms': ['facebook']}]
        tue_9 = datetime(2026, 12, 29, 9)
        self.assertEqual(len(queue_due(q, '', [], tue_9, platform='facebook')), 1)
        self.assertEqual(queue_due(q, '', [], tue_9, platform='instagram'), [])
        self.assertEqual(queue_due([self.item], '', [], tue_9, platform='telegram'), [])   # explainers never go to alerts

    def test_posted_today_reads_local_dates(self):
        now = datetime(2026, 12, 29, 12)
        posts = [self.entry('Planned A', now)]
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
            if it.get('slides'):
                from tools.facebook_post import carousel_cards
                cards = carousel_cards(it)
                self.assertEqual(len(cards), len(it['slides']) + 1)
                self.assertLessEqual(len(cards), 10)   # Instagram carousels hold at most 10
            known = {t for t, _ in DEMAND_TOPICS}
            self.assertTrue(it.get('topics') and set(it['topics']) <= known, it['tag'])


if __name__ == '__main__':
    unittest.main()


class NewsPosts(unittest.TestCase):
    def test_ircc_announcements_post_immediately_and_only_when_relevant(self):
        from unittest import mock
        import tools.facebook_post as fb
        items = [{'title': 'Canada announces 2027 Express Entry categories', 'link': 'https://www.canada.ca/en/news/a.html',
                  'published': '2027-02-10T14:00:00+00:00', 'summary': 'New category-based selection priorities for 2027.'},
                 {'title': 'Minister visits a museum', 'link': 'https://www.canada.ca/en/news/b.html',
                  'published': '2027-02-10T15:00:00+00:00', 'summary': 'A visit.'}]
        fb._news = None
        with mock.patch('policy_watch.fetch', lambda url: b''), mock.patch('policy_watch.news_items', lambda data, now, days: items):
            posts = fb.news_posts(datetime(2027, 2, 10, 12), 'facebook')
        fb._news = None
        self.assertEqual([p[0] for p in posts], ['IRCC update: Canada announces 2027 Express Entry categories'])
        tag, caption, card, link = posts[0]
        self.assertEqual(link, 'https://www.canada.ca/en/news/a.html')
        self.assertIn('not immigration advice', caption)
        self.assertNotIn('first comment', ig_caption(caption))
        self.assertTrue(card().startswith(b'\x89PNG'))


class PoolPosts(unittest.TestCase):
    def test_new_pool_snapshot_posts_with_totals_and_change(self):
        from tools.facebook_post import pool_post
        pool = {'latest': {'asof': '2027-01-10', 'bands': {'601-1200': 500, '501-600': 40000, '491-500': 11000, '481-490': 12000, '0-300': 1000}},
                'series': [{'date': '2027-01-03', 'total': 64000}, {'date': '2027-01-10', 'total': 64500}]}
        posts = pool_post(pool, datetime(2027, 1, 12, 9))
        self.assertEqual(len(posts), 1)
        tag, caption, card, link = posts[0]
        self.assertIn('64,500 candidates', caption)
        self.assertIn('40,500 with a CRS score above 500', caption)
        self.assertIn('Up 500 since', caption)
        self.assertTrue(link.endswith('pool.html'))
        self.assertEqual(pool_post(pool, datetime(2027, 2, 1, 9)), [])   # stale snapshots are not posted
        self.assertTrue(card().startswith(b'\x89PNG'))


class WeekReview(unittest.TestCase):
    def test_friday_evening_recap_of_the_weeks_rounds(self):
        from tools.facebook_post import week_review
        rounds = [{'n': 470, 'date': '2027-01-05', 'name': 'Canadian Experience Class', 'size': 3000, 'cutoff': 520, 'type': 'CEC'},
                  {'n': 469, 'date': '2026-12-30', 'name': 'Provincial Nominee Program', 'size': 700, 'cutoff': 710, 'type': 'PNP'}]
        sc = {'live': [{'round': 470, 'forecast': 516.4}]}
        posts = week_review(rounds, sc, datetime(2027, 1, 8, 18))
        self.assertEqual(len(posts), 1)
        tag, caption, card, link = posts[0]
        self.assertTrue(tag.startswith('Week in review: week of January 4, 2027'))
        self.assertIn('Round #470', caption); self.assertNotIn('#469', caption)   # only this week's rounds
        self.assertIn('our forecast 516', caption)
        self.assertEqual(week_review(rounds, sc, datetime(2027, 1, 8, 10)), [])   # evenings only
        self.assertEqual(week_review(rounds, sc, datetime(2027, 1, 15, 18)), [])  # no rounds that week
        self.assertTrue(card().startswith(b'\x89PNG'))
