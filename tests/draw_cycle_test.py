import json
import re
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import tools.facebook_post as fb
import draw_cycle as dc   # tools/ is on the path once facebook_post is imported
from tools.instagram_post import HASHTAGS, ig_caption
from tools.writer import BANNED

ROOT = Path(__file__).resolve().parent.parent
QUEUE = json.loads((ROOT / 'content/queue.json').read_text())
FC = {'models_size': 772, 'rows': [{'size': 772, 'cutoff': 707.3, 'low': 604, 'high': 811}]}
WEEK = {'made_at': '2026-12-17T21:01',
        'this_week': {'monday': '2026-12-14', 'expected': []},
        'next_week': {'monday': '2027-01-04', 'expected': [
            {'type': 'PNP', 'name': 'Provincial Nominee Program', 'p_before_week': 0.9, 'forecast': FC},
            {'type': 'CEC', 'name': 'Canadian Experience Class', 'p_before_week': 0.3, 'forecast': FC}]}}
R460 = {'n': 460, 'date': '2026-12-16', 'type': 'French', 'name': 'French-Language proficiency 2026-Version 2', 'size': 3000, 'cutoff': 424}
R461 = {'n': 461, 'date': '2026-12-17', 'type': 'Researchers', 'name': 'Researchers with Canadian Work Experience, 2026-Version 2', 'size': 500, 'cutoff': 518}
SC = {'live': [{'round': 460, 'forecast': 400.1, 'low': 388, 'high': 412, 'in_range': False, 'size_used': '4000'},
               {'round': 461, 'forecast': 515, 'low': 505, 'high': 525, 'in_range': True}]}
NEGATED = re.compile(r"\b(not|no|doesn't|don't|isn't)( a)? guarantee\w*", re.I)   # the house disclaimer ('estimates, not guarantees')
banned = lambda text: BANNED.search(NEGATED.sub('', text))
POSTED = 'New Express Entry round: Round #460\nNew Express Entry round: Round #461'


def check_wording(t, case):
    tag, caption, make, link = t
    case.assertTrue(caption.startswith(tag + '\n'), tag)
    for must in ('not immigration advice', 'canada.ca', 'in the first comment.'):
        case.assertIn(must, caption if must != 'not immigration advice' else caption.lower(), tag)
    case.assertNotIn('first comment', ig_caption(caption))
    case.assertIsNone(re.search(fb.playbook.load()['worry_words'], caption, re.I), tag)   # no fear or urgency
    case.assertIsNone(banned(caption), tag)                                         # no advice, no bait
    case.assertTrue(link.startswith(fb.HOME) and (ROOT / 'site' / link[len(fb.HOME):].partition('#')[0]).is_file(), link)
    cards = make()
    case.assertTrue(isinstance(cards, list) and 2 <= len(cards) <= 10 and all(c.startswith(b'\x89PNG') for c in cards), tag)
    case.assertIsNotNone(fb.playbook.type_of(tag))
    return caption


class BuildUp(unittest.TestCase):
    def test_sunday_from_ten_with_a_round_at_fifty_percent(self):
        sun = datetime(2027, 1, 3, 10, 23)
        [t] = dc.build_up(WEEK, sun)
        self.assertEqual(t[0], 'Likely this week: week of January 4, 2027')
        self.assertEqual(fb.playbook.type_of(t[0]), 'likely_this_week')
        caption = check_wording(t, self)
        self.assertIn('Provincial Nominee Program: 90%', caption)
        self.assertNotIn('Canadian Experience Class', caption)          # under 50%: not "likely"
        self.assertIn('not an IRCC schedule', caption)

    def test_only_the_right_moment(self):
        self.assertEqual(dc.build_up(WEEK, datetime(2027, 1, 3, 9, 23)), [])     # before 10:00
        self.assertEqual(dc.build_up(WEEK, datetime(2027, 1, 2, 12, 23)), [])    # Saturday
        self.assertEqual(dc.build_up(WEEK, datetime(2026, 12, 27, 12, 23)), [])  # next week isn't tomorrow's week
        low = json.loads(json.dumps(WEEK)); low['next_week']['expected'][0]['p_before_week'] = 0.49
        self.assertEqual(dc.build_up(low, datetime(2027, 1, 3, 12, 23)), [])


