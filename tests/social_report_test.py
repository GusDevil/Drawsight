import unittest

from tools.social_report import add_visits, held_out, kind_of, readiness, score, site_use, tagged, weekly_issue
import tools.social_report as sr


class Report(unittest.TestCase):
    def test_shares_and_saves_rank_first_and_table_is_complete(self):
        rows = [{'platform': 'instagram', 'title': 'A | guide', 'reach': 1000, 'shares': 10, 'saved': 5, 'reactions': 0},
                {'platform': 'instagram', 'title': 'B', 'reach': 1000, 'shares': 0, 'saved': 0, 'reactions': 50},
                {'platform': 'facebook', 'title': 'C', 'shares': 2, 'comments': 3, 'reactions': 10}]
        self.assertGreater(score(rows[0]), score(rows[1]))
        issue = weekly_issue(rows, '2027-01-10')
        body = issue['body']
        self.assertEqual(issue['labels'], ['social-report'])
        self.assertLess(body.index('A / guide'), body.index('| instagram | B |'))   # pipes in titles never break the table
        self.assertIn('| facebook | C |', body)
        self.assertIn('By kind and format', body); self.assertIn('not enough evidence yet', body)

    def test_website_visits_are_credited_to_their_post_and_weigh_most(self):
        rows = [tagged({'platform': 'facebook', 'title': 'Draw watch: January 5, 2027', 'at': '2027-01-05T09:23:00-05:00'}, 'image'),
                tagged({'platform': 'facebook', 'title': 'Guide A', 'at': '2027-01-05T13:23:00-05:00'}, 'carousel'),
                tagged({'platform': 'facebook', 'title': 'Guide B', 'at': '2027-01-05T17:23:00-05:00'}, 'carousel')]
        add_visits(rows, {'2027-01-05': {'fb/forecast-0105/forecasts.html': 9, 'fb/guide-0105/proof-of-funds.html': 4, 'ig/bio/': 3}})
        self.assertEqual([r['visits'] for r in rows], [9, 2.0, 2.0])
        self.assertGreater(score({'visits': 1}), score({'shares': 1}))

    def test_monetization_readiness_shows_followers_growth_and_reels(self):
        lines = '\n'.join(readiness({'2027-01-03': {'facebook': 100, 'instagram': 50}, '2027-01-10': {'facebook': 160, 'instagram': 80}},
                                     [{'format': 'reel', 'views': 900}, {'format': 'image'}]))
        self.assertIn('Facebook: 160 followers (+60 this week)', lines)
        self.assertIn('Reels this week: 1, 900 Instagram views', lines)

    def test_site_use_by_source(self):
        lines = '\n'.join(site_use({'2027-01-09': {'view/calculator/fb': 40, 'calc/calculator/fb': 10, 'view/index/direct': 5},
                                     '2026-12-01': {'view/index/fb': 999}}, '2027-01-10'))
        self.assertIn('| Facebook | 40 | 10 | 25.0 |', lines); self.assertNotIn('999', lines)

    def test_posts_are_tagged_for_learning(self):
        r = tagged({'title': "Next week's forecast, January 6, 2027", 'at': '2027-01-06T19:23:00-05:00'}, 'image')
        self.assertEqual((r['kind'], r['format'], r['slot']), ('forecast', 'image', 'evening'))
        self.assertEqual(kind_of('Video: How your CRS score adds up'), 'guide')
        self.assertEqual(kind_of('Round #470'), 'round result')

    def test_held_out_rule_needs_three_weeks_and_a_leader_that_holds(self):
        def post(day, fmt, shares):
            return {'platform': 'instagram', 'kind': 'guide', 'format': fmt, 'at': f'2027-01-{day:02d}T12:00:00', 'reach': 100, 'shares': shares}
        early = [post(d, 'carousel', 5) for d in (1, 3, 5, 8, 10)] + [post(d, 'image', 1) for d in (2, 4, 6, 9, 11)]
        holds = early + [post(d, 'carousel', 6) for d in (23, 24, 25)] + [post(d, 'image', 2) for d in (23, 24, 26)]
        flips = early + [post(d, 'carousel', 1) for d in (23, 24, 25)] + [post(d, 'image', 4) for d in (23, 24, 26)]
        keys = ('platform', 'kind', 'format')
        self.assertEqual(held_out(holds, keys)[0], ('instagram', 'guide', 'carousel'))
        self.assertIsNone(held_out(flips, keys))           # led before, lost on the held-out week: not adopted
        self.assertIsNone(held_out(early, keys))           # under three weeks of data


