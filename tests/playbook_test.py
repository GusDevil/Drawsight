import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import tools.facebook_post as fb

pb = fb.playbook   # the module plan() uses
ROOT = Path(__file__).resolve().parent.parent
QUEUE = json.loads((ROOT / 'content/queue.json').read_text())
TUE = datetime(2026, 12, 29)


def post(tag, when, reel=False):
    return {'caption': f'{tag}\nmore', 'timestamp': when.astimezone().isoformat(), 'media_product_type': 'REELS' if reel else 'FEED'}


def todo(*tags):
    return [(t, f'{t}\nSource: IRCC. Not immigration advice.', None, '') for t in tags]


def feed(todo_, pool=(), entries=(), now=TUE.replace(hour=18, minute=23), queue=(), learned=None, moment='quiet'):
    return [t[0] for t in pb.instagram_feed(todo(*todo_), lambda: todo(*pool), list(entries), now, list(queue), learned, moment)]


class PlaybookFile(unittest.TestCase):
    def test_loads_and_covers_every_post_type_the_machine_makes(self):
        book = pb.load()
        self.assertAlmostEqual(sum(book['weights'].values()), 1)
        self.assertEqual(book['weights'], {'useful_now': 0.30, 'trust': 0.25, 'audience_pull': 0.20, 'fresh': 0.15, 'platform_fit': 0.10})
        labels = {l for t in book['types'].values() for l in t.get('labels', [])}
        self.assertLessEqual({i['label'] for i in QUEUE}, labels)                   # every queue label has a type
        for prefix, _kind in fb.KINDS:                                               # every tag prefix the machine makes
            self.assertNotEqual(pb.type_of(prefix.removeprefix('Video: ') or 'x'), None)
        cases = {'Round #461': 'round_result', 'New Express Entry round: Round #461, December 17': 'round_result',
                 'Week of January 4, 2027': 'monday_outlook', 'Draw watch: January 5, 2027': 'draw_watch',
                 'Category spotlight: STEM, January 5, 2027': 'category_spotlight', "Next week's forecast, every category, x": 'next_week_forecast',
                 "What's next after round #462": 'whats_next', 'Week in review: week of x': 'week_in_review', 'Forecast record: December 2026': 'forecast_record',
                 'Latest Express Entry cutoffs, January 3, 2027': 'cutoff_board', 'Express Entry in 2026: the full year': 'year_review',
                 'IRCC update: x': 'ircc_update', 'Express Entry pool on December 20, 2026': 'pool_update', 'Video: Round #461': 'round_result'}
        for tag, want in cases.items(): self.assertEqual(pb.type_of(tag), want, tag)
        self.assertEqual(pb.type_of('Week of January 4: your 5-point Express Entry checklist', QUEUE), 'checklist')   # label before prefix
        self.assertEqual(pb.type_of('Video: Myth: an LMIA still adds CRS points', QUEUE), 'myth_or_fact')
        for t in ('likely_this_week', 'invited_60_days', 'missed_this_one', 'surprise_explainer', 'waiting_game'):
            self.assertEqual(book['types'][t]['status'], 'live')                     # draw-cycle posts (tools/draw_cycle.py)
        for t in ('example_character', 'round_story', 'weekly_journey'):
            self.assertEqual(book['types'][t]['status'], 'planned')                  # room for the post types later PRs add

    def test_score_follows_the_weights_and_learns_audience_pull(self):
        quiet = pb.score('guide', 'quiet')
        self.assertAlmostEqual(quiet, 0.30 * 1 + 0.25 * 0.8 + 0.20 * 0.5 + 0.15 * 1 + 0.10 * 0.9)
        self.assertLess(pb.score('guide', 'round_live'), quiet)                       # not what the moment needs
        self.assertLess(pb.score('guide', 'quiet', recent=['guide', 'guide']), quiet)  # ran twice this week: not fresh
        learned = {'pull': {'instagram': {'guide': {'rate': 0.02, 'posts': 5}, 'quiz': {'rate': 0.04, 'posts': 5}, 'stay_safe': {'rate': 0.9, 'posts': 2}}}}
        self.assertAlmostEqual(pb.score('guide', 'quiet', learned=learned) - quiet, 0.20 * (0.5 - 0.5))   # half the best type (2 posts don't count)
        self.assertAlmostEqual(pb.score('quiz', 'quiet', learned=learned) - pb.score('quiz', 'quiet'), 0.20 * 0.5)


