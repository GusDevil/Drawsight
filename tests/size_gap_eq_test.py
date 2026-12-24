import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'work', 'pipeline'))
import size_gap_eq as SG

T = pd.read_csv(os.path.join(os.path.dirname(__file__), '..', 'work', 'ee_model', 'data', 'ircc_rounds.csv'), parse_dates=['date']).sort_values(['date', 'round'])


class SizeGapEquationTest(unittest.TestCase):
    def test_reproduces_the_pre_registered_calls(self):
        # E1's walk-forward calls as pre-registered on Dec 23 2026 (rounds #454 Nov 23 and #457 Dec 7 2026)
        g = T[T.type == 'PNP']
        for rnd, want in ((454, 705.9), (457, 723.7)):
            r = g[g['round'] == rnd].iloc[0]
            self.assertAlmostEqual(SG.call(g[g.date < r.date], r.itas, r.date), want, delta=0.05)

    def test_needs_eight_rounds_from_2023(self):
        g = T[(T.type == 'PNP') & (T.date < '2023-03-01')]
        self.assertIsNone(SG.call(g, 500, '2023-03-01'))


if __name__ == '__main__':
    unittest.main()
