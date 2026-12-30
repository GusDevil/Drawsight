"""Claude's steps inside the machine (tools/claude_steps.py): off without the token, each step on its own, every answer
checked before anything is kept. A fake `claude` CLI answers by model, so nothing here touches the network."""
import json
import stat
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import tools.facebook_post as fb   # puts tools/ on the path
import claude_steps as cs
import draw_cycle as dc
import motion_reel as m
import policy_watch
import stories
import writer

ROOT = Path(__file__).resolve().parent.parent
R460 = {'n': 460, 'date': '2026-12-16', 'type': 'French', 'name': 'French-Language proficiency 2026-Version 2', 'size': 3000, 'cutoff': 424}
SC = {'live': [{'round': 460, 'date': '2026-12-16', 'forecast': 400.1, 'low': 388, 'high': 412, 'in_range': False, 'size_used': '4000'}]}
POSTED = 'New Express Entry round: Round #460'
NOW = datetime(2026, 12, 17, 13, 41)
W, C = writer.WRITER_MODEL, writer.CHECKER_MODEL

# A stand-in for the `claude` CLI: answers each model from its own list in order, records every call; no answer left = a failure.
FAKE = """#!/usr/bin/env python3
import json, os, sys
d = os.environ['FAKE_DIR']; a = sys.argv[1:]; model = a[a.index('--model') + 1]
calls = json.load(open(d + '/calls.json')) if os.path.exists(d + '/calls.json') else []
calls.append({'model': model, 'system': a[a.index('--system-prompt') + 1], 'stdin': sys.stdin.read()})
json.dump(calls, open(d + '/calls.json', 'w'))
q = json.load(open(d + '/answers.json')); ans = q.get(model, []).pop(0); json.dump(q, open(d + '/answers.json', 'w'))
print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, 'stop_reason': 'end_turn',
                  'result': ans if isinstance(ans, str) else json.dumps(ans), 'modelUsage': {'claude-' + model + '-test': {'outputTokens': 5}}}))
"""


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.dir = Path(tmp.name)
        bin_ = self.dir / 'claude'; bin_.write_text(FAKE); bin_.chmod(bin_.stat().st_mode | stat.S_IEXEC)
        self.store, self.gh_calls = {}, []
        for p in (mock.patch.dict('os.environ', {'FAKE_DIR': str(self.dir), 'CLAUDE_CODE_OAUTH_TOKEN': 'tok'}),
                  mock.patch.object(writer, 'CLAUDE', str(bin_)), mock.patch.dict(writer.USED, {}, clear=True),
                  mock.patch.object(cs, 'get_state', lambda name: self.store.setdefault(name, {})),
                  mock.patch.object(cs, 'put_state', lambda name, data: self.store.__setitem__(name, data)),
                  mock.patch.object(policy_watch, 'gh', self.gh)):
            p.start(); self.addCleanup(p.stop)
        self.gh_answers = {}

    def gh(self, method, path, body=None, token=None):
        self.gh_calls.append((method, path, body))
        for k, v in self.gh_answers.items():
            if method == 'GET' and k in path: return v
        return {'number': 7} if method == 'POST' else []

    def answers(self, **by_model):
        (self.dir / 'answers.json').write_text(json.dumps({{'W': W, 'C': C}[k]: v for k, v in by_model.items()}))

    def calls(self):
        f = self.dir / 'calls.json'
        return json.loads(f.read_text()) if f.exists() else []

    def ctx(self, queue=(), notes=None, site=ROOT / 'site', now=NOW, st=None):
        cfg = cs.config()
        return cs.SimpleNamespace(queue=list(queue), notes={} if notes is None else notes, st={} if st is None else st, dry=False,
                                  now=now, site=Path(site), cfg=cfg, budget=cs.Budget(cfg['calls_per_run']))


