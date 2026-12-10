"""Size of the Nov 3 2026 point gains among healthcare-eligible candidates (Dec 8, owner's question).
Gain = job-offer points + occupation points (listed occupation, in Canada, >= 1 year Canadian experience), as score() adds them.
Two moments: (1) the Nov 3 rescore itself (everyone in the pool that day; scores the day before vs Nov 3);
(2) now: the pool after the last published IRCC round (each count reconciled exactly), which also holds newcomers since Nov 3
and has lost those invited since. Nominated (PNP +600) blocks are left out: they do not compete in category rounds.
Usage: hc_gain_dist.py <seed> '<prm json>' <tag>"""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
seed, extra, tag = int(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3]
prm = {**RN.PRM, **FINAL, **extra}
EV = RN.load_events('2026-10-20', '2100-01-01'); d_start = EV[0][0]
P, _, _ = RN.run(prm, seed=seed, verbose=False, stop_before=d_start)
ALL = RN.load_events('2025-04-13', '2100-01-01'); prev = [e for e in ALL if e[0] < d_start]
t = P._t_last; t_snap = [e[0] for e in prev if e[2] is not None][-1]
SIZES = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
def tab(tt, pre=None):
    ix = P.ids(); s, cdn = P.score(tt, ix, parts=True); hc = P.eligible(tt, 'Healthcare', ix, cdn) & ~P.nominated[ix]
    occ = np.where(P.incan[ix] & (cdn >= 1), P.tier[P.noc[ix]], 0); off = P.offer[ix].astype(int); g = (occ + off)[hc]
    o, f, sc = occ[hc], off[hc], s[hc]; n = int(hc.sum()); ng = int((g > 0).sum())
    out = dict(n_hc=n, gainers=ng, share_gaining=round(ng / n, 4), mean_gain_gainers=round(float(g[g > 0].mean()), 1))
    def dist(m):
        gg = g[m]; nn = len(gg); ngg = int((gg > 0).sum()); d = {}
        for k in SIZES:
            c = int((gg == k).sum()); d[str(k)] = dict(n=c, pct_all=round(100 * c / max(nn, 1), 2), pct_gainers=(round(100 * c / max(ngg, 1), 2) if k else None))
        other = int(((gg > 0) & ~np.isin(gg, SIZES)).sum()); d['other'] = dict(n=other, values=sorted(set(map(int, gg[(gg > 0) & ~np.isin(gg, SIZES)]))),
                                                                              pct_all=round(100 * other / max(nn, 1), 2), pct_gainers=round(100 * other / max(ngg, 1), 2))
        return dict(n=nn, gainers=ngg, dist=d)
    out['all'] = dist(np.ones(n, bool)); out['score_492plus'] = dist(sc >= 492); out['score_471_491'] = dist((sc >= 471) & (sc <= 491))
    # where the gain comes from (gainers only)
    gm = g > 0
    out['source'] = dict(occupation_only=int((gm & (o > 0) & (f == 0)).sum()), offer_only=int((gm & (o == 0) & (f > 0)).sum()), both=int((gm & (o > 0) & (f > 0)).sum()),
                         occupation_values={str(int(k)): int(v) for k, v in pd.Series(o[o > 0]).value_counts().sort_index().items()},
                         offer_values={str(int(k)): int(v) for k, v in pd.Series(f[f > 0]).value_counts().sort_index().items()},
                         in_canada=int((gm & P.incan[ix][hc]).sum()), abroad=int((gm & ~P.incan[ix][hc]).sum()))
    return out
R = dict(tag=tag, seed=seed, prm_extra=extra)
for d, kind, snap, payload in EV:
    if t < E.NOV3 <= d:
        P.advance(t, E.NOV3)
        if prm.get('pile_share'): P.set_pile_share(E.NOV3 - 1, prm['pile_share'])
        P.nov3(E.NOV3); R['nov3'] = tab(E.NOV3); t = E.NOV3
    P.advance(t, d); t = d
    if snap is not None: P.snapshot(d, snap, t_snap); t_snap = d
    typ, n, c, rid = payload; P.round(d, typ, n, c)
R['now_date'] = str(E.D0 + pd.Timedelta(days=int(t)))[:10]; R['now'] = tab(t)
json.dump(R, open(f'/home/claude/work/sandbox/data/hcgain_{tag}_s{seed}.json', 'w'), indent=1)
print('ok', tag, seed, R['now_date'], 'nov3 hc', R['nov3']['n_hc'], R['nov3']['gainers'], 'now hc', R['now']['n_hc'], R['now']['gainers'])
