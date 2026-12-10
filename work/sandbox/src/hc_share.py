import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
prm = dict(RN.PRM, eta_cec=1.4, om_cec=0.6, eta_fr=1.4, om_fr=0.6, eta_cat=1.4, om_cat=0.6, win=30, learn_inflow=0.25, shrink=0.04)
dates = {'2025-11-14': 'before Nov 14 2025 round', '2026-02-20': 'before Feb 20 2026 round', '2026-09-04': 'before Sep 4 2026 round'}
def hook(P, d, rec):
    pass
res = []
def pre_hook(P, d):
    ix = P.ids(); s, cdn = P.score(d, ix, parts=True); el = P.eligible(d, 'Healthcare', ix, cdn)
    out = {}
    for lo, hi in ((441, 450), (451, 460), (461, 470), (471, 475), (476, 480), (481, 490), (491, 500)):
        m = (s >= lo) & (s <= hi); out[f'{lo}-{hi}'] = (round(float(el[m].mean()), 3), int((el & m).sum()))
    return out
# re-run with a stop before each date to read the pool just before those rounds
for dd, lab in dates.items():
    P, snaps, rounds = RN.run(prm, seed=7, verbose=False, stop_before=E.day(dd))
    # bring the pool to the round day (inflow since the previous event), as the run loop does before predicting
    last = max(r['day'] for r in rounds); P.advance(last, E.day(dd))
    print(lab, pre_hook(P, E.day(dd)))
P, snaps, rounds = RN.run(prm, seed=7, verbose=False, stop_before=E.day('2026-11-23'))
P.advance(E.day('2026-10-28'), E.NOV3 - 1)
print('Nov 2 2026 (before Nov 3 points)', pre_hook(P, E.NOV3 - 1))
