"""Story templates (tools/stories.py): labels, calculator-true CRS points, unique tags, slot fills, IRCC reveals, cards."""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

import tools.facebook_post as fb
import stories
import writer

ROOT = Path(__file__).resolve().parent.parent
CHARS, TPL = stories.data()
CS = CHARS['characters']
ROUNDS = json.loads((ROOT / 'site/data/rounds.json').read_text())
SCORE = json.loads((ROOT / 'site/data/scorecard.json').read_text())
BY_N = {r['n']: r for r in ROUNDS}
TODAY = date(2026, 12, 29)
WORRY = re.compile(fb.playbook.load()['worry_words'], re.I)


def all_stories():
    out = [stories.example_story(c, a, ROUNDS, TODAY) for a in TPL['templates']['example_candidate']['angles'] for c in CS]
    start = date.fromisoformat(TPL['templates']['weekly_journey']['start'])
    out += [stories.journey_story(CS, ROUNDS, start + timedelta(weeks=w)) for w in range(4 * len(CS))]
    out += [s for r in ROUNDS[-80:] if (s := stories.round_story(r, CS, TODAY))]
    out += [stories.forecast_story(c, BY_N[c['round']]) for c in SCORE['live'] if c.get('forecast') is not None and c['round'] in BY_N]
    return out


def texts(st):
    item, caption = stories.item_of(st, {})
    return [caption, item['title'], *item['points'], *(f"{s['title']} {' '.join(s['points'])}" for s in item['slides'])]


class Characters(unittest.TestCase):
    def test_four_pool_profiles_or_more_with_story_beats(self):
        self.assertGreaterEqual(len(CS), 4)
        pools = ' '.join(c['pool'] for c in CS)
        for want in ('nurse', 'French speaker', 'international student', 'from abroad'):
            self.assertIn(want, pools)
        for c in CS:
            self.assertEqual(len(c['beats']), 4)
            self.assertLessEqual(len(c['profile_lines']), 4)

    @unittest.skipUnless(shutil.which('node'), 'node not installed')
    def test_crs_points_are_the_site_calculators(self):
        js = ("const C=require(process.argv[1]);const cs=JSON.parse(require('fs').readFileSync(process.argv[2]));"
              "console.log(JSON.stringify(cs.characters.map(c=>{const s=C.score(c.profile,cs.scored_on);"
              "return {total:s.total,sections:Object.fromEntries(s.sections.map(x=>[x.id,x.pts])),"
              "what_if:C.score(Object.assign({},c.profile,c.what_if.change),cs.scored_on).total};})))")
        got = json.loads(subprocess.run(['node', '-e', js, str(ROOT / 'site/assets/crs.js'), str(stories.CHARS)],
                                        capture_output=True, text=True, check=True).stdout)
        for c, g in zip(CS, got):
            self.assertEqual(c['crs'], g['total'], c['id'])
            self.assertEqual(c['sections'], g['sections'], c['id'])
            self.assertEqual(c['what_if']['crs'], g['what_if'], c['id'])

    def test_profile_lines_say_what_the_calculator_was_given(self):
        for c in CS:
            p, lines = c['profile'], ' '.join(c['profile_lines'])
            self.assertIn(f"age {p['age']}".lower(), lines.lower(), c['id'])
            self.assertIn(f"{'NCLC' if p['lang1']['lang'] == 'fr' else 'CLB'} {p['lang1']['clb'][0]}", lines, c['id'])
            self.assertEqual(len(set(p['lang1']['clb'])), 1)

    def test_categories_and_nocs_are_on_irccs_lists(self):
        cats = {k['id']: k for k in json.loads((ROOT / 'site/data/categories_2026.json').read_text())['categories']}
        for c in CS:
            if c['category']['id'] in ('CEC', 'PNP'): continue   # programs, not categories
            self.assertIn(c['category']['id'], cats)
            if c['noc']: self.assertIn(c['noc'], {n['code'] for n in cats[c['category']['id']]['nocs']}, c['id'])


