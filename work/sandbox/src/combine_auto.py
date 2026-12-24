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
Writes data/scenarios_final_current.json and data/scenarios_final_auto_<stamp>.json. Usage: python3 combine_auto.py [--v18]\n(--v18 reproduced v18's first-week special case, which needed the retired single-score chance; it now only uses v18's CEC weights)."""
import json, sys, datetime, os, numpy as np, pandas as pd
W = os.environ.get('EE_WORK', '/home/claude/work')
D = f'{W}/sandbox/data/'; L = f'{W}/ee_model/live/'
sys.path.insert(0, f'{W}/pipeline')
from simulation_capacity import validate_healthcare
ST = json.load(open(D + 'standing.json'))
H = json.load(open(L + 'hc_latest.json'))
WC = json.load(open(L + 'weekcall_latest.json'))
T = pd.read_csv(f'{W}/ee_model/data/ircc_rounds.csv', parse_dates=['date'])
SP = {int(k): v for k, v in H['size_probs'].items()}; SZ = [str(z) for z in sorted(SP)]   # every size IRCC may use (Dec 23 audit)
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
# Dec 23 2026: every score is served, so each setup publishes the distribution of the round's whole-point cutoff (any score's chance:
# P(cutoff below it) + half P(cutoff at it), the site's tie rule). The simulation's cutoff carries its own tested miss (normal,
# sd = its healthcare p80 / 1.2816), as the single-score chance did since Dec 23 (before: the rank alone, as if it were exact).
from math import log
from scipy.special import ndtr
SIG = json.load(open(f'{W}/pipeline/category_tests.json'))['types']['Healthcare']['methods']['simulation']['p80'] / 1.2816
G = np.arange(380, 641)   # whole-point cutoffs covered (healthcare cutoffs since 2023: 422-510)
def to_dict(v): return {str(int(k)): round(float(x), 4) for k, x in zip(G, v) if x >= 5e-5}
def from_dict(d):
    v = np.zeros(len(G))
    for k, x in d.items():
        if G[0] <= int(k) <= G[-1]: v[int(k) - G[0]] = x
    return v
def cut_at(x, z):
    """simulated cutoff at size z; sizes not simulated: straight line in ln(size) through the two nearest simulated sizes"""
    ks = sorted(int(k) for k in x if k.isdigit())
    if z in ks: return x[str(z)]['cutoff']
    lo, hi = (ks[0], ks[1]) if z < ks[0] else (ks[-2], ks[-1]) if z > ks[-1] else (max(k for k in ks if k < z), min(k for k in ks if k > z))
    return x[str(lo)]['cutoff'] + (log(z) - log(lo)) / (log(hi) - log(lo)) * (x[str(hi)]['cutoff'] - x[str(lo)]['cutoff'])
def cut_pmf(c):
    """whole-point cutoff distribution of a simulated cutoff c with the simulation's tested miss"""
    return ndtr((G + 0.5 - c) / SIG) - ndtr((G - 0.5 - c) / SIG)
def stats(runs, piles, corr, b):
    res = {}
    for d in DATES:
        w = pcf(d); cut = {}; pp = []
        for pile in piles:
            for z in SZ:
                v = [np.mean([cut_at(r['o']['by_date'][d], int(z)) for r in runs if r['pile'] == pile and r['cec'] == c]) for c in (True, False)]
                cut.setdefault(z, []).append(w * v[0] + (1 - w) * v[1] + corr)
            v = [np.mean([sum(p * cut_pmf(cut_at(r['o']['by_date'][d], zz) + b) for zz, p in SP.items()) for r in runs if r['pile'] == pile and r['cec'] == c], axis=0) for c in (True, False)]
            pp.append(w * v[0] + (1 - w) * v[1])
        res[d] = dict(cut={z: float(np.mean(v)) for z, v in cut.items()}, pmf=to_dict(np.mean(pp, axis=0)))
    return res
def mix(a, b, wa):
    return {d: dict(cut={z: round(wa * a[d]['cut'][z] + (1 - wa) * b[d]['cut'][z], 1) for z in SZ}, pmf=to_dict(wa * from_dict(a[d]['pmf']) + (1 - wa) * from_dict(b[d]['pmf']))) for d in DATES}
out = dict(made_at=datetime.datetime.now().strftime('%Y-%m-%dT%H:%M'), standing=ST, dates=DATES,
           main={d: dict(cut=H['by_week'][nearest_main(d)]['forecast_2500_3500_4000'], pmf=H['by_week'][nearest_main(d)]['pmf_if_healthcare'], main_date=nearest_main(d)) for d in DATES})
# the equation model's weekly output lists 2,500 / 3,500 / 4,000 only. Fill the other sizes from its by-size run (sizes it doesn't list: straight
# line in ln(size), as the site does), moved by the date shift seen at the listed sizes (its level is additive in ln(days since the last round)),
# so every size's headline is a true average of both models.
MB = {k: dict(cutoff=v['forecast']) for k, v in H.get('by_size', {}).items()}
for d in DATES:
    c = dict(out['main'][d]['cut']); out['main'][d]['cut'] = c
    listed = [z for z in c if z in MB]
    sh = float(np.mean([c[z] - MB[z]['cutoff'] for z in listed])) if listed else None
    for z in SZ:
        if z not in c and len(MB) > 1 and sh is not None: c[z] = round(cut_at(MB, int(z)) + sh, 1)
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
    sb = np.mean([out['A_F'][d]['cut']['3500'], out['B_F'][d]['cut']['3500']]); m = out['main'][d]
    sp = (from_dict(out['A_F'][d]['pmf']) + from_dict(out['B_F'][d]['pmf'])) / 2
    # any score's chance: central from pmf; the stress range per score = min / max of the corner's and the equation model's chance
    out['final'][d] = dict(cut3500=round(float((1 - WM) * sb + WM * m['cut']['3500']), 1), cut3500_worst=round(max(out['corner_worst'][d]['cut']['3500'], m['cut']['3500']), 1),
                           cut3500_best=round(min(out['corner_best'][d]['cut']['3500'], m['cut']['3500']), 1),
                           pmf=to_dict((1 - WM) * sp + WM * from_dict(m['pmf'])), pmf_sim=to_dict(sp), pmf_main=m['pmf'],
                           pmf_corner_worst=out['corner_worst'][d]['pmf'], pmf_corner_best=out['corner_best'][d]['pmf'],
                           by_size={z: round(float((1 - WM) * np.mean([out['A_F'][d]['cut'][z], out['B_F'][d]['cut'][z]]) + WM * (m['cut'][z] if z in m['cut'] else np.mean([out['A_F'][d]['cut'][z], out['B_F'][d]['cut'][z]]))), 1) for z in SZ},
                           sandbox_cut3500=round(float(sb), 1), main_cut3500=m['cut']['3500'])
stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M')
if '--v18' not in sys.argv:
    json.dump(out, open(D + f'scenarios_final_auto_{stamp}.json', 'w'), indent=1)
    json.dump(out, open(D + 'scenarios_final_current.json', 'w'), indent=1)
else:
    json.dump(out, open('/tmp/combine_auto_v18check.json', 'w'), indent=1)
for d in DATES:
    f = out['final'][d]
    print(d, '| main', out['main'][d]['cut'].get('3500'), '| A', out['A_F'][d]['cut']['3500'], '| B', out['B_F'][d]['cut']['3500'],
          '| FINAL 3500', f['cut3500'], (f['cut3500_best'], f['cut3500_worst']), 'pcf', out['pcf'][d])
