import copy
import csv
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from work.model_lab.collaborative_walk_forward import evaluate, load_snapshots, pool_signal
from work.model_lab.rebuild_pool_walkforward import BANDS


def fixtures():
    start = date(2025, 1, 1)
    rounds = [
        {"round": f"{i}-{kind}", "date": start + timedelta(days=7 * i), "type": kind,
         "size": 500 + i * 40, "cutoff": 500 + (i % 5)}
        for i in range(18) for kind in ("CEC", "French")
    ]
    snapshots = [
        {"asof": start + timedelta(days=7 * i),
         "first_associated_round": start + timedelta(days=7 * i + 1),
         "bands": tuple(1000 + (i * 50 if band == 13 else 0) for band in range(len(BANDS)))}
        for i in range(18)
    ]
    return rounds, snapshots


class CollaborativeWalkForwardTests(unittest.TestCase):
    def test_outcomes_on_or_after_target_day_cannot_change_predictions(self):
        rounds, snapshots = fixtures()
        original, _ = evaluate(rounds, snapshots)
        target = rounds[24]["date"]
        changed = copy.deepcopy(rounds)
        for row in changed:
            if row["date"] >= target:
                row["size"] += 20000
                row["cutoff"] += 300
        revised, _ = evaluate(changed, snapshots)
        for a, b in zip(original, revised):
            if a["date"] == target.isoformat():
                for key in ("size_experts", "shared_size", "size_method", "pool_signal",
                            "pool_training_count", "cutoff_experts", "weights", "cutoff"):
                    self.assertEqual(a[key], b[key])
                self.assertIsNotNone(a["cutoff_experts"]["shared_pool"]["pool_band"])

    def test_snapshot_associated_on_target_date_is_not_used(self):
        _, snapshots = fixtures()
        day = snapshots[5]["first_associated_round"]
        result = pool_signal(snapshots, day, 510)
        self.assertEqual(result["latest_asof"], snapshots[4]["asof"].isoformat())
        self.assertLess(result["latest_first_associated_round"], day.isoformat())
        self.assertIsNone(pool_signal(snapshots, snapshots[1]["first_associated_round"], 510))

    def test_only_earlier_comparisons_train_pool_and_size(self):
        rounds, snapshots = fixtures()
        predictions, excluded = evaluate(rounds, snapshots)
        self.assertEqual(len(excluded), 2)
        rows = [r for r in predictions if r["type"] == "CEC"]
        self.assertEqual(rows[0]["size_selection_history"], 0)
        self.assertIsNone(rows[0]["cutoff_experts"]["shared_pool"]["pool_band"])
        self.assertGreaterEqual(rows[-1]["pool_training_count"], 5)
        self.assertIn("pool_band", rows[-1]["weights"]["shared_pool"])
        self.assertEqual(rows[-1]["size_experts"]["last"], rounds[-4]["size"])

    def test_conflicting_first_associated_snapshot_values_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "rounds.csv"
            fields = ["date", "round", "asof", "dd18"] + [b[3] for b in BANDS]
            row = {field: "1" for field in fields}
            row.update(date="2025-01-03", **{"round": "1"}, asof="2025-01-01", dd18="15")
            other = dict(row, **{"round": "2", "dd17": "2", "dd18": "16"})
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                writer.writerows([row, other])
            with self.assertRaisesRegex(ValueError, "Conflicting snapshot"):
                load_snapshots(path)

    def test_cec_pool_expert_requires_matching_outcome_and_earlier_snapshot(self):
        rounds, snapshots = fixtures()
        row = rounds[24]
        cec = {"itas": row["size"], "actual": row["cutoff"], "prev_size": rounds[22]["size"],
               "snapshot": snapshots[10]["asof"].isoformat(), "pool_blind": 505}
        report = {row["date"].isoformat(): cec}
        predictions, _ = evaluate(rounds, snapshots, report)
        day = [r for r in predictions if r["date"] == row["date"].isoformat()]
        by_type = {r["type"]: r for r in day}
        self.assertEqual(by_type["CEC"]["cutoff_experts"]["shared_all"]["cec_pool"], 505)
        self.assertIsNone(by_type["French"]["cutoff_experts"]["shared_all"]["cec_pool"])
        changed = copy.deepcopy(report)
        changed[row["date"].isoformat()]["prev_size"] += 1
        with self.assertRaisesRegex(ValueError, "do not match"):
            evaluate(rounds, snapshots, changed)
        late = copy.deepcopy(snapshots)
        late[10]["first_associated_round"] = row["date"]
        with self.assertRaisesRegex(ValueError, "earlier round"):
            evaluate(rounds, late, report)


if __name__ == "__main__":
    unittest.main()
