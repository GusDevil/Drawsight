"""Dec 8-9 night: one equation for the sandbox's healthcare cutoff, fitted to every forecast run on file (fc18-fc27): each run x date x
size is one row. cutoff = b0 + b1*ln(size/3500) + b2*weeks_after_Dec10 + b3*cec_first + b4*pile17 + b5*pile13 + b6*shift(100s)
+ b7*offer(pct) + b8*lp + b9*lp*weeks + b10*cec_first*weeks + b11*ln(size)*weeks. Writes data/cutoff_equation.json."""
import json, glob, re, numpy as np
D = '/home/claude/work/sandbox/data/'
CFG = {'fc18': 'config_AR.json', 'fc19': 'config_BR.json', 'fc20': 'config_AR_shiftp300.json', 'fc21': 'config_AR_shiftm300.json',
       'fc22': 'config_AR_offer07.json', 'fc23': 'config_BR_lp100.json', 'fc24': 'config_AF.json', 'fc25': 'config_BF.json',
       'fc26': 'config_corner_worst.json', 'fc27': 'config_corner_best.json', 'fc28': 'config_BF_surge20.json'}
DATES = {'2026-12-10': 0, '2026-12-24': 2, '2027-01-07': 4, '2027-01-21': 6}
rows = []
for fc, cf in CFG.items():
    try: c = json.load(open(D + cf))
    except FileNotFoundError: continue
    sg = (c.get('surge_listed') or [0])[0] / 10; sh = c.get('hc_shift', 0) / 100; oc = c.get('offer_cec', 0.049) * 100; lp = c.get('learn_inflow_post', 0) if c.get('learn_post') else 0
    for f in glob.glob(D + f'{fc}_s*_p*_*.json'):
        m = re.search(r'_s(\d+)_p([\d.]+)_(\w+)\.json', f)
        try: o = json.load(open(f))['by_date']
        except Exception: continue
        for d, w in DATES.items():
            for z in ('2000', '2500', '3000', '3500', '4000', '4500', '5000'):
                if z not in o[d]: continue
                rows.append([o[d][z]['cutoff'], np.log(int(z) / 3500), w, 1.0 if m.group(3) == 'cec' else 0.0, 1.0 if m.group(2) == '0.17' else 0.0,
                             1.0 if m.group(2) == '0.13' else 0.0, sh, oc, lp, sg, fc, int(m.group(1))])
R = np.array([r[:10] for r in rows], float); y = R[:, 0]
X = np.column_stack([np.ones(len(R)), R[:, 1], R[:, 2], R[:, 3], R[:, 4], R[:, 5], R[:, 6], R[:, 7], R[:, 8], R[:, 8] * R[:, 2], R[:, 3] * R[:, 2], R[:, 1] * R[:, 2], R[:, 9], R[:, 9] * R[:, 2]])
names = ['intercept (3,500, this week, own pile, no CEC first, base)', 'ln(size/3500)', 'per week after Dec 10', 'CEC round first', 'pile 0.17 (vs own)',
         'pile 0.13 (vs own)', 'per +100 healthcare moved to 476-500', 'per +1 pt job-offer rate', 'new-profile learning rate (x1.0)', 'learning x weeks',
         'CEC first x weeks', 'ln(size) x weeks', 'per +10/day post-reform wave at 501-600', 'wave x weeks']
b, *_ = np.linalg.lstsq(X, y, rcond=None); res = y - X @ b; r2 = 1 - res.var() / y.var()
out = dict(n_rows=len(y), r2=round(float(r2), 4), resid_sd=round(float(res.std()), 2), coef={n: round(float(v), 3) for n, v in zip(names, b)},
           note='raw sandbox cutoffs (add the +1 backtest correction); seeds pooled; rows = run x date x size')
json.dump(out, open(D + 'cutoff_equation.json', 'w'), indent=1)
print('rows', len(y), 'R2', round(r2, 4), 'resid sd', round(res.std(), 2))
for n, v in zip(names, b): print(f'  {v:+8.3f}  {n}')
