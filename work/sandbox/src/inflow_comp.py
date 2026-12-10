import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
prm = dict(RN.PRM, eta_cec=1.4, om_cec=0.6, eta_fr=1.4, om_fr=0.6, eta_cat=1.4, om_cat=0.6, win=30, learn_inflow=0.25, shrink=0.04)
P, snaps, rounds = RN.run(prm, seed=7, verbose=False, stop_before=E.day('2026-11-23'))
t28 = E.day('2026-10-28'); P.advance(t28, E.NOV3); P.nov3(E.NOV3); n0 = P.n
d23 = E.day('2026-11-23'); P.advance(E.NOV3, d23)
ix = np.arange(n0, P.n); ix = ix[P.alive[ix]]; days = d23 - E.NOV3
s, cdn = P.score(d23, ix, parts=True); el = P.eligible(d23, 'Healthcare', ix, cdn)
b = P.offer[ix] + np.where(P.incan[ix] & (cdn >= 1), P.tier[P.noc[ix]], 0); pre = s - b
print('new entrants Nov 3-23:', len(ix), f'({len(ix)/days:.0f}/day); healthcare-eligible {int(el.sum())} ({el.sum()/days:.1f}/day)')
for lo, hi in ((0, 450), (451, 475), (476, 491), (492, 520), (521, 2000)):
    m = el & (s >= lo) & (s <= hi); mp = el & (pre >= lo) & (pre <= hi)
    print(f'  healthcare at {lo}-{hi}: post-score {m.sum()/days:5.1f}/day (in Canada {(m & P.incan[ix]).sum()/days:4.1f}, with LMIF {(m & (P.tier[P.noc[ix]] > 0) & P.incan[ix] & (cdn >= 1)).sum()/days:4.1f}, offer {(m & (P.offer[ix] > 0)).sum()/days:4.1f}) | pre-score {mp.sum()/days:5.1f}/day')
allm = (s >= 471) & (s <= 500)
print('share of healthcare among all new entrants at post-score 471-500:', round(float(el[allm].mean()), 3), '| at 451-470:', round(float(el[(s >= 451) & (s <= 470)].mean()), 3))
