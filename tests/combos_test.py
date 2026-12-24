import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'work', 'pipeline'))
import combos as CB


class CombosTest(unittest.TestCase):
    def test_pnp_is_the_mean_of_avg_sim_size_and_the_equation_or_the_equation_alone(self):
        c = dict(simulation=700, last_size_adj=720, size_gap_eq=740)
        self.assertAlmostEqual(CB.pnp(c), ((700 + 720) / 2 + 740) / 2)
        self.assertEqual(CB.pnp(dict(size_gap_eq=740, last_size_adj=720)), 740)
        self.assertIsNone(CB.pnp(dict(last_size_adj=720)))

    def test_guard_drops_history_only_members_unless_nothing_is_left(self):
        c = dict(simulation=700, last_size_adj=720, size_gap_eq=740)
        self.assertEqual(CB.pnp(c, guard=True), 700)
        self.assertEqual(CB.pnp(dict(size_gap_eq=740), guard=True), 740)

    def test_guard_covers_a_types_first_two_rounds_after_a_rule_change(self):
        before = ['2025-04-01', '2025-06-01', '2026-10-01']
        self.assertTrue(CB.guard_active(before, '2026-11-23'))
        self.assertTrue(CB.guard_active(before + ['2026-11-23'], '2026-12-07'))
        self.assertFalse(CB.guard_active(before + ['2026-11-23', '2026-12-07'], '2027-01-04'))
        self.assertFalse(CB.guard_active(before, '2026-10-20'))
        self.assertFalse(CB.guard_active([], '2015-01-01'))

    def test_healthcare_needs_all_three_members(self):
        self.assertAlmostEqual(CB.hc(dict(simulation=500, equation=503, ensemble=497)), 500)
        self.assertIsNone(CB.hc(dict(simulation=500, equation=503)))


if __name__ == '__main__':
    unittest.main()