class Off(Base):
    def test_without_the_token_every_step_is_a_logged_skip_and_nothing_is_read_or_changed(self):
        queue = json.loads((ROOT / 'content/queue.json').read_text()); before = json.dumps(queue)
        st = {}
        with mock.patch.dict('os.environ', {}, clear=True):
            log = cs.run_all(queue, {}, st, now=NOW)
        self.assertEqual([e['step'] for e in log], [s.__name__ for s in cs.STEPS])
        self.assertTrue(all(e['result'] == 'skipped' and 'no CLAUDE_CODE_OAUTH_TOKEN' in e['why'] for e in log))
        self.assertEqual((json.dumps(queue), self.gh_calls, self.calls(), self.store), (before, [], [], {}))
        self.assertEqual(cs.status_line(False, log, '2026-12-17'), 'Claude steps: off (no token)')

    def test_writer_ask_skips_without_the_token(self):
        with mock.patch.dict('os.environ', {}, clear=True), self.assertRaises(writer.Skip): writer.ask(W, 's', 'u')


class Isolation(Base):
    def test_a_failing_step_never_stops_the_next_and_the_call_cap_holds(self):
        asked = lambda c: c.budget.ask(W, 's', 'u') and 'ran'
        def broken(c): raise RuntimeError('boom')
        a, b, d = (lambda c: asked(c)), (lambda c: asked(c)), (lambda c: asked(c))
        for f, n in ((a, 'a'), (b, 'b'), (d, 'd'), (broken, 'broken')): f.__name__ = n
        self.answers(W=['{"x": 1}', '{"x": 1}', '{"x": 1}'])
        with mock.patch.object(cs, 'config', lambda: {**cs.DEFAULTS, 'calls_per_run': 2}):
            log = cs.run_all([], {}, {}, now=NOW, steps=(broken, a, b, d))
        self.assertEqual([(e['step'], e['result']) for e in log], [('broken', 'skipped'), ('a', 'ran'), ('b', 'ran'), ('d', 'skipped')])
        self.assertIn('RuntimeError: boom', log[0]['why']); self.assertIn('call cap reached (2', log[3]['why'])
        self.assertEqual(len(self.calls()), 2)
        self.assertEqual(cs.status_line(True, log, '2026-12-17'), 'Claude steps: on, 2 steps ran, 2 skipped (e.g. RuntimeError: boom; call cap reached (2 Claude calls this run))')

    def test_caps_come_from_the_playbook(self):
        caps = json.loads((ROOT / 'content/playbook.json').read_text())['claude']
        self.assertEqual({k: caps[k] for k in cs.DEFAULTS}, {k: cs.config()[k] for k in cs.DEFAULTS})
        self.assertLessEqual(caps['calls_per_run'], 10)


class StoryFills(Base):
    def story(self):
        chars, tpl = stories.data()
        return stories.example_story(chars['characters'][0], list(tpl['templates']['example_candidate']['angles'])[0],
                                     json.loads((ROOT / 'site/data/rounds.json').read_text()), NOW.date())

    def run_step(self, verdicts):
        st = self.story()
        good, bad = 'Amara waits on round day with 470 points', 'Amara has 999 points and an invitation'
        self.answers(W=[{'hook': good, 'story': bad}], C=[verdicts])
        c = self.ctx()
        with mock.patch.object(stories, 'due', lambda *a, **k: [st]):
            self.assertEqual(cs.story_fills(c), 'ran')
            self.assertEqual(cs.story_fills(c), 'idle')   # tried today: not asked again
        return st, good, c

    def test_a_checked_fill_is_saved_and_posts_and_an_unbacked_number_never_does(self):
        st, good, _ = self.run_step({'0:hook': {'pass': True}})
        self.assertEqual(self.store['story_fills'], {st['tag']: {'hook': good}})   # the story with 999 was dropped before the check
        self.assertEqual([x['model'] for x in self.calls()], [W, C])
        _, caption, cards, _ = stories.render(st, self.store['story_fills'][st['tag']])
        self.assertEqual(len(cards()), len(st['slides']) + 1)
        self.assertEqual(stories.item_of(st, {'hook': good})[0]['hook'], good)
        self.assertNotIn('999', caption)

    def test_a_fill_the_checker_rejects_leaves_the_template_text(self):
        st, _, c = self.run_step({'0:hook': {'pass': False, 'why': 'adds a feeling'}})
        self.assertEqual(self.store.get('story_fills'), {})
        self.assertIn(st['tag'], c.st['story_tried'])

    def test_a_check_on_the_writers_own_model_keeps_nothing(self):
        st = self.story()
        self.answers(W=[{'hook': 'Amara waits on round day with 470 points'}], C=[{'0:hook': {'pass': True}}])
        with mock.patch.object(stories, 'due', lambda *a, **k: [st]), mock.patch.object(writer, 'independent', lambda: False):
            cs.story_fills(self.ctx())
        self.assertEqual(self.store.get('story_fills'), {})


