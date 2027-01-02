import io, json, os, sys, unittest
from contextlib import redirect_stdout
from datetime import date
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
import email_digest as ed  # noqa: E402

ROUNDS = [{'n': 460, 'date': '2026-12-15', 'type': 'CEC', 'size': 3000, 'cutoff': 515},
          {'n': 461, 'date': '2026-12-17', 'type': 'Researchers', 'name': 'Researchers with Canadian Work Experience', 'size': 500, 'cutoff': 518},
          {'n': 400, 'date': '2026-01-01', 'type': 'PNP', 'size': 100, 'cutoff': 700}]
GOOD = {'RESEND_API_KEY': 're_test', 'EMAIL_MAILING_ADDRESS': 'PO Box 123, Toronto ON M4P 0A1', 'EMAIL_FROM': 'DrawSight <digest@expressentrydrawsight.com>'}


def subs(n):
    return {f'person{i}@example.com': {'consent_at': f'2026-12-28T10:{i % 60:02d}:00Z', 'consent_version': '2026-12-28',
                                       'token': f'{i:032x}'} for i in range(n)}


class Digest(unittest.TestCase):
    def test_lists_only_irccs_rounds_of_the_last_7_days_with_the_not_advice_line(self):
        subject, body, text = ed.digest(ROUNDS, date(2026, 12, 18))
        self.assertIn('2 rounds confirmed by IRCC', subject)
        self.assertIn('Round #461, 2026-12-17: Researchers with Canadian Work Experience, 500 invited, lowest score invited 518', text)
        self.assertNotIn('#400', text)
        for part in (body, text):
            self.assertIn('not immigration advice', part.lower()); self.assertIn('rounds-invitations.html', part)
        self.assertIn('no new rounds', ed.digest(ROUNDS, date(2026, 12, 30))[0])

    def test_refuses_without_key_mailing_address_or_our_own_sender(self):
        self.assertEqual(ed.refusal(GOOD), '')
        self.assertIn('RESEND_API_KEY', ed.refusal({**GOOD, 'RESEND_API_KEY': ''}))
        self.assertIn('MAILING_ADDRESS', ed.refusal({**GOOD, 'EMAIL_MAILING_ADDRESS': ' '}))
        for sender in ('me@gmail.com', 'DrawSight <x@expressentrydrawsight.com.evil.io>', ''):
            self.assertIn('EMAIL_FROM', ed.refusal({**GOOD, 'EMAIL_FROM': sender}), sender)

    def test_each_email_identifies_the_sender_and_unsubscribes_in_one_click(self):
        batch = list(subs(1).items())
        [m] = ed.messages(batch, GOOD['EMAIL_FROM'], 's', '<p>b</p>', 't\n', GOOD['EMAIL_MAILING_ADDRESS'])
        link = 'https://expressentrydrawsight.com/unsubscribe?token=' + '0' * 32
        self.assertEqual(m['to'], ['person0@example.com'])
        self.assertEqual(m['headers'], {'List-Unsubscribe': f'<{link}>', 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click'})
        for part in (m['html'], m['text']):
            self.assertIn(link, part); self.assertIn('PO Box 123, Toronto ON', part); self.assertIn('contact@expressentrydrawsight.com', part)
            self.assertIn('signed up at expressentrydrawsight.com on 2026-12-28', part)

    def test_caps_stay_under_resends_free_plan(self):
        self.assertEqual(ed.room({}, date(2026, 12, 28)), 90)
        self.assertEqual(ed.room({'days': {'2026-12-28': 85}}, date(2026, 12, 28)), 5)
        self.assertEqual(ed.room({'days': {f'2026-12-{d:02d}': 100 for d in range(1, 29)}}, date(2026, 12, 29)), 90)   # 2,800 this month
        self.assertEqual(ed.room({'days': {f'2026-12-{d:02d}': 105 for d in range(1, 29)}}, date(2026, 12, 29)), 0)
        self.assertLessEqual(ed.DAILY_CAP, 100); self.assertLessEqual(ed.MONTHLY_CAP, 3000); self.assertLessEqual(ed.BATCH, 100)

    def test_skips_bad_entries_and_people_already_sent_this_week(self):
        lst = {**subs(3), 'x@example.com': {'consent_at': '2026-12-28', 'token': 'short'}, 'y@example.com': {'token': 'a' * 32}}
        got = ed.recipients(lst, {f'{1:032x}'})
        self.assertEqual([e for e, _ in got], ['person0@example.com', 'person2@example.com'])


class Sending(unittest.TestCase):
    def run_main(self, argv, env, store, day=28):
        posted = []
        class Clock(ed.datetime):
            @classmethod
            def now(cls, tz=None): return ed.datetime(2026, 12, day, 14, 17, tzinfo=tz)
        def state(name, data=None):
            if data is None: return store.get(name, {})
            store[name] = json.loads(json.dumps(data)); return data
        out = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, 'argv', ['email_digest.py', *argv]), \
             mock.patch('machine_state.available', return_value=True), mock.patch('machine_state.state', side_effect=state), \
             mock.patch.object(ed, 'post', side_effect=lambda payload, key, idem: posted.append((payload, idem)) or {'data': []}), \
             mock.patch.object(ed.time, 'sleep'), mock.patch.object(ed, 'datetime', Clock), redirect_stdout(out):
            ed.main()
        return posted, out.getvalue()

    def test_preview_and_missing_setup_never_send_or_print_addresses(self):
        for argv, env in (([], GOOD), (['--send'], {**GOOD, 'EMAIL_MAILING_ADDRESS': ''}), (['--send'], {**GOOD, 'RESEND_API_KEY': ''})):
            posted, out = self.run_main(argv, env, {'subscribers': subs(5)})
            self.assertEqual(posted, [], argv)
            self.assertIn('preview only', out); self.assertIn('5 on the list', out); self.assertNotIn('@example.com', out)

    def test_sends_within_the_day_cap_and_finishes_the_week_later_without_repeats(self):
        store = {'subscribers': subs(150)}
        posted, out = self.run_main(['--send'], GOOD, store)
        self.assertEqual([len(p) for p, _ in posted], [90])
        self.assertNotIn('@example.com', out)
        log = store['email-digest']
        self.assertEqual(len(log['sent']), 90); self.assertEqual(sum(log['days'].values()), 90)
        posted2, _ = self.run_main(['--send'], GOOD, store, day=29)   # Tuesday, same ISO week: the other 60, nobody twice
        self.assertEqual([len(p) for p, _ in posted2], [60])
        self.assertEqual(self.run_main(['--send'], GOOD, store, day=30)[0], [])   # everyone has this week's digest
        sent = [m['to'][0] for p, _ in posted + posted2 for m in p]
        self.assertEqual(len(sent), 150); self.assertEqual(len(set(sent)), 150)


if __name__ == '__main__':
    unittest.main()