class Moments(unittest.TestCase):
    def site(self, d, rounds=(), live=(), pool_asof='2026-12-01', this=None, nxt=None):
        data = Path(d) / 'data'; data.mkdir()
        (data / 'rounds.json').write_text(json.dumps(list(rounds)))
        (data / 'scorecard.json').write_text(json.dumps({'live': list(live)}))
        (data / 'pool.json').write_text(json.dumps({'latest': {'asof': pool_asof}}))
        (data / 'week.json').write_text(json.dumps({'this_week': this or {}, 'next_week': nxt or {}}))
        return d

    def test_each_moment_from_the_site_data(self):
        r = lambda n, d: {'n': n, 'date': d}
        tue = datetime(2027, 1, 12, 14)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(pb.moment(self.site(d, [r(1, '2027-01-12')]), tue), 'round_live')
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(pb.moment(self.site(d, [r(1, '2027-01-11')]), tue), 'round_aftermath')
        with tempfile.TemporaryDirectory() as d:   # outside the range saved before the round
            s = self.site(d, [r(1, '2027-01-11')], [{'round': 1, 'forecast': 500, 'in_range': False}])
            self.assertEqual(pb.moment(s, tue), 'surprise')
            self.assertEqual(pb.moment(s, datetime(2027, 1, 15, 14)), 'quiet')     # 4 days on
        with tempfile.TemporaryDirectory() as d:   # a round with no saved forecast is no surprise
            self.assertEqual(pb.moment(self.site(d, [r(1, '2027-01-11')], [{'round': 1, 'forecast': None, 'in_range': None}]), tue), 'round_aftermath')
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(pb.moment(self.site(d, [r(1, '2026-12-17')], pool_asof='2027-01-11'), tue), 'policy_change')
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(pb.moment(self.site(d, [r(1, '2026-12-17')]), tue, news=[{'title': 'x'}]), 'policy_change')
        with tempfile.TemporaryDirectory() as d:
            s = self.site(d, [r(1, '2026-12-17')], this={'monday': '2027-01-11', 'expected': [{'p_now': 0.6}]})
            self.assertEqual(pb.moment(s, tue), 'build_up')
            self.assertEqual(pb.moment(s, datetime(2027, 1, 16, 14)), 'quiet')     # Saturday: this week is over
        with tempfile.TemporaryDirectory() as d:
            s = self.site(d, [r(1, '2026-12-17')], nxt={'monday': '2027-01-18', 'expected': [{'p_before_week': 0.9}]})
            self.assertEqual(pb.moment(s, tue), 'quiet')                            # next week counts from Thursday
            self.assertEqual(pb.moment(s, datetime(2027, 1, 14, 9)), 'build_up')

    def test_moment_of_the_real_site_data_reads(self):
        self.assertIn(pb.moment('site', datetime(2026, 12, 29, 12)), pb.load()['moments'])