class Templates(unittest.TestCase):
    def setUp(self):
        self.all = all_stories()

    def test_every_type_is_made_and_tags_are_unique(self):
        self.assertEqual({s['type'] for s in self.all}, {'example_character', 'weekly_journey', 'round_story', 'forecast_vs_reality'})
        tags = [s['tag'] for s in self.all]
        self.assertEqual(len(tags), len(set(tags)))
        for s in self.all:   # tags match the playbook's types, so results are learned per type
            self.assertEqual(fb.playbook.type_of(s['tag']), s['type'], s['tag'])

    def test_examples_are_labelled_everywhere_and_every_post_says_not_advice(self):
        for s in self.all:
            item, caption = stories.item_of(s, {})
            self.assertIn('not immigration advice', caption.lower())
            self.assertIn('IRCC', caption)
            self.assertNotRegex(caption, r'Round #\d|Week of |Draw watch')   # never mistaken for the machine's own round or forecast posts
            if s['type'] != 'forecast_vs_reality':
                self.assertEqual(item['label'], 'Example: not a real person')   # every card's label
                self.assertIn('Example: not a real person', caption)
                self.assertIn('(example)' if s['type'] == 'weekly_journey' else 'xample', s['tag'])

    def test_no_banned_worry_or_pronoun_words_and_numbers_only_from_the_facts(self):
        for s in self.all:
            for t in texts(s):
                self.assertIsNone(writer.BANNED.search(t.replace('estimates, not guarantees', '')), t)   # the machine's standard disclaimer
                self.assertIsNone(WORRY.search(t), t)
                self.assertIsNone(stories.PRONOUN.search(t), t)
            self.assertEqual(writer.numbers(' '.join(texts(s))) - writer.numbers(' '.join(s['facts'])), set(), s['tag'])

    def test_cards_render_and_end_on_where_would_you_land(self):
        for s in self.all:
            tag, caption, maker, link = stories.render(s)
            cards = maker()
            self.assertTrue(all(c[:8] == b'\x89PNG\r\n\x1a\n' for c in cards))
            self.assertEqual(link, fb.HOME + 'calculator.html')
            self.assertIn('Where would you land', caption)
            self.assertIn('Where would you land', s['slides'][-1]['title'] + ' '.join(s['slides'][-1]['points']))

    def test_journey_episodes_end_on_next_week(self):
        for s in (x for x in self.all if x['type'] == 'weekly_journey'):
            self.assertRegex(stories.item_of(s, {})[1], r'\nNext week: .+\.')
            self.assertTrue(s['slides'][-1]['title'].startswith('Next week: '))
        self.assertIsNone(stories.journey_story(CS, ROUNDS, date(2027, 1, 1)))   # the series starts January 2, 2027


class Reveal(unittest.TestCase):
    def test_missed_reveal_uses_irccs_cutoff_and_size(self):
        r = BY_N[441]   # Healthcare, Sep 4 2026: cutoff 475, 3,500 invitations
        s = stories.round_story(r, CS, TODAY)
        caption = stories.item_of(s, {})[1]
        self.assertIn('Ines', s['tag'])   # 471, the nearest example who could be in a Healthcare round
        for want in ('475', '3,500', 'September 4, 2026', '4 points below'):
            self.assertIn(want, caption)
        self.assertEqual(s['slides'][2]['title'], "IRCC's cutoff: 475")

    def test_invited_reveal_carries_irccs_60_day_rule(self):
        s = stories.round_story({**BY_N[460], 'cutoff': 455}, CS, TODAY)   # French: Luc (461) is the nearest, and above it
        caption = stories.item_of(s, {})[1]
        self.assertIn('Luc', s['tag'])
        self.assertIn('60 days', caption)
        self.assertIn('ircc_apply_pr', s['sources'])
        self.assertIn('ita_60_days', TPL['facts'])
        self.assertEqual(TPL['facts']['ita_60_days']['source'], 'ircc_apply_pr')

    def test_no_story_when_no_example_is_near_or_level(self):
        self.assertIsNone(stories.round_story({**BY_N[459]}, CS, TODAY))   # Military: no example could be in it
        self.assertIsNone(stories.round_story({**BY_N[441], 'type': 'Physicians', 'cutoff': 471}, CS, TODAY))   # level (Ines, 471): tie-breaking would decide
        self.assertIsNone(stories.round_story({**BY_N[441], 'cutoff': 300}, CS, TODAY))   # too far to be a story

    def test_forecast_story_names_the_miss(self):
        call = next(c for c in SCORE['live'] if c['round'] == 460)
        caption = stories.item_of(stories.forecast_story(call, BY_N[460]), {})[1]
        self.assertIn('We missed this one: 24 points off, outside our range.', caption)
        self.assertIn('424', caption)
        hit = stories.item_of(stories.forecast_story({**call, 'forecast': 421.2, 'in_range': True}, BY_N[460]), {})[1]
        self.assertIn("That's 3 points off, inside our range.", hit)


