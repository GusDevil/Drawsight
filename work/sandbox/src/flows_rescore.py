"""Flow accounting of the sandbox through the Nov 3 rescore (Dec 8): where people sat before Nov 3, who gained points and where they
landed, where newcomers fell, who left, who was invited, and how the sandbox's predicted Nov 22 and Dec 6 counts compare with IRCC's
(before the sandbox is reconciled to them). Same walk-forward replay as everything else; every block is tracked.
Periods run from one IRCC count to the next: Oct 25 -> Nov 22 (includes the Nov 3 rescore) and Nov 22 -> Dec 6.
Usage: flows_rescore.py <seed> '<prm json>' <tag>"""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
seed, extra, tag = int(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3]
prm = {**RN.PRM, **FINAL, **extra}; NB = E.NB; LAB = [f'{lo}-{hi}' if hi < 2000 else '601+' for _, lo, hi in E.BANDS]
EV = RN.load_events('2026-10-20', '2100-01-01'); d_start = EV[0][0]
P, _, _ = RN.run(prm, seed=seed, verbose=False, stop_before=d_start)
ALL = RN.load_events('2025-04-13', '2100-01-01'); prev = [e for e in ALL if e[0] < d_start]
t = P._t_last; t_snap = [e[0] for e in prev if e[2] is not None][-1]
def state(tt):
    ix = P.ids(); s, cdn = P.score(tt, ix, parts=True); hc = P.eligible(tt, 'Healthcare', ix, cdn)
    return dict(ix=ix, s=s, band=E.band_of(s), hc=hc)
def bv(st, m=None): return np.bincount(st['band'] if m is None else st['band'][m], minlength=NB)[:NB]
def flow(a, b):
    A = pd.Series(a['band'], index=a['ix']); B = pd.Series(b['band'], index=b['ix']); Ah = pd.Series(a['hc'], index=a['ix']); Bh = pd.Series(b['hc'], index=b['ix'])
    stay = A.index.intersection(B.index); new = B.index.difference(A.index); gone = A.index.difference(B.index)
    f = dict(new=np.bincount(B[new].values, minlength=NB)[:NB], gone=np.bincount(A[gone].values, minlength=NB)[:NB],
             moved=np.bincount(B[stay].values, minlength=NB)[:NB] - np.bincount(A[stay].values, minlength=NB)[:NB])
    f['hc_new'] = np.bincount(B[new][Bh[new].values].values, minlength=NB)[:NB]
    return f
Z = lambda: np.zeros(NB, int)
periods = []; cur = None; per = None; R = {'tag': tag, 'seed': seed, 'bands': LAB}
for d, kind, snap, payload in EV:
    if t < E.NOV3 <= d:
        P.advance(t, E.NOV3); a = state(E.NOV3 - 1); f = flow(cur, a)      # scores the day before Nov 3 (score() adds the new points from Nov 3 on)
        for k in ('new', 'gone', 'hc_new'): per[k] += f[k]
        per['drift'] += f['moved']
        if prm.get('pile_share'): P.set_pile_share(E.NOV3 - 1, prm['pile_share'])
        P.nov3(E.NOV3); b = state(E.NOV3); per['rescore'] += bv(b) - bv(a); per['hc_rescore'] = (bv(b, b['hc']) - bv(a, a['hc'])).tolist()
        S2 = pd.Series(a['s'], index=a['ix']); S3 = pd.Series(b['s'], index=b['ix'])
        G = pd.DataFrame(dict(pre=S2.values, post=S3.reindex(S2.index).values, pb=a['band'], qb=pd.Series(b['band'], index=b['ix']).reindex(S2.index).values,
                              hc=pd.Series(b['hc'], index=b['ix']).reindex(S2.index).values), index=S2.index); G['gain'] = G.post - G.pre
        R['gainers'] = G; R['hc_nov3_before'] = bv(a, a['hc']).tolist(); R['hc_nov3_after'] = bv(b, b['hc']).tolist()
        cur = b; t = E.NOV3
    if cur is not None: P.advance(t, d); nxt = state(d); f = flow(cur, nxt)
    else: P.advance(t, d); nxt = None
    t = d
    if snap is not None:
        if per is not None:
            for k in ('new', 'gone', 'hc_new'): per[k] += f[k]
            per['drift'] += f['moved']; per['predicted'] = bv(nxt); per['hc_predicted'] = bv(nxt, nxt['hc']); per['ircc'] = np.array(snap); periods.append(per)
        P.snapshot(d, snap, t_snap); t_snap = d; after = state(d)
        if per is not None: per['reconcile'] = bv(after) - per['predicted']; per['hc_matched'] = bv(after, after['hc'])
        per = dict(start=bv(after), hc_start=bv(after, after['hc']), invited=Z(), new=Z(), gone=Z(), drift=Z(), rescore=Z(), hc_new=Z(), invited_detail={})
        cur = after
    else:
        for k in ('new', 'gone', 'hc_new'): per[k] += f[k]
        per['drift'] += f['moved']; cur = nxt
    typ, n, c, rid = payload; before = cur; P.round(d, typ, n, c)
    inv = np.bincount(E.band_of(P.score(d, P._inv)), minlength=NB)[:NB];   # score at invitation (includes blocks the exactness step created at the cutoff)
    per['invited'] += inv; per['invited_detail'][f'{typ} {n} ({str(E.D0 + pd.Timedelta(days=int(d)))[:10]})'] = inv.tolist()
    cur = state(d)
R['periods'] = [{k: (v.tolist() if hasattr(v, 'tolist') else v) for k, v in p.items()} for p in periods]
R['hc_now'] = bv(cur, cur['hc']).tolist()
G = R.pop('gainers')
def gtab(g):
    rows = []
    for bi in range(NB):
        x = g[g.pb == bi]; y = x[x.gain > 0]
        rows.append(dict(band=LAB[bi], n=len(x), gainers=len(y), share=round(len(y) / max(len(x), 1), 3), med_gain=float(y.gain.median()) if len(y) else 0,
                         landed_491_500=int((y.qb == 12).sum()), landed_501_600=int((y.qb == 13).sum()), landed_601=int((y.qb == 14).sum()), med_after=float(y.post.median()) if len(y) else 0))
    vc = g[g.gain > 0].gain.round().value_counts(); return dict(rows=rows, total=int((g.gain > 0).sum()), gain_sizes={int(k): int(v) for k, v in vc.items() if v >= 100})
R['gainers_all'] = gtab(G); R['gainers_hc'] = gtab(G[G.hc.astype(bool)])
json.dump(R, open(f'/home/claude/work/sandbox/data/flows_{tag}_s{seed}.json', 'w'), indent=1)
print('ok', tag, seed, 'periods', len(R['periods']), 'gainers', R['gainers_all']['total'], 'hc gainers', R['gainers_hc']['total'])
