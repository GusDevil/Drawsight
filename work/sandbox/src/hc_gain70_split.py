"""Dec 8 check: +70 healthcare gainers at the Nov 3 rescore, pre-gain band split by in Canada (occupation points) vs abroad (job offer)."""
import sys, json, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
seed, extra = int(sys.argv[1]), json.loads(sys.argv[2]); prm = {**RN.PRM, **FINAL, **extra}; NB = E.NB
LAB = [f'{lo}-{hi}' if hi < 2000 else '601+' for _, lo, hi in E.BANDS]
EV = RN.load_events('2026-10-20', '2100-01-01'); d_start = EV[0][0]
P, _, _ = RN.run(prm, seed=seed, verbose=False, stop_before=d_start)
ALL = RN.load_events('2025-04-13', '2100-01-01'); prev = [e for e in ALL if e[0] < d_start]; t = prev[-1][0]
P.advance(t, E.NOV3)
if prm.get('pile_share'): P.set_pile_share(E.NOV3 - 1, prm['pile_share'])
P.nov3(E.NOV3); tt = E.NOV3
ix = P.ids(); s, cdn = P.score(tt, ix, parts=True); hc = P.eligible(tt, 'Healthcare', ix, cdn) & ~P.nominated[ix]
occ = np.where(P.incan[ix] & (cdn >= 1), P.tier[P.noc[ix]], 0); off = P.offer[ix].astype(int); g = occ + off; pre = s - g
out = {}
for lab, m in (('in_canada', hc & (g == 70) & P.incan[ix]), ('abroad', hc & (g == 70) & ~P.incan[ix])):
    out[lab] = dict(n=int(m.sum()), pre={b: int(v) for b, v in zip(LAB, np.bincount(E.band_of(pre[m]), minlength=NB)[:NB])}, med=int(np.median(pre[m])))
print(json.dumps(out))
