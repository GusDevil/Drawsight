import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "work/model_lab"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "work/pipeline"))
from virtual_forward import run_selector  # noqa: E402


def rows(n, inc, cha):
    return [{"round": i + 1, "date": f"{2025 + (i >= n // 2)}-{1 + i % 12:02d}-{1 + i:02d}", "actual": 500,
             "last_size_adj": 500 + inc[i % len(inc)], "simulation": 500 + cha[i % len(cha)]} for i in range(n)]


class VirtualForwardTest(unittest.TestCase):
    def test_switches_only_once_the_evidence_is_there(self):
        used, switches = run_selector(rows(16, [20, -18, 22], [2, -1, 3]), methods=["last_size_adj", "simulation"])
        self.assertEqual([s[2] for s in switches], ["simulation"])
        first = next(i for i, u in enumerate(used) if u[1] == "simulation")
        self.assertGreaterEqual(first, 8)                    # never before 8 rounds of paired evidence exist

    def test_no_switch_between_equals(self):
        _, switches = run_selector(rows(16, [5, -5], [5, -5]), methods=["last_size_adj", "simulation"])
        self.assertEqual(switches, [])


if __name__ == "__main__":
    unittest.main()
