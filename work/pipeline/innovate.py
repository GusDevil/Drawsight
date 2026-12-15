"""Weekly method search ("innovation"): generate methods and compare them retrospectively against the method in use.
Generated families (each one's settings are chosen ONLY from rounds before the round it forecasts = nested walk-forward, so no method is
tuned on the data it is scored on, although the base forecasts may be reconstructed and use actual draw sizes):
  blend(a, b)        weighted average of two existing methods; weight 0..1 chosen on earlier rounds
  bias_fix(a)        method a minus its average miss on earlier rounds
  recency(k)         mean of the last k cutoffs of the same type; k (2..6) chosen on earlier rounds
  median_all         median of every available method's call
A generated method is flagged only if it beats the method in use in EVERY year by 5% or more, on the same rounds. A flag is
informational: automatic method switching is paused pending frozen pre-draw paired evidence. Reads pipeline/category_tests.json rows. Writes pipeline/innovate.json.
Usage: python3 innovate.py"""
import json, os, itertools, math, numpy as np, pandas as pd
P = os.path.dirname(os.path.abspath(__file__))
CT = json.load(open(f'{P}/category_tests.json'))
_REG = json.load(open(f'{P}/category_methods.json'))
IN_USE = {t: _REG.get(t) or d for t, d in {'CEC': 'simulation', 'French': 'avg_sim_ens', 'Healthcare': 'avg_sim_ens', 'PNP': 'mean_last3'}.items()}
from generated_methods import BASE, MIN_PRIOR, nested, mae, gen_methods, names, nested_pairs
out = dict(at=pd.Timestamp.now().strftime('%Y-%m-%dT%H:%M'), types={}, flags=[])
for tp, use in IN_USE.items():
    x = CT['types'].get(tp)
    if not x: continue
    rows = sorted(x['rows'], key=lambda r: (r['date'], r['round']))
    M = gen_methods(tp, rows)
    if use in names():
        gen_in_use = {r['round']: p for r, p in nested_pairs(rows, use)}
        base_pairs = [(r, gen_in_use.get(r['round'])) for r in rows]
    else:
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
