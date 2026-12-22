"""Virtual forward test: run the method selector through every IRCC round since 2015 as if the machine had been live all along.
At each round the type's current method makes the call (scored against IRCC), then the selector looks only at rounds already
held and switches if a challenger passes the strict bar (8 paired rounds, 2 years, 10%/15% gain in every year, luck test).
Methods before 2025 are the history-only rules and the generated methods built from them; the simulation and the statistical
ensemble join where their calls exist (category_tests.json, from Apr 2025). Usage: python3 virtual_forward.py"""
import json, math, os, sys
import numpy as np
import pandas as pd

W = os.environ.get('EE_WORK', '/home/claude/work')
sys.path.insert(0, f'{W}/pipeline')
import generated_methods as GM
import method_selector as MS

SLOPE = -15.658
START = {'PNP': 'mean_last3'}   # each type starts on the size-moved last cutoff, PNP on its mean of the last 3 (the site's choices)


def history_rows(rounds, later):
    """One row per round with the history-only methods (same definitions as category_tests.py) and any later model calls."""
    rows = []
    for tp, g in rounds.groupby('type'):
        g = g.sort_values(['date', 'round']).reset_index(drop=True)
        for i, r in g.iterrows():
            c = dict(round=int(r['round']), date=str(r['date'].date()), type=tp, size=int(r.itas), actual=int(r.crs))
            prev = g.iloc[:i]
            if len(prev):
                c['repeat_last'] = float(prev.crs.iloc[-1])
                c['last_size_adj'] = float(prev.crs.iloc[-1] + SLOPE * math.log(r.itas / max(1, prev.itas.iloc[-1])))
            if len(prev) >= 3: c['mean_last3'] = float(prev.crs.tail(3).mean())
            if len(prev) >= 4: c['median_last4'] = float(prev.crs.tail(4).median())
            c.update({k: v for k, v in later.get(int(r['round']), {}).items() if k in ('simulation', 'ensemble', 'avg_sim_ens')})
            rows.append(c)
    return rows


def run_selector(rows, start='last_size_adj', methods=None):
    """rows of one type in time order. Returns per-round (date, method used, error) and the switches made."""
    rows = [dict(r) for r in rows]
    for name in GM.names():
        for r, p in GM.nested_pairs(rows, name):
            r[name] = float(p)
    methods = methods or [m for m in ('repeat_last', 'mean_last3', 'median_last4', 'last_size_adj', 'simulation', 'ensemble', 'avg_sim_ens')] + GM.names()
    current, used, switches = start, [], []
    for i, r in enumerate(rows):
        call = r.get(current, r.get('last_size_adj', r.get('repeat_last')))
        if call is not None:
            used.append((r['date'], current if current in r else 'fallback', call - r['actual']))
        past = MS._unambiguous(rows[:i + 1])
        best = None
        for m in methods:
            if m == current: continue
            paired = MS._clean(past, 'actual', current, m)
            if MS.passes_bar(paired, current, m) and (best is None or MS._mae(paired, m) < best[0]):
                best = (MS._mae(paired, m), m)
        if best:
            switches.append((r['date'], current, best[1])); current = best[1]
    return used, switches


if __name__ == '__main__':
    rounds = pd.read_csv(f'{W}/ee_model/data/ircc_rounds.csv', parse_dates=['date'])
    ct = json.load(open(f'{W}/pipeline/category_tests.json'))
    later = {r['round']: r for v in ct['types'].values() for r in v.get('rows', [])}
    rows = history_rows(rounds, later)
    out = {}
    for tp in sorted({r['type'] for r in rows}):
        rs = sorted([r for r in rows if r['type'] == tp], key=lambda r: (r['date'], r['round']))
        if len(rs) < 10: continue
        start = START.get(tp, 'last_size_adj')
        used, switches = run_selector(rs, start)
        fixed, _ = run_selector(rs, start, methods=[start])
        e = lambda u: round(float(np.mean([abs(x) for *_, x in u])), 2) if u else None
        out[tp] = dict(rounds=len(rs), selector_mae=e(used), never_switch_mae=e(fixed), switches=switches,
                       last_2_years=dict(selector=e([u for u in used if u[0] >= '2025-01-01']), never_switch=e([u for u in fixed if u[0] >= '2025-01-01'])))
        print(tp, out[tp])
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'virtual_forward_latest.json'), 'w'), indent=1)
