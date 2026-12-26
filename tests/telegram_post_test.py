import unittest

from tools.telegram_post import ALERTS, tg_caption
from tools.facebook_post import round_post

ROUND = {'n': 999, 'date': '2026-12-20', 'name': 'Canadian Experience Class', 'size': 3000, 'cutoff': 520, 'type': 'CEC'}


class Captions(unittest.TestCase):
    def test_link_replaces_first_comment_and_fits(self):
        link = 'https://expressentrydrawsight.com/cec-draws.html'
        out = tg_caption(round_post(ROUND), link)
        self.assertNotIn('first comment', out)
        self.assertIn(link, out)
        self.assertLessEqual(len(out), 1024)
        self.assertTrue(round_post(ROUND).startswith('New Express Entry round: Round #999') and 'Round #999' in out)

    def test_only_alerts(self):
        self.assertTrue('Round #5'.startswith(ALERTS) and 'Week of Jan 4'.startswith(ALERTS) and 'IRCC update: x'.startswith(ALERTS))
        self.assertFalse('Express Entry changed on November 3, 2026'.startswith(ALERTS))


if __name__ == '__main__':
    unittest.main()
