"""Automatic version of the Dec 9 2026 hand-run combiner (site build). Same math, no hand-typed dates or file names.
Inputs:
  data/standing.json            {"A": "<prefix>", "B": "<prefix>", "worst": "<prefix>", "best": "<prefix>", "w_hist": 0.92, "alt": {"A": ..., "B": ...}}
                                (alt = runs with the older fortnightly-French schedule, weight 1 - w_hist; if missing, the main runs are used)
  ee_model/live/hc_latest.json  main model (by_week, size_probs)
  ee_model/live/weekcall_latest.json  chance of a CEC round in a draw week
Rule for the sandbox's two variants (CEC round in each future draw week or not): weight = 0 in a draw week where a CEC round already ran
(both variants are then the same run); later weeks = the week call's chance of a CEC round. (v18 used the main model's p_cec_first, which
now means "a post-Nov 3 CEC round has run", = 1 since round #458; the week-call chance is the closer match to what the variants simulate.)
Main model date for each non-expired sandbox date = the nearest by_week date (within 4 days).
Writes data/scenarios_final_current.json and data/scenarios_final_auto_<stamp>.json. Usage: python3 combine_auto.py [--v18]"""
import json, sys, datetime, os, numpy as np, pandas as pd
W = os.environ.get('EE_WORK', '/home/claude/work')
D = f'{W}/sandbox/data/'; L = f'{W}/ee_model/live/'
sys.path.insert(0, f'{W}/pipeline')
from simulation_capacity import validate_healthcare
ST = json.load(open(D + 'standing.json'))
H = json.load(open(L + 'hc_latest.json'))
WC = json.load(open(L + 'weekcall_latest.json'))
T = pd.read_csv(f'{W}/ee_model/data/ircc_rounds.csv', parse_dates=['date'])
SP = {int(k): v for k, v in H['size_probs'].items()}; SZ = ['2500', '3000', '3500', '4000']
W_HIST = float(ST.get('w_hist', 1.0))
SEEDS = ST.get('seeds', [7, 11])
if (not isinstance(SEEDS, list) or not SEEDS
        or any(type(seed) is not int or seed < 0 for seed in SEEDS)
        or len(set(SEEDS)) != len(SEEDS)):
    raise ValueError('Standing simulation seeds must be a nonempty list of unique non-negative integers')
def load(fc, piles):
    out = []
    for seed in SEEDS:
        for pile in piles:
            for scenario in ('cec', 'nocec'):
                path = D + f'{fc}_s{seed}_p{pile}_{scenario}.json'
                with open(path, encoding='utf-8') as file:
                    result = json.load(file)
                try:
                    validate_healthcare(result)
                except ValueError as error:
                    raise ValueError(f'Invalid simulation output {path}: {error}') from error
                out.append(dict(pile=pile, cec=scenario == 'cec', o=result))
    return out
PILES = {'A': ('0', '0.17'), 'B': ('0', '0.17'), 'worst': ('0',), 'best': ('0.17',)}
RUNS = {k: load(ST[k], PILES[k]) for k in PILES}
as_of = pd.Timestamp(H['as_of']).normalize()
DATES = sorted(d for d in RUNS['A'][0]['o']['by_date'] if pd.Timestamp(d) >= as_of)
if not DATES:
    raise ValueError(f'No non-expired sandbox healthcare dates remain as of {as_of.date()}; rerun the simulation')
def nearest_main(d):
    ks = sorted(H['by_week']); dd = pd.Timestamp(d)
    if not ks:
        raise ValueError('Healthcare model has no weekly forecasts')
    k = min(ks, key=lambda x: abs((pd.Timestamp(x) - dd).days))
    if abs((pd.Timestamp(k) - dd).days) > 4:
        raise ValueError(f'No healthcare model date within 4 days of sandbox date {d}; rerun the simulation or model')
    return k
