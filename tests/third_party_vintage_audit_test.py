import unittest
from datetime import date, datetime, timezone

from work.model_lab.third_party_vintage_audit import choose_version, evaluate


class ThirdPartyVintageAuditTests(unittest.TestCase):
    def test_selects_latest_strictly_before_target_and_rejects_ties(self):
        early = datetime(2026, 1, 2, 23, 59, tzinfo=timezone.utc)
        same_day = datetime(2026, 1, 3, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(choose_version([(early, "a"), (same_day, "b")], "2026-01-03"), (early, "a"))
        self.assertIsNone(choose_version([(early, "a"), (early, "b")], "2026-01-03"))
        self.assertIsNone(choose_version([(same_day, "b")], "2026-01-03"))

    def test_compares_latest_version_without_treating_it_as_official(self):
        history = [(datetime(2026, 1, 2, 12, tzinfo=timezone.utc), "early"),
                   (datetime(2026, 1, 3, 12, tzinfo=timezone.utc), "late")]
        local = [{"asof": date(2026, 1, 1), "bands": (10, 20)}]
        predictions = [
            {"target_asof": "2026-01-03", "input_asof": "2026-01-01", "previous_input_asof": None},
            {"target_asof": "2026-01-04", "input_asof": "2026-01-01", "previous_input_asof": None},
        ]
        def load(sha):
            return {"snapshots": {"2026-01-01": (10, 20) if sha == "early" else (11, 19)},
                    "blob_git_sha": sha, "blob_sha256": sha, "invalid_feed_rows": 0}
        results, count = evaluate(predictions, local, history, load)
        self.assertEqual(count, 2)
        self.assertTrue(results[0]["all_inputs_match"])
        self.assertEqual(results[1]["inputs"][0]["status"], "different")
        self.assertFalse(results[1]["all_inputs_match"])


if __name__ == "__main__":
    unittest.main()
