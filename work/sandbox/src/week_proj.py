"""From the sandbox matched to IRCC's Dec 6 count and Dec 7 round: (1) this week's cutoffs by size, alone and after CEC 3,000;
(2) projected pool counts on Dec 20 (the next IRCC count) with no more rounds, and with CEC 3,000 + French 5,000 this week;
(3) healthcare-eligible counts by band on Dec 10. Usage: week_proj.py <tag> <seed> '<prm json>'"""
import sys, json, copy, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
tag, seed, extra = sys.argv[1], int(sys.argv[2]), json.loads(sys.argv[3])
P, _, _ = RN.run({**RN.PRM, **FINAL, **extra}, seed=seed, verbose=False)
LAB = [f'{lo}-{hi}' if hi < 2000 else '601+' for _, lo, hi in E.BANDS]
t0 = E.day('2026-12-07'); t = E.day('2026-12-09'); P.advance(t0, t)
SZ = {'CEC': [2000, 2500, 3000, 3500, 4000, 5000], 'French': [3000, 4000, 5000, 6000], 'Healthcare': [2500, 3000, 3500, 4000, 5000]}
out = dict(tag=tag, seed=seed, bands=LAB, alone={k: {z: P.predict(t, k, z) for z in v} for k, v in SZ.items()})
Q = copy.deepcopy(P); Q.round(t, 'CEC', 3000); out['after_cec3000'] = {k: {z: Q.predict(t + 1, k, z) for z in v} for k, v in SZ.items() if k != 'CEC'}
ix = P.ids(); s, cdn = P.score(t, ix, parts=True); hc = P.eligible(t, 'Healthcare', ix, cdn)
out['hc_dec9'] = np.bincount(E.band_of(s[hc]), minlength=E.NB)[:E.NB].tolist()
t20 = E.day('2026-12-20')
A = copy.deepcopy(P); A.advance(t, t20); out['dec20_no_rounds'] = A.bands(t20).tolist()
B = copy.deepcopy(P); B.round(t, 'CEC', 3000); B.advance(t, t + 1); B.round(t + 1, 'French', 5000); B.advance(t + 1, t20); out['dec20_cec3000_french5000'] = B.bands(t20).tolist()
json.dump(out, open(f'/home/claude/work/sandbox/data/wp_{tag}_s{seed}.json', 'w'), indent=1); print('ok', tag, seed)