def week_monday(d): d = pd.Timestamp(d); return d - pd.Timedelta(days=d.weekday())
def pcf(d):
    if '--v18' in sys.argv: return 0.0 if d == DATES[0] else H['by_week'][nearest_main(d)]['p_cec_first']
    mon = week_monday(d)
    if ((T.type == 'CEC') & (T.date >= mon) & (T.date <= pd.Timestamp(d))).any(): return 0.0
    return float(WC['probs'].get('CEC', 0.5))
# Dec 23 2026: the simulation's chance a 491 is invited carries its own tested miss (was the rank alone, as if the simulation were exact)
from math import erf, log, sqrt
SIG = json.load(open(f'{W}/pipeline/category_tests.json'))['types']['Healthcare']['methods']['simulation']['p80'] / 1.2816
Phi = lambda x: 0.5 * (1 + erf(x / sqrt(2)))
def cut_at(x, z):
    """simulated cutoff at size z; sizes not simulated: straight line in ln(size) through the two nearest simulated sizes"""
    ks = sorted(int(k) for k in x if k.isdigit())
    if z in ks: return x[str(z)]['cutoff']
    lo, hi = (ks[0], ks[1]) if z < ks[0] else (ks[-2], ks[-1]) if z > ks[-1] else (max(k for k in ks if k < z), min(k for k in ks if k > z))
    return x[str(lo)]['cutoff'] + (log(z) - log(lo)) / (log(hi) - log(lo)) * (x[str(hi)]['cutoff'] - x[str(lo)]['cutoff'])
def p_invited(c, tie):
    """a 491 is invited if the round's cutoff is below 491, or at 491 and the profile wins the tie-break; cutoff = c + tested miss"""
    return Phi((490.5 - c) / SIG) + tie * (Phi((491.5 - c) / SIG) - Phi((490.5 - c) / SIG))
def stats(runs, piles, corr, b):
    res = {}
    for d in DATES:
        w = pcf(d); cut = {}; pp = []
        for pile in piles:
            for z in SZ:
                v = [np.mean([r['o']['by_date'][d][z]['cutoff'] for r in runs if r['pile'] == pile and r['cec'] == c]) for c in (True, False)]
                cut.setdefault(z, []).append(w * v[0] + (1 - w) * v[1] + corr)
            tie = H['by_week'][nearest_main(d)]['p_win_tie_at_491']
            v = [np.mean([sum(p * p_invited(cut_at(r['o']['by_date'][d], zz) + b, tie) for zz, p in SP.items()) for r in runs if r['pile'] == pile and r['cec'] == c]) for c in (True, False)]
            pp.append(w * v[0] + (1 - w) * v[1])
        res[d] = dict(cut={z: float(np.mean(v)) for z, v in cut.items()}, p491=float(np.mean(pp)))
    return res
def mix(a, b, wa):
    return {d: dict(cut={z: round(wa * a[d]['cut'][z] + (1 - wa) * b[d]['cut'][z], 1) for z in SZ}, p491=round(wa * a[d]['p491'] + (1 - wa) * b[d]['p491'], 3)) for d in DATES}
out = dict(made_at=datetime.datetime.now().strftime('%Y-%m-%dT%H:%M'), standing=ST, dates=DATES,
           main={d: dict(cut=H['by_week'][nearest_main(d)]['forecast_2500_3500_4000'], p491=H['by_week'][nearest_main(d)]['p491_if_healthcare'], main_date=nearest_main(d)) for d in DATES})
if '--v18' in sys.argv:   # reproduce v18's special case for the first week (main CEC-first branch, size-weighted)
    _sp = {z: float(p) for z, p in H['size_probs'].items()}
    out['main'][DATES[0]]['p491'] = round(sum(_sp[z] * H['by_size'][z]['cec_first']['p491'] for z in H['by_size'] if z in _sp), 3)
    out['main'][DATES[0]]['cut'] = {z: H['by_size'][z]['cec_first']['forecast'] for z in ('2500', '3500', '4000')}
