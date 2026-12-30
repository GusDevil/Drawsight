"""The "learn what works" step (owner, 2026-12-29): post types and hours ranked by follows, visits, sends, saves and views
per person reached, shrunk for small samples, adopted only after the held-out check, fed into which post goes next and
when, never into how many. Synthetic results only: no network."""
import unittest
from datetime import datetime, timedelta
from unittest import mock

import tools.facebook_post as fb
import tools.social_report as sr

pb = fb.playbook
TUE = datetime(2026, 12, 29)


def row(day, ptype, fmt='image', slot='evening', reach=100, platform='instagram', **m):
    return {'platform': platform, 'ptype': ptype, 'format': fmt, 'slot': slot, 'at': f'2027-01-{day:02d}T18:00:00', 'reach': reach, 'title': ptype, **m}


def hour(explore, day=TUE):
    """A run hour on `day` that explores (or doesn't), by the playbook's rule."""
    return next(day.replace(hour=h, minute=23) for h in range(12, 24) if pb.explores(day.replace(hour=h), 0.2) == explore)


class Collect(unittest.TestCase):
    def test_follows_are_asked_only_for_feed_posts_and_one_failing_metric_keeps_the_rest(self):
        calls = []
        def graph(verb, path, token, **p):
            calls.append((path, p.get('metric')))
            if path == 'page': return {'instagram_business_account': {'id': 'ig'}}
            if path == 'ig/media': return {'data': [{'id': 'r', 'timestamp': '2027-01-05T18:00:00+0000', 'caption': 'Video: Guide', 'media_type': 'VIDEO', 'media_product_type': 'REELS'},
                                                    {'id': 'f', 'timestamp': '2027-01-05T19:00:00+0000', 'caption': 'Guide', 'media_type': 'CAROUSEL_ALBUM', 'media_product_type': 'FEED'}]}
            if p['metric'] == sr.IG_FEED_ONLY and path == 'f/insights': return {'data': [{'name': 'follows', 'values': [{'value': 4}]}]}
            return {'data': [{'name': 'reach', 'values': [{'value': 200}]}, {'name': 'views', 'values': [{'value': 300}]}]}
        with mock.patch.object(sr, 'graph', graph):
            reel, feed = sr.ig_results('page', 't', datetime(2027, 1, 1).astimezone())
        self.assertNotIn(('r/insights', sr.IG_FEED_ONLY), calls)                   # Meta: follows aren't given for Reels
        self.assertEqual((reel.get('follows'), feed['follows'], feed['views']), (None, 4, 300))

    def test_facebook_views_are_collected_beside_reach(self):
        def graph(verb, path, token, **p):
            if path.endswith('/posts'): return {'data': [{'id': 'p1', 'message': 'Guide', 'created_time': '2027-01-05T18:00:00+0000'}]}
            if p['metric'] == 'post_media_view': raise RuntimeError('metric gone')
            return {'data': [{'values': [{'value': 90}]}]}
        with mock.patch.object(sr, 'graph', graph):
            r, = sr.fb_results('page', 't', datetime(2027, 1, 1).astimezone())
        self.assertEqual((r['reach'], r.get('views')), (90, None))                 # a missing metric never costs the others