class InstagramFeedGate(unittest.TestCase):
    def test_starts_on_december_29_toronto_time(self):
        self.assertFalse(pb.gate_on(datetime(2026, 12, 28, 23, 59)))
        self.assertTrue(pb.gate_on(datetime(2026, 12, 29, 0, 5)))
        self.assertFalse(pb.gate_on(datetime(2027, 1, 5), 'facebook'))
        old = [post(f'Guide {i}', datetime(2026, 12, 28, 8 + i)) for i in range(10)]   # yesterday's volume doesn't count
        self.assertEqual(feed([], ['Quiz: new'], old), ['Quiz: new'])

    def test_one_pick_a_day_at_the_slot_hour(self):
        self.assertEqual(feed([], ['Guide A'], now=TUE.replace(hour=17, minute=23)), [])          # Tuesday's slot is 18:00
        self.assertEqual(feed(['Guide B'], ['Guide A', 'Guide B']), ['Guide A'])                    # the plan's own guide waits for the pick
        self.assertEqual(feed([], ['Guide A'], now=TUE.replace(hour=21, minute=23)), ['Guide A'])   # a missed run: the next one picks
        picked = [post('Guide A', TUE.replace(hour=18, minute=23))]
        self.assertEqual(feed(['Guide C'], ['Guide C'], picked, now=TUE.replace(hour=19, minute=23)), [])
        self.assertEqual(feed([], ['Guide A'], now=datetime(2027, 1, 4, 9, 23)), ['Guide A'])     # Monday: 9:00

    def test_rolling_week_target_and_news_that_always_goes(self):
        week = [post(f'Guide {i}', TUE + timedelta(days=i, hours=18)) for i in range(7)]           # Dec 29 - Jan 4
        sun = datetime(2027, 1, 5, 18, 23)
        self.assertEqual(feed([], ['Quiz: new'], week[:6], now=sun - timedelta(days=1)), ['Quiz: new'])  # 6 so far: room for the 7th
        self.assertEqual(feed([], ['Quiz: new'], week, now=sun.replace(hour=17)), [])                 # 7 in 7 days: the target holds
        dated = {'tag': 'Owner post', 'label': 'Stay safe', 'extra': True}
        got = feed(['Round #470', 'IRCC update: new rules', 'Owner post'], ['Quiz: new'], week, now=sun.replace(hour=17), queue=[dated])
        self.assertEqual(got, ['Round #470', 'IRCC update: new rules', 'Owner post'])                 # real news and owner-dated posts always
        news = [post('New Express Entry round: Round #470', TUE.replace(hour=10)), post('Owner post', TUE.replace(hour=12))]
        self.assertEqual(feed([], ['Guide A'], news, queue=[dated]), ['Guide A'])                   # they count, but don't use the day's pick
        full = news + [post(f'IRCC update: {i}', TUE.replace(hour=11)) for i in range(5)]
        self.assertEqual(feed([], ['Guide A'], full, queue=[dated]), [])                            # ...toward the week's target

    def test_never_the_same_type_twice_in_a_row_and_calm_after_rounds(self):
        last = [post('Category spotlight: CEC, December 28, 2026', datetime(2026, 12, 28, 9))]
        self.assertEqual(feed([], ['Category spotlight: PNP, December 29, 2026', 'Quiz: x'], last), ['Quiz: x'])
        self.assertEqual(feed([], ['Category spotlight: PNP, December 29, 2026'], last), [])
        self.assertEqual(feed([], ['Quiz: x', 'Guide A'], moment='round_aftermath'), ['Guide A'])     # playful posts wait
        scary = [('Guide A', 'Guide A\nHurry, last chance before the round!', None, '')]
        self.assertEqual([t[0] for t in pb.instagram_feed([], lambda: scary, [], TUE.replace(hour=18), [])], [])   # never rewards worry

    def test_the_moment_decides_between_candidates(self):
        pool = ['Guide A', "What's next after round #462"]
        self.assertEqual(feed([], pool, moment='round_live'), ["What's next after round #462"])
        self.assertEqual(feed([], ['Guide A', 'Stay safe A'], queue=[{'tag': 'Stay safe A', 'label': 'Stay safe'}]), ['Guide A'])

    def test_about_one_day_in_five_tries_the_least_known_type(self):
        learned = {'pull': {'instagram': {'guide': {'rate': 0.05, 'posts': 9}, 'quiz': {'rate': 0.01, 'posts': 1}}}}
        explore = next(TUE + timedelta(days=i) for i in range(5) if (TUE + timedelta(days=i)).toordinal() % 5 == 0)
        exploit = explore + timedelta(days=1)
        self.assertEqual(feed([], ['Guide A', 'Quiz: x'], now=explore.replace(hour=18, minute=23), learned=learned), ['Quiz: x'])
        self.assertEqual(feed([], ['Guide A', 'Quiz: x'], now=exploit.replace(hour=18, minute=23), learned=learned), ['Guide A'])

    def test_reels_two_a_day_rounds_first(self):
        self.assertEqual(feed(['Video: Guide A', 'Video: Guide B', 'Video: Guide C'], now=TUE.replace(hour=13)), ['Video: Guide A', 'Video: Guide B'])
        one = [post('Video: Guide A', TUE.replace(hour=12), reel=True)]
        self.assertEqual(feed(['Video: Guide B', 'Video: Guide C'], entries=one, now=TUE.replace(hour=13)), ['Video: Guide B'])
        two = one + [post('Video: Guide B', TUE.replace(hour=13), reel=True)]
        self.assertEqual(feed(['Video: Round #470', 'Video: Guide C'], entries=two, now=TUE.replace(hour=14)), ['Video: Round #470'])


