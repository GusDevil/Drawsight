import unittest

from tools.social_report import score, weekly_issue


class Report(unittest.TestCase):
    def test_shares_and_saves_rank_first_and_table_is_complete(self):
        rows = [{'platform': 'instagram', 'title': 'A | guide', 'reach': 1000, 'shares': 10, 'saved': 5, 'reactions': 0},
                {'platform': 'instagram', 'title': 'B', 'reach': 1000, 'shares': 0, 'saved': 0, 'reactions': 50},
                {'platform': 'facebook', 'title': 'C', 'shares': 2, 'comments': 3, 'reactions': 10}]
        self.assertGreater(score(rows[0]), score(rows[1]))
        issue = weekly_issue(rows, '2027-01-10')
        body = issue['body']
        self.assertEqual(issue['labels'], ['social-report'])
        self.assertLess(body.index('A / guide'), body.index('| instagram | B |'))   # pipes in titles never break the table
        self.assertIn('| facebook | C |', body)


if __name__ == '__main__':
    unittest.main()