class Score(unittest.TestCase):
    def test_missing_metrics_are_left_out_and_formats_are_compared_with_their_own(self):
        rows = [row(1, 'guide', 'reel', shares=10, views=500), row(2, 'quiz', 'reel', shares=10, views=500),
                row(3, 'guide', 'image', shares=1, follows=2, views=120), row(4, 'quiz', 'image', shares=1, follows=0, views=120)]
        got = {(r['ptype'], r['format']): round(r['learn'], 3) for r in sr.per_reach(rows, 'instagram')}
        self.assertEqual(got[('guide', 'reel')], 1.0)                              # a Reel isn't marked down for having no follows count
        self.assertGreater(got[('guide', 'image')], got[('quiz', 'image')])         # follows weigh in where Meta gives them
        self.assertEqual(sr.per_reach([row(1, 'guide', reach=0, shares=3)], 'instagram'), [])   # per reach: no reach, no score

    def test_small_samples_are_pulled_to_the_average_and_only_a_held_out_leader_is_adopted(self):
        steady = [row(d, 'guide', shares=4) for d in range(1, 31)]
        lucky = [row(d, 'quiz', shares=12) for d in (2, 3)]
        r = sr.rank_types(sr.per_reach(steady + lucky, 'instagram'))
        raw_quiz = 12 / (sum(x['shares'] for x in steady + lucky) / 32)
        self.assertAlmostEqual(r['scores']['quiz']['score'], (2 * raw_quiz + 5 * 1.0) / 7, 2)   # 5 imaginary average posts beside the 2 real ones
        self.assertLess(r['scores']['quiz']['score'], 0.6 * raw_quiz)              # 2 posts can't claim their raw lead
        self.assertIsNone(r['adopted'])                                            # 2 quizzes are no rival: nothing to lead
        self.assertEqual(pb.tilt('Quiz: x', [], 'instagram', {'types': {'instagram': {**r, 'adopted': 'guide'}}}, hour(False)), 0)   # under 3 posts: no lean
        early = [row(d, 'guide', shares=6) for d in (1, 3, 5, 8)] + [row(d, 'quiz', shares=2) for d in (2, 4, 6, 9)]
        holds = early + [row(d, 'guide', shares=6) for d in (23, 24, 25)] + [row(d, 'quiz', shares=2) for d in (23, 24, 26)]
        flips = early + [row(d, 'guide', shares=1) for d in (23, 24, 25)] + [row(d, 'quiz', shares=6) for d in (23, 24, 26)]
        self.assertEqual(sr.rank_types(sr.per_reach(holds, 'instagram'))['adopted'], 'guide')
        self.assertIsNone(sr.rank_types(sr.per_reach(flips, 'instagram'))['adopted'])

    def test_learn_ranks_both_platforms_and_learns_hours_only_from_posts_the_queue_times(self):
        early = [row(d, 'guide', slot='evening', shares=6) for d in (1, 3, 5)] + [row(d, 'guide', slot='midday', shares=2) for d in (2, 4, 6)]
        late = [row(d, 'guide', slot='evening', shares=6) for d in (23, 24, 25)] + [row(d, 'guide', slot='midday', shares=2) for d in (23, 24, 26)]
        rounds = [row(d, 'round_result', slot='morning', shares=40) for d in (1, 2, 3, 23, 24, 25)]   # rounds go out when IRCC holds them
        out = sr.learn(early + late + rounds, '2027-01-27')
        self.assertEqual(out['slot'], {'instagram': 'evening'})
        self.assertEqual(out['types']['facebook']['scores'], {})
        self.assertEqual(out['types']['instagram']['adopted'], 'round_result')


class Tilt(unittest.TestCase):
    q = [{'tag': 'G', 'label': 'Guide'}, {'tag': 'M', 'label': 'Myth or fact'}, {'tag': 'S', 'label': 'Stay safe'}]
    ranked = {'types': {'facebook': {'scores': {'guide': {'score': 1.5, 'posts': 20}, 'myth_or_fact': {'score': 0.7, 'posts': 20}},
                                     'mean': 1.0, 'adopted': 'guide'}}}

    def tilt(self, tag, learned, now, moment='quiet'):
        with mock.patch.dict(pb.MOMENT, {'facebook': moment} if moment else {}, clear=True):
            return pb.tilt(tag, self.q, 'facebook', learned, now)

    def test_nothing_learned_changes_nothing(self):
        self.assertEqual(self.tilt('G', {}, hour(False)), 0)
        self.assertEqual(self.tilt('G', {'types': {'facebook': {**self.ranked['types']['facebook'], 'adopted': None}}}, hour(False)), 0)   # not held out yet

    def test_adopted_ranking_leans_within_limits_and_exploring_favours_the_least_tried(self):
        self.assertAlmostEqual(self.tilt('G', self.ranked, hour(False)), 0.5)
        self.assertAlmostEqual(self.tilt('M', self.ranked, hour(False)), -0.3)
        big = {'types': {'facebook': {'scores': {'guide': {'score': 9, 'posts': 50}}, 'mean': 1.0, 'adopted': 'guide'}}}
        self.assertEqual(self.tilt('G', big, hour(False)), 1.0)                     # never more than tilt_max
        e = hour(True)
        self.assertGreater(self.tilt('S', self.ranked, e), self.tilt('G', self.ranked, e))   # no results yet: tried first
        self.assertAlmostEqual(sum(pb.explores(TUE + timedelta(hours=h), 0.2) for h in range(24 * 30)) / (24 * 30), 0.2)

    def test_quizzes_and_myths_never_gain_after_rounds(self):
        self.assertEqual(self.tilt('M', self.ranked, hour(True), 'round_aftermath'), -1.0)
        self.assertEqual(self.tilt('M', self.ranked, hour(True), None), 0)          # moment unknown: no points for types that wait
        self.assertGreater(self.tilt('G', self.ranked, hour(True), None), 0)

    def test_a_broken_playbook_never_stops_posting(self):
        with mock.patch.object(pb, 'load', side_effect=ValueError('broken')):
            self.assertEqual(self.tilt('G', self.ranked, hour(False)), 0)


