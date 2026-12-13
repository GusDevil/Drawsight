import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'work', 'pipeline'))
import size_model as sm


class SizeModelTest(unittest.TestCase):
    def test_probabilities_sum_to_one_and_follow_recent_rounds(self):
        p = sm.size_probs([2000, 2000, 2000, 6000], [1000, 2000, 4000, 6000])
        self.assertAlmostEqual(sum(p.values()), 1.0)
        self.assertGreater(p[6000], p[1000])
        self.assertTrue(all(v > 0 for v in p.values()))

    def test_no_history_gives_nothing(self):
        self.assertIsNone(sm.size_probs([], [1000, 2000]))


if __name__ == '__main__':
    unittest.main()
