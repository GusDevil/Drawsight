import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "work/pipeline"))
from category_replay import load_challengers  # noqa: E402


class ChallengerReplayTest(unittest.TestCase):
    def test_only_rounds_after_registration_are_scored(self):
        config = {"registered": "2026-12-22", "seeds": [7, 11], "challengers": {"x": {}, "missing": {}}}
        with tempfile.TemporaryDirectory() as d:
            for seed, pred in ((7, 500), (11, 504)):
                rows = [{"round": 460, "date": "2026-12-16", "pred": pred}, {"round": 462, "date": "2027-01-07", "pred": pred}]
                (Path(d) / f"catbt_x_s{seed}.json").write_text(json.dumps(rows))
            calls = load_challengers(d, config)
        self.assertEqual(calls, {"x": {462: 503.0}})     # mean 502 + the standing +1; round 460 predates registration

    def test_no_config_means_no_challengers(self):
        self.assertEqual(load_challengers("/nonexistent", None), {})


if __name__ == "__main__":
    unittest.main()
