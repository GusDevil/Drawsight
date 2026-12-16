import copy
import hashlib
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from work.model_lab.hybrid_category_walk_forward import choose, evaluate, run, summarize
from work.model_lab.sandbox_blind_walk_forward import size_assumptions


def draws():
    return [
        {"round": str(i + 1), "date": date(2025, 1, 1) + timedelta(days=7 * i),
         "type": "CEC", "size": 1000 + i * 10, "cutoff": 500 - i}
        for i in range(20)
    ]


def sandbox_for(rows):
    assumptions = size_assumptions(rows)
    result = []
    for row in rows[1:]:
        day = row["date"].isoformat()
        prior = assumptions[(day, row["type"])]
        result.append({
            "round": int(row["round"]), "date": day, "type": row["type"],
            "actual_size": row["size"], "actual_cutoff": row["cutoff"], "sizes": prior,
            "eligible_count": 100000,
            "blind": {name: prior["last_cutoff"] - 1 for name in ("last", "median3", "mean3")},
        })
    return result


class HybridCategoryWalkForwardTests(unittest.TestCase):
    def test_selection_requires_paired_earlier_hits_and_no_worse_mae(self):
        forecasts = {"baseline": 500, "analogue": 499, "committee": 500, "hybrid": None}
        previous = [
            {"baseline": 2, "analogue": 0 if i == 0 else 2, "committee": 2, "hybrid": None}
            for i in range(5)
        ]
        self.assertEqual(choose(forecasts, previous[:4]), "baseline")
        self.assertEqual(choose(forecasts, previous), "analogue")
        previous[-1]["analogue"] = 20
        self.assertEqual(choose(forecasts, previous), "baseline")

    def test_target_and_future_outcomes_do_not_change_target_forecast(self):
        rows = draws()
        original, _ = evaluate(rows, sandbox_for(rows))
        changed = copy.deepcopy(rows)
        for row in changed[12:]:
            row["size"] += 50000
            row["cutoff"] += 300
        updated, _ = evaluate(changed, sandbox_for(changed))
        target = 11
        self.assertEqual(original[target]["forecasts"], updated[target]["forecasts"])
        self.assertEqual(original[target]["selected_method"], updated[target]["selected_method"])
        self.assertEqual(original[target]["selected"], updated[target]["selected"])

    def test_rejects_mismatched_target_and_prior_size(self):
        rows = draws()
        sandbox = sandbox_for(rows)
        sandbox[0]["actual_cutoff"] += 1
        with self.assertRaisesRegex(ValueError, "does not match history"):
            evaluate(rows, sandbox)
        sandbox = sandbox_for(rows)
        sandbox[0]["sizes"]["last_size"] += 1
        with self.assertRaisesRegex(ValueError, "prior inputs do not match history"):
            evaluate(rows, sandbox)

    def test_infeasible_sandbox_scenario_is_not_used_for_hybrid(self):
        rows = draws()
        sandbox = sandbox_for(rows)
        sandbox[-1]["eligible_count"] = sandbox[-1]["sizes"]["last_size"]
        result, _ = evaluate(rows, sandbox)
        self.assertIsNotNone(result[-1]["forecasts"]["hybrid"])
        sandbox[-1]["eligible_count"] -= 1
        result, _ = evaluate(rows, sandbox)
        self.assertIsNone(result[-1]["forecasts"]["hybrid"])
        self.assertNotEqual(result[-1]["selected_method"], "hybrid")
        del sandbox[-1]["eligible_count"]
        with self.assertRaisesRegex(ValueError, "eligible count"):
            evaluate(rows, sandbox)

    def test_summary_counts_one_point_hits(self):
        rows = [
            {"date": "2026-01-01", "type": "CEC", "actual_cutoff": 500,
             "forecasts": {"baseline": 502}, "selected_method": "analogue", "selected": 501},
            {"date": "2026-01-02", "type": "CEC", "actual_cutoff": 500,
             "forecasts": {"baseline": 500}, "selected_method": "baseline", "selected": 500},
        ]
        result = summarize(rows, "2026-01-01")["by_type"]["CEC"]
        self.assertEqual(result["n"], 2)
        self.assertEqual(result["baseline"]["within_one"], 1)
        self.assertEqual(result["selected"]["within_one"], 2)
        self.assertEqual(result["selected_methods"]["analogue"], 1)

    def test_rejects_mismatched_history_hash_and_seed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            history = root / "rounds.csv"
            history.write_text("test data", encoding="utf-8")
            report = root / "seed.json"
            report.write_text(json.dumps({"seed": 7, "rows": []}), encoding="utf-8")
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({
                "input_sha256": {"ee_model/data/ircc_rounds.csv": "wrong"}, "seeds": [7],
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "history do not match"):
                run(history, report)
            manifest.write_text(json.dumps({
                "input_sha256": {"ee_model/data/ircc_rounds.csv": hashlib.sha256(history.read_bytes()).hexdigest()},
                "seeds": [3],
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "seed is not recorded"):
                run(history, report)


if __name__ == "__main__":
    unittest.main()
