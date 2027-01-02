import copy
import json
import unittest
from unittest import mock
from pathlib import Path

import tools.blueprint as bp

ROOT = Path(__file__).resolve().parent.parent

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / 'content/episodes/test-expiry-dates.json').read_text())


class Standard(unittest.TestCase):
    def test_the_sample_passes_with_its_facts(self):
        self.assertEqual(bp.check(SAMPLE, set(bp.facts())), [])

    def test_misses_are_refused(self):
        def broken(change):
            b = copy.deepcopy(SAMPLE); change(b); return bp.check(b, set(bp.facts()))
        self.assertTrue(broken(lambda b: b['scenes'].pop(0)))   # no hook first
        self.assertTrue(broken(lambda b: b['scenes'][0]['lines'][0].update(say='one two three four five six seven eight nine ten words here, no break')))
        self.assertTrue(broken(lambda b: b.update(caption='See expressentrydrawsight.com')))   # links stay out of captions
        self.assertTrue(broken(lambda b: [s for s in b['scenes'] if s['kind'] == 'reset'][0].update(kind='quote')))   # no turn
        self.assertTrue(broken(lambda b: b['facts'].append({'claim': 'x', 'fact_id': 'not-verified'})))
        self.assertTrue(broken(lambda b: b['ask'].update(text='Comment below')))   # the ask is a question

    def test_the_caption_carries_only_the_legal_lines_that_apply(self):
        c = bp.caption(SAMPLE)
        self.assertIn('Kai is an example', c)
        self.assertIn('RCIC', c)   # it explains a rule someone may act on
        self.assertIn('An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.', c)   # owner, Jan 2 (Dec 30 rule, his neutral wording): the line on every post
        self.assertNotIn('legal', c.lower())
        self.assertNotRegex(c, r'https?:|www\.')

    def test_claude_writes_episodes_and_the_old_reel_steps_are_retired(self):
        import tools.claude_steps as cs
        names = [s.__name__ for s in cs.STEPS]
        self.assertIn('blueprints', names)
        self.assertNotIn('episodes', names)
        self.assertNotIn('reel_scripts', names)
        self.assertIn('keep getting better', bp.STANDARD)

class Approvals(unittest.TestCase):
    def test_every_approved_slot_has_its_source(self):
        """An approved slot needs a recorded pass: inside Ian's standing approval window, or his own yes to that script (words and message id)."""
        a = json.loads((ROOT / 'content/approvals.json').read_text()); st = a['standing']
        passed = {(p['date'], p['hour'], p.get('episode') or p.get('blueprint')): p for p in a['passed']}
        for r in json.loads((ROOT / 'content/schedule.json').read_text()):
            if r.get('approved'):
                p = passed.get((r['date'], r['hour'], r.get('episode') or r.get('blueprint')))
                self.assertIsNotNone(p, r)
                own_yes = bool(p.get('words') and p.get('message', '').startswith('cmsg_'))
                self.assertTrue(own_yes or st['from'] <= r['date'] <= st['to'], r)


class Templates(unittest.TestCase):
    def setUp(self):
        import tools.triggered as T; self.T = T

    def rec(self, fam, **kw):
        return {'templates': {fam: {'by': 'Ian', 'words': 'I approve the round template', 'message': 'cmsg_x', 'wording': self.T.wording(fam), **kw}}}

    def test_approval_is_tied_to_the_wording(self):
        with mock.patch.object(Path, 'read_text', return_value=json.dumps(self.rec('round'))):
            self.assertEqual(self.T.approval('round')['template'], 'round')
        with mock.patch.object(Path, 'read_text', return_value=json.dumps(self.rec('round', wording='stale'))):
            self.assertIsNone(self.T.approval('round'))
        with mock.patch.object(Path, 'read_text', return_value=json.dumps(self.rec('round', words=''))):
            self.assertIsNone(self.T.approval('round'))

    def test_unapproved_families_keep_the_existing_post(self):
        todo = [('Round #457', 'cap', lambda: 'card.png', 'link')]
        with mock.patch.object(self.T, 'approval', return_value=None):
            self.assertIs(self.T.upgrade(todo, [], {}, [], 'facebook')[0], todo[0])

    def test_approved_round_becomes_the_template_video_with_a_fallback(self):
        rounds = json.loads((ROOT / 'site/data/rounds.json').read_text())
        todo = [('Round #457', 'cap', lambda: 'card.png', 'link')]
        with mock.patch.object(self.T, 'approval', return_value={'template': 'round'}), mock.patch.object(self.T, 'ircc_times', return_value={}):
            t = self.T.upgrade(todo, rounds, {}, [], 'facebook')[0]
        import blueprint as B   # the module triggered.py imports
        with mock.patch.object(B, 'video', side_effect=ValueError('not approved by the gates')):
            self.assertEqual(t[2](), 'card.png')
        with mock.patch.object(B, 'video', return_value='v.mp4'):
            self.assertEqual(t[2](), 'v.mp4')

    def test_recorded_template_approvals_match_the_wording(self):
        """Ian approved these families' wording; changing a family's words lapses his approval, so the change must be approved again."""
        rec = json.loads((ROOT / 'content/approvals.json').read_text()).get('templates', {})
        for fam, r in rec.items():
            self.assertEqual(r['wording'], self.T.wording(fam), f'{fam}: wording changed since Ian approved it')

    def test_spoken_lines_have_no_digits(self):
        rounds = json.loads((ROOT / 'site/data/rounds.json').read_text())
        r = next(x for x in rounds if x['n'] == 457)
        b = self.T.round_bp({**r, 'when': '2026-12-07T11:14:56Z', 'tie': '2026-10-09T17:41:43Z'}, rounds)
        self.assertEqual(bp.check(b), [])
        self.assertEqual(self.T.et_say('2026-12-09T11:28:27Z'), 'December ninth, six twenty-eight in the morning, Eastern')