class Fills(unittest.TestCase):
    def setUp(self):
        self.st = stories.example_story(CS[0], 'score', ROUNDS, TODAY)

    def test_a_good_fill_posts(self):
        good = {'hook': 'Two years of nursing abroad, one in Canada', 'story': 'Amara counts the days to each round, with 470 points.'}
        self.assertEqual(stories.check_fill(self.st, 'story', good['story']), [])
        tag, caption, maker, _ = stories.render(self.st, good)
        self.assertIn(good['story'], caption)
        self.assertEqual(len(maker()), 5)

    def test_bad_fills_are_dropped_and_the_template_text_posts(self):
        bad = {'too long': 'x ' * 200, 'banned': 'You should retake the test.', 'worry': 'Hurry, rounds are coming.',
               'pronoun': 'She waits for the round.', 'number': 'Amara needs 512 points.', 'link': 'See www.example.org',
               'lines': 'one\ntwo'}
        for why, text in bad.items():
            self.assertTrue(stories.check_fill(self.st, 'story', text), why)
            caption = stories.render(self.st, {'story': text})[1]
            self.assertIn(self.st['slots']['story']['default'], caption, why)
        self.assertTrue(stories.check_fill(self.st, 'nope', 'x'))

    def test_a_fill_that_overflows_a_card_is_dropped(self):
        self.st['slots']['hook']['max_chars'] = 2000
        long = ' '.join(['waiting'] * 120)
        self.assertEqual(stories.check_fill(self.st, 'hook', long), [])
        tag, caption, maker, _ = stories.render(self.st, {'hook': long})
        maker()   # renders: the template hook was used

    def test_ask_fills_keeps_only_passing_answers(self):
        answer = json.dumps({'hook': 'A nurse, one year in Canada', 'story': 'Amara is sure to be invited with 999 points.', 'extra': 'x'})
        seen = {}
        def ask(model, system, user):
            seen.update(model=model, user=json.loads(user)); return f'Here you go: {answer}'
        got = stories.ask_fills(self.st, ask, 'haiku')
        self.assertEqual(got, {'hook': 'A nurse, one year in Canada'})
        self.assertEqual(seen['model'], 'haiku')
        self.assertIn('max_chars', seen['user']['slots']['story'])
        self.assertTrue(seen['user']['facts'])
        self.assertEqual(stories.ask_fills(self.st, lambda *a: 'no json', 'haiku'), {})


