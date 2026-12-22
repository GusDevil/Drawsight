import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "work/model_lab"))
from walk_forward_backtest import backtest, conformal  # noqa: E402


def row(n, actual, **calls):
    return dict(round=n, date=f"2026-01-{n:02d}", type="CEC", size=3000, actual=actual, **calls)


class WalkForwardBacktestTest(unittest.TestCase):
    def test_conformal_needs_enough_earlier_misses(self):
        self.assertEqual(conformal([1, 2, 3, 4]), 4)      # ceil(5 x 0.8) = 4th smallest
        self.assertIsNone(conformal([1, 2, 3]))           # ceil(4 x 0.8) = 4 > 3 misses

    def test_method_choice_uses_only_earlier_rounds(self):
        # the simulation is better on rounds 1-3, repeat_last on rounds 4-6: the choice must lag the evidence
        rows = [row(i, 500, simulation=501, repeat_last=510) for i in (1, 2, 3)]
        rows += [row(i, 500, simulation=530, repeat_last=500) for i in (4, 5, 6, 7)]
        chosen = {s["round"]: s["method"] for s in backtest(rows)}
        self.assertEqual(chosen[4], "simulation")          # 3 earlier rounds favour the simulation
        self.assertEqual(chosen[7], "repeat_last")         # by round 7 repeat_last has the lower earlier average
        scored = {s["round"]: s for s in backtest(rows)}
        self.assertEqual(scored[4]["margin_p80"], 1.0)     # from rounds 1-3 only, never round 4 itself


if __name__ == "__main__":
    unittest.main()
