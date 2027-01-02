import re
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
            self.assertIn('IRCC', text); self.assertIn('not immigration advice', text.lower())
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
        self.assertIn('Express Entry Draw Sight dot com', m.say('Every category: expressentrydrawsight.com.'))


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
        self.assertGreaterEqual(L['left'], 65); self.assertLessEqual(L['right'], 960)   # the owner's brief box: x 65-960, y 270-1470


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

    def test_the_week_reel_always_opens_with_b_the_owners_pick_and_records_it_as_b(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(m, 'CACHE', Path(tmp)), mock.patch.dict(os.environ, {'MOTION_REELS': 'on'}), \
                mock.patch.object(m.shutil, 'which', return_value='/usr/bin/npx'), \
                mock.patch.object(m, 'make', side_effect=lambda c, ss, *a: Path(a[-2]).write_bytes(ss[0]['show'].encode())):
            for d in range(4):   # every day, never rotating
                said = m.week_reel(f'Video: w{d}', 'Next week', WEEK, ITEMS, 'next_week', datetime(2027, 1, 4 + d, 15)).decode()
                self.assertTrue(said.startswith('Which Express Entry round is most likely next week?'), said)
                self.assertEqual(variants.chosen[f'Video: w{d}'], {'series': 'week forecast reel', 'variant': 'B'})
        self.assertEqual(m.hooks(ITEMS[0], WEEK)[m.WEEK_OPENING]['big'], 'Next round?')

    def test_guide_and_quiz_openings_put_a_question_or_a_number_first_from_the_items_own_words(self):
        self.assertEqual(m.question('Myth: the CEC needs a degree'), 'Myth or fact? The CEC needs a degree')
        self.assertEqual(m.question('What the tie-breaking rule means'), 'Do you know what the tie-breaking rule means?')
        self.assertEqual(m.question('CEC: what work doesn\'t count'), 'CEC: do you know what work doesn\'t count?')
        self.assertEqual(m.question('Federal Skilled Worker: the 67-point test'), 'Federal Skilled Worker: the 67-point test')
        self.assertEqual(m.question('Federal Skilled Trades: the basics'), 'Federal Skilled Trades: the basics')   # no question form: as written
        quiz = {'title': 'How many CRS points does a provincial or territorial nomination add?', 'options': ['50', '600']}
        self.assertEqual([h['title'] for h in m.guide_hooks(quiz)],
                         [quiz['title'], 'Quick quiz: how many CRS points does a provincial or territorial nomination add?'])
        guide = {'title': 'Federal Skilled Worker: the 67-point test', 'hook': 'Six factors, 100 points, a pass mark of 67. Swipe for the details.'}
        self.assertEqual(m.guide_hooks(guide), [{'title': guide['title'], 'cover': 'Six factors, 100 points, a pass mark of 67.'},
                                                {'title': 'Six factors, 100 points, a pass mark of 67.', 'cover': guide['title']}])   # number first
        self.assertEqual(len(m.guide_hooks({'title': 'Myth: x', 'hook': 'No numbers here.'})), 1)
        asks = 0
        for it in queue_items():
            for h in m.guide_hooks(it):
                ss = m.guide_check(m.guide_script(it, h), it)   # no number the item doesn't have
                self.assertEqual(ss[0]['show'], m.sentence(h['title']))   # what is big on screen from frame 0 is said first
                asks += '?' in h['title'] or any(c.isdigit() for c in h['title'])
        self.assertGreater(asks / sum(len(m.guide_hooks(it)) for it in queue_items()), 0.85)

    def test_one_ai_voice_line_everywhere(self):
        import tools.facebook_post as fb
        self.assertEqual(m.AI_LINE, 'Narration in this video is AI-generated.')
        self.assertEqual(fb.AI_VOICE_LINE, m.AI_LINE); self.assertIn(m.AI_LINE, m.END_LINES)
        for tsx in ('WeekForecast', 'RoundResult', 'GuideExplainer'):
            self.assertIn(m.AI_LINE, (ROOT / f'video/src/{tsx}.tsx').read_text())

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


ROUND = {'n': 460, 'date': '2026-12-16', 'type': 'French', 'name': 'French-Language proficiency 2026-Version 2', 'size': 3000, 'cutoff': 424}
CALL = {'round': 460, 'actual': 424, 'forecast': 400.1, 'low': 388, 'high': 412, 'in_range': False}
WHEN = 'December 16, 2026'


class RoundReel(unittest.TestCase):
    def test_every_opening_shows_the_cutoff_first_and_the_script_holds_only_the_rounds_numbers(self):
        fc = m.forecast_call(CALL, ROUND['cutoff'])
        self.assertEqual(fc, {'value': 400, 'low': 388, 'high': 412, 'miss': 24, 'inside': False})
        for h in m.round_hooks(ROUND, WHEN):
            self.assertEqual(h['big'], '424'); self.assertIn('424', h['say']); self.assertIn('3,000', h['say'])
            ss = m.round_check(m.round_script(ROUND, fc, h), ROUND, fc, WHEN)
            text = ' '.join(s['show'] for s in ss)
            self.assertIn('Our forecast before the round: 400, likely 388–412.', text)
            self.assertIn('24 points off, outside our range.', text)   # the miss, named plainly
            self.assertIn("What's next", text); self.assertIn('not immigration advice', text.lower())
        with self.assertRaises(ValueError):
            m.round_check(ss + [{'scene': 'end', 'show': 'Cutoff about 431.'}], ROUND, fc, WHEN)

    def test_the_reel_says_what_the_round_post_says(self):
        from tools.facebook_post import round_post
        fc = m.forecast_call(CALL, ROUND['cutoff'])
        self.assertIn(f"{fc['value']} ({fc['miss']} points off, outside our range)", round_post(ROUND, CALL))
        inside = m.forecast_call({**CALL, 'forecast': 423.6, 'in_range': True}, 424)
        self.assertEqual((inside['miss'], inside['inside']), (0, True))
        self.assertIn('Exactly on the cutoff, inside our range.', ' '.join(s['show'] for s in m.round_script(ROUND, inside, m.round_hooks(ROUND, WHEN)[0])))

    def test_a_round_without_a_forecast_says_so_and_props_follow_the_voice(self):
        self.assertIsNone(m.forecast_call({'round': 461, 'forecast': None}, 518))
        ss = m.round_check(m.round_script(ROUND, None, m.round_hooks(ROUND, WHEN)[0]), ROUND, None, WHEN)
        self.assertIn('DrawSight made no forecast for this round.', [s['show'] for s in ss])
        tl = m.timeline(ss, [2.0] * len(ss))
        p = m.round_props(ROUND, None, m.round_hooks(ROUND, WHEN)[0], WHEN, tl, ss)
        self.assertIsNone(p['forecast']); self.assertIsNone(p['verdict'])
        self.assertLess(0, p['compare']); self.assertLess(p['compare'], p['next']); self.assertLess(p['next'], p['end']); self.assertLess(p['end'], p['duration'])

    def test_spoken_names_are_short_and_ircc_capitals_do_not_matter(self):
        self.assertEqual(m.round_name('French-Language proficiency 2026-Version 2'), 'French')
        self.assertEqual(m.round_name('Researchers with Canadian Work Experience, 2026-Version 2'), 'Researchers')
        self.assertEqual(m.round_name('Healthcare and Social Services Occupations, 2026-Version 3'), 'Healthcare')
        self.assertEqual(m.round_name('STEM occupations, 2026-Version 3'), 'STEM')
        self.assertEqual(m.round_name('Canadian Experience Class'), 'Canadian Experience Class')
        self.assertEqual(m.say('likely 388–412, round #460'), 'likely 388 to 412, round 460')


def queue_items():
    from tools.facebook_post import with_forecast, QUEUE_FILE
    week = json.loads((ROOT / 'site/data/week.json').read_text())
    return [it for it in (with_forecast(q, week) for q in json.loads(QUEUE_FILE.read_text())) if it]


class GuideReel(unittest.TestCase):
    def test_every_queue_item_becomes_a_checked_script_that_reads_all_its_text(self):
        items = queue_items()
        self.assertTrue(any(i.get('slides') for i in items) and any(i.get('options') for i in items))
        for it in items:
            for hook in m.guide_hooks(it):
                ss = m.guide_check(m.guide_script(it, hook), it)
                text = ' '.join(s['show'] for s in ss)
                if it.get('options'):
                    for o in it['options']: self.assertIn(o, text, it['tag'])
                    continue
                for sl in m.guide_slides(it) if it.get('slides') else [{'title': '', 'points': it['points']}]:
                    self.assertIn(m.unnumbered(sl['title']), text, it['tag'])
                    for pt in sl['points']: self.assertIn(pt.rstrip('.'), text, it['tag'])
                self.assertNotIn('Swipe', text, it['tag'])
                tl = m.timeline(ss, [1.0] * len(ss))
                p = m.guide_props(it, hook, tl, ss)
                for sl in p['slides']:   # each point slides in as the voice reaches it, in order, after its slide is up
                    ats = [pt['at'] for pt in sl['points']]
                    self.assertEqual(ats, sorted(ats)); self.assertGreaterEqual(ats[0], sl['start'] - 0.2, it['tag'])
                self.assertEqual(sum(len(sl['points']) for sl in p['slides']),
                                 sum(len(sl['points']) for sl in it['slides']) if it.get('slides') else len(it['points']))

    def test_a_quiz_pauses_before_the_answer(self):
        it = next(i for i in queue_items() if i.get('options'))
        ss = m.guide_script(it, m.guide_hooks(it)[0])
        tl = m.timeline(ss, [2.0] * len(ss))
        ans = next(s for s in ss if s.get('answer'))
        before = ss[ss.index(ans) - 1]
        self.assertAlmostEqual(ans['start'] - before['end'], m.SCENE_GAP + m.QUIZ_PAUSE, places=3)
        q = m.guide_props(it, m.guide_hooks(it)[0], tl, ss)['quiz']
        self.assertLess(q['pause'], q['reveal']); self.assertGreaterEqual(q['pause'], before['end'])
        self.assertIn(it['options'][it['answer']], ans['show'])

    def test_a_number_not_in_the_guide_is_refused(self):
        it = next(i for i in queue_items() if i.get('slides'))
        ss = m.guide_script(it, m.guide_hooks(it)[0])
        with self.assertRaises(ValueError): m.guide_check(ss + [{'scene': 0, 'show': 'You need 999 points.'}], it)
        with self.assertRaises(ValueError): m.guide_check([s for s in ss if s['scene'] != 'end'], it)   # no source / not-advice


class Wiring(unittest.TestCase):
    def test_round_and_guide_reels_fall_back_to_card_reels_and_only_a_voiced_reel_says_ai(self):
        import tools.facebook_post as fb
        now = datetime(2027, 1, 4, 15)
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(m, 'CACHE', Path(tmp)), mock.patch.dict(os.environ, {'MOTION_REELS': 'on'}), \
                mock.patch.object(m, 'make', side_effect=RuntimeError('render failed')), \
                mock.patch.object(fb, 'with_end_card', return_value=b'CARDS'), mock.patch.object(fb, 'reel_video', return_value=b'GUIDE'):
            made = fb.round_video('Video: Round #460', ROUND, CALL, '2027-01-04', now)
            self.assertEqual(made, {'video': b'CARDS'})
            self.assertEqual(fb.guide_video(queue_items()[0]), {'video': b'GUIDE'})
        self.assertEqual(fb.voiced('Caption', made), 'Caption')
        self.assertEqual(fb.voiced('Caption', {'video': b'x', 'ai_voice': True}), f'Caption\n{fb.AI_VOICE_LINE}')
        with mock.patch.object(m, 'round_reel', return_value=b'MOTION'):
            self.assertEqual(fb.round_video('Video: Round #460', ROUND, CALL, '2027-01-04', now), {'video': b'MOTION', 'ai_voice': True})

    def test_video_events_and_queued_reels_use_the_motion_paths(self):
        import tools.facebook_post as fb
        it = {**queue_items()[0], 'format': 'reel'}
        with mock.patch.object(fb, 'guide_video', return_value={'video': b'G'}) as g:
            self.assertEqual(fb.queued(it)[2](), {'video': b'G'}); g.assert_called_once()
        rounds = [{**ROUND, 'date': '2027-01-03'}]
        with mock.patch.object(fb, 'round_video', return_value={'video': b'R'}) as rv:
            ev = [e for e in fb.video_events({}, rounds, {'live': [CALL]}, 'New Express Entry round: Round #460', datetime(2027, 1, 4, 10)) if e[0] == 'Video: Round #460']
            self.assertEqual(ev[0][2](), {'video': b'R'})
        self.assertEqual(rv.call_args.args[2], CALL)

    def test_renders_stop_once_the_runs_budget_is_used(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(m, 'CACHE', Path(tmp)), \
                mock.patch.dict(os.environ, {'MOTION_REELS': 'on', 'GITHUB_RUN_ID': '7'}), mock.patch.object(m.shutil, 'which', return_value='/usr/bin/npx'), \
                mock.patch.object(m, 'make') as make:
            (Path(tmp) / 'spent-7').write_text(str(m.RUN_BUDGET - 30))
            self.assertIsNone(m.round_reel('Video: Round #460', ROUND, CALL, WHEN, datetime(2027, 1, 4, 15)))
            make.assert_not_called()


if __name__ == '__main__':
    unittest.main()


class EveryReelHasSound(unittest.TestCase):
    """Owner, 2026-12-29: every Reel has sound and a voice. Motion Reels carry the voice and music; the card Reel that
    stands in when one can't be made (or for French and Spanish) carries the music."""
    def test_example_story_reels_take_the_voiced_path_and_say_they_are_examples(self):
        import stories
        import facebook_post as fb   # the module stories.render imports
        chars, _ = stories.data()
        rounds = json.loads((ROOT / 'site/data/rounds.json').read_text())
        st = stories.example_story(chars['characters'][0], 'score', rounds, date(2026, 12, 30))
        st = {**st, 'tag': f"Video: {st['tag']}", 'reel': True}
        with mock.patch.object(fb, 'guide_video', return_value={'video': b'MP4', 'ai_voice': True}) as gv:
            tag, caption, make, _ = stories.render(st)
            self.assertEqual(make(), {'video': b'MP4', 'ai_voice': True})
        self.assertEqual(gv.call_args[0][0]['tag'], tag)
        item = gv.call_args[0][0]
        said = ' '.join(s['show'] for s in m.guide_script(item, m.guide_hooks(item)[0]))
        self.assertIn('This is an example, not a real person.', said)
        m.guide_check(m.guide_script(item, m.guide_hooks(item)[0]), item)   # every number spoken is on the cards

    def test_card_reel_music_follows_the_owners_switch(self):
        import reels
        with mock.patch.dict(os.environ, {'MOTION_MUSIC': 'off'}):
            self.assertIsNone(reels.music_bed('guide'))
        with mock.patch.dict(os.environ, {'MOTION_MUSIC': ''}), mock.patch.object(reels, 'MUSIC_CACHE', Path('/tmp/drawsight-music-test')):
            bed = reels.music_bed('guide')
            self.assertTrue(bed and bed.is_file() and bed.name.startswith('calm-') and bed.name.endswith('-90.wav'))

    @unittest.skipUnless(__import__('shutil').which('ffmpeg'), 'ffmpeg not installed')
    def test_a_card_reel_is_not_silent(self):
        import subprocess, tempfile
        import tools.facebook_post as fb
        it = next(i for i in json.loads((ROOT / 'content/queue.json').read_text()) if not i.get('slides') and not i.get('options'))
        with tempfile.NamedTemporaryFile(suffix='.mp4') as f:
            f.write(fb.reel_video(it)); f.flush()
            out = subprocess.run(['ffmpeg', '-hide_banner', '-i', f.name, '-af', 'volumedetect', '-vn', '-f', 'null', '-'], capture_output=True, text=True).stderr
        mean = float(out.split('mean_volume:')[1].split('dB')[0])
        self.assertGreater(mean, -40)   # silence reads about -91 dB


class ShortForms(unittest.TestCase):
    def test_the_voice_reads_short_forms_letter_by_letter_and_the_screen_keeps_them(self):
        """Owner, 2026-12-29: IRCC is said I-R-C-C, never as one word; the same for every short form."""
        self.assertEqual(m.say("Source: IRCC's official pages."), "Source: I R C C's official pages.")
        self.assertEqual(m.say('CRS, CEC, ECA, NOC, LMIA, PNP, NCLC 7'), 'C R S, C E C, E C A, N O C, L M I A, P N P, N C L C 7')
        self.assertEqual(m.say('STEM jobs and IELTS results'), 'STEM jobs and IELTS results')   # said as words
        self.assertEqual(m.say('Express Entry Draw Sight'), 'Express Entry Draw Sight')


class Cast(unittest.TestCase):
    """Pin and the example people (content/cast.json, owner 2026-12-29): every example has a look, jokes stay clean and
    number-free, and no joke reaches a scam, money or non-English post, or the 2 days after a round."""
    def test_every_example_person_has_a_look_and_a_voice(self):
        chars = json.loads((ROOT / 'content' / 'stories' / 'characters.json').read_text())['characters']
        for c in chars:
            look = m.CAST['people'][c['id']]
            self.assertTrue(all(look[k] for k in ('skin', 'hair', 'shirt', 'style', 'voice')), c['id'])

    def test_jokes_have_no_numbers_and_no_worry_words(self):
        import playbook
        lines = [j['text'] for j in m.CAST['humour']['jokes']] + [o['text'] for o in m.CAST['host_frames']['openers']] \
            + m.CAST['host_frames']['turns'] + m.CAST['host_frames']['closers'] + m.CAST['host_frames']['example_intros']
        self.assertGreaterEqual(len({j['type'] for j in m.CAST['humour']['jokes']}), 5)    # real variety, not one kind of joke
        for j in lines:
            self.assertFalse(re.search(r'\d', j), j)
            self.assertFalse(playbook.worried(j), j)

    def test_who_stands_on_the_cover(self):
        self.assertEqual(m.cast_for({'tag': 'Video: Example: Mei, former student: the score'})['person']['name'], 'Mei')
        self.assertEqual(m.cast_for({'tag': 'Example: 3 people, one quiet week before 2027'}), {})
        self.assertEqual(m.cast_for({'tag': 'How your CRS score adds up in 2026'}), {})

    def test_no_joke_where_it_would_hurt(self):
        quiet = datetime(2026, 12, 29, 12)
        guide = {'tag': 'How your CRS score adds up', 'label': 'Guide', 'topics': ['crs']}
        self.assertIsNotNone(m.joke_for(guide, quiet))
        m._LOG.clear(); m._LOG.update({'jokes': {}, 'frames': {}})
        told = [m.joke_for({**guide, 'tag': f'Guide {i}'}, quiet) for i in range(len(m.CAST['humour']['jokes']))]
        self.assertEqual(len(set(told)), len(told))                                        # never the same joke twice in the window
        self.assertIsNone(m.joke_for({**guide, 'topics': ['scams']}, quiet))
        self.assertIsNone(m.joke_for({**guide, 'topics': ['funds']}, quiet))
        self.assertIsNone(m.joke_for({**guide, 'label': 'Stay safe'}, quiet))
        self.assertIsNone(m.joke_for({**guide, 'lang': 'fr'}, quiet))
        self.assertIsNone(m.joke_for({**guide, 'options': ['a', 'b']}, quiet))
        last = max(r['date'] for r in json.loads((ROOT / 'site' / 'data' / 'rounds.json').read_text()))
        self.assertIsNone(m.joke_for(guide, datetime.fromisoformat(last).replace(hour=15)))   # round day and the 2 after

    def test_the_joke_is_spoken_before_the_verified_slides(self):
        it = {'tag': 'T', 'label': 'Guide', 'title': 'T', 'checked': 'Dec 29, 2026', 'points': ['A point.']}
        ss = m.guide_script(it, {'title': 'T', 'cover': ''}, joke='A joke.')
        self.assertEqual([s['show'] for s in ss if s['scene'] == 'hook'][-1], 'A joke.')


class HostFrames(unittest.TestCase):
    def test_consecutive_posts_never_open_turn_or_close_the_same_way(self):
        m._LOG.clear(); m._LOG.update({'jokes': {}, 'frames': {}})
        now = datetime(2026, 12, 30, 12)
        a, b = m.frames_for({'tag': 'A'}, now), m.frames_for({'tag': 'B'}, now)
        for k in ('opener', 'turn', 'closer'): self.assertNotEqual(a[k], b[k], k)

    def test_an_example_story_opens_on_its_person_and_still_says_example(self):
        f = m.frames_for({'tag': 'Video: Example: Mei, former student: the score'}, datetime(2026, 12, 30, 12))
        self.assertIn('Mei', f['intro']); self.assertIn('not a real person', f['intro'].lower())

    def test_frames_wrap_the_verified_text_without_changing_it(self):
        it = {'tag': 'T', 'label': 'Guide', 'title': 'T', 'checked': 'Dec 29, 2026',
              'slides': [{'title': 'One', 'points': ['A point.']}, {'title': 'Two', 'points': ['Another point.']}]}
        ss = m.guide_script(it, {'title': 'T', 'cover': ''}, frames={'opener': 'O.', 'turn': 'Turn.', 'closer': 'C.'})
        shows = [x['show'] for x in ss]
        self.assertLess(shows.index('Turn.'), shows.index('Two.')); self.assertEqual(shows[-3], 'C.')
        self.assertEqual([x for x in shows if x not in ('O.', 'Turn.', 'C.')],
                         [x['show'] for x in m.guide_script(it, {'title': 'T', 'cover': ''})])


class ReadAloud(unittest.TestCase):
    def test_links_handles_and_codes_are_read_as_people_say_them(self):
        self.assertIn('Express Entry Draw Sight dot com', m.say('Check it at expressentrydrawsight.com.'))
        self.assertEqual(m.say('Get round alerts: follow this Page, and find us on Instagram @drawsight and Telegram t.me/DrawSight.'),
                         'Get round alerts: follow this Page, and find Draw Sight on Instagram and Telegram.')
        self.assertIn('N O C 3 1 3 0 1', m.say('Registered nurses (NOC 31301)'))
        self.assertIn('1,365 dollars', m.say('The fee is $1,365 CAD.'))
        self.assertNotIn('www', m.say('www.expressentrydrawsight.com'))

    def test_ircc_in_full_the_first_time_in_a_guide_then_letters(self):
        import delivery
        ss = delivery.full_name_first([{'show': 'No IRCC here? IRCC twice.'}, {'show': 'IRCC again.'}])
        self.assertTrue(ss[0]['spoken'].startswith('No Immigration, Refugees and Citizenship Canada here? IRCC twice'))
        self.assertNotIn('spoken', ss[1])


class MusicVariety(unittest.TestCase):
    def test_one_mood_has_several_tracks_picked_by_the_post(self):
        import music
        picks = {music.mood_for('guide', f'post {i}') for i in range(40)}
        self.assertGreaterEqual(len(picks), 4)
        self.assertTrue(all(p.startswith('calm:') for p in picks))
        self.assertEqual(music.mood_for('guide', 'same'), music.mood_for('guide', 'same'))   # the same post keeps its track (cache)


class Beat(unittest.TestCase):
    def test_no_caption_stays_longer_than_3_seconds(self):
        caps = m.chunks('Express Entry candidates in the Canadian Experience Class waited eleven weeks for a round.', 0, 9.0)
        self.assertTrue(all(c['end'] - c['start'] <= m.BEAT + 1e-6 for c in caps), caps)
        self.assertEqual(' '.join(c['text'] for c in caps), 'Express Entry candidates in the Canadian Experience Class waited eleven weeks for a round.')


class CaptionTrack(unittest.TestCase):
    def test_srt_matches_the_captions(self):
        out = m.srt([{'start': 0.15, 'end': 2.5, 'text': 'Draw watch'}, {'start': 62.0, 'end': 64.25, 'text': 'Next'}])
        self.assertEqual(out, '1\n00:00:00,150 --> 00:00:02,500\nDraw watch\n\n2\n00:01:02,000 --> 00:01:04,250\nNext\n\n')


class FrenchUnder(unittest.TestCase):
    def test_french_is_cut_into_as_many_parts_as_the_english_and_kept_whole(self):
        fr = "Les rondes d'invitations d'IRCC indiquent la date, l'heure et le score le plus bas invité."
        caps = m.chunks('Every IRCC round lists the date, the time and the lowest score invited.', 0, 6.0, fr=fr)
        self.assertTrue(all(c['fr'] for c in caps))
        self.assertEqual(' '.join(c['fr'] for c in caps), fr)
        self.assertTrue(all(c['end'] - c['start'] <= m.BEAT + 1e-6 for c in caps))
        self.assertNotIn('fr', m.chunks('No French here.', 0, 2.0)[0])


class French(unittest.TestCase):
    def test_every_french_line_keeps_the_english_numbers_and_every_pool_moment_line_has_french(self):
        import re, relatable
        num = lambda t: sorted(re.findall(r'\d+', re.sub(r'(?<=\d)[ ,\u202f](?=\d{3}\b)', '', t)))
        for en, fr in m.FRENCH.items(): self.assertEqual(num(en), num(fr), en)
        for s in relatable.scripts(static=True):
            for h in s['hooks']:
                for x in relatable.sentences(s, h): self.assertIn(x['show'], m.FRENCH, x['show'])


class TemplateFrench(unittest.TestCase):
    def test_week_and_round_lines_have_french_with_the_same_numbers(self):
        import re
        num = lambda t: sorted(re.findall(r'\d+', re.sub(r'(?<=\d)[ ,](?=\d{3}\b)', '', t)))
        items = [{'name': 'Canadian Experience Class', 'chance': 0.62, 'cutoff': 512}, {'name': 'French-language proficiency', 'chance': 0.41, 'cutoff': 420},
                 {'name': 'STEM', 'chance': 0.03, 'cutoff': 480}, {'name': 'Education', 'chance': 0.02, 'cutoff': 470}]
        hook = m.hooks(items[0], 'Week of January 4, 2027')[m.WEEK_OPENING]
        r = {'n': 470, 'name': 'Canadian Experience Class', 'cutoff': 515, 'size': 3000}
        fc = {'value': 510, 'low': 498, 'high': 522, 'miss': 5, 'inside': True}
        for ss in (m.script('Week of January 4, 2027', items, hook), m.round_script(r, fc, m.round_hooks(r, 'January 7, 2027')[0])):
            for s in ss:
                self.assertTrue(s.get('fr'), s['show'])
                self.assertEqual(num(s['show']), num(s['fr']), s['show'])