class SurpriseNotes(Base):
    TEXT = 'Rounds of invitations\nFrench-language proficiency (2026-Version 2)\nNumber of invitations issued: 3,000\nRank required to be invited: 424'
    NOTE = {'why': "IRCC's rounds page lists 3,000 invitations in this French-language proficiency round.",
            'points': ['IRCC lists 3,000 invitations'],
            'claims': [{'text': '3,000 invitations', 'quote': 'Number of invitations issued: 3,000', 'source': 'ircc_rounds_page'}]}

    def site(self):
        site = self.dir / 'site'; (site / 'data').mkdir(parents=True)
        (site / 'data/rounds.json').write_text(json.dumps([R460])); (site / 'data/scorecard.json').write_text(json.dumps(SC))
        return site

    def run_step(self, note, verdict):
        self.answers(W=[note], C=[verdict])
        c = self.ctx(site=self.site())
        with mock.patch.object(cs, 'official_texts', lambda r, now: {'ircc_rounds_page': ('https://www.canada.ca/rounds.html', self.TEXT)}):
            self.assertEqual(cs.surprise_notes(c), 'ran')
            self.assertEqual(cs.surprise_notes(c), 'idle')   # one note per round
        return c.notes

    def post(self, notes):
        f = self.dir / 'notes.json'; f.write_text(json.dumps(notes))
        with mock.patch.object(dc, 'NOTES', f):
            return dc.surprise([R460], SC, POSTED, NOW)[0][1]

    def test_a_checked_note_waits_for_the_owners_label_and_only_then_posts(self):
        notes = self.run_step(self.NOTE, {'verdict': 'pass', 'problems': []})
        n = notes['460']
        self.assertEqual((n['approved'], n['draft_issue'], n['sources']), (False, 7, ['ircc_rounds_page']))
        [issue] = [b for m_, p, b in self.gh_calls if m_ == 'POST']
        self.assertEqual(issue['labels'], ['draft', 'surprise-note']); self.assertIn('never approved automatically', issue['body'])
        self.assertNotIn('What changed', self.post(notes))                 # pending: the post stands on the facts
        lab = lambda *ls: [{'name': x} for x in ls]
        st = {'streak': 19}
        self.assertEqual(writer.apply_approvals([], [{'number': 7, 'labels': lab('draft', 'surprise-note', 'draft-approved')}], st, notes), [7])
        self.assertEqual(st['streak'], 19)                                  # notes never count toward automatic approval
        self.assertIn("What changed: IRCC's rounds page lists 3,000", self.post(notes))

    def test_a_rejected_note_never_posts(self):
        notes = self.run_step(self.NOTE, {'verdict': 'pass', 'problems': []})
        lab = lambda *ls: [{'name': x} for x in ls]
        writer.apply_approvals([], [{'number': 7, 'labels': lab('draft', 'surprise-note', 'draft-rejected')}], {}, notes)
        writer.apply_approvals([], [{'number': 7, 'labels': lab('draft', 'surprise-note', 'draft-approved')}], {}, notes)
        self.assertFalse(notes['460']['approved']); self.assertNotIn('What changed', self.post(notes))

    def test_unquoted_numbers_or_a_failed_check_discard_the_note_and_open_nothing(self):
        bad = {**self.NOTE, 'why': 'IRCC invited 3,000 people because 50 fewer were in the pool.'}
        notes = self.run_step(bad, {'verdict': 'pass', 'problems': []})
        self.assertIn('numbers not backed by a quote: 50', notes['460']['discarded'][0])
        self.assertFalse([1 for m_, _, _ in self.gh_calls if m_ == 'POST'])
        self.setUp_again()
        notes = self.run_step(self.NOTE, {'verdict': 'fail', 'problems': ['overstated']})
        self.assertEqual(notes['460']['discarded'], ['checker: overstated'])
        self.assertNotIn('What changed', self.post({'460': {**self.NOTE, 'sources': ['x'], 'approved': False}}))

    def setUp_again(self):
        self.gh_calls.clear(); (self.dir / 'calls.json').unlink(missing_ok=True)
        import shutil; shutil.rmtree(self.dir / 'site')


