import unittest

import numpy as np

from work.recon.crs import LANG_M, LANG_S, _lang, _sp_lang


class ReconstructionLanguageTests(unittest.TestCase):
    def test_integer_lookup_matches_original_for_clipped_and_random_values(self):
        rng = np.random.default_rng(42)
        values = np.vstack((np.arange(-4, 16).reshape(-1, 4), rng.integers(-4, 16, (10000, 4))))
        clipped = np.clip(values, 0, 10)
        for table in (LANG_S, LANG_M):
            expected = np.zeros(clipped.shape)
            for key, points in table.items():
                expected[clipped == key] = points
            expected[clipped < 4] = 0
            np.testing.assert_array_equal(_lang(values, table), expected.sum(axis=1))
        expected_spouse = np.where(clipped >= 9, 5, np.where(clipped >= 7, 3, np.where(clipped >= 5, 1, 0)))
        np.testing.assert_array_equal(_sp_lang(values), expected_spouse.sum(axis=1))

    def test_fractional_values_retain_original_semantics(self):
        values = np.array([[-1.0, 4.0, 7.5, 11.0], [4.5, 5.0, 8.5, 9.0]])
        clipped = np.clip(values, 0, 10)
        expected = np.zeros(clipped.shape)
        for key, points in LANG_S.items():
            expected[clipped == key] = points
        expected[clipped < 4] = 0
        np.testing.assert_array_equal(_lang(values, LANG_S), expected.sum(axis=1))
        expected_spouse = np.where(clipped >= 9, 5, np.where(clipped >= 7, 3, np.where(clipped >= 5, 1, 0)))
        np.testing.assert_array_equal(_sp_lang(values), expected_spouse.sum(axis=1))


if __name__ == "__main__":
    unittest.main()
