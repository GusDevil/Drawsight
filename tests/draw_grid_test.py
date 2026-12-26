import unittest
from pathlib import Path

import pandas as pd

from work.pipeline.draw_grid import follow, on_grid

ROOT = Path(__file__).resolve().parents[1]


class DrawGridTests(unittest.TestCase):
    def test_one_off_grid_week_does_not_move_the_grid(self):
        # Dec 7 (on the grid), then Dec 14 2026 (off it): a one-off, as in 2026
        self.assertIsNone(follow(['2026-12-07', '2026-12-09', '2026-12-14', '2026-12-17'], '2026-11-23'))

    def test_two_off_grid_weeks_a_fortnight_apart_move_it(self):
        self.assertEqual(follow(['2026-12-07', '2027-01-12', '2027-01-26'], '2026-11-23'), '2027-01-25')

    def test_on_grid_rounds_keep_it(self):
        self.assertIsNone(follow(['2026-12-07', '2026-12-21'], '2026-11-23'))
        self.assertIsNone(follow(['2026-12-07'], '2026-11-23'))

    def test_replay_on_ircc_rounds_matches_the_documented_result(self):
        dates = pd.read_csv(ROOT / 'work/ee_model/data/ircc_rounds.csv', parse_dates=['date']).date
        dates = sorted(d for d in dates if pd.Timestamp('2023-01-01') <= d < pd.Timestamp('2027-01-01'))
        weeks = sorted({d - pd.Timedelta(days=d.weekday()) for d in dates})
        anchor, on, moves = '2023-01-02', 0, []
        for i, w in enumerate(weeks):
            on += on_grid(w, anchor)
            moved = follow(weeks[:i + 1], anchor)
            if moved:
                anchor = moved
                moves.append(moved)
        self.assertEqual(moves[:3], ['2024-01-22', '2024-02-12', '2025-01-20'])
        self.assertEqual(on_grid('2026-11-23', anchor), True)
        self.assertGreaterEqual(on, 80)


if __name__ == '__main__':
    unittest.main()