class AfterARound(unittest.TestCase):
    def test_invited_after_each_result_with_unique_tags(self):
        posts = dc.invited([R460, R461], POSTED, datetime(2026, 12, 17, 15, 23))
        self.assertEqual([t[0] for t in posts], ['Invited? Your 60 days after round #460', 'Invited? Your 60 days after round #461'])
        self.assertEqual(fb.playbook.type_of(posts[0][0]), 'invited_60_days')
        caption = check_wording(posts[1], self)
        self.assertIn('valid for 60 days only', caption)
        self.assertIn('Researchers with Canadian work experience', caption)   # the site's name, not IRCC's internal round name
        self.assertEqual(dc.invited([R461], 'Round #460', datetime(2026, 12, 17, 15, 23)), [])   # its result goes first
        self.assertEqual(dc.invited([R461], POSTED, datetime(2026, 12, 20, 15, 23)), [])          # 3 days on: too late

    def test_missed_the_day_after_once_the_forecast_includes_the_round(self):
        [t] = dc.missed([R461], WEEK, POSTED, datetime(2026, 12, 18, 10, 23))
        self.assertEqual(t[0], 'Missed this one? After round #461')
        caption = check_wording(t, self)
        self.assertTrue(t[3].endswith('calculator.html'))
        self.assertIn('Most likely next', caption)
        self.assertIn('600 points', caption)
        self.assertEqual(dc.missed([R461], WEEK, POSTED, datetime(2026, 12, 17, 18, 23)), [])     # not on round day
        self.assertEqual(dc.missed([R461], WEEK, POSTED, datetime(2026, 12, 18, 9, 23)), [])      # from 10:00
        old = {**WEEK, 'made_at': '2026-12-16T21:01'}
        self.assertEqual(dc.missed([R461], old, POSTED, datetime(2026, 12, 18, 10, 23)), [])      # forecast not updated yet

    def test_surprise_names_the_miss_and_the_slot_is_optional(self):
        day_after = datetime(2026, 12, 17, 12, 23)
        [t] = dc.surprise([R460, R461], SC, POSTED, day_after, why={})   # 461 was inside its range
        self.assertEqual(t[0], 'Why the cutoff surprised us: round #460')
        self.assertEqual(fb.playbook.type_of(t[0]), 'surprise_explainer')
        caption = check_wording(t, self)
        self.assertIn('forecast before the round: 400 (likely 388 to 412)', caption)
        self.assertIn('24 points above our forecast, outside our range: a miss', caption)
        self.assertIn('assumed about 4,000 invitations; IRCC invited 3,000', caption)
        self.assertNotIn('What changed', caption)                         # stands alone on the facts
        note = {460: {'why': 'Fewer French-speaking candidates were in the pool.', 'points': ['A note'], 'sources': ['ircc_rounds_page'], 'approved': True}}
        [t] = dc.surprise([R460], SC, POSTED, day_after, why=note)
        self.assertIn('What changed: Fewer French-speaking', t[1])
        self.assertEqual(len(t[2]()), 4)
        self.assertEqual(dc.surprise([R460], SC, POSTED, datetime(2026, 12, 17, 11, 23), why={}), [])   # from 12:00

    def test_only_approved_sourced_notes_fill_the_slot(self):
        with mock.patch.object(dc, 'NOTES', ROOT / 'nope.json'):
            self.assertEqual(dc.notes(), {})