class Planner(unittest.TestCase):
    q = [{'tag': f'G{i}', 'label': 'Guide', 'after': '2026-12-01', 'approved': True} for i in range(6)] + \
        [{'tag': f'M{i}', 'label': 'Myth or fact', 'after': '2026-12-01', 'approved': True, 'priority': 4} for i in range(6)]

    def day(self, learned):
        """Every hourly run of one Tuesday on Facebook: what the queue posts, in order."""
        entries, posted = [], ''
        with mock.patch.dict(pb.MOMENT, {'facebook': 'quiet'}, clear=True):
            for h in range(10, 24):   # from 10 AM: 9:23 is an exploring run (about 1 in 5), which would hide the lean
                now = TUE.replace(hour=h, minute=23)
                for it in fb.queue_due(self.q, posted, entries, now, learned=learned):
                    entries.insert(0, {'message': f"{it['tag']}\nx", 'created_time': now.astimezone().isoformat()}); posted += '\n' + it['tag']
        return [e['message'].split('\n')[0] for e in reversed(entries)]

    def test_learning_changes_the_order_never_the_count(self):
        plain = self.day(None)
        learned = {'types': {'facebook': {'scores': {'guide': {'score': 2.0, 'posts': 30}, 'myth_or_fact': {'score': 0.5, 'posts': 30}},
                                          'mean': 1.0, 'adopted': 'guide'}}}
        leaned = self.day(learned)
        self.assertEqual(len(plain), len(leaned))
        self.assertTrue(plain[0].startswith('M'))                                  # priority 4 beats the guides
        self.assertTrue(leaned[0].startswith('G'))                                 # the held-out winner outranks it

    def test_learned_morning_moves_the_first_slot(self):
        it = [{'tag': 'G', 'label': 'Guide', 'after': '2026-12-01', 'approved': True}]
        self.assertEqual(fb.queue_due(it, '', [], TUE.replace(hour=8, minute=23)), [])   # 8 AM: before the floor's first slot (9)
        self.assertEqual(len(fb.queue_due(it, '', [], TUE.replace(hour=8, minute=23), learned={'slot': {'facebook': 'morning'}})), 1)


class Report(unittest.TestCase):
    def test_sunday_report_says_what_was_learned_and_what_changed(self):
        learned = {'types': {'instagram': {'scores': {'guide': {'score': 1.4, 'posts': 12}, 'quiz': {'score': 0.8, 'posts': 5}}, 'mean': 1.0, 'adopted': 'guide'}},
                   'slot': {'instagram': 'evening'}}
        text = '\n'.join(sr.learned_lines(learned, {'slot': {'instagram': 'midday'}}))
        self.assertIn('Guide 1.40x (12 posts)', text)
        self.assertIn('Facebook: no scored posts yet', text)
        self.assertIn('Changed: Best time of day for queue posts on Instagram: midday -> evening', text)
        self.assertIn('Changed: Leading type on Instagram: none -> Guide', text)
        self.assertIn('daily floor', text)
        same = '\n'.join(sr.learned_lines(learned, learned))
        self.assertIn('Nothing the planner uses changed', same)
        body = sr.weekly_issue([], '2027-01-10', learned=learned)['body']
        self.assertIn('What the machine learned', body)


if __name__ == '__main__':
    unittest.main()
