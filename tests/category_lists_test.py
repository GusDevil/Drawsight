"""Every occupation list in the simulation matches the Government of Canada's published list (data/category_lists_official.json),
converted to NOC 2011 codes with Statistics Canada's correspondence table."""
import ast, collections, csv, json, re, unittest
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "work/sandbox"


def official_sets():
    J = json.loads((D / "data/category_lists_official.json").read_text())
    fan, cont = collections.defaultdict(set), {}
    with open(D / "data/noc2016v1_3-noc2021v1_0-eng.csv", encoding="utf-8-sig") as f: rows = list(csv.reader(f))[1:]
    for r in rows:
        if len(r) > 5 and r[0].strip().isdigit() and r[3].strip().isdigit():
            fan[r[0]].add(r[3])
            m = re.match(r"\d{4} continues as (\d{5})", r[5])
            if m: cont[r[0]] = m.group(1)
    out = {}
    for name, L in J["lists"].items():
        codes = set(L["noc2021"].split())
        def on(o):
            if o in cont: return cont[o] in codes
            k, n = len(fan[o] & codes), len(fan[o])
            return 2 * k > n or (2 * k == n and o in J["ties_in"])
        out[name] = {o for o in fan if fan[o] & codes and on(o)}
    return out


def tables_sets():
    env = {}
    for node in ast.parse((D / "src/tables.py").read_text()).body:   # set literals and set expressions only; tables.py reads local files when run
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id.isupper():
            try: env[node.targets[0].id] = eval(compile(ast.Expression(node.value), "tables", "eval"), {"set": set}, env)
            except Exception: pass
    return env


class CategoryListsTest(unittest.TestCase):
    def test_every_list_matches_the_official_list(self):
        want, have = official_sets(), tables_sets()
        self.assertEqual(len(want), 17)
        for name, codes in want.items():
            with self.subTest(name=name):
                self.assertEqual(have[name], codes)

    def test_continuation_rule_reads_the_statcan_notes(self):
        want = official_sets()
        self.assertIn("8252", want["AGRI_2023"]); self.assertNotIn("8252", want["TRANSPORT_2023"])   # continues as 82030
        self.assertIn("2171", want["STEM_2023"]); self.assertNotIn("2171", want["STEM_2025"])        # continues as 21222
        self.assertNotIn("7252", want["TRADES_2025"]); self.assertIn("7253", want["TRADES_2025"])    # 72301 steamfitters off, 72302 gas fitters on


if __name__ == "__main__":
    unittest.main()
