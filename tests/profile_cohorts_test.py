import unittest

import numpy as np

from work.model_lab.profile_cohorts import build_class_cohorts, iter_class_cohorts


def profiles(crs):
    n = len(crs)
    return {
        "crs": np.array(crs, dtype=np.int16),
        "age": np.array([24, 28, 35][:n], dtype=np.int8),
        "edu": np.array([6, 3, 5][:n], dtype=np.int8),
        "cedu": np.array([0, 15, 30][:n], dtype=np.int8),
        "cdn": np.array([1, 0, 2][:n], dtype=np.int8),
        "frn": np.array([3, 1, 3][:n], dtype=np.int8),
        "clb": np.array([[9, 9, 9, 9], [7, 8, 7, 8], [10, 9, 10, 9]][:n], dtype=np.int8),
        "sp": np.array([False, True, False][:n]),
        "sp_edu": np.array([0, 3, 5][:n], dtype=np.int8),
        "sp_clb": np.array([[0, 0, 0, 0], [8, 8, 7, 8], [0, 0, 0, 0]][:n], dtype=np.int8),
        "sp_cdn": np.array([0, 1, 0][:n], dtype=np.int8),
        "sib": np.array([False, False, True][:n]),
        "frb": np.array([0, 0, 0][:n], dtype=np.int8),
        "fr2": np.array([0, 0, 6][:n], dtype=np.int8),
    }


class ProfileCohortsTests(unittest.TestCase):
    def test_in_canada_lmif_scenario_only_shifts_profiles_with_canadian_experience(self):
        rows = build_class_cohorts("in", profiles([500, 500]), np.array([1.0, 1.0]))
        scenarios = {row["lmif_scenario_points"] for row in rows}
        self.assertEqual(scenarios, {0, 20, 40, 70})
        expected_shifted_band = {20: "501-550", 40: "501-550", 70: "551-600"}
        for scenario, band in expected_shifted_band.items():
            shifted = [row for row in rows if row["lmif_scenario_points"] == scenario]
            self.assertTrue(any(row["score_band"] == band for row in shifted))
            self.assertTrue(any(row["score_band"] == "451-500" for row in shifted))
        self.assertAlmostEqual(
            sum(row["within_class_band_weight_share"] for row in rows if row["lmif_scenario_points"] == 0),
            1.0,
        )

    def test_abroad_profiles_do_not_receive_lmif_scenarios(self):
        rows = build_class_cohorts("ab", profiles([450, 450]), np.array([1.0, 1.0]))
        self.assertEqual({row["lmif_scenario_points"] for row in rows}, {0})

    def test_zero_weight_profiles_are_not_counted_as_supported(self):
        rows = build_class_cohorts("in", profiles([450, 450]), np.array([1.0, 0.0]))
        self.assertEqual(sum(row["template_count"] for row in rows if row["lmif_scenario_points"] == 0), 1)

    def test_chunking_preserves_group_counts_and_weights(self):
        source = profiles([350, 450, 500])
        weights = np.array([0.5, 1.0, 2.0])
        single_chunk = build_class_cohorts("in", source, weights)
        multi_chunk = [
            row
            for frame in iter_class_cohorts("in", source, weights, chunk_size=1)
            for row in frame.to_dict(orient="records")
        ]
        self.assertEqual(single_chunk, multi_chunk)

    def test_rejects_negative_weights(self):
        with self.assertRaisesRegex(ValueError, "non-negative"):
            build_class_cohorts("in", profiles([450]), np.array([-1.0]))


if __name__ == "__main__":
    unittest.main()
