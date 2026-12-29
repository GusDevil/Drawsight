import json
import os
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import motion_reel as m  # noqa: E402
import variants  # noqa: E402

WEEK = 'Week of January 4, 2027'
ITEMS = [dict(type='PNP', name='Provincial Nominee Program', chance=0.897, size=772, cutoff=707, low=604, high=811),
         dict(type='CEC', name='Canadian Experience Class', chance=0.612, size=6000, cutoff=547, low=542, high=552),
         dict(type='French', name='French-language proficiency', chance=0.38, size=4000, cutoff=420, low=397, high=443),
         dict(type='Healthcare', name='Healthcare and social services', chance=0.218, size=3500, cutoff=496, low=488, high=509),
         dict(type='SeniorManagers', name='Senior managers with Canadian work experience', chance=0.205, size=250, cutoff=389, low=334, high=444),
         dict(type='Military', name='Skilled military recruits', chance=0.036, size=2, cutoff=367, low=312, high=422)]


class Script(unittest.TestCase):
    def sentences(self, v=0):
        return m.check(m.script(WEEK, ITEMS, m.hooks(ITEMS[0], WEEK)[v]), ITEMS, WEEK)

    def test_every_opening_names_the_likeliest_round_with_its_chance_and_cutoff(self):
        for h in m.hooks(ITEMS[0], WEEK):
            self.assertIn('Provincial Nominee Program', h['say']); self.assertIn('90%', h['say']); self.assertIn('707', h['say'])
            self.assertLessEqual(len(h['big']), 12)   # fits one line in the first second

    def test_source_and_not_advice_are_spoken_and_every_kind_of_round_is_on_screen(self):
        for v in range(3):
            text = ' '.join(s['show'] for s in self.sentences(v))
            self.assertIn('IRCC', text); self.assertIn('not immigration advice', text)
            for i in ITEMS: self.assertIn(m.spoken_name(i['name']), text)
        p = m.props('Next week', WEEK, ITEMS, m.hooks(ITEMS[0], WEEK)[0], {'pages': {0: 3.0, 1: 9.0}, 'end': 20.0, 'captions': [], 'duration': 30})
        self.assertEqual([i['name'] for g in p['pages'] for i in g['items']], [i['name'] for i in ITEMS])   # never a partial list
        self.assertTrue(all(len(g['items']) <= 4 for g in p['pages']))
        self.assertEqual(p['pages'][1]['items'][0]['pct'], 20)   # Python's rounding (0.205 -> 20), as the voice says it
        self.assertIn('not immigration advice', ' '.join(p['endLines'] + [p['source']]).lower())

    def test_a_number_not_in_the_forecast_is_refused(self):
        bad = self.sentences() + [{'scene': 'end', 'show': 'Cutoff about 999.'}]
        with self.assertRaises(ValueError): m.check(bad, ITEMS, WEEK)
        with self.assertRaises(ValueError): m.check([{'scene': 'hook', 'show': 'A 90% chance.'}], ITEMS, WEEK)   # no source / not-advice

    def test_spoken_text_reads_dates_and_the_address_aloud(self):
        self.assertEqual(m.say('Week of January 4, 2027'), 'Week of January 4th')
        self.assertEqual(m.spoken_day('March 22, 2027 and May 11, 2027'), 'March 22nd and May 11th')
        self.assertIn('Express Entry DrawSight dot com', m.say('Every category: expressentrydrawsight.com.'))


class Timing(unittest.TestCase):
    def test_captions_follow_the_voice_sentence_by_sentence(self):
        ss = m.script(WEEK, ITEMS, m.hooks(ITEMS[0], WEEK)[0])
        tl = m.timeline(ss, [3.0] * len(ss))
        self.assertEqual(ss[0]['start'], m.LEAD)
        for a, b in zip(ss, ss[1:]):
            self.assertAlmostEqual(b['start'] - a['end'], m.SCENE_GAP if a['scene'] != b['scene'] else m.GAP, places=3)
        self.assertAlmostEqual(tl['duration'], ss[-1]['end'] + m.TAIL, places=3)
        for s in ss:   # each sentence's captions fill exactly its own voiced time, in order, a few words at a time
            caps = [c for c in tl['captions'] if s['start'] - 1e-6 <= c['start'] < s['end']]
            self.assertAlmostEqual(caps[0]['start'], s['start'], places=2); self.assertAlmostEqual(caps[-1]['end'], s['end'], places=2)
            self.assertEqual(' '.join(c['text'] for c in caps), ' '.join(s['show'].split()))
            self.assertTrue(all(len(c['text'].split()) <= 8 for c in caps))
        self.assertLess(tl['pages'][0], next(s['start'] for s in ss if s['scene'] == 0))   # the page is up before its line is read
        self.assertLess(tl['end'], next(s['start'] for s in ss if s['scene'] == 'end'))


class SafeArea(unittest.TestCase):
    def test_every_text_block_sits_inside_the_reels_safe_area(self):
        L = m.LAYOUT
        top, bottom = 0.14 * L['height'], 0.65 * L['height']
        self.assertEqual((L['width'], L['height'], L['fps']), (1080, 1920, 30))
        for k in ('header', 'hook', 'heading', 'end', 'captions'):
            self.assertGreaterEqual(L[k]['top'], top, k); self.assertLessEqual(L[k]['bottom'], bottom, k)
        self.assertLessEqual(L['rows']['top'] + L['rows']['count'] * L['rows']['height'], L['bar']['top'])
        self.assertGreaterEqual(L['rows']['top'], L['heading']['bottom'])
        self.assertLessEqual(L['captions']['right'], 900)   # clear of the like/comment buttons on the right
        self.assertGreaterEqual(L['left'], 60); self.assertLessEqual(L['right'], 1020)


