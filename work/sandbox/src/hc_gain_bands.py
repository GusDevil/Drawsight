"""Dec 8: for healthcare-eligible blocks whose Nov 3 gain is exactly +40 or +70 (also +20 for reference), the IRCC band they sat in
before the gain (score without the new points) and the band after. Moments: the Nov 3 rescore and now (after the last published round).
Pre score = score - (job-offer points + occupation points), i.e. the same day's score without the reform. Nominees excluded.
Usage: hc_gain_bands.py <seed> '<prm json>' <tag>"""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
seed, extra, tag = int(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3]
prm = {**RN.PRM, **FINAL, **extra}; NB = E.NB; LAB = [f'{lo}-{hi}' if hi < 2000 else '601+' for _, lo, hi in E.BANDS]
EV = RN.load_events('2026-10-20', '2100-01-01'); d_start = EV[0][0]
P, _, _ = RN.run(prm, seed=seed, verbose=False, stop_before=d_start)
ALL = RN.load_events('2025-04-13', '2100-01-01'); prev = [e for e in ALL if e[0] < d_start]
t = P._t_last; t_snap = [e[0] for e in prev if e[2] is not None][-1]
def tab(tt):
    ix = P.ids(); s, cdn = P.score(tt, ix, parts=True); hc = P.eligible(tt, 'Healthcare', ix, cdn) & ~P.nominated[ix]
    occ = np.where(P.incan[ix] & (cdn >= 1), P.tier[P.noc[ix]], 0); off = P.offer[ix].astype(int); g = occ + off; pre = s - g
    out = {}
    for k in (20, 40, 70):
        m = hc & (g == k); n = int(m.sum())
        pb = np.bincount(E.band_of(pre[m]), minlength=NB)[:NB]; qb = np.bincount(E.band_of(s[m]), minlength=NB)[:NB]
        out[str(k)] = dict(n=n, occupation_only=int((m & (off == 0)).sum()), in_canada=int((m & P.incan[ix]).sum()),
                           pre=dict(zip(LAB, pb.tolist())), post=dict(zip(LAB, qb.tolist())),
                           pre_q=[int(np.percentile(pre[m], q)) for q in (10, 25, 50, 75, 90)] if n else [],
                           pre_le491_post_gt491=int((m & (pre <= 491) & (s > 491)).sum()), pre_gt491=int((m & (pre > 491)).sum()),
                           post_gt491=int((m & (s > 491)).sum()), pre_eq491=int((m & (pre == 491)).sum()))
    return out
R = dict(tag=tag, seed=seed, bands=LAB)
for d, kind, snap, payload in EV:
    if t < E.NOV3 <= d:
        P.advance(t, E.NOV3)
        if prm.get('pile_share'): P.set_pile_share(E.NOV3 - 1, prm['pile_share'])
        P.nov3(E.NOV3); R['nov3'] = tab(E.NOV3); t = E.NOV3
    P.advance(t, d); t = d
    if snap is not None: P.snapshot(d, snap, t_snap); t_snap = d
    typ, n, c, rid = payload; P.round(d, typ, n, c)
R['now_date'] = str(E.D0 + pd.Timedelta(days=int(t)))[:10]; R['now'] = tab(t)
json.dump(R, open(f'/home/claude/work/sandbox/data/hcgband_{tag}_s{seed}.json', 'w'), indent=1)
print('ok', tag, seed, R['now_date'], {k: v['n'] for k, v in R['nov3'].items()}, {k: v['n'] for k, v in R['now'].items()})
