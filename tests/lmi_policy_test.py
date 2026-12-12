import unittest
from types import SimpleNamespace

import numpy as np

from work.model_lab.lmi_policy import corrected_lmi, lmi_increment, work_points


class LmiPolicyTests(unittest.TestCase):
    def test_selects_higher_work_or_offer_without_double_counting(self):
        cdn = np.array([0, 1, 2, 1, 1])
        spouse = np.array([False, False, False, False, True])
        occupation = np.array([0, 20, 40, 20, 20])
        offer = np.array([100, 70, 70, 50, 100])
        np.testing.assert_array_equal(
            lmi_increment(cdn, spouse, occupation, offer), [100, 30, 40, 20, 65]
        )

    def test_score_recalculates_offer_when_work_experience_changes(self):
        class FakePool:
            def __init__(self):
                self.sp = np.array([False])
                self.offer = np.array([100])
                self.cdn = np.array([1])

            def ids(self):
                return np.array([0])

            def lm_pts(self, ix, cdn):
                return np.full(len(ix), 20)

            def score(self, day, ix=None, parts=False):
                ix = self.ids() if ix is None else ix
                cdn = self.cdn[ix]
                score = 400 + work_points(cdn, self.sp[ix])
                if day >= 10:
                    score += self.offer[ix] + self.lm_pts(ix, cdn)
                return (score, cdn) if parts else score

            def _assign_offers(self, ix):
                pass

            def _settle(self, day, ix, target):
                pass

        engine = SimpleNamespace(Pool=FakePool, NOV3=10)
        original = FakePool.score
        pool = FakePool()
        with corrected_lmi(engine):
            self.assertEqual(pool.score(9)[0], 440)
            self.assertEqual(pool.score(10)[0], 500)
            pool.cdn[0] = 3
            self.assertEqual(pool.score(10)[0], 500)
            pool.cdn[0] = 5
            self.assertEqual(pool.score(10)[0], 500)
        self.assertIs(FakePool.score, original)
        self.assertFalse(hasattr(FakePool, "lmi_challenger"))

    def test_synthetic_offers_have_full_offer_values(self):
        class FakePool:
            score = lambda self, *args, **kwargs: None
            _assign_offers = lambda self, ix: None
            _settle = lambda self, *args, **kwargs: None

            def __init__(self):
                self.rng = np.random.default_rng(7)
                self.p = {"offer_cec": 1.0, "offer_mode_ab": "listed", "offer_abroad_listed": 1.0}
                self.incan = np.array([True, True, False, False])
                self.noc = np.array([0, 0, 1, 2])
                self.tier = np.array([0, 40, 0])
                self.offer = np.zeros(4, dtype=int)

        engine = SimpleNamespace(Pool=FakePool, NOV3=10, AT={50: .35, 70: .55, 100: .10})
        pool = FakePool()
        with corrected_lmi(engine):
            pool._assign_offers(np.arange(4))
        self.assertTrue(set(pool.offer[:2]).issubset({50, 70, 100}))
        self.assertEqual(list(pool.offer[2:]), [70, 0])


if __name__ == "__main__":
    unittest.main()
