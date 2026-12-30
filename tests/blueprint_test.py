import copy
import json
import unittest
from unittest import mock
from pathlib import Path

import tools.blueprint as bp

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
        self.assertNotIn('estimates', c)   # no forecast in it
        self.assertNotRegex(c, r'https?:|www\.')

    def test_claude_writes_episodes_and_the_old_reel_steps_are_retired(self):
        import tools.claude_steps as cs
        names = [s.__name__ for s in cs.STEPS]
        self.assertIn('blueprints', names)
        self.assertNotIn('episodes', names)
        self.assertNotIn('reel_scripts', names)
        self.assertIn('keep getting better', bp.STANDARD)


if __name__ == '__main__':
    unittest.main()


class ScheduledDay(unittest.TestCase):
    def test_each_episode_posts_in_its_own_slot_and_a_missed_one_stays_empty(self):
        from datetime import datetime
        import json, tempfile
        from pathlib import Path
        import tools.episodes as ep
        rows = [{'date': '2026-12-30', 'hour': h, 'episode': e, 'approved': a} for h, e, a in
                ((9, 'letter', True), (12, 'refresh', True), (13, 'elena', False), (18, 'doors', False), (20, 'clock', True), (21, 'countdown', False))]
        f = Path(tempfile.mkdtemp()) / 'schedule.json'; f.write_text(json.dumps(rows))
        with mock.patch.object(ep, 'SCHEDULE', f):
            got = {h: [t[0] for t in ep.posts('site', '', [], datetime(2026, 12, 30, h, 23), platform='instagram')] for h in range(24)}
        self.assertEqual(got[9], ['Video: The 600-point letter'])
        self.assertEqual(got[11], [])   # two hours late: the slot stays empty, nothing old fills it
        self.assertEqual(got[12], ['Video: Refresh. Refresh. Refresh.'])
        self.assertEqual(got[20], ['Video: The 60-day clock'])
        self.assertEqual(got[13], [])   # not approved yet: the slot stays empty
        with mock.patch.object(ep, 'SCHEDULE', f):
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
