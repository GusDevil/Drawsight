"""Weekly method search ("innovation"): generate new forecasting methods and test them honestly against the method in use.
Generated families (each one's settings are chosen ONLY from rounds before the round it forecasts = nested walk-forward, so no method is
tuned on the data it is scored on):
  blend(a, b)        weighted average of two existing methods; weight 0..1 chosen on earlier rounds
  bias_fix(a)        method a minus its average miss on earlier rounds
  recency(k)         mean of the last k cutoffs of the same type; k (2..6) chosen on earlier rounds
  median_all         median of every available method's call
A generated method is flagged only if it beats the method in use in EVERY year by 5% or more, on the same rounds. Nothing is adopted
automatically: a flag opens an issue for review. Reads pipeline/category_tests.json rows. Writes pipeline/innovate.json.
Usage: python3 innovate.py"""
import json, os, itertools, math, numpy as np, pandas as pd
P = os.path.dirname(os.path.abspath(__file__))
CT = json.load(open(f'{P}/category_tests.json'))
IN_USE = {'CEC': 'simulation', 'French': 'avg_sim_ens', 'Healthcare': 'avg_sim_ens', 'PNP': 'mean_last3'}
BASE = ['simulation', 'ensemble', 'last_size_adj', 'mean_last3', 'repeat_last']
MIN_PRIOR = 3
def nested(rows, make_pred):
    """rows in time order; make_pred(prior_rows, row) -> forecast or None. Returns list of (row, pred)."""
    out = []
    for i, r in enumerate(rows):
        p = make_pred(rows[:i], r)
        if p is not None: out.append((r, p))
    return out
def mae(pairs): return float(np.mean([abs(p - r['actual']) for r, p in pairs])) if pairs else None
def gen_methods(tp, rows):
    M = {}
    for a, b in itertools.combinations(BASE, 2):
        def mk(prior, r, a=a, b=b):
            if a not in r or b not in r: return None
            pr = [x for x in prior if a in x and b in x]
            if len(pr) < MIN_PRIOR: return None
            best = min((w / 10 for w in range(11)), key=lambda w: np.mean([abs(w * x[a] + (1 - w) * x[b] - x['actual']) for x in pr]))
            return best * r[a] + (1 - best) * r[b]
        M[f'blend({a}, {b})'] = mk
    for a in BASE:
        def mk(prior, r, a=a):
            if a not in r: return None
            pr = [x for x in prior if a in x]
            if len(pr) < MIN_PRIOR: return None
            return r[a] - np.mean([x[a] - x['actual'] for x in pr])
        M[f'bias_fix({a})'] = mk
    def rec(prior, r):
        hist = [x['actual'] for x in prior]
        if len(hist) < 8: return None
        def wf_k(k):
            errs = [abs(np.mean(hist[j - k:j]) - hist[j]) for j in range(k, len(hist))]
            return np.mean(errs) if errs else 1e9
        k = min(range(2, 7), key=wf_k)
        return float(np.mean(hist[-k:]))
    M['recency(k chosen on earlier rounds)'] = rec
    def med(prior, r):
        v = [r[a] for a in BASE if a in r]
        return float(np.median(v)) if len(v) >= 3 else None
    M['median_all'] = med
    return M
out = dict(at=pd.Timestamp.now().strftime('%Y-%m-%dT%H:%M'), types={}, flags=[])
for tp, use in IN_USE.items():
    x = CT['types'].get(tp)
    if not x: continue
    rows = sorted(x['rows'], key=lambda r: (r['date'], r['round']))
    M = gen_methods(tp, rows)
    base_pairs = [(r, r[use] if use in r else (None)) for r in rows]
    base = {r['round']: p for r, p in base_pairs if p is not None}
    res = {}
    for name, mk in M.items():
        pairs = nested(rows, mk)
        common = [(r, p) for r, p in pairs if r['round'] in base]
        if len(common) < 6: continue
        yrs = sorted({r['date'][:4] for r, _ in common})
        by_year = {y: (mae([(r, p) for r, p in common if r['date'][:4] == y]), mae([(r, base[r['round']]) for r, _ in common if r['date'][:4] == y])) for y in yrs}
        res[name] = dict(n=len(common), mae=round(mae(common), 2), in_use_mae=round(mae([(r, base[r['round']]) for r, _ in common]), 2),
                         by_year={y: [round(a, 2), round(b, 2)] for y, (a, b) in by_year.items()})
        if len(yrs) >= 2 and all(a <= b * 0.95 for a, b in by_year.values()) and res[name]['mae'] <= res[name]['in_use_mae'] * 0.95:
            out['flags'].append(f'{tp}: new method "{name}" beats the method in use ("{use}") in every year (average miss {res[name]["mae"]} vs {res[name]["in_use_mae"]} on {len(common)} rounds, nested walk-forward)')
    best = sorted(res.items(), key=lambda kv: kv[1]['mae'])[:5]
    out['types'][tp] = dict(in_use=use, tried=len(M), tested=len(res), best=[dict(name=k, **v) for k, v in best])
json.dump(out, open(f'{P}/innovate.json', 'w'), indent=1)
for tp, v in out['types'].items():
    print(tp, 'in use:', v['in_use'], '| tried', v['tried'], '| best generated:', [(b['name'], b['mae'], b['in_use_mae'], b['by_year']) for b in v['best'][:3]])
print('FLAGS:', out['flags'] if out['flags'] else 'none: no generated method beats the methods in use in every year')