class Apply(unittest.TestCase):
    queue = [{'tag': 'Quiz: x', 'label': 'Quiz', 'caption': 'Quiz: x\nq\nSource: IRCC.', 'topics': ['crs']},
             {'tag': 'Guide x', 'label': 'Guide', 'caption': 'Guide x\ng\nSource: IRCC.', 'topics': ['crs']},
             {'tag': 'Owner quiz', 'label': 'Quiz', 'caption': 'Owner quiz\nSource: IRCC.', 'extra': True, 'at': 12}]

    def test_calm_after_rounds_and_owner_posts_still_go(self):
        with mock.patch.object(dc.playbook, 'moment', return_value='round_aftermath'):
            todo, q = dc.apply('site', [('A', 'A', None, '')], self.queue, '', datetime(2026, 12, 29, 12), 'facebook')
        self.assertEqual([i['tag'] for i in q], ['Guide x', 'Owner quiz'])
        self.assertEqual(todo[0][0], 'A')
        with mock.patch.object(dc.playbook, 'moment', return_value='quiet'):
            self.assertEqual(len(dc.apply('site', [], self.queue, '', datetime(2026, 12, 29, 12), 'facebook')[1]), 3)
        self.assertEqual(dc.apply('site', [], self.queue, '', datetime(2026, 12, 29, 12), 'telegram'), ([], self.queue))

    def test_keyword_line_only_where_switched_on(self):
        self.assertIsNone(dc.keyword_line('facebook'))   # Meta demotes comment bait on Facebook: off by default
        self.assertIsNone(dc.keyword_line('instagram'))
        line = fb.playbook.load()['keyword_cta']['line']
        with mock.patch.object(dc, 'keyword_line', return_value=line), mock.patch.object(dc.playbook, 'moment', return_value='quiet'):
            _, q = dc.apply('site', [], self.queue, '', datetime(2026, 12, 29, 12), 'instagram')
        self.assertIn(f'\n{line}\nSource:', q[1]['caption'])
        self.assertIsNone(BANNED.search(line))

    def test_plan_keeps_posting_if_the_draw_cycle_fails(self):
        with mock.patch.object(dc, 'apply', side_effect=RuntimeError('boom')), mock.patch.object(fb, 'news_posts', return_value=[]):
            self.assertIsInstance(fb.plan('site', '', [], datetime(2026, 12, 29, 12)), list)


class KeywordReply(unittest.TestCase):
    def test_one_word_crs_gets_the_calculator_and_never_advice(self):
        for t in ('CRS', 'crs!', ' Calculator '):
            a, r = fb.classify(t)
            self.assertEqual(a, 'reply', t); self.assertIn('calculator.html', r); self.assertIn('not immigration advice', r.lower())
            self.assertIn("can't assess your own case", r)
        self.assertEqual(fb.classify('CRS whatsapp me')[0], 'hide')     # sellers are still hidden first
        self.assertEqual(fb.classify('CRS is going up again'), ('skip', None))


class MetaInsights(unittest.TestCase):
    def test_hashtags(self):
        tags = HASHTAGS.split()
        self.assertEqual(tags, ['#ExpressEntry', '#CanadaImmigration', '#CRS', '#CanadaPR'])
        self.assertLessEqual(len(tags), 5)
        self.assertNotIn('#cdnpoli', HASHTAGS.lower())

    def test_every_queue_post_names_canada_ca_and_the_new_content_is_there(self):
        for it in QUEUE: self.assertIn('canada.ca', it['caption'], it['tag'])
        new = [it for it in QUEUE if it['checked'] == 'Dec 29, 2026']
        count = lambda label: sum(it['label'] == label for it in new)
        self.assertGreaterEqual(count('Myth or fact'), 8)
        self.assertGreaterEqual(count('Checklist'), 4)
        self.assertGreaterEqual(count('Waiting game'), 4)
        self.assertGreaterEqual(count('Quiz'), 4)
        myths = [it for it in new if it['label'] == 'Myth or fact']
        self.assertTrue(all(it['tag'].startswith('Myth: ') and '\nFact: ' in it['caption'] for it in myths))   # the myth, then the fact
        year = next(it for it in new if it['tag'].startswith('New Year'))
        self.assertNotRegex(json.dumps(year), r'January \d')                # never a round date IRCC hasn't announced
        for it in new:
            self.assertIsNone(banned(it['caption']), it['tag'])
            if it.get('question'):
                self.assertNotRegex(it['question'], r'(?i)\byour (crs|score|points)\b')   # never about anyone's own case
                self.assertNotRegex(it['question'], r'(?i)\bcomment\b')


if __name__ == '__main__':
    unittest.main()
