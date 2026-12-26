import json
import unittest
from unittest import mock

from tools import writer

PAGE = ('Federal Skilled Worker Program\nIf you score 67 points or higher, you may qualify for the Federal Skilled Worker Program.\n'
        'You need an Educational Credential Assessment for immigration purposes.')
GOOD = {'tag': 'The FSW pass mark', 'label': 'Guide', 'title': 'The FSW pass mark', 'points': ['You need 67 points or more'],
        'body': 'IRCC scores Federal Skilled Worker candidates out of 100 points; 67 or more may qualify.',
        'claims': [{'text': '67 points', 'quote': 'If you score 67 points or higher, you may qualify'}]}


class Checks(unittest.TestCase):
    def test_a_draft_backed_by_the_page_passes(self):
        d = {**GOOD, 'claims': GOOD['claims'] + [{'text': 'out of 100', 'quote': 'If you score 67 points or higher'}]}
        self.assertEqual(writer.check_draft({**d, 'body': 'IRCC scores Federal Skilled Worker candidates; 67 or more may qualify.'}, PAGE), [])

    def test_unquoted_numbers_invented_quotes_and_banned_words_fail(self):
        self.assertIn('numbers not backed by a quote: 100', writer.check_draft(GOOD, PAGE))
        fake = {**GOOD, 'body': 'x', 'claims': [{'text': 'x', 'quote': 'You will be invited within 6 months'}]}
        self.assertTrue(any('not found word for word' in p for p in writer.check_draft(fake, PAGE)))
        bait = {**GOOD, 'body': 'You should apply now.', 'claims': GOOD['claims']}
        self.assertTrue(any('banned wording' in p for p in writer.check_draft(bait, PAGE)))
        self.assertIn('missing claims', writer.check_draft({**GOOD, 'claims': []}, PAGE))
        long_points = {**GOOD, 'body': 'x', 'points': ['word ' * 60] * 4}
        self.assertTrue(any('overflows' in p for p in writer.check_draft(long_points, PAGE)))

    def test_quotes_survive_typographic_differences(self):
        self.assertEqual(writer.norm('You\u2019re  here \u2013 now'), "you're here - now")
        self.assertEqual(writer.numbers('$15,263 and 67% in 2026.'), {'15263', '67', '2026'})


class Approvals(unittest.TestCase):
    def test_labels_publish_drop_and_count_the_streak(self):
        queue = [{'tag': 'A', 'draft_issue': 1, 'approved': False}, {'tag': 'B', 'draft_issue': 2, 'approved': False}]
        st = {}
        lab = lambda *ls: [{'name': l} for l in ls]
        done = writer.apply_approvals(queue, [{'number': 1, 'labels': lab('draft', 'draft-approved')}, {'number': 2, 'labels': lab('draft')}], st)
        self.assertEqual((done, queue[0]['approved'], queue[1]['approved'], st['streak']), ([1], True, False, 1))
        self.assertEqual(writer.apply_approvals(queue, [{'number': 1, 'labels': lab('draft', 'draft-approved')}], st), [])   # once
        writer.apply_approvals(queue, [{'number': 1, 'labels': lab('draft', 'draft-approved', 'draft-rejected')}], st)    # rejected later
        self.assertEqual(([i['tag'] for i in queue], st['streak']), (['B'], 0))