if __name__ == '__main__':
    unittest.main()


class Learning(unittest.TestCase):
    def test_learn_adopts_only_held_out_winners_and_guards_fatigue(self):
        from tools.social_report import learn
        def post(day, fmt, slot, shares, reach=100):
            return {'platform': 'instagram', 'kind': 'guide', 'format': fmt, 'slot': slot, 'at': f'2027-01-{day:02d}T12:00:00',
                    'reach': reach, 'shares': shares}
        rows = ([post(d, 'reel', 'evening', 6) for d in (1, 3, 5, 8, 10)] + [post(d, 'carousel', 'midday', 1) for d in (2, 4, 6, 9, 11)] +
                [post(d, 'reel', 'evening', 7) for d in (23, 24, 25)] + [post(d, 'carousel', 'midday', 2) for d in (23, 24, 26)])
        out = learn(rows, '2027-01-27')
        self.assertEqual((out['format'], out['slot']), ({'instagram': 'reel'}, {}))   # every evening post was a Reel: the hour can't be told from the format
        rows = ([post(d, 'reel', 'evening', 8) for d in (1, 3, 5)] + [post(d, 'reel', 'midday', 4) for d in (2, 4, 6)] +
                [post(d, 'carousel', 'evening', 4) for d in (8, 10, 12)] + [post(d, 'carousel', 'midday', 2) for d in (9, 11, 13)] +
                [post(d, 'reel', 'evening', 8) for d in (23, 24)] + [post(d, 'carousel', 'evening', 4) for d in (25, 26)] +
                [post(23, 'reel', 'midday', 4)] + [post(d, 'carousel', 'midday', 2) for d in (24, 25)])
        out = learn(rows, '2027-01-27')
        self.assertEqual((out['format'], out['slot']), ({'instagram': 'reel'}, {'instagram': 'evening'}))   # evening wins within each format
        self.assertEqual(out['daily_max'], {})
        tired = [post(d, 'image', 'evening', 1, 1000) for d in range(1, 15)] + [post(d, 'image', 'evening', 1, 400) for d in range(15, 29)]
        self.assertEqual(learn(tired, '2027-01-29')['daily_max'], {'instagram': 3})


class CleanupList(unittest.TestCase):
    def test_lists_only_quiet_old_posts_and_keeps_posts_with_no_numbers(self):
        from datetime import datetime, timezone
        now = datetime(2027, 1, 10, tzinfo=timezone.utc)
        post = lambda i, at, **k: {'platform': 'facebook', 'id': i, 'title': f'Post {i}', 'at': at, **k}
        posts = [post('quiet', '2027-01-01T12:00:00+0000', reach=50, reactions=0),
                 post('shared', '2027-01-01T12:00:00+0000', reach=50, shares=1),
                 post('new', '2027-01-09T12:00:00+0000', reach=50),
                 post('nodata', '2027-01-01T12:00:00+0000', reach=0),
                 *[post(f'good{i}', '2027-01-02T12:00:00+0000', reach=10, reactions=5) for i in range(4)]]
        issue = sr.cleanup_list(posts, now)
        body = issue['body'].split('No reach or views')
        self.assertIn('| quiet |', body[0]); self.assertNotIn('| shared |', body[0]); self.assertNotIn('| new |', issue['body'])
        self.assertIn('| nodata |', body[1]); self.assertNotIn('| good0 |', issue['body'])
        self.assertIn('Nothing has been deleted', issue['body']); self.assertEqual(issue['labels'], ['cleanup-list'])
