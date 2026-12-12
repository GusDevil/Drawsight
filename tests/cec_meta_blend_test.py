import unittest

from work.model_lab.cec_meta_blend import evaluate


def rows():
    return [
        {
            "date": f"2026-01-{day:02d}",
            "type": "CEC",
            "actual": actual,
            "naive": naive,
            "pool_blind": pool,
        }
        for day, actual, naive, pool in [
            (1, 500, 500, 510),
            (2, 501, 501, 511),
            (3, 502, 502, 512),
            (4, 503, 503, 513),
            (5, 504, 504, 514),
            (6, 505, 505, 515),
        ]
    ]


class CECMetaBlendTests(unittest.TestCase):
    def test_only_scores_after_warmup_and_reports_comparable_metrics(self):
        result = evaluate(rows(), min_train=3)
        self.assertEqual(len(result["forecasts"]), 3)
        self.assertEqual(result["scored_dates"], [
            "2026-01-04", "2026-01-05", "2026-01-06",
        ])
        self.assertEqual(result["metrics"]["challenger"]["n"], 3)
        self.assertEqual(result["metrics"]["naive"]["mae"], 0)

    def test_current_and_future_outcomes_do_not_change_forecast_weights(self):
        original = rows()
        changed = rows()
        changed[3]["actual"] = 900
        changed[4]["actual"] = 901
        changed[5]["actual"] = 902
        original_result = evaluate(original, min_train=3)
        changed_result = evaluate(changed, min_train=3)
        self.assertEqual(
            [row["weight_pool"] for row in original_result["forecasts"]],
            [row["weight_pool"] for row in changed_result["forecasts"]],
        )
        self.assertEqual(
            [row["challenger"] for row in original_result["forecasts"]],
            [row["challenger"] for row in changed_result["forecasts"]],
        )

    def test_duplicate_dates_are_rejected(self):
        data = rows()
        data.append(data[0].copy())
        with self.assertRaisesRegex(ValueError, "duplicate"):
            evaluate(data)


if __name__ == "__main__":
    unittest.main()