class Holds(unittest.TestCase):
    def run_holds(self, answers, queue, register):
        issue = {'number': 7, 'body': 'Source: https://www.canada.ca/x.html\n<!-- policy-watch key=k sources=ircc_crs_criteria -->', 'labels': []}
        calls = []
        gh = lambda m, path, body=None: calls.append((m, path, body)) or ([issue] if m == 'GET' else {})
        with mock.patch.object(writer, 'gh', gh), mock.patch.object(writer, 'fetch', lambda u: b'<main><p>page</p></main>'), \
             mock.patch.object(writer, 'ask', side_effect=answers), mock.patch.object(writer, 'alert', lambda *a: None), \
             mock.patch.object(writer.REGISTER.__class__, 'read_text', lambda self: json.dumps(register)):
            writer.check_holds(queue, {}, dry=False)
        return calls

    def test_released_only_when_both_checks_agree_and_affected_posts_are_pulled(self):
        q = [{'tag': 'P', 'caption': 'P\nCore points: up to 600.', 'sources': ['ircc_crs_criteria'], 'approved': True}]
        no = json.dumps({'affected': False, 'statements': []})
        calls = self.run_holds([no, no], q, {})
        self.assertIn(('PATCH', '/repos/' + writer.repo() + '/issues/7', {'state': 'closed'}), calls)
        self.assertTrue(q[0]['approved'])
        yes = json.dumps({'affected': True, 'statements': ['Core points: up to 600.'], 'why': 'changed'})
        calls = self.run_holds([no, yes], q, {})                       # one model disagrees: the post is pulled
        self.assertFalse(q[0]['approved'])
        self.assertTrue(any(c[0] == 'PATCH' for c in calls))           # nothing else relies on it: released for the rest

    def test_hold_stays_when_forecast_posts_are_affected(self):
        yes = json.dumps({'affected': True, 'statements': [], 'why': 'CRS changed'})
        calls = self.run_holds([yes, yes], [], {'facebook_week_ahead': ['ircc_crs_criteria']})
        self.assertFalse(any(c[0] == 'PATCH' for c in calls))

    def test_made_up_quotes_count_as_affected(self):
        with mock.patch.object(writer, 'ask', return_value=json.dumps({'affected': False, 'statements': ['not in our text']})):
            self.assertTrue(writer.impact('m', 'change', 'page', 'our content')[0])


class Drafting(unittest.TestCase):
    def test_off_without_a_key(self):
        with mock.patch.dict('os.environ', {}, clear=True), mock.patch('sys.argv', ['writer.py']):
            self.assertEqual(writer.main(), 0)

    def test_draft_queued_for_approval_then_automatic_after_20(self):
        draft = {**GOOD, 'body': 'IRCC says candidates who score 67 points or higher may qualify.'}
        passed = json.dumps({'verdict': 'pass', 'problems': []})
        issues = []
        gh = lambda m, path, body=None: issues.append(body) or {'number': 40 + len(issues)}
        for streak, approved in ((0, False), (20, True)):
            queue = []
            with mock.patch.object(writer, 'fetch', lambda u: PAGE.encode()), mock.patch.object(writer, 'page_lines', lambda b: PAGE.split('\n')), \
                 mock.patch.object(writer, 'ask', side_effect=[json.dumps(draft), passed]), mock.patch.object(writer, 'gh', gh), \
                 mock.patch.object(writer, 'demand_counts', lambda now: {}):
                item = writer.draft_guide(queue, {'streak': streak}, dry=False)
            self.assertEqual((item['approved'], queue[0]['tag'], item['drafted_by']), (approved, 'The FSW pass mark', 'machine'))
            self.assertTrue(item['caption'].startswith(item['tag'] + '\n') and 'in the first comment.' in item['caption'])

    def test_checker_failure_discards(self):
        queue = []
        with mock.patch.object(writer, 'fetch', lambda u: PAGE.encode()), mock.patch.object(writer, 'page_lines', lambda b: PAGE.split('\n')), \
             mock.patch.object(writer, 'ask', side_effect=[json.dumps({**GOOD, 'body': 'Scores of 67 points or higher may qualify.'}),
                                                            json.dumps({'verdict': 'fail', 'problems': ['overstated']})]), \
             mock.patch.object(writer, 'demand_counts', lambda now: {}):
            self.assertIsNone(writer.draft_guide(queue, {}, dry=False))
        self.assertEqual(queue, [])


if __name__ == '__main__':
    unittest.main()