class ScheduledBlueprints(unittest.TestCase):
    def test_an_approved_blueprint_row_posts_in_its_slot_and_an_unapproved_one_never(self):
        import episodes
        from datetime import datetime
        rows = [{'date': '2026-12-31', 'hour': 9, 'blueprint': 'content/scheduled/dec31-0900.json', 'approved': True},
                {'date': '2026-12-31', 'hour': 12, 'blueprint': 'content/scheduled/dec31-1200.json', 'approved': False}]
        with mock.patch.object(Path, 'read_text', side_effect=lambda *a, **k: json.dumps(rows)):
            day = episodes.scheduled(datetime(2026, 12, 31, 9, 30))
        self.assertEqual(day, [(9, 'bp:content/scheduled/dec31-0900.json')])

    def test_a_day_of_only_unapproved_rows_is_still_reserved(self):
        import episodes
        from datetime import datetime
        rows = [{'date': '2027-01-05', 'hour': 9, 'blueprint': 'content/scheduled/jan05-0900.json', 'approved': False}]
        with mock.patch.object(Path, 'read_text', side_effect=lambda *a, **k: json.dumps(rows)):
            self.assertEqual(episodes.scheduled(datetime(2027, 1, 5, 9, 30)), [])
            self.assertTrue(episodes.reserved(datetime(2027, 1, 5, 9, 30)), 'other content must not fill an unapproved day')
            self.assertFalse(episodes.reserved(datetime(2027, 1, 6, 9, 30)))

    def test_an_approved_row_waits_while_its_source_is_held(self):
        import episodes, policy_watch, gates
        from datetime import datetime
        rows = [{'date': '2027-01-05', 'hour': 9, 'blueprint': 'content/scheduled/jan05-0900.json', 'approved': True}]
        real = Path.read_text
        fake = lambda self, *a, **k: json.dumps(rows) if self.name == 'schedule.json' else real(self, *a, **k)
        now = datetime(2027, 1, 5, 9, 30)
        with mock.patch.object(Path, 'read_text', fake), mock.patch('facebook_post.post_log', lambda platform: {}), \
             mock.patch.object(gates, 'store', lambda data=None: {}):
            with mock.patch.object(policy_watch, 'held', lambda sources: 'waiting for re-verification of: ircc_express_entry_changes'):
                self.assertEqual(episodes.posts('site', '', [], now), [])
            with mock.patch.object(policy_watch, 'held', lambda sources: ''):
                self.assertEqual(len(episodes.posts('site', '', [], now)), 1)

    def test_dec31_blueprints_pass_the_checks_inside_their_zones(self):
        known = set(json.loads((ROOT / 'content/facts.json').read_text()))
        for f in sorted((ROOT / 'content/scheduled').glob('dec31-*.json')):
            b = json.loads(f.read_text())
            self.assertEqual(bp.check(b, known), [], f.name)


if __name__ == '__main__':
    unittest.main()


