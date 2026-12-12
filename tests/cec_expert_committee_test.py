import copy
import unittest
from datetime import date

from work.model_lab.cec_expert_committee import evaluate


def fixtures():
    pool, meeting, published = [], [], {}
    for i in range(1, 10):
        target = f"2026-01-{i + 10:02d}"
        snap = f"2026-01-{i:02d}"
        published[date.fromisoformat(snap)] = date(2026, 1, i + 1)
        pool.append({"date": target, "type": "CEC", "itas": 1000, "prev_size": 900,
                     "actual": 500 + i, "snapshot": snap, "pool_blind": 501 + i})
        meeting.append({"date": target, "type": "CEC", "round": str(i), "actual_size": 1000,
                        "assumed_size": 900, "actual_cutoff": 500 + i,
                        "experts": {"last": 498 + i, "median4": 497 + i, "flow": None, "level": None},
                        "committee": 498 + i})
    return {"rows": pool}, {"predictions": meeting}, published


class CECExpertCommitteeTests(unittest.TestCase):
    def test_pool_and_history_share_earlier_errors_only(self):
        pool, meeting, published = fixtures()
        original = evaluate(pool, meeting, published)
        changed_pool, changed_meeting = copy.deepcopy(pool), copy.deepcopy(meeting)
        changed_pool["rows"][6]["actual"] += 30
        changed_meeting["predictions"][6]["actual_cutoff"] += 30
        changed = evaluate(changed_pool, changed_meeting, published)
        for field in ("weights", "committee"):
            self.assertEqual(original["predictions"][6][field], changed["predictions"][6][field])
        self.assertIn("pool", original["predictions"][5]["weights"])

    def test_snapshot_published_on_target_date_is_rejected(self):
        pool, meeting, published = fixtures()
        published[date(2026, 1, 1)] = date(2026, 1, 11)
        with self.assertRaisesRegex(ValueError, "not recorded before"):
            evaluate(pool, meeting, published)

    def test_mismatched_target_size_is_rejected(self):
        pool, meeting, published = fixtures()
        pool["rows"][0]["prev_size"] = 1000
        with self.assertRaisesRegex(ValueError, "assumed sizes differ"):
            evaluate(pool, meeting, published)


if __name__ == "__main__":
    unittest.main()
