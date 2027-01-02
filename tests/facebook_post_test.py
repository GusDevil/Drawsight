import re
import unittest
from datetime import datetime

from tools.facebook_post import classify, comment_actions, due, round_card, round_post, week_card, week_items

R = [{'n': 460, 'date': '2026-12-16', 'type': 'French', 'name': 'French language proficiency', 'size': 6000, 'cutoff': 424},
     {'n': 461, 'date': '2026-12-17', 'type': 'Researchers', 'name': 'Researchers', 'size': 500, 'cutoff': 518},
     {'n': 300, 'date': '2024-05-01', 'type': 'CEC', 'name': 'Canadian Experience Class', 'size': 3000, 'cutoff': 522}]
S = {'live': [{'round': 460, 'forecast': 400.1, 'in_range': False}, {'round': 461, 'forecast': None}]}
W = {'monday': '2027-01-04', 'expected': [
    {'name': 'Canadian Experience Class', 'p_before_week': 0.61, 'forecast': {'models_size': 6000, 'rows': [
        {'size': 2000, 'cutoff': 562.4, 'low': 557, 'high': 568}, {'size': 6000, 'cutoff': 548.2, 'low': 541, 'high': 556}]}},
    {'name': 'Healthcare and social services', 'p_before_week': 0.22, 'forecast': {'models_size': 3500, 'rows': [
        {'size': 3500, 'cutoff': 496.2, 'low': 488, 'high': 509}]}}]}
QUIET = datetime(2026, 12, 20, 15)


class FacebookPostTest(unittest.TestCase):
    def test_round_post_reports_the_result_and_our_call_honestly(self):
        m = round_post(R[0], S['live'][0])
        self.assertIn('Round #460, December 16, 2026', m)
        self.assertIn('6,000 invitations, lowest score invited 424.', m)
        self.assertIn('forecast before the round: 400 (24 points off, outside our range)', m)
        self.assertIn('Source: IRCC', m)
        self.assertIn('not immigration advice', m.lower())
        self.assertNotIn('forecast before the round', round_post(R[1], S['live'][1]))

    def test_only_recent_unposted_rounds_in_order(self):
        todo = due(R, S, W, posted_text='... Round #460, ...', now=QUIET)
        self.assertEqual([t for t, *_ in todo], ['Round #461'])  # 460 already on the Page, 300 too old

    def test_round_tag_does_not_match_a_longer_number(self):
        self.assertEqual([t for t, *_ in due(R, S, W, 'Round #4600', QUIET)], ['Round #460', 'Round #461'])

    def test_week_post_only_on_its_monday_morning_and_once(self):
        mon = datetime(2027, 1, 4, 9)
        self.assertEqual([t for t, *_ in due([], S, W, '', mon)], ['Week of January 4, 2027'])
        self.assertEqual(due([], S, W, 'Week of January 4, 2027: ...', mon), [])
        self.assertEqual(due([], S, W, '', datetime(2027, 1, 4, 14)), [])
        self.assertEqual(due([], S, W, '', datetime(2027, 1, 5, 9)), [])

    def test_week_items_list_every_round_with_the_headline_size(self):
        self.assertEqual(week_items(W), [dict(type=None, name='Canadian Experience Class', chance=0.61, size=6000, cutoff=548, low=541, high=556),
                                         dict(type=None, name='Healthcare and social services', chance=0.22, size=3500, cutoff=496, low=488, high=509)])

    def test_cards_render(self):
        for data in (round_card(R[0], S['live'][0]), round_card(R[1]), week_card(W['monday'], week_items(W))):
            self.assertTrue(data.startswith(b'\x89PNG'))


    def test_comment_replies_link_the_right_page_and_never_advise(self):
        a, r = classify('When is the next healthcare draw?')
        self.assertEqual(a, 'reply'); self.assertIn('healthcare-draws.html', r); self.assertIn('not immigration advice', r.lower())
        a, r = classify('My CRS is 480, will I get invited in the French draw?')
        self.assertIn("can't advise on individual cases", r); self.assertIn('french-draws.html', r); self.assertIn('licensed', r)
        self.assertEqual(classify('Thanks for the update!')[0], 'reply')      # a short thank-you gets a short thank-you
        self.assertEqual(classify('The cutoff will rise again next month thanks to the new rules, everyone says so'), ('skip', None))

    def test_reply_templates_cover_common_comments_and_never_judge_a_case(self):
        from tools import facebook_post as fb
        cases = {'Can you check my profile pls': ("can't advise on individual cases", 'calculator.html', 'licensed'),
                 'Am I eligible for CEC': ("can't advise on individual cases", 'cec-draws.html'),
                 'Is this email from IRCC a scam?': ('protect-fraud/internet-email-telephone.html', 'immigration-scams.html', "can't tell whether"),
                 'When is the next draw?': ('IRCC decides when each round happens', 'forecasts.html', 'rounds-invitations.html'),
                 'Next round?': ('IRCC decides', 'forecasts.html'),
                 'When is the next healthcare round?': ('healthcare-draws.html',),
                 'How do I show proof of funds?': ('proof-of-funds.html',),
                 'Which documents do I need?': ('express-entry-documents.html',),
                 'thank you so much': ('Thank you!', 'forecasts.html'),
                 'CRS': ('calculator.html',)}
        for text, wanted in cases.items():
            action, reply = classify(text)
            self.assertEqual(action, 'reply', text)
            for w in wanted: self.assertIn(w, reply, text)
            self.assertTrue(reply.endswith(fb.NOT_ADVICE), text)
            self.assertNotRegex(reply.lower(), r'you will|(?<!not a )guarantee|don.t worry|you should|hurry|last chance', text)
            for link in re.findall(r'https://\S+', reply):
                self.assertRegex(link, r'^https://(expressentrydrawsight\.com/|www\.canada\.ca/)', text)
        for kind in fb.REPLIES: self.assertTrue(fb.reply_text(kind, 'https://expressentrydrawsight.com/x', 'x').endswith(fb.NOT_ADVICE))
        self.assertEqual(classify('Thanks! WhatsApp me for help')[0], 'hide')   # sellers are hidden before any thank-you

    def test_service_sellers_are_hidden_but_honest_questions_are_not(self):
        for t in ('For PR help WhatsApp +254 712 345 678', 'DM me for guaranteed ITA', 'call 416-555-1234'):
            self.assertEqual(classify(t)[0], 'hide', t)
        for t in ('Is an ITA guaranteed at 500?', 'Round #461 on 2026-12-17 was 518?'):
            self.assertEqual(classify(t)[0], 'reply', t)

    def test_each_comment_is_handled_once(self):
        cs = [{'id': 'a', 'message': 'Any CEC draw soon?'},
              {'id': 'b', 'message': 'Any CEC draw soon?', 'comments': {'data': [{'from': {'id': 'P'}}]}},  # already answered
              {'id': 'c', 'message': 'Forecasts: https://x', 'from': {'id': 'P'}},                            # our own link comment
              {'id': 'd', 'message': 'WhatsApp me', 'is_hidden': True}]                                       # already hidden
        self.assertEqual([(i, act) for i, act, _ in comment_actions(cs, 'P')], [('a', 'reply')])


if __name__ == '__main__':
    unittest.main()