class PlanOnInstagramAndFacebook(unittest.TestCase):
    def plan(self, now, platform, entries=(), posted=''):
        with mock.patch.object(fb, '_news', []), mock.patch.object(fb, 'demand_counts', lambda now: {}), \
             mock.patch.object(fb, 'forecast_history', lambda now, save=None: None), mock.patch.dict('os.environ', {'GH_TOKEN': '', 'GITHUB_TOKEN': ''}):
            return [t[0] for t in fb.plan('site', posted, list(entries), now, text='caption', when='timestamp', platform=platform)]

    def test_facebook_is_unchanged_and_instagram_falls_back_if_the_playbook_fails(self):
        for h in (9, 12, 15, 17, 19, 20):
            now = datetime(2026, 12, 29, h, 23)
            fb_now = self.plan(now, 'facebook')
            with mock.patch.object(pb, 'load', side_effect=ValueError('broken playbook')):
                self.assertEqual(self.plan(now, 'facebook'), fb_now)
                ig_fallback = self.plan(now, 'instagram')
            dec28 = self.plan(now.replace(day=28), 'instagram')
            with mock.patch.object(pb, 'load', side_effect=ValueError('broken playbook')):
                self.assertEqual(self.plan(now.replace(day=28), 'instagram'), dec28)   # today (Dec 28) the gate is off anyway
            self.assertEqual(ig_fallback, [t for t in fb_now])                       # no playbook: Instagram as Facebook, as before

    def test_a_gated_day_on_instagram(self):
        entries, posted, feed_posts, reels = [], '', [], []
        for h in range(24):
            now = datetime(2026, 12, 30, h, 23)
            for tag in self.plan(now, 'instagram', entries, posted):
                entries.insert(0, post(tag, now, tag.startswith('Video: '))); posted += f'\n{tag}'
                (reels if tag.startswith('Video: ') else feed_posts).append(tag)
        dated = {q['tag'] for q in QUEUE if q.get('extra') or 'at' in q}
        self.assertLessEqual(len([t for t in feed_posts if t not in dated]), 1)
        self.assertLessEqual(len(reels), 2)
        self.assertGreaterEqual(len(feed_posts), 1)


class ResultsByType(unittest.TestCase):
    def test_rows_get_their_type_and_moment_and_pull_is_learned(self):
        log = {'instagram': {'Round #461': {'type': 'round_result', 'moment': 'round_live', 'date': '2026-12-17'},
                             'Round #46': {'type': 'guide', 'moment': 'quiet', 'date': '2026-12-17'},
                             'Video: Round #461': {'type': 'round_result', 'moment': 'round_aftermath', 'date': '2026-12-17'}}}
        rows = [{'platform': 'instagram', 'title': 'New Express Entry round: Round #461, December 17, 2026', 'reach': 100, 'shares': 2, 'saved': 3, 'at': '2026-12-17T20:00:00+00:00'},
                {'platform': 'instagram', 'title': 'Video: New Express Entry round: Round #461, December 17, 2026', 'reach': 50, 'shares': 1, 'at': '2026-12-17T21:00:00+00:00'},
                {'platform': 'instagram', 'title': 'Quiz: how long an ECA lasts', 'reach': 10, 'saved': 1, 'at': '2026-12-18T21:00:00+00:00'}]
        pb.tag_rows(rows, log, QUEUE)
        self.assertEqual([(r['ptype'], r['moment']) for r in rows], [('round_result', 'round_live'), ('round_result', 'round_aftermath'), ('quiz', None)])
        self.assertEqual(pb.pull(rows, 'instagram'), {'round_result': {'rate': 0.035, 'posts': 2}, 'quiz': {'rate': 0.1, 'posts': 1}})
        from tools.social_report import learn
        out = learn(rows, '2026-12-20')
        self.assertEqual(set(out), {'slot', 'format', 'daily_max', 'as_of', 'pull'})          # earlier outputs unchanged
        self.assertEqual(out['pull']['instagram']['quiz']['posts'], 1)

    def test_record_keeps_type_and_moment_for_30_days(self):
        saved = {}
        old = {'instagram': {'Old post': {'type': 'guide', 'moment': 'quiet', 'date': '2026-01-01'}}}
        ms = mock.MagicMock(available=lambda: True, state=lambda name, data=None: old if data is None else saved.update(data))
        with mock.patch.dict('sys.modules', {'machine_state': ms}), mock.patch.dict(pb.MOMENT, {'instagram': 'build_up'}):
            pb.record('Draw watch: January 5, 2027', 'instagram')
            pb.record('Draw watch: January 5, 2027', 'telegram')                     # only where results are read
        self.assertEqual(list(saved['instagram']), ['Draw watch: January 5, 2027'])
        self.assertEqual(saved['instagram']['Draw watch: January 5, 2027']['type'], 'draw_watch')
        self.assertEqual(saved['instagram']['Draw watch: January 5, 2027']['moment'], 'build_up')


if __name__ == '__main__':
    unittest.main()
