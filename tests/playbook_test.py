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
        for t in ('example_character', 'round_story', 'weekly_journey', 'forecast_vs_reality'):
            self.assertEqual(book['types'][t]['status'], 'live')                     # story posts (tools/stories.py)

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


class DailyFloor(unittest.TestCase):
    """Owner, 2026-12-28: at least 6 posts a day on each platform, spread through the day."""
    def test_behind_follows_the_floors_share_of_the_day_and_the_gap(self):
        at = lambda h, m=23: TUE.replace(hour=h, minute=m)
        self.assertFalse(fb.behind([], at(8), 'timestamp'))                                                 # before the fill hours
        self.assertTrue(fb.behind([], at(9), 'timestamp'))                                                  # slots 9, 12, 13, 18, 20, 21 (Toronto)
        self.assertFalse(fb.behind([post('A', at(9, 30))], at(11), 'timestamp'))                            # 1 of 6 by 11:00 is on pace
        self.assertTrue(fb.behind([post('A', at(9, 30))], at(12), 'timestamp'))                             # by 12:00 the share is 2
        self.assertFalse(fb.behind([post('A', at(11, 50))], at(12), 'timestamp'))                           # but not 33 minutes after the last post
        six = [post(f'P{i}', at(9 + 2 * i, 0)) for i in range(6)]
        self.assertFalse(fb.behind(six, at(21), 'timestamp'))                                               # the floor is met
        self.assertTrue(fb.behind(six[:4], at(21), 'timestamp'))
        self.assertFalse(fb.behind(six[:4], at(22), 'timestamp'))                                           # nothing after the fill hours
        yesterday = [post(f'P{i}', at(10 + i, 0) - timedelta(days=1)) for i in range(6)]
        self.assertTrue(fb.behind(yesterday, at(12), 'timestamp'))                                          # only today's posts count

    def test_queue_due_adds_floor_posts_outside_the_slots_and_keeps_variety(self):
        q = [{'tag': f'G{i}', 'label': 'Guide', 'after': '2026-12-01', 'approved': True} for i in range(3)] + \
            [{'tag': 'M1', 'label': 'Myth or fact', 'after': '2026-12-01', 'approved': True}]
        entry = lambda tag, h: {'caption': f'{tag}\nx', 'timestamp': TUE.replace(hour=h).astimezone().isoformat()}
        due = lambda entries, h: [i['tag'] for i in fb.queue_due(q, '\n'.join(e['caption'] for e in entries), entries, TUE.replace(hour=h, minute=23), 'instagram', 'caption', 'timestamp')]
        self.assertEqual(due([], 10), ['G0'])                                                  # 10:00 is not a slot, but the day is empty
        self.assertEqual(due([entry('G0', 10)], 11), [])                                       # on pace
        self.assertEqual(due([entry('G0', 10)], 16), ['M1'])                                   # behind by 16:00: a different label first
        on_pace = [entry(f'R{i}', 10 + i) for i in range(6)]
        self.assertEqual(due(on_pace, 16), [])                                                 # floor met and no slot open: nothing extra

    def test_telegram_takes_the_feeds_verified_posts(self):
        it = {'tag': 'G', 'label': 'Guide', 'after': '2026-12-01', 'approved': True}
        self.assertEqual(len(fb.ready_items([it], '', TUE, 'telegram')), 1)                     # default feed platforms
        self.assertEqual(len(fb.ready_items([{**it, 'platforms': ['facebook']}], '', TUE, 'telegram')), 1)
        self.assertEqual(fb.ready_items([{**it, 'platforms': ['youtube']}], '', TUE, 'telegram'), [])
        self.assertEqual(fb.ready_items([{**it, 'platforms': ['facebook'], 'format': 'reel'}], '', TUE, 'telegram'), [])   # no Reels there

    def test_never_a_post_that_sells_worry_and_the_floor_survives_a_broken_playbook(self):
        scary = {'tag': 'G', 'label': 'Guide', 'after': '2026-12-01', 'approved': True, 'caption': 'G\nHurry, last chance before the round!'}
        self.assertEqual(fb.queue_due([scary], '', [], TUE.replace(hour=12, minute=23)), [])
        with mock.patch.object(pb, 'load', side_effect=ValueError('broken playbook')):
            self.assertEqual(pb.floor()['daily_floor'], 6)
            self.assertTrue(fb.behind([], TUE.replace(hour=10), 'timestamp'))

    def test_a_caption_that_says_there_is_no_guarantee_is_not_worry(self):
        for safe in ('with no guarantee of another invitation', "doesn't guarantee an invitation", 'offers of guaranteed or faster immigration'):
            self.assertFalse(pb.worried(safe), safe)
        for scary in ('Guaranteed invitation!', 'We guarantee your spot'):
            self.assertTrue(pb.worried(scary), scary)


class PlanOnInstagramAndFacebook(unittest.TestCase):
    def plan(self, now, platform, entries=(), posted=''):
        import blueprint, episodes, gates   # a bank of episodes (tools/blueprint.py) fills the planned slots, as it does once Claude has written them
        bank = [{'title': f'Episode {i}', 'facts': [], 'caption': 'x', 'legal': {}, 'scenes': [], 'review': {'goal': 5}} for i in range(60)]
        with mock.patch.object(fb, '_news', []), mock.patch.object(fb, 'demand_counts', lambda now: {}), \
             mock.patch.object(fb, 'forecast_history', lambda now, save=None: None), mock.patch.dict('os.environ', {'GH_TOKEN': '', 'GITHUB_TOKEN': ''}), \
             mock.patch.object(blueprint, 'bank', lambda saved=None: bank), mock.patch.object(blueprint, 'check', lambda bp, facts=None: []), \
             mock.patch.object(blueprint, 'caption', lambda bp: bp['caption']), mock.patch.object(episodes, 'scheduled', lambda now: []), mock.patch.object(episodes, 'reserved', lambda now: False), mock.patch('gates.store', lambda data=None: {}):   # an ordinary day, not a scheduled one
            return [t[0] for t in fb.plan('site', posted, list(entries), now, text='caption', when='timestamp', platform=platform)]

    def test_every_platform_reaches_six_and_spreads_them(self):
        for platform in ('facebook', 'instagram'):
            entries, posted, hours = [], '', []
            for h in range(24):
                now = datetime(2026, 12, 30, h, 23)
                for tag in self.plan(now, platform, entries, posted):
                    entries.insert(0, post(tag, now, tag.startswith('Video: '))); posted += f'\n{tag}'; hours.append(h)
            self.assertGreaterEqual(len(hours), 6, platform)
            self.assertGreaterEqual(len(set(hours)), 4, platform)                              # spread across the day, not bunched

    def test_instagram_has_no_weekly_cap_and_plans_like_facebook(self):
        for h in (9, 12, 15, 17, 19, 20):
            now = datetime(2026, 12, 30, h, 23)
            self.assertEqual(self.plan(now, 'instagram'), self.plan(now, 'facebook'))
            with mock.patch.object(pb, 'load', side_effect=ValueError('broken playbook')):
                self.assertEqual(self.plan(now, 'instagram'), self.plan(now, 'facebook'))      # a broken playbook never stops posting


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
        self.assertEqual(set(out), {'slot', 'format', 'daily_max', 'as_of', 'pull', 'types'})   # earlier outputs unchanged, plus the type ranking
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
