import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'work', 'pipeline'))
import generated_methods as gm


def rounds(n=12):
    return [{'round': i, 'date': f'2025-{1 + i % 12:02d}-{1 + i:02d}', 'actual': 500 + (i % 4) * 3,
             'simulation': 498 + i % 3, 'ensemble': 505 - i % 2, 'last_size_adj': 501, 'mean_last3': 503, 'repeat_last': 500}
            for i in range(n)]


class GeneratedMethodsTest(unittest.TestCase):
    def test_site_prediction_matches_the_tested_walk_forward_value(self):
        rows = rounds()
        for name in gm.names():
            for r, p in gm.nested_pairs(rows, name)[-3:]:
                prior = [x for x in rows if x['round'] < r['round']]
                self.assertAlmostEqual(gm.predict(name, prior, r), p, msg=name)

    def test_names_are_stable_and_unique(self):
        n = gm.names()
        self.assertEqual(len(n), len(set(n)))
        self.assertIn('median_all', n)


if __name__ == '__main__':
    unittest.main()
