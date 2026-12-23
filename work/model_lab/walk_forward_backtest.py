"""Strict walk-forward backtest of what the site would have published for each IRCC round, using only rounds before it.
For each round: pick the method with the lowest average miss on earlier rounds of the same type (at least 3 earlier misses), state a
margin from that method's earlier misses, then score its call at IRCC's actual size. Types with too few rounds fall back to the
simulation (else the size-moved last cutoff) with misses pooled across the small types. Margins two ways:
  p80        the 80th percentile of earlier misses (the site's rule)
  conformal  the ceil((n+1) x 0.8)-th smallest earlier miss: at least 80% coverage in finite samples if misses are exchangeable
Method calls come from pipeline/category_tests.json (statistical methods walk-forward; the simulation's one-step replay calls).
Usage: python3 walk_forward_backtest.py -> prints the summary, writes model_lab/walk_forward_latest.json"""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline'))
from generated_methods import aci, aci80

W = os.environ.get('EE_WORK', '/home/claude/work')
METHODS = ('repeat_last', 'mean_last3', 'median_last4', 'last_size_adj', 'ensemble', 'simulation', 'avg_sim_ens', 'avg_sim_size')
FALLBACK = ('simulation', 'last_size_adj', 'repeat_last')
BIG = ('CEC', 'PNP', 'French', 'Healthcare')
MIN_N = 3
SIM_FROM = '2025-07-01'   # replays start Apr 13 2025: their first 11 weeks are burn-in
FROZEN = '2026-12-06'   # the simulation's settings were tuned on IRCC data up to this date


def conformal(errs, q=0.8):
    k = math.ceil((len(errs) + 1) * q)
    return sorted(errs)[k - 1] if k <= len(errs) else None


def backtest(rows):
    rows = sorted(rows, key=lambda r: (r['date'], r['round']))
    out = []
    for i, row in enumerate(rows):
        prior = rows[:i]
        miss = lambda m, rs: [abs(r[m] - r['actual']) for r in rs if r.get(m) is not None]
        own = [r for r in prior if r['type'] == row['type']]
        ok = [m for m in METHODS if row.get(m) is not None and len(miss(m, own)) >= MIN_N]
        if ok:
            method = min(ok, key=lambda m: np.mean(miss(m, own))); errs = miss(method, own); basis = 'own'
        else:
            method = next((m for m in FALLBACK if row.get(m) is not None), None)
            if method is None: continue
            errs = miss(method, [r for r in prior if r['type'] not in BIG]); basis = 'pooled small'
        err = row[method] - row['actual']
        p80 = float(np.percentile(errs, 80)) if len(errs) >= MIN_N else None
        conf = conformal(errs) if len(errs) >= MIN_N else None
        a80 = aci80(errs) if len(errs) >= MIN_N else None   # the site's rule since Dec 22 2026 (misses in time order)
        # 95% the site's way: the 80% margin x the 95/80 ratio of its own misses (19+) or of all earlier rounds' misses in 80% units
        # simulation-based calls count from SIM_FROM, as on the site (export_site._misses)
        tail = [abs(r[method] - r['actual']) for r in own if r.get(method) is not None and ('sim' not in method or r['date'] >= SIM_FROM)]
        units = tail if len(tail) >= 19 else [abs(s['error']) / s['margin_aci'] for s in out if s['margin_aci'] and ('sim' not in s['method'] or s['date'] >= SIM_FROM)]
        a95 = a80 * max(aci(units, 0.95) / aci(units, 0.8), 1.0) if a80 and len(units) >= 19 and aci(units, 0.8) else None
        out.append(dict(round=row['round'], date=row['date'], type=row['type'], size=row['size'], actual=row['actual'], method=method,
                        basis=basis, call=round(row[method], 1), error=round(err, 1), margin_p80=p80 and round(p80, 1),
                        margin_conformal=conf and round(conf, 1), margin_aci=a80 and round(a80, 1), margin_aci95=a95 and round(a95, 1),
                        **{f'{m}_error': round(row[m] - row['actual'], 1) for m in METHODS if row.get(m) is not None}))
    return out


def summarize(scored):
    e = np.array([abs(s['error']) for s in scored])
    res = dict(n=len(scored), mae=round(float(e.mean()), 1), median=round(float(np.median(e)), 1),
               p80=round(float(np.percentile(e, 80)), 1), best=round(float(e.min()), 1), worst=round(float(e.max()), 1),
               bias=round(float(np.mean([s['error'] for s in scored])), 1))
    for k in ('p80', 'conformal', 'aci', 'aci95'):
        m = [s for s in scored if s[f'margin_{k}'] is not None]
        res[f'{k}_stated'] = len(m)
        if m:
            res[f'{k}_coverage'] = round(float(np.mean([abs(s['error']) <= s[f'margin_{k}'] for s in m])), 2)
            res[f'{k}_avg_margin'] = round(float(np.mean([s[f'margin_{k}'] for s in m])), 1)
    res['side_by_side_mae'] = {m: round(float(np.mean([abs(s[f'{m}_error']) for s in scored if f'{m}_error' in s])), 1)
                               for m in METHODS if any(f'{m}_error' in s for s in scored)}
    return res


if __name__ == '__main__':
    ct = json.load(open(f'{W}/pipeline/category_tests.json'))
    rows = [dict(r, type=tp) for tp, v in ct['types'].items() for r in v.get('rows', []) if r.get('actual') is not None]
    scored = [s for s in backtest(rows) if s['date'] >= '2025-07-01']
    report = dict(made_from=ct['made_at'], scored_from='2025-07-01', frozen=FROZEN,
                  by_type={tp: summarize([s for s in scored if s['type'] == tp]) for tp in sorted({s['type'] for s in scored})},
                  after_frozen=[s for s in scored if s['date'] > FROZEN], rounds=scored)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'walk_forward_latest.json'), 'w') as f:
        json.dump(report, f, indent=1)
    for tp, r in report['by_type'].items():
        print(tp, {k: v for k, v in r.items() if k != 'side_by_side_mae'})
        print('   side by side MAE:', r['side_by_side_mae'])