class ScheduledDay(unittest.TestCase):
    def test_each_episode_posts_in_its_own_slot_and_a_missed_one_stays_empty(self):
        from datetime import datetime
        import json, tempfile
        from pathlib import Path
        import episodes as ep
        rows = [{'date': '2026-12-30', 'hour': h, 'episode': e, 'approved': a} for h, e, a in
                ((9, 'letter', True), (12, 'refresh', True), (13, 'elena', False), (18, 'doors', False), (20, 'clock', True), (21, 'countdown', False))]
        f = Path(tempfile.mkdtemp()) / 'schedule.json'; f.write_text(json.dumps(rows))
        import gates
        failed = {f"ep-elena-{ep.key('elena')}": {'approved': False}}   # Elena failed a gate; 6 PM and 9 PM have no verdict yet
        with mock.patch.object(ep, 'SCHEDULE', f), mock.patch.object(gates, 'store', lambda data=None: failed):
            got = {h: [t[0] for t in ep.posts('site', '', [], datetime(2026, 12, 30, h, 23), platform='instagram')] for h in range(24)}
        self.assertEqual(got[9], ['Video: The 600-point letter'])
        self.assertEqual(got[11], [])   # two hours late: the slot stays empty, nothing old fills it
        self.assertEqual(got[12], ['Video: Refresh. Refresh. Refresh.'])
        self.assertEqual(got[20], ['Video: The 60-day clock'])
        self.assertEqual(got[13], [])   # failed the gates: the slot stays empty
        self.assertEqual(got[18], ['Video: Which round could invite you?'])   # no verdict yet: the maker renders it and runs the gates
        with mock.patch.object(ep, 'SCHEDULE', f), mock.patch.object(gates, 'store', lambda data=None: failed):
            self.assertEqual(ep.posts('site', '', [], datetime(2026, 12, 30, 9, 23), platform='telegram'), [])
            self.assertEqual(ep.posts('site', 'Video: The 600-point letter', [], datetime(2026, 12, 30, 9, 40), platform='facebook'), [])

    def test_every_episode_has_french_for_every_line_and_a_link_free_caption(self):
        import re
        import tools.episodes as ep
        for name, e in ep.EPISODES.items():
            self.assertEqual(len(ep.FR[name]), len(e['lines']), name)
            self.assertNotRegex(ep.POST[name][1], r'https?:|www\.|@|#', name)


class Review(unittest.TestCase):
    def test_the_rulebooks_bar_every_line_four_and_44_in_all(self):
        from tools.claude_steps import review_ok
        keys = ('goal', 'facts', 'weight', 'hook', 'structure', 'twist', 'story', 'speech', 'layers', 'ending', 'comprehension')
        self.assertTrue(review_ok({'pass': True, 'scores': dict.fromkeys(keys, 4)}))
        self.assertFalse(review_ok({'pass': True, 'scores': {**dict.fromkeys(keys, 5), 'twist': 3}}))   # one weak line is enough to rewrite
        self.assertFalse(review_ok({'pass': False, 'scores': dict.fromkeys(keys, 5)}))                   # a fact problem fails outright
        self.assertFalse(review_ok({'pass': True, 'scores': dict.fromkeys(keys[:10], 5)}))                # every line must be scored
        self.assertFalse(review_ok(None))


class Gates(unittest.TestCase):
    def test_a_video_posts_only_with_every_gate_passed(self):
        import gates, writer
        from pathlib import Path
        import tempfile
        out = Path(tempfile.mkdtemp()) / 'v.mp4'; out.write_bytes(b'x')
        props = {'scenes': {'a': {'start': 0, 'end': 1}}, 'qa': {}}
        good = dict.fromkeys(('goal', 'facts', 'weight', 'hook', 'structure', 'twist', 'story', 'speech', 'layers', 'ending', 'comprehension'), 5)
        saved = {}
        def store(data=None):
            if data is not None: saved.clear(); saved.update(data)
            return dict(saved)
        with mock.patch.object(gates, 'store', store), mock.patch.object(gates, 'frames_grid', lambda *a: None):
            with mock.patch.object(gates, 'ask_script', lambda spec: {'pass': True, 'scores': good}), mock.patch.object(gates, 'ask_frames', lambda g: {'pass': True}):
                self.assertTrue(gates.review('k1', out, props, spec={}))
            with mock.patch.object(gates, 'ask_script', lambda spec: {'pass': True, 'scores': good}), mock.patch.object(gates, 'ask_frames', lambda g: {'pass': False, 'problems': ['1: face covered']}):
                self.assertFalse(gates.review('k2', out, props, spec={}))
            def skip(*a): raise writer.Skip('no token')
            with mock.patch.object(gates, 'ask_script', skip), mock.patch.object(gates, 'ask_frames', skip):
                self.assertFalse(gates.review('k3', out, props, spec={}))                   # never reviewed, no Claude: not approved
                self.assertTrue(gates.review('k4', out, props, saved_review=good))         # a bank script reviewed earlier: render checks carry it
            self.assertTrue(gates.approved('k1', saved)); self.assertFalse(gates.approved('k2', saved))
            with self.assertRaises(ValueError): gates.gate('k2', out, props, 'x')         # a recorded failure never posts