class ReelScripts(Base):
    def script(self):
        fc = m.forecast_call(SC['live'][0], R460['cutoff'])
        ss = m.round_check(m.round_script(R460, fc, m.round_hooks(R460, 'Dec 16')[0]), R460, fc, 'Dec 16')
        return ss, (lambda x: m.round_check(x, R460, fc, 'Dec 16'))

    def test_splice_keeps_scenes_and_the_guard_refuses_new_numbers(self):
        ss, recheck = self.script()
        lines = m.page_lines(ss)
        new = recheck(m.splice(ss, [f'{x} ' for x in lines]))
        self.assertEqual([(s['scene'], s.get('verdict')) for s in new], [(s['scene'], s.get('verdict')) for s in ss])
        self.assertEqual([s['show'] for s in new if not m.rewritable(s)], [s['show'] for s in ss if not m.rewritable(s)])   # hook and end lines stay
        with self.assertRaises(ValueError): recheck(m.splice(ss, lines[:-1] + ['With a 100% chance next week.']))
        with self.assertRaises(ValueError): m.splice(ss, lines[:-1])
        with self.assertRaises(ValueError): m.splice(ss, lines[:-1] + ['See expressentrydrawsight.com'])
        key = m.script_key('RoundResult', ss)
        self.assertEqual(m.scripted('RoundResult', ss, recheck, {key: {'lines': lines[:-1] + ['New: 100%.']}}), ss)   # template kept
        good = lines[:-1] + ["Next: fresh chances for every kind of round."]
        self.assertEqual(m.page_lines(m.scripted('RoundResult', ss, recheck, {key: {'lines': good}})), good)
        self.assertEqual(m.scripted('GuideExplainer', ss, recheck, {key: {'lines': good}}), ss)   # another template's key

    def run_step(self, lines, verdict=True):
        ss, recheck = self.script()
        key = m.script_key('RoundResult', ss)
        self.answers(W=[{key: lines}], C=[{f'{key}:{j}': {'pass': verdict} for j in range(len(lines))}])
        with mock.patch.object(cs, 'reel_candidates', lambda *a: iter([('RoundResult', ss, recheck)])):
            self.assertEqual(cs.reel_scripts(self.ctx()), 'ran')
        return key, ss

    def test_checked_lines_are_saved_whole_and_used(self):
        ss, _ = self.script()
        good = m.page_lines(ss)[:-1] + ["Next: fresh chances for every kind of round."]
        key, ss = self.run_step(good)
        self.assertEqual(self.store['reel_scripts'][key]['lines'], good)

    def test_lines_with_a_new_number_or_a_failed_check_keep_the_template(self):
        ss, _ = self.script()
        key, _ = self.run_step(m.page_lines(ss)[:-1] + ['A 100% chance next week.'])
        self.assertNotIn(key, self.store['reel_scripts'])
        self.assertEqual([x['model'] for x in self.calls()], [W])           # nothing to check: the guard refused it
        (self.dir / 'calls.json').unlink()
        key, _ = self.run_step(m.page_lines(ss)[:-1] + ['Next: fresh chances for every kind of round.'], verdict=False)
        self.assertNotIn(key, self.store['reel_scripts'])


