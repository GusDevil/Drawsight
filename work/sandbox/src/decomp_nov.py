import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
prm = dict(RN.PRM, eta_cec=1.4, om_cec=0.6, eta_fr=1.4, om_fr=0.6, eta_cat=1.4, om_cat=0.6, win=30, learn_inflow=0.25, shrink=0.04)
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 7
P, snaps, rounds = RN.run(prm, seed=seed, verbose=False, stop_before=E.day('2026-11-23'))
ev = RN.load_events('2026-11-01'); d23, _, snap22, pay23 = ev[0]
def hc(t, lab):
    ix = P.ids(); s, cdn = P.score(t, ix, parts=True); el = P.eligible(t, 'Healthcare', ix, cdn)
    print(f'{lab:38s} healthcare >491 {int((el & (s > 491)).sum()):5d}  >475 {int((el & (s > 475)).sum()):5d}  | all 501-600 {int(((s >= 501) & (s <= 600)).sum())}')
    return ix, s, el
t28 = E.day('2026-10-28'); hc(t28, 'Oct 28 (after last round)')
P.advance(t28, E.NOV3); hc(E.NOV3 - 1e-9 if False else E.NOV3, 'Nov 3 before offers (LMIF in score)')
P.nov3(E.NOV3); hc(E.NOV3, 'Nov 3 after offers')
inflow_before = P.inflow.copy()
P.advance(E.NOV3, d23); hc(d23, 'Nov 23 before reconcile (inflow only)')
sp, corr = P.snapshot(d23, snap22, E.day('2026-10-26'))
hc(d23, 'Nov 23 after Nov 22 reconcile')
print('band   pred    actual   corr   inflow/day before -> after')
for bi, (nm, lo, hi) in enumerate(E.BANDS):
    print(f'{lo:4d}-{hi:<4d} {sp[bi]:8.0f} {snap22[bi]:8.0f} {corr[bi]:7.0f}   {inflow_before[bi]:6.1f} -> {P.inflow[bi]:6.1f}')
