import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E, tables as TB
prm = dict(RN.PRM, eta_cec=1.4, om_cec=0.6, eta_fr=1.4, om_fr=0.6, eta_cat=1.4, om_cat=0.6, win=30, learn_inflow=0.25, shrink=0.04)
P, snaps, rounds = RN.run(prm, seed=7, verbose=False, stop_before=E.NOV3)
t = E.NOV3; ix = P.ids()
s0, cdn = P.score(t, ix, parts=True); el = P.eligible(t, 'Healthcare', ix, cdn)
hc = el
# tiers of healthcare codes
codes = np.array(P.codes); hcm = np.array([c in TB.HC_2026 for c in P.codes])
print('tier by healthcare code:', {c: int(P.tier[i]) for i, c in enumerate(P.codes) if hcm[i] and P.tier[i] > 0})
inc = P.incan[ix]; tierv = P.tier[P.noc[ix]]; gets = inc & (cdn >= 1) & (tierv > 0)
print('healthcare blocks alive Nov 2:', int(hc.sum()), 'in Canada:', int((hc & inc).sum()), 'in Canada & cdn>=1 & listed:', int((hc & gets).sum()))
for lo, hi in ((0, 400), (400, 420), (421, 450), (451, 470), (471, 491), (492, 520), (521, 2000)):
    m = hc & (s0 >= lo) & (s0 <= hi); print(f'  {lo}-{hi}: all {int(m.sum())}, in Canada {int((m & inc).sum())}, gets LMIF {int((m & gets).sum())}, tier mix {pd.Series(tierv[m & gets]).value_counts().to_dict()}')
offer_before = P.offer[ix].copy()
P.nov3(E.NOV3); s1, _ = P.score(t, ix, parts=True)
print('healthcare >491 before rescore:', int((hc & (s0 > 491)).sum()), 'after rescore:', int((hc & (s1 > 491)).sum()))
cross = hc & (s0 <= 491) & (s1 > 491)
print('  crossers:', int(cross.sum()), 'via offer:', int((cross & (P.offer[ix] > 0)).sum()), 'via LMIF only:', int((cross & (P.offer[ix] == 0)).sum()))
print('  crossers by code:', pd.Series(codes[P.noc[ix][cross]]).value_counts().head(8).to_dict())