class HookVariants(Base):
    ITEM = {'tag': 'Proof of funds: who needs it', 'label': 'Guide', 'title': 'Proof of funds', 'hook': 'Who needs proof of funds? Swipe.',
            'points': ['FSW and FST need it'], 'checked': 'Dec 29, 2026', 'approved': True,
            'slides': [{'title': 'Who needs it', 'points': ['Federal Skilled Worker', 'Federal Skilled Trades']},
                       {'title': 'How much', 'points': ['$15,263 for 1 person']}]}

    def run_step(self, lines, verdicts=(True, True)):
        it = json.loads(json.dumps(self.ITEM))
        self.answers(W=[{'0': lines}], C=[{f'0:{j}': {'pass': v} for j, v in enumerate(verdicts)}])
        c = self.ctx(queue=[it])
        cs.hook_variants(c)
        return c.queue[0]

    def test_two_checked_openings_are_added_and_the_verified_text_is_untouched(self):
        lines = ['$15,263 for 1 person: who has to show it? Swipe.', 'Not every program asks for proof of funds. Swipe.']
        it = self.run_step(lines)
        self.assertEqual(it['hooks'], lines)
        self.assertEqual({k: v for k, v in it.items() if k not in ('hooks', 'hooks_by')}, self.ITEM)
        self.assertIn(fb.cover_hook(it), [self.ITEM['hook'], *lines])
        self.assertIn('Playbook rules for hooks', self.calls()[0]['system'])

    def test_a_number_not_in_the_post_or_one_failed_check_adds_nothing(self):
        self.assertNotIn('hooks', self.run_step(['$20,000 for 1 person? Swipe.', 'Not every program asks for it. Swipe.']))
        self.assertNotIn('hooks', self.run_step(['$15,263 for 1 person? Swipe.', 'Not every program asks for it. Swipe.'], (True, False)))


class Weekly(Base):
    MON = datetime(2026, 12, 21, 1, 41)   # the first writer run after the Sunday 21:00 report

    def test_failed_runs_become_one_machine_care_issue_on_the_review_model_once_a_week(self):
        self.gh_answers = {'/actions/runs?': {'workflow_runs': [{'id': 5, 'name': 'social', 'html_url': 'https://github.com/x/runs/5', 'created_at': '2026-12-20T15:23:00Z'}]},
                           '/actions/runs/5/jobs': {'jobs': [{'id': 9, 'name': 'post', 'conclusion': 'failure', 'steps': [{'name': 'Instagram', 'conclusion': 'failure'}]}]}}
        self.answers(C=[{'0': {'cause': 'The Instagram media was not ready.', 'fix': 'Wait longer before publishing.', 'sure': 'medium'}}])
        c = self.ctx(now=self.MON)
        with mock.patch.object(cs, 'gh_log', lambda path: 'Error: media not ready'):
            self.assertEqual(cs.care_failures(c), 'ran')
            self.assertEqual(cs.care_failures(c), 'idle')
        [issue] = [b for m_, p, b in self.gh_calls if m_ == 'POST' and p.endswith('/issues')]
        self.assertEqual(issue['labels'], ['machine-care']); self.assertIn('Wait longer before publishing', issue['body'])
        self.assertEqual(issue['title'], 'Machine care: failed runs, week to 2026-12-20')
        self.assertEqual([x['model'] for x in self.calls()], [C])
        self.assertFalse([1 for m_, p, _ in self.gh_calls if m_ in ('PUT', 'PATCH') or '/contents/' in p])   # never edits code

    def test_ircc_changes_are_summarised_with_what_relies_on_them(self):
        body = 'Source: https://www.canada.ca/crs.html\n### Added\n> Job offer points removed\n' + policy_watch.marker('k', ['ircc_crs_criteria'])
        self.gh_answers = {f'labels={policy_watch.WATCH}': [{'number': 12, 'title': 'Policy watch: CRS page changed (points)', 'body': body, 'state': 'open',
                                                            'created_at': '2026-12-18T10:00:00Z', 'labels': [{'name': policy_watch.WATCH}, {'name': policy_watch.HOLD}]}]}
        self.answers(C=[{'12': {'what': 'Job offer points were removed.', 'check': 'CRS totals in posts.'}}])
        q = [{'tag': 'CRS guide', 'caption': 'c', 'sources': ['ircc_crs_criteria'], 'approved': True}]
        self.assertEqual(cs.care_ircc(self.ctx(queue=q, now=self.MON)), 'ran')
        [issue] = [b for m_, p, b in self.gh_calls if m_ == 'POST' and p.endswith('/issues')]
        self.assertIn('post: CRS guide', issue['body']); self.assertIn('Held:', issue['body'])

    def test_the_learning_review_is_added_to_the_sunday_report_or_waits_for_it(self):
        self.answers(C=[{'lines': ['Carousels led on Instagram, 3 weeks of data.']}])
        c = self.ctx(now=self.MON)
        self.assertEqual(cs.run_all([], {}, c.st, now=self.MON, steps=(cs.care_review,))[0]['result'], 'skipped')   # no report yet
        self.gh_answers = {'labels=social-report': [{'number': 30, 'title': 'Weekly social report: week to 2026-12-20', 'body': 'report'}]}
        self.assertEqual(cs.care_review(c), 'ran')
        [(_, path, body)] = [x for x in self.gh_calls if x[0] == 'POST']
        self.assertTrue(path.endswith('/issues/30/comments')); self.assertIn('Carousels led', body['body'])

    def test_week_of(self):
        self.assertEqual(cs.week_of(datetime(2026, 12, 20, 21, 41)), '2026-12-13')   # Sunday before 22:00: last week's
        self.assertEqual(cs.week_of(datetime(2026, 12, 20, 22, 41)), '2026-12-20')
        self.assertEqual(cs.week_of(datetime(2026, 12, 24, 10)), '2026-12-20')