class Switch(unittest.TestCase):
    def test_off_by_default_and_nothing_is_rendered(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(m, 'make') as make:
            self.assertFalse(m.enabled())
            self.assertIsNone(m.week_reel('Video: x', 'Next week', WEEK, ITEMS, 'next_week', datetime(2027, 1, 4, 15)))
            make.assert_not_called()

    def test_any_failure_falls_back_to_the_card_reel(self):
        import tools.facebook_post as fb
        with mock.patch.dict(os.environ, {'MOTION_REELS': 'on', 'MOTION_CACHE': '/tmp/motion-test-cache-none'}), \
                mock.patch.object(m, 'make', side_effect=RuntimeError('voice model missing')), \
                mock.patch.object(fb, 'with_end_card', return_value=b'CARDS') as cards:
            self.assertIsNone(m.week_reel('Video: x', 'Next week', WEEK, ITEMS, 'next_week', datetime(2027, 1, 4, 15)))
            out = fb.week_video('Video: x', 'Next week', {'monday': '2027-01-04'}, ITEMS, 'next_week', lambda: [b'a', b'b'], '2027-01-04', datetime(2027, 1, 4, 15))
        self.assertEqual(out, {'video': b'CARDS'}); cards.assert_called_once()

    def test_a_render_is_made_once_and_reused_by_every_platform(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(m, 'CACHE', Path(tmp)), mock.patch.dict(os.environ, {'MOTION_REELS': 'on'}), \
                mock.patch.object(m.shutil, 'which', return_value='/usr/bin/npx'), \
                mock.patch.object(m, 'make', side_effect=lambda *a: Path(a[-2]).write_bytes(b'MP4')) as make:
            for _ in range(3):
                self.assertEqual(m.week_reel('Video: x', 'Next week', WEEK, ITEMS, 'next_week', datetime(2027, 1, 4, 15)), b'MP4')
        self.assertEqual(make.call_count, 1)


class Openings(unittest.TestCase):
    def test_openings_rotate_by_day_and_are_recorded_with_the_post(self):
        start = date(2027, 1, 4)
        seen = [variants.pick('t', 's', ['a', 'b', 'c'], datetime.combine(start + timedelta(days=d), datetime.min.time()))[1] for d in range(3)]
        self.assertEqual(sorted(seen), ['a', 'b', 'c'])
        mondays = {variants.pick('t', 's', ['a', 'b', 'c'], start + timedelta(weeks=w))[1] for w in range(3)}
        self.assertEqual(mondays, {'a', 'b', 'c'})   # a weekly series still tries every opening
        self.assertEqual(variants.pick('t', 's', ['a', 'b'], start), variants.pick('t', 's', ['a', 'b'], start))
        self.assertEqual(variants.chosen['t']['series'], 's')
        rows = variants.label([{'title': 'Video: Express Entry chances, week of January 4, 2027'}, {'title': 'Other'}],
                              {'Video: Express Entry chances, week of January 4, 2027': {'series': 'week forecast reel', 'variant': 'B', 'date': '2027-01-04'}})
        self.assertEqual((rows[0]['series'], rows[0]['variant']), ('week forecast reel', 'B')); self.assertNotIn('series', rows[1])

    def test_carousel_cover_rotates_only_for_items_with_written_alternatives(self):
        from tools.facebook_post import cover_hook
        it = {'tag': 'Guide X', 'label': 'Guide', 'hook': 'One', 'hooks': ['Two', 'Three']}
        got = {cover_hook(it, datetime(2027, 1, 4) + timedelta(days=d)) for d in range(3)}
        self.assertEqual(got, {'One', 'Two', 'Three'})
        self.assertEqual(cover_hook({'tag': 'Y', 'label': 'Guide', 'hook': 'Only'}), 'Only')

    def test_weekly_report_compares_openings_within_a_series(self):
        from tools.social_report import weekly_issue
        rows = [{'platform': 'instagram', 'title': f'Video: {i}', 'at': '2027-01-04T20:00:00+0000', 'kind': 'forecast', 'format': 'reel', 'slot': 'afternoon',
                 'series': 'week forecast reel', 'variant': v, 'saved': 2} for i, v in enumerate('ABC')]
        self.assertIn('Opening cards (A/B), by series and opening', weekly_issue(rows, '2027-01-10')['body'])


class Music(unittest.TestCase):
    def test_track_is_exactly_the_video_length_and_the_same_every_time(self):
        import music
        a, b = music.track('calm', 4.0), music.track('calm', 4.0)
        self.assertEqual(a.shape, (2, 4 * music.SR)); self.assertTrue((a == b).all()); self.assertLessEqual(abs(a).max(), 1.0)
        with self.assertRaises(ValueError): music.track('loud', 4.0)

    def test_mood_per_kind_and_owner_override(self):
        import music
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(music.mood_for('this_week'), 'building'); self.assertEqual(music.mood_for('round'), 'upbeat')
        with mock.patch.dict(os.environ, {'MOTION_MUSIC': 'off'}): self.assertIsNone(music.mood_for('guide'))
        with mock.patch.dict(os.environ, {'MOTION_MUSIC': 'upbeat'}): self.assertEqual(music.mood_for('guide'), 'upbeat')


class YouTube(unittest.TestCase):
    def test_an_ai_voice_is_disclosed(self):
        from tools.youtube_post import metadata
        now = datetime(2027, 1, 4, 15)
        self.assertTrue(metadata('Video: x', 'c', 'https://expressentrydrawsight.com/', now, True)['status']['containsSyntheticMedia'])
        self.assertFalse(metadata('Video: x', 'c', 'https://expressentrydrawsight.com/', now)['status']['containsSyntheticMedia'])


if __name__ == '__main__':
    unittest.main()
