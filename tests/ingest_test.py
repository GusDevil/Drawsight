"""Dec 23 2026 data audit: IRCC rounds with zero or wrong bands, letter-suffixed draw numbers, and past-dated runs that must not see later
rounds or week calls, or overwrite the live forecasts."""
import contextlib
import io
import json
import math
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
LIVE = WORK / "ee_model/live"
NAME = "Canadian Experience Class"


def line(number, date="2026-12-30", bands=None, asof="2026-12-28"):
    # a consistent table: 451-600 = 5 x 10, 401-450 = 5 x 20, total = 5 + 6 + 50 + 100 + 7 + 8 + 9 = 185
    b = bands or [5, 6, 50, 10, 10, 10, 10, 10, 100, 20, 20, 20, 20, 20, 7, 8, 9, 185]
    return "|".join([str(number), date, NAME, "1000", "500", asof] + [str(x) for x in b])


class IngestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        for rel in ("ee_model/data/ircc_rounds.csv", "hist/ee_rounds_all.csv", "ee_model/data/ircc_typos.json"):
            (self.base / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(WORK / rel, self.base / rel)

    def ingest(self, *lines):
        rounds = self.base / "new.txt"
        rounds.write_text("\n".join(lines) + "\n")
        result = subprocess.run([sys.executable, str(LIVE / "ingest.py"), str(rounds)], env={**os.environ, "EE_BASE": str(self.base)},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return (result.stdout, pd.read_csv(self.base / "ee_model/data/ircc_rounds.csv", parse_dates=["asof"]),
                pd.read_csv(self.base / "hist/ee_rounds_all.csv", dtype={"round": str}))

    def test_zero_band_round_is_kept_without_a_snapshot(self):
        out, rounds, _ = self.ingest(line(9001, bands=[0] * 18))
        self.assertNotIn("WARNING", out)
        row = rounds[rounds["round"] == 9001].iloc[0]
        self.assertTrue(pd.isna(row["asof"]))          # never the latest pool table
        self.assertEqual(row["dd18"], 0)
        self.assertEqual(row["crs"], 500)              # the round itself still counts

    def test_sum_error_warns_unless_review_listed_it_with_that_value(self):
        bad = [5, 6, 230, 10, 10, 10, 10, 10, 100, 20, 20, 20, 20, 20, 7, 8, 9, 365]   # 451-600 total 230 vs sub-bands 50
        out, _, _ = self.ingest(line(9002, bands=bad))
        self.assertIn("WARNING", out)
        typos = json.loads((self.base / "ee_model/data/ircc_typos.json").read_text())
        typos["9003"] = {"chk_451": 180.0}
        (self.base / "ee_model/data/ircc_typos.json").write_text(json.dumps(typos))
        out, rounds, _ = self.ingest(line(9003, bands=bad))
        self.assertNotIn("WARNING", out)
        self.assertEqual(rounds[rounds["round"] == 9003].iloc[0]["dd3"], 230)   # kept as IRCC published it
        typos["9004"] = {"chk_451": 1.0}
        (self.base / "ee_model/data/ircc_typos.json").write_text(json.dumps(typos))
        out, _, _ = self.ingest(line(9004, bands=bad))
        self.assertIn("WARNING", out)                  # a different error than the one reviewed

    def test_missing_band_fails_the_sum_check(self):
        b = [5, 6, 50, 10, 10, 10, 10, "", 100, 20, 20, 20, 20, 20, 7, 8, 9, 185]
        out, _, _ = self.ingest(line(9005, bands=b))
        self.assertIn("WARNING", out)

    def test_a_later_b_round_is_added_beside_its_a_round(self):
        self.ingest(line("9006a"))
        out, rounds, hist = self.ingest(line("9006b", date="2026-12-31"), line("9006a"))
        self.assertIn("NEW ROUND #9006", out)
        self.assertEqual(int((rounds["round"] == 9006).sum()), 2)
        self.assertEqual(sorted(hist[hist["rnum"] == 9006]["round"]), ["9006a", "9006b"])
        out, rounds, _ = self.ingest(line("9006b"))
        self.assertIn("NO NEW ROUNDS", out)
        self.assertEqual(int((rounds["round"] == 9006).sum()), 2)


class FetchDrawNumberTests(unittest.TestCase):
    def test_feed_b_round_is_new_when_only_its_a_round_is_known(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            for rel in ("ee_model/data/ircc_rounds.csv", "hist/ee_rounds_all.csv"):
                (work / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(WORK / rel, work / rel)
            hist = pd.read_csv(work / "hist/ee_rounds_all.csv", dtype={"round": str})
            row = hist.iloc[-1].copy(); row["round"], row["rnum"] = "9007a", 9007
            pd.concat([hist, row.to_frame().T]).to_csv(work / "hist/ee_rounds_all.csv", index=False)
            feed = [{"drawNumber": n, "drawDate": "2026-12-30", "drawName": NAME} for n in ("9007a", "9007b", "91a", "91b", "90")]
            feed += [{"drawNumber": str(n)} for n in range(1000, 1101)]
            response = mock.MagicMock()
            response.__enter__.return_value.geturl.return_value = "https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json"
            response.__enter__.return_value.read.return_value = json.dumps({"rounds": feed}).encode()
            with mock.patch.dict(os.environ, {"EE_WORK": str(work), "IRCC_EVIDENCE_DIR": ""}), \
                 mock.patch.object(sys, "argv", ["fetch_ircc.py", str(work / "out.txt")]), \
                 mock.patch("urllib.request.urlopen", return_value=response), contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(str(WORK / "pipeline/fetch_ircc.py"), run_name="__main__")
            numbers = [x.split("|")[0] for x in (work / "out.txt").read_text().splitlines()]
            self.assertIn("9007b", numbers)
            self.assertNotIn("9007a", numbers)
            self.assertFalse({"91a", "91b", "90"} & set(numbers))


class PastDatedRunTests(unittest.TestCase):
    def base(self, temp, live_files=("config.json",)):
        base = Path(temp)
        (base / "ee_model/live").mkdir(parents=True)
        (base / "ee_model/data").mkdir(parents=True)
        for name in live_files:
            if (LIVE / name).exists(): shutil.copy(LIVE / name, base / "ee_model/live" / name)
        shutil.copy(WORK / "ee_model/data/ircc_rounds.csv", base / "ee_model/data")
        return base

    def run_script(self, script, base, asof):
        result = subprocess.run([sys.executable, str(LIVE / script), asof, "--nolog"], env={**os.environ, "EE_BASE": str(base)},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout[result.stdout.index("{"):])

    def test_week_call_does_not_see_rounds_after_its_date(self):
        with tempfile.TemporaryDirectory() as temp:
            base = self.base(temp)
            before = self.run_script("week_call.py", base, "2026-12-02")
            rounds = pd.read_csv(base / "ee_model/data/ircc_rounds.csv")
            extra = rounds.iloc[-1].copy(); extra["round"], extra["date"], extra["type"] = 9008, "2026-12-03", "Healthcare"
            pd.concat([rounds, extra.to_frame().T]).to_csv(base / "ee_model/data/ircc_rounds.csv", index=False)
            self.assertEqual(self.run_script("week_call.py", base, "2026-12-02"), before)

    def test_healthcare_model_does_not_use_week_calls_made_after_its_date(self):
        with tempfile.TemporaryDirectory() as temp:
            base = self.base(temp, ("config.json", "hc_rule_effect.json", "calibration.json", "forecast_history.jsonl"))
            before = self.run_script("hc_model.py", base, "2026-12-02")
            late = [dict(type="weekcall", made_at="2026-12-05T10:00", week_start=w, probs={"Healthcare": 0.99}) for w in ("2026-12-07", "2026-12-21")]
            with open(base / "ee_model/live/forecast_history.jsonl", "a") as f:
                f.write("".join(json.dumps(x) + "\n" for x in late))
            (base / "ee_model/live/weekcall_latest.json").write_text(json.dumps(dict(as_of="2026-12-20", week_start="2026-12-21", probs={"Healthcare": 0.99})))
            after = self.run_script("hc_model.py", base, "2026-12-02")
            self.assertEqual(after["next_healthcare_round"], before["next_healthcare_round"])

    def test_next_round_past_dated_run_skips_zero_tables_and_leaves_live_files(self):
        with tempfile.TemporaryDirectory() as temp:
            base = self.base(temp, ("config.json", "err90.json", "accuracy_all.csv", "forecasts_latest.json", "forecast_history.jsonl"))
            (base / "bt").symlink_to(WORK / "bt"); (base / "hist").symlink_to(WORK / "hist")
            rounds = pd.read_csv(base / "ee_model/data/ircc_rounds.csv")
            zero = rounds.iloc[-1].copy(); zero["round"], zero["date"], zero["type"], zero["asof"] = 9009, "2026-11-30", "PNP", "2026-11-29"
            for i in range(1, 19): zero[f"dd{i}"] = 0.0
            pd.concat([rounds, zero.to_frame().T]).to_csv(base / "ee_model/data/ircc_rounds.csv", index=False)
            live = {n: (base / "ee_model/live" / n).read_bytes() for n in ("forecasts_latest.json", "forecast_history.jsonl")}
            result = subprocess.run([sys.executable, str(LIVE / "next_round.py"), "2026-12-02"], env={**os.environ, "EE_BASE": str(base)},
                                    capture_output=True, text=True, timeout=600)
            self.assertEqual(result.returncode, 0, result.stderr[-2000:])
            out = json.loads(result.stdout[result.stdout.index("{"):])
            for kind in ("CEC", "French", "Healthcare"):
                self.assertTrue(all(math.isfinite(v["forecast"]) for v in out["types"][kind]["by_size"].values()), kind)
            self.assertEqual({n: (base / "ee_model/live" / n).read_bytes() for n in live}, live)


if __name__ == "__main__":
    unittest.main()