# the equation model's weekly output lists 2,500 / 3,500 / 4,000 only. Fill the other simulated sizes (3,000) from its by-size run, moved by the
# date shift seen at the listed sizes (its level is additive in ln(days since the last round)), so every size's headline is a true average of both models.
for d in DATES:
    c = dict(out['main'][d]['cut']); out['main'][d]['cut'] = c
    listed = [z for z in c if z in H.get('by_size', {})]
    sh = float(np.mean([c[z] - H['by_size'][z]['forecast'] for z in listed])) if listed else None
    for z in SZ:
        if z not in c and z in H.get('by_size', {}) and sh is not None: c[z] = round(H['by_size'][z]['forecast'] + sh, 1)
alt = ST.get('alt', {})
for nm in ('A', 'B'):
    main_s = stats(RUNS[nm], ('0', '0.17'), 1, 1)
    alt_s = stats(load(alt[nm], PILES[nm]), ('0', '0.17'), 1, 1) if alt.get(nm) else main_s
    out[nm + '_F'] = mix(main_s, alt_s, W_HIST); out[nm + '_F_hist_only'] = main_s
out['corner_worst'] = stats(RUNS['worst'], ('0',), 2, 2); out['corner_best'] = stats(RUNS['best'], ('0.17',), 0, 0)
out['pcf'] = {d: pcf(d) for d in DATES}
out['final'] = {}
try: WM = float(json.load(open(f'{W}/pipeline/machine_state.json'))['weights']['Healthcare']['main'])
except Exception: WM = 0.5
if '--v18' in sys.argv: WM = 0.5
out['weight_main'] = WM
for d in DATES:
    sb = np.mean([out['A_F'][d]['cut']['3500'], out['B_F'][d]['cut']['3500']]); sp = np.mean([out['A_F'][d]['p491'], out['B_F'][d]['p491']]); m = out['main'][d]
    out['final'][d] = dict(cut3500=round(float((1 - WM) * sb + WM * m['cut']['3500']), 1), cut3500_worst=round(max(out['corner_worst'][d]['cut']['3500'], m['cut']['3500']), 1),
                           cut3500_best=round(min(out['corner_best'][d]['cut']['3500'], m['cut']['3500']), 1), p491=round(float((1 - WM) * sp + WM * m['p491']), 3),
                           p491_worst=round(min(out['corner_worst'][d]['p491'], m['p491']), 3), p491_best=round(max(out['corner_best'][d]['p491'], m['p491']), 3),
                           by_size={z: round(float((1 - WM) * np.mean([out['A_F'][d]['cut'][z], out['B_F'][d]['cut'][z]]) + WM * (m['cut'][z] if z in m['cut'] else np.mean([out['A_F'][d]['cut'][z], out['B_F'][d]['cut'][z]]))), 1) for z in SZ},
                           sandbox_cut3500=round(float(sb), 1), main_cut3500=m['cut']['3500'], sandbox_p491=round(float(sp), 3), main_p491=m['p491'])
stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M')
if '--v18' not in sys.argv:
    json.dump(out, open(D + f'scenarios_final_auto_{stamp}.json', 'w'), indent=1)
    json.dump(out, open(D + 'scenarios_final_current.json', 'w'), indent=1)
else:
    json.dump(out, open('/tmp/combine_auto_v18check.json', 'w'), indent=1)
for d in DATES:
    f = out['final'][d]
    print(d, '| main', out['main'][d]['cut'].get('3500'), out['main'][d]['p491'], '| A', out['A_F'][d]['cut']['3500'], out['A_F'][d]['p491'], '| B', out['B_F'][d]['cut']['3500'], out['B_F'][d]['p491'],
          '| FINAL 3500', f['cut3500'], (f['cut3500_best'], f['cut3500_worst']), 'P491', f['p491'], (f['p491_worst'], f['p491_best']), 'pcf', out['pcf'][d])