class Report(unittest.TestCase):
    def test_the_weekly_report_carries_the_claude_line(self):
        import social_report
        with mock.patch.dict('os.environ', {'CLAUDE_ON': 'false'}):
            line = social_report.claude_line('2026-12-20')
        self.assertEqual(line, 'Claude steps: off (no token)')
        self.assertIn(line, social_report.weekly_issue([], '2026-12-20', claude=line)['body'])


if __name__ == '__main__':
    unittest.main()


class Episodes(Base):
    def ep(self, beat_say='Nothing new. Same page as last time.'):
        h = {'big': 'Refresh *again?*', 'line': 'The rounds page, one more time', 'say': 'Refresh again? We have all been there.'}
        b = {'screen': 'Still *nothing.*', 'say': beat_say, 'mood': 'worried'}
        return {'title': 'One more refresh', 'hooks': [h, dict(h)], 'beats': [b, {**b, 'mood': 'thinking'}, {**b, 'mood': 'relieved', 'pose': 'shrug'}]}

    def test_a_checked_episode_is_saved_with_the_base_fact_copied(self):
        import relatable
        base = next(s for s in relatable.scripts(static=True) if s['series'] == 'relatable')
        self.answers(W=[{base['id']: self.ep()}], C=[{f"ep-{base['id']}-1": {'pass': True, 'why': 'ok'}}])
        queue = json.loads((ROOT / 'content/queue.json').read_text())
        self.assertEqual(cs.episodes(self.ctx(queue=queue)), 'ran')
        saved = self.store['episodes'][f"ep-{base['id']}-1"]
        self.assertEqual((saved['fact'], saved['source'], saved['base']), (base['fact'], base['source'], base['id']))

    def test_an_episode_with_a_new_number_or_a_failed_check_is_dropped(self):
        import relatable
        base = next(s for s in relatable.scripts(static=True) if s['series'] == 'relatable')
        queue = json.loads((ROOT / 'content/queue.json').read_text())
        self.answers(W=[{base['id']: self.ep('About 98,000 people refresh it daily.')}])
        cs.episodes(self.ctx(queue=queue)); self.assertEqual(self.store.get('episodes'), {})
        self.answers(W=[{base['id']: self.ep()}], C=[{f"ep-{base['id']}-1": {'pass': False, 'why': 'mocks candidates'}}])
        cs.episodes(self.ctx(queue=queue)); self.assertEqual(self.store.get('episodes'), {})
