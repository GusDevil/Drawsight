import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'work', 'pipeline'))
import method_selector as ms

ROOT = Path(__file__).resolve().parents[1]


def rows(n, inc_err, cha_err, start=1):
    out = []
    for i in range(n):
        month = 1 + i * 11 // max(n - 1, 1)
        year = 2025 + (i >= n // 2)
        out.append({'round': start + i, 'date': f'{year}-{month:02d}-{i + 1:02d}', 'actual': 500,
                    'mean_last3': 500 + inc_err, 'last_size_adj': 500 + cha_err})
    return out


def tests_for(r):
    return {'types': {'PNP': {'rows': r}}}


class SelectorTest(unittest.TestCase):
    def test_isolated_cli_imports_generated_methods_from_its_own_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            pipeline = Path(temp)
            for name in ("method_selector.py", "generated_methods.py"):
                shutil.copy(ROOT / "work" / "pipeline" / name, pipeline / name)
            (pipeline / "category_tests.json").write_text(json.dumps({"types": {}}), encoding="utf-8")
            (pipeline / "category_methods.json").write_text("{}", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-I", str(pipeline / "method_selector.py")],
                cwd=pipeline,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("METHOD SELECTOR: 0 events", result.stdout)

    def test_bar_needs_enough_clear_rounds(self):
        self.assertFalse(ms.passes_bar(rows(7, 20, 5), 'mean_last3', 'last_size_adj'))
        self.assertFalse(ms.passes_bar(rows(10, 20, 19), 'mean_last3', 'last_size_adj'))
        self.assertTrue(ms.passes_bar(rows(10, 20, 5), 'mean_last3', 'last_size_adj'))

    def test_reconstructed_trial_never_promotes_or_rolls_back(self):
        methods = {'PNP': 'mean_last3', 'CEC': 'simulation'}
        r = rows(10, 20, 5)
        m, st, ev = ms.evaluate(tests_for(r), methods, {}, 't')
        self.assertEqual(m['PNP'], 'mean_last3')
        self.assertEqual([e['kind'] for e in ev], ['candidate'])
        r += rows(3, 20, 5, start=11)
        r = [dict(x, date=f'2026-12-{i + 1:02d}') if x['round'] > 10 else x for i, x in enumerate(r)]
        m, st, ev = ms.evaluate(tests_for(r), m, st, 't')
        self.assertEqual(m['PNP'], 'mean_last3')
        self.assertEqual(ev, [])
        self.assertEqual(methods['PNP'], 'mean_last3')
        st['types']['PNP']['probation'] = {'method': 'last_size_adj', 'previous': 'mean_last3', 'since_round': 10}
        probation = dict(st['types']['PNP']['probation'])
        worse = [dict(x, round=100 + i, date=f'2027-01-{i + 1:02d}', last_size_adj=540, mean_last3=505) for i, x in enumerate(rows(3, 0, 0))]
        m, st, ev = ms.evaluate(tests_for(r + worse), {'PNP': 'last_size_adj'}, st, 't')
        self.assertEqual(m['PNP'], 'last_size_adj')
        self.assertEqual(ev, [])
        self.assertEqual(st['types']['PNP']['probation'], probation)

    def test_size_gap_equation_can_only_become_a_pnp_candidate(self):
        # a clear pass makes it a candidate (Dec 23 2026: switching is paused); the published method stays
        r = [dict(x, size_gap_eq=x['last_size_adj'], last_size_adj=520) for x in rows(10, 20, 5)]
        self.assertEqual(ms._gain('size_gap_eq'), ms.MIN_GAIN)   # pre-registered as one equation, not a searched family
        m, st, ev = ms.evaluate(tests_for(r), {'PNP': 'mean_last3'}, {}, 't')
        self.assertEqual(m, {'PNP': 'mean_last3'})
        self.assertEqual([e['kind'] for e in ev], ['candidate'])
        self.assertEqual(st['types']['PNP']['candidate']['method'], 'size_gap_eq')
        self.assertIn('No automatic switch', ev[0]['text'])

    def test_combinations_are_routable_only_in_their_own_category(self):
        for t, routed in ms.ROUTABLE_BY_TYPE.items():
            self.assertEqual('combo_pnp' in routed and 'combo_pnp_guard' in routed, t == 'PNP')
            self.assertEqual('combo_hc' in routed, t == 'Healthcare')
        self.assertEqual(ms._gain('combo_pnp'), ms.MIN_GAIN)   # pre-registered, not a searched family

    def test_a_clear_combination_pass_only_makes_a_candidate(self):
        r = [dict(x, combo_pnp=x['last_size_adj'], last_size_adj=520) for x in rows(10, 20, 5)]
        m, st, ev = ms.evaluate(tests_for(r), {'PNP': 'mean_last3'}, {}, 't')
        self.assertEqual(m, {'PNP': 'mean_last3'})
        self.assertEqual(st['types']['PNP']['candidate']['method'], 'combo_pnp')

    def test_unrouted_categories_untouched(self):
        m, _, ev = ms.evaluate({'types': {'Healthcare': {'rows': rows(10, 20, 5)}}}, {'Healthcare': 'avg_sim_ens'}, {}, 't')
        self.assertEqual(m, {'Healthcare': 'avg_sim_ens'})
        self.assertEqual(ev, [])

    def test_generated_method_must_clear_the_higher_bar(self):
        base = rows(12, 20, 20)
        r = [dict(x, simulation=520, ensemble=520, last_size_adj=520, repeat_last=520, **{'median_all': 505}) for x in base]
        self.assertGreater(ms.GENERATED_GAIN, ms.MIN_GAIN)
        self.assertEqual(ms._gain('median_all'), ms.GENERATED_GAIN)
        self.assertEqual(ms._gain('ensemble'), ms.MIN_GAIN)
        self.assertTrue(ms.passes_bar(r, 'simulation', 'median_all'))
        close = [dict(x, median_all=519) for x in r]
        self.assertFalse(ms.passes_bar(close, 'simulation', 'median_all'))

    def test_an_erratic_gain_is_not_enough(self):
        # misses alternate 0 and 33 against a steady 20: 17.5% better on average and in each year, but too erratic to trust
        r = [dict(x, last_size_adj=500 + (0 if i % 2 == 0 else 33)) for i, x in enumerate(rows(12, 20, 20))]
        self.assertGreater(ms.dm_pvalue(r, 'mean_last3', 'last_size_adj'), ms.MAX_P)
        self.assertFalse(ms.passes_bar(r, 'mean_last3', 'last_size_adj'))

    def test_model_based_categories_can_be_candidates(self):
        r = [dict(x, simulation=x['mean_last3'], ensemble=x['last_size_adj']) for x in rows(10, 20, 5)]
        m, st, ev = ms.evaluate({'types': {'CEC': {'rows': r}}}, {'CEC': 'simulation'}, {}, 't')
        self.assertEqual([e['kind'] for e in ev], ['candidate'])
        self.assertEqual(st['types']['CEC']['candidate']['method'], 'ensemble')


if __name__ == '__main__':
    unittest.main()
