import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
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


# A stand-in for the `claude` CLI: records its arguments, stdin and the few environment variables the tests check, then
# answers as told (no network). It never writes the rest of the environment anywhere.
FAKE = """#!/usr/bin/env python3
import json, os, sys
d = os.environ['FAKE_DIR']
keep = ('CLAUDE_CODE_OAUTH_TOKEN', 'ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK')
json.dump({'argv': sys.argv[1:], 'stdin': sys.stdin.read(), 'env': {k: os.environ[k] for k in keep if k in os.environ}, 'cwd': os.getcwd()},
          open(d + '/call.json', 'w'))
sys.stderr.write(open(d + '/stderr').read() if os.path.exists(d + '/stderr') else '')
sys.stdout.write(open(d + '/answer.json').read()); sys.exit(int(open(d + '/exit').read()))
"""
OK = {'type': 'result', 'subtype': 'success', 'is_error': False, 'stop_reason': 'end_turn', 'result': '{}'}


class ClaudeCode(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.dir = tmp.name   # removed after each test
        bin_ = Path(self.dir, 'claude'); bin_.write_text(FAKE); bin_.chmod(bin_.stat().st_mode | stat.S_IEXEC)
        self.env = mock.patch.dict('os.environ', {'FAKE_DIR': self.dir, 'CLAUDE_CODE_OAUTH_TOKEN': 'tok', 'ANTHROPIC_API_KEY': 'paid-key'})
        self.env.start(); self.addCleanup(self.env.stop)
        for p in (mock.patch.object(writer, 'CLAUDE', str(bin_)), mock.patch.dict(writer.USED, {}, clear=True)):
            p.start(); self.addCleanup(p.stop)

    def answer(self, out, code=0):
        Path(self.dir, 'answer.json').write_text(json.dumps(out)); Path(self.dir, 'exit').write_text(str(code))

    def test_text_only_call_signed_in_with_the_pro_token(self):
        self.answer({'type': 'result', 'subtype': 'success', 'is_error': False, 'stop_reason': 'end_turn', 'result': '{"ok": 1}',
                     'modelUsage': {'claude-haiku-x': {'outputTokens': 9}}})
        self.assertEqual(writer.ask('haiku', 'SYSTEM', 'the page'), '{"ok": 1}')
        call = json.loads(Path(self.dir, 'call.json').read_text())
        a = call['argv']
        self.assertEqual((a[a.index('--model') + 1], a[a.index('--tools') + 1], a[a.index('--disallowedTools') + 1],
                          a[a.index('--system-prompt') + 1], call['stdin']), ('haiku', '', '*', 'SYSTEM', 'the page'))
        self.assertIn('-p', a); self.assertNotIn('--bare', a)            # bare mode would ignore the Pro token
        self.assertEqual(call['env']['CLAUDE_CODE_OAUTH_TOKEN'], 'tok')
        self.assertNotIn('ANTHROPIC_API_KEY', call['env'])               # a paid key would outrank the Pro token
        self.assertEqual(call['env']['CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK'], '1')
        self.assertEqual(json.loads(a[a.index('--settings') + 1]), {'disableAllHooks': True})   # no hooks from user settings either
        self.assertNotEqual(Path(call['cwd']).resolve(), writer.ROOT)    # repo hooks or settings can't load
        self.assertEqual(writer.USED, {'haiku': 'claude-haiku-x'})

    def test_usage_limit_auth_errors_and_refusals_skip(self):
        for out, code in (({'subtype': 'success', 'is_error': True, 'result': "You've hit your session limit"}, 1),
                          ({'subtype': 'success', 'is_error': True, 'result': 'Login expired'}, 1),
                          ({'subtype': 'success', 'is_error': False, 'stop_reason': 'refusal', 'result': ''}, 0),
                          ({'subtype': 'error_during_execution', 'is_error': True}, 1)):
            self.answer(out, code)
            with self.assertRaises(writer.Skip): writer.ask('haiku', 's', 'u')
        Path(self.dir, 'answer.json').write_text('not json')
        with self.assertRaises(writer.Skip): writer.ask('haiku', 's', 'u')
        with mock.patch.object(writer, 'CLAUDE', '/nonexistent/claude'), self.assertRaises(writer.Skip): writer.ask('haiku', 's', 'u')

    def test_an_answer_without_the_model_that_ran_skips(self):
        for usage in (None, {}, [], {'': {}}):
            self.answer({**OK, **({'modelUsage': usage} if usage is not None else {})})
            with mock.patch.dict(writer.USED, {'haiku': 'claude-haiku-earlier'}), self.assertRaises(writer.Skip):
                writer.ask('haiku', 's', 'u')                            # an earlier call's model is never reused

    def test_unusable_answers_skip_with_short_redacted_details(self):
        for body in ('null', '[]', '"text"', ''):
            Path(self.dir, 'answer.json').write_text(body); Path(self.dir, 'exit').write_text('3')
            Path(self.dir, 'stderr').write_text('auth failed for tok and sk-ant-oat01-SECRETSECRET ' + 'x' * 500)
            with self.assertRaises(writer.Skip) as e: writer.ask('haiku', 's', 'u')
            msg = str(e.exception)
            self.assertIn('exit 3', msg); self.assertNotIn('tok ', msg); self.assertNotIn('SECRET', msg); self.assertLess(len(msg), 320)

    def test_a_timeout_message_leaves_out_the_command(self):
        def slow(cmd, **kw): raise subprocess.TimeoutExpired(cmd, 300)
        with mock.patch.object(writer.subprocess, 'run', slow), self.assertRaises(writer.Skip) as e:
            writer.ask('haiku', 'THE SYSTEM PROMPT', 'u')
        self.assertNotIn('SYSTEM PROMPT', str(e.exception)); self.assertNotIn('--model', str(e.exception))

    def test_an_earlier_same_model_pair_skips_the_hold_without_writes(self):
        q = [{'tag': t, 'caption': t, 'sources': ['ircc_crs_criteria'], 'approved': True} for t in ('P1', 'P2')]
        issue = {'number': 7, 'body': 'Source: https://www.canada.ca/x.html\n<!-- sources=ircc_crs_criteria -->'}
        ran = iter(['claude-same', 'claude-same', 'claude-haiku', 'claude-sonnet'])   # pair 1 on one model, pair 2 on two
        def ask(model, system, user):
            writer.USED[model] = next(ran); return json.dumps({'affected': False, 'statements': []})
        writes, st = [], {}
        gh = lambda m, path, body=None: [issue] if m == 'GET' else writes.append((m, path))
        with mock.patch.object(writer, 'gh', gh), mock.patch.object(writer, 'ask', ask), mock.patch.object(writer, 'fetch', lambda u: b'<main><p>page</p></main>'), \
             mock.patch.object(writer.REGISTER.__class__, 'read_text', lambda self: '{}'), self.assertRaises(writer.Skip):
            writer.check_holds(q, st, dry=False)
        self.assertEqual((writes, [i['approved'] for i in q], st.get('holds_checked')), ([], [True, True], []))

    def test_usage_limit_mid_hold_check_changes_nothing(self):
        self.answer({'subtype': 'success', 'is_error': True, 'result': "You've hit your weekly limit"}, 1)
        q = [{'tag': 'P', 'caption': 'P', 'sources': ['ircc_crs_criteria'], 'approved': True}]
        issue = {'number': 7, 'body': 'Source: https://www.canada.ca/x.html\n<!-- sources=ircc_crs_criteria -->'}
        writes = []
        gh = lambda m, path, body=None: [issue] if m == 'GET' else writes.append((m, path))
        st = {}
        with mock.patch.object(writer, 'gh', gh), mock.patch.object(writer, 'fetch', lambda u: b'<main><p>page</p></main>'), \
             mock.patch.object(writer.REGISTER.__class__, 'read_text', lambda self: '{}'), self.assertRaises(writer.Skip):
            writer.check_holds(q, st, dry=False)
        self.assertEqual((writes, q[0]['approved'], st.get('holds_checked')), ([], True, []))   # not pulled, not marked checked

    def test_main_records_a_skip_and_exits_cleanly(self):
        qf = Path(self.dir, 'queue.json'); qf.write_text('[]\n')
        def stop(queue, st, dry): raise writer.Skip("You've hit your session limit")
        with mock.patch.object(writer, 'QUEUE_FILE', qf), mock.patch.object(writer, 'gh', lambda *a, **k: []), \
             mock.patch.object(writer, 'check_holds', stop), mock.patch.object(writer, 'draft_guide', lambda *a: self.fail('ran on')), \
             mock.patch('claude_steps.run_all') as steps, mock.patch('sys.argv', ['writer.py']):
            self.assertEqual(writer.main(), 0)
        self.assertEqual(qf.read_text(), '[]\n')
        steps.assert_called_once()   # Claude's other steps still run after a skip (tests/claude_steps_test.py)

    def test_off_without_the_token_does_nothing(self):
        with mock.patch.dict('os.environ', {}, clear=True), mock.patch.object(writer, 'gh', lambda *a, **k: self.fail('called GitHub')), \
             mock.patch.object(writer, 'ask', lambda *a: self.fail('called Claude')), mock.patch('sys.argv', ['writer.py']):
            self.assertEqual(writer.main(), 0)

    def test_checker_on_the_same_model_as_the_writer_discards_the_draft(self):
        draft = {**GOOD, 'body': 'IRCC says candidates who score 67 points or higher may qualify.'}
        def ask(model, system, user):
            writer.USED[model] = 'claude-sonnet-same'
            return json.dumps(draft) if model == writer.WRITER_MODEL else json.dumps({'verdict': 'pass', 'problems': []})
        queue = []
        with mock.patch.object(writer, 'fetch', lambda u: PAGE.encode()), mock.patch.object(writer, 'page_lines', lambda b: PAGE.split('\n')), \
             mock.patch.object(writer, 'ask', ask), mock.patch.object(writer, 'demand_counts', lambda now: {}):
            self.assertIsNone(writer.draft_guide(queue, {}, dry=False))
        self.assertEqual(queue, [])


if __name__ == '__main__':
    unittest.main()


class ApiKeyFallback(unittest.TestCase):
    def test_the_key_is_used_only_under_the_owners_cap(self):
        with mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'k', 'CLAUDE_API_CAP_USD': '0'}):
            self.assertFalse(writer.with_key())   # no cap set: paid calls stay off
        with mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'k', 'CLAUDE_API_CAP_USD': '10'}), mock.patch.object(writer, 'api_spend', return_value=9.5):
            self.assertTrue(writer.with_key())
        with mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'k', 'CLAUDE_API_CAP_USD': '10'}), mock.patch.object(writer, 'api_spend', return_value=10.0):
            self.assertFalse(writer.with_key())   # cap reached
        with mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'k', 'CLAUDE_API_CAP_USD': '10'}), mock.patch.object(writer, 'api_spend', return_value=None):
            self.assertFalse(writer.with_key())   # spend unreadable: never risk going over

    def test_pro_sign_in_first_then_the_key(self):
        calls = []
        def fake(model, system, user, key):
            calls.append(key)
            if not key: raise writer.Skip('usage limit')
            return 'ok'
        with mock.patch.object(writer, '_ask', side_effect=fake), mock.patch.object(writer, 'with_key', return_value=True), \
                mock.patch.dict(os.environ, {'CLAUDE_CODE_OAUTH_TOKEN': 't'}):
            self.assertEqual(writer.ask('m', 's', 'u'), 'ok')
        self.assertEqual(calls, [False, True])
