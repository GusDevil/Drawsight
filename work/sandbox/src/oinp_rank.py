"""Side quest (Dec 3 2026): Ontario's Dec 1 2026 Workforce Priority (OWPS) draw: if the invitees were in the Express Entry pool, where
would they rank on their own CRS (no nomination)? OWPS EOI grid (Ontario, Jul 20 2026; earnings top band Oct 5) applied to the
sandbox's in-Canada candidates with 12+ months of Canadian work. Cut-offs (Dec 1): general TEER 0-3 97; healthcare TEER 0-3 89,
TEER 4-5 83; francophone TEER 0-3 92, TEER 4-5 75. Age is not in the OWPS grid but is in CRS: that is what spreads invitees' CRS.
Unknown per person, set as assumption ranges: job location, hourly wage, number of Canadian credentials."""
import sys, json, itertools, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
extra = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}; tag = sys.argv[2] if len(sys.argv) > 2 else 'base'
P, _, _ = RN.run({**RN.PRM, **FINAL, **extra}, seed=7, verbose=False)
t = E.day('2026-12-01'); ix = P.ids(); s, cdn = P.score(t, ix, parts=True); s_all = np.sort(s)[::-1]
def rank(x): return np.searchsorted(-s_all, -x, side='left') + 1          # 1 + number scoring strictly higher
m = P.incan[ix] & (cdn >= 1) & ~P.nominated[ix]; c = ix[m]; sc = s[m]; cy = cdn[m]
code = np.array([P.codes[k] for k in P.noc[c]]); age = ((t - P.birth[c]) / 365.25).astype(int)
d1 = np.array([int(k[1]) for k in code]); d0 = np.array([int(k[0]) for k in code])
teer = np.where(d0 == 0, 0, np.where(d1 <= 1, 1, np.where(d1 <= 3, 2, np.where(d1 <= 5, 4, 5))))
broad = np.where(d0 == 0, d1, d0)
health = (broad == 3) | np.isin(code, ['4153', '4412'])
tier = P.tier[P.noc[c]]
# wage proxy (hourly): occupation level by Nov 3 tier (a wage-based list) or TEER, then personal spread
lvl = np.where(tier == 70, 52, np.where(tier == 40, 44, np.where(tier == 20, 38, np.select([teer == 0, teer == 1, teer == 2, teer == 4], [40, 36, 28, 21], 18))))
rng = np.random.default_rng(5); spread = np.exp(rng.normal(0, 0.25, len(c)))
edu_pts = np.array([0, 5, 5, 6, 6, 8, 10])[P.edu[c]]
clb_min = P.clb[c].min(1); lang = np.select([clb_min >= 9, clb_min == 8, clb_min == 7, clb_min == 6], [15, 12, 8, 4], 0)
both = P.french[c] & (clb_min >= 6); bil = np.where(both, 10, np.where(clb_min >= 6, 5, 0))
teer_pts = np.select([teer <= 1, teer <= 3], [9, 6], 0); cat_pts = np.select([broad == 3, broad == 7, broad == 2, broad == 6, broad == 5], [10, 8, 6, 2, 2], 4)
exp_pts = np.where(cy >= 2, 18, 15); status = 10
def eoi(region, payf, cred2):
    u = rng.random(len(c)); cum = np.cumsum(region)
    reg = np.select([u < cum[0], u < cum[1], u < cum[2]], [0, 5, 10], 15)
    w = lvl * spread * payf; wage = np.select([w >= 40, w >= 35, w >= 30, w >= 25, w >= 20], [15, 12, 10, 8, 5], 0)
    earn_y = w * 1950; earn = np.select([earn_y >= 80000, earn_y >= 70000, earn_y >= 50000, earn_y >= 30000], [10, 8, 6, 4], 0)
    cred = np.where(P.cedu[c] == 0, 0, np.where(cred2 & (P.cedu[c] == 30) & (P.edu[c] >= 4), 10, 5))
    return reg + teer_pts + cat_pts + wage + exp_pts + earn + status + edu_pts + cred + lang + bil
draws = {'General (TEER 0-3, cut-off 97)': (teer <= 3) & (broad != 6),
         'Healthcare (cut-off 89 TEER 0-3, 83 TEER 4-5)': health & ((teer <= 3) | np.isin(code, ['4412'])),
         'Francophone (cut-off 92 TEER 0-3, 75 TEER 4-5)': P.french[c]}
def cutoff(name):
    if name.startswith('General'): return np.full(len(c), 97)
    if name.startswith('Health'): return np.where(teer <= 3, 89, 83)
    return np.where(teer <= 3, 92, 75)
REG = {'Toronto 40 / rest of GTA 30 / other south 27 / north 3': [.40, .30, .27, .03], 'Toronto 30 / GTA 30 / south 34 / north 6': [.30, .30, .34, .06]}
PAY = {'pay as proxy': 1.0, 'pay 15% lower': 0.85, 'pay 15% higher': 1.15}
out = {}
for (rn, rv), (pn, pv), c2 in itertools.product(REG.items(), PAY.items(), (False, True)):
    e = eoi(rv, pv, c2)
    for name, elig in draws.items():
        inv = elig & (e >= cutoff(name)); x = sc[inv]
        if inv.sum() < 30: continue
        r = rank(x); key = (name, rn, pn, c2)
        out[key] = dict(n=int(inv.sum()), crs_p10=int(np.percentile(x, 10)), crs_p25=int(np.percentile(x, 25)), crs_med=int(np.median(x)), crs_p75=int(np.percentile(x, 75)), crs_p90=int(np.percentile(x, 90)),
                        rank_med=int(np.median(r)), rank_p25=int(np.percentile(r, 25)), rank_p75=int(np.percentile(r, 75)), pool=len(s_all),
                        top_pct_med=round(100 * float(np.median(r)) / len(s_all), 1), share_ge_491=round(float((x >= 491).mean()), 2), share_ge_520=round(float((x >= 520).mean()), 2),
                        bands={b: round(float(((x >= lo) & (x <= hi)).mean()), 3) for b, lo, hi in (('<=440', 0, 440), ('441-470', 441, 470), ('471-490', 471, 490), ('491-500', 491, 500), ('501-520', 501, 520), ('521-550', 521, 550), ('551+', 551, 2000))},
                        age_med=float(np.median(age[inv])), share_clb9=round(float((clb_min[inv] >= 9).mean()), 2))
res = {' | '.join(map(str, k)): v for k, v in out.items()}
json.dump(dict(rank_491=int(rank(np.array([491]))[0]), pool=len(s_all), results=res), open(f'/home/claude/work/sandbox/data/oinp_rank_{tag}.json', 'w'), indent=1)
print('pool', len(s_all), '| rank of a 491:', int(rank(np.array([491]))[0]))
for name in draws:
    ks = [k for k in out if k[0] == name]
    if not ks: continue
    cen = out.get((name, list(REG)[0], 'pay as proxy', False)) or out[ks[0]]
    print(name, '| central:', {k: cen[k] for k in ('n', 'crs_p25', 'crs_med', 'crs_p75', 'rank_med', 'top_pct_med', 'share_ge_491', 'age_med', 'share_clb9')}, cen['bands'])
    print('   range over assumptions: median CRS', min(out[k]['crs_med'] for k in ks), '-', max(out[k]['crs_med'] for k in ks), '| median rank', min(out[k]['rank_med'] for k in ks), '-', max(out[k]['rank_med'] for k in ks))