class Due(unittest.TestCase):
    def due(self, now, moment='quiet', entries=(), posted='', whole=False, site=str(ROOT / 'site')):
        at = (lambda h: now.replace(hour=h, minute=23)) if whole else (lambda h: now)
        with mock.patch.object(fb.playbook, 'moment', lambda site, n: moment):
            return [s['tag'] for s in stories.due(site, at, posted, list(entries), now, 'caption', 'timestamp', 'instagram')]

    def test_one_example_a_run_between_rounds_and_none_on_round_days(self):
        tue = datetime(2026, 12, 29, 10, 5)
        self.assertEqual(len(self.due(tue)), 1)
        self.assertEqual(self.due(tue.replace(hour=9)), [])
        self.assertEqual(self.due(tue.replace(hour=20)), [])
        for m in ('round_live', 'round_aftermath', 'surprise'):
            self.assertFalse([t for t in self.due(tue, m) if t.startswith('Example: ')])

    def test_slot_already_used_today_waits_and_the_next_slot_picks_someone_else(self):
        tue = datetime(2026, 12, 29, 10, 5)
        first = self.due(tue)[0]
        entry = {'caption': f'{first}\nmore', 'timestamp': tue.astimezone().isoformat()}
        self.assertEqual(self.due(tue.replace(hour=11), entries=[entry]), [])
        second = self.due(tue.replace(hour=16), entries=[entry], posted=first)
        self.assertEqual(len(second), 1)
        self.assertNotEqual(second[0].split(':')[1], first.split(':')[1])   # a different example

    def test_example_rotation_covers_every_person_and_angle(self):
        angles, cs = list(TPL['templates']['example_candidate']['angles']), CS
        pairs = {(angles[i % len(angles)], cs[i % len(cs)]['id']) for i in range(len(angles) * len(cs))}
        self.assertEqual(len(pairs), len(angles) * len(cs))   # fails if the counts share a factor: add or drop an example

    def test_an_earlier_days_example_comes_back_as_one_reel_per_slot(self):
        mon, tue = datetime(2026, 12, 28, 10, 5), datetime(2026, 12, 29, 14, 5)
        first = self.due(mon)[0]
        seen = [{'caption': f'{first}\nmore', 'timestamp': mon.astimezone().isoformat()}]
        queue_reel = {'caption': 'Video: Example: 4 New Year resolutions\nmore', 'timestamp': tue.replace(hour=12).astimezone().isoformat()}
        reels = [t for t in self.due(tue, entries=seen + [queue_reel]) if t.startswith('Video: ')]
        self.assertEqual(reels, [f'Video: {first}'])   # the queue's own Reel doesn't use up the slot
        posted = {'caption': f'Video: {first}\nmore', 'timestamp': tue.astimezone().isoformat()}
        self.assertFalse([t for t in self.due(tue.replace(minute=35), entries=seen + [posted], posted=f'Video: {first}') if t.startswith('Video: ')])
        self.assertFalse([t for t in self.due(tue.replace(hour=16), entries=seen + [posted], posted=f'Video: {first}') if t.startswith('Video: ')])   # one per slot
        self.assertEqual(len([t for t in self.due(tue.replace(hour=18), entries=seen + [posted], posted=f'Video: {first}') if t.startswith('Video: ')]), 0)   # Mon had one example: nothing new to replay
        self.assertFalse([t for t in self.due(tue, 'round_live', entries=seen) if t.startswith('Video: ')])

    def test_whole_day_pick_sees_each_slot(self):
        self.assertEqual(len(self.due(datetime(2026, 12, 29, 8, 5), whole=True)), 3)

    def test_journey_on_saturdays_and_round_stories_after_a_round(self):
        sat = datetime(2027, 1, 2, 11, 5)
        self.assertIn('Journey week 1: Amara, nurse (example)', self.due(sat))
        self.assertFalse([t for t in self.due(sat.replace(day=3)) if t.startswith('Journey')])
        with tempfile.TemporaryDirectory() as site:
            shutil.copytree(ROOT / 'site/data', Path(site) / 'data')
            (Path(site) / 'data/rounds.json').write_text(json.dumps(ROUNDS + [{**BY_N[441], 'n': 470, 'date': '2027-01-05'}]))
            evening = self.due(datetime(2027, 1, 5, 18, 5), 'round_live', site=site)
            morning = self.due(datetime(2027, 1, 6, 10, 5), 'round_aftermath', site=site)
        self.assertIn('Round story: round #470 and Ines, an example', evening)
        self.assertIn('Round story: round #470 and Ines, an example', morning)

    def test_forecast_story_a_day_to_three_after_a_scored_round(self):
        self.assertIn('Forecast vs reality: round #460, French-Language proficiency 2026-Version 2', self.due(datetime(2026, 12, 18, 12, 5), 'round_aftermath'))
        self.assertFalse([t for t in self.due(datetime(2026, 12, 29, 12, 5)) if t.startswith('Forecast vs')])

    def test_posts_never_raise_and_held_sources_wait(self):
        self.assertEqual(stories.posts('/nonexistent', lambda h: datetime.now(), '', [], datetime.now()), [])
        tue = datetime(2026, 12, 29, 10, 5)
        with mock.patch.object(fb.playbook, 'moment', lambda site, n: 'quiet'):
            with mock.patch('policy_watch.held', lambda s: 'waiting'):
                self.assertEqual(stories.posts(str(ROOT / 'site'), lambda h: tue, '', [], tue), [])
            with mock.patch('policy_watch.held', lambda s: ''):
                out = stories.posts(str(ROOT / 'site'), lambda h: tue, '', [], tue)
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0][0].startswith('Example: '))


class Hook(unittest.TestCase):
    def test_plan_calls_stories_once_and_facebook_links_the_calculator(self):
        src = (ROOT / 'tools/facebook_post.py').read_text()
        self.assertEqual(src.count('stories.posts('), 1)
        self.assertTrue(fb.link_line(fb.HOME + 'calculator.html', 'Example: x', datetime(2026, 12, 29)).startswith('Check your own CRS score: '))


if __name__ == '__main__':
    unittest.main()


class Mix(unittest.TestCase):
    def mix(self, tags, moment='quiet'):
        now = datetime(2026, 12, 30, 15, 5)
        entries = [{'message': t, 'created_time': now.replace(hour=8 + i).astimezone().isoformat()} for i, t in enumerate(tags)]
        return fb.story_mix(entries, json.loads(fb.QUEUE_FILE.read_text()), now, moment)

    def test_non_story_posts_wait_while_stories_are_under_the_target_between_rounds(self):
        share = fb.playbook.load()['stories']['target_story_share_between_rounds']
        self.assertEqual(share, 0.6)
        ex = [f'Example: {c["name"]}, x: the score' for c in CS]
        self.assertFalse(self.mix(['Latest Express Entry cutoffs, December 30, 2026']))
        self.assertTrue(self.mix(ex[:3] + ['Latest Express Entry cutoffs, December 30, 2026']))
        self.assertIsNone(self.mix([], 'round_live'))
