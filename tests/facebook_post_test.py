import unittest
from datetime import datetime

from tools.facebook_post import due, round_card, round_post, week_card, week_items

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
        self.assertIn('not immigration advice', m)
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

    def test_week_items_use_the_headline_size_and_skip_unlikely_rounds(self):
        self.assertEqual(week_items(W), [dict(name='Canadian Experience Class', chance=0.61, size=6000, cutoff=548, low=541, high=556)])

    def test_cards_render(self):
        for data in (round_card(R[0], S['live'][0]), round_card(R[1]), week_card(W['monday'], week_items(W))):
            self.assertTrue(data.startswith(b'\x89PNG'))


if __name__ == '__main__':
    unittest.main()
