import sys, numpy as np, pandas as pd, json
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
prm = dict(RN.PRM, eta_cec=1.4, om_cec=0.6, eta_fr=1.4, om_fr=0.6, eta_cat=1.4, om_cat=0.6, win=30, learn_inflow=0.25, shrink=0.04)
def hook(P, d, rec):
    if rec['kind'] != 'Healthcare' or d < E.day('2026-01-01'): return
    inv = P._inv; s = P.score(d, inv); m = s >= 501
    nom = P.nominated[inv][m]; inc = P.incan[inv][m]; fr = P.french[inv][m]
    print(str((E.D0 + pd.Timedelta(days=int(d))).date()), 'healthcare invitees 501+:', int(m.sum()), '| nominated', int(nom.sum()), '| in Canada', int((inc & ~nom).sum()), '| abroad', int((~inc & ~nom).sum()), '| French', int((fr & ~nom).sum()))
    sc = s[m & ~P.nominated[inv]]
    print('   score bands (non-nominated):', {f'{a}-{b}': int(((sc >= a) & (sc <= b)).sum()) for a, b in ((501, 510), (511, 520), (521, 540), (541, 600), (601, 2000))})
    sc_in = s[m & ~P.nominated[inv] & P.incan[inv]]
    print('   in-Canada score bands:', {f'{a}-{b}': int(((sc_in >= a) & (sc_in <= b)).sum()) for a, b in ((501, 510), (511, 520), (521, 540), (541, 600))})
P, snaps, rounds = RN.run(prm, seed=7, verbose=False, hooks=hook)
R = pd.DataFrame(rounds); R['date'] = E.D0 + pd.to_timedelta(R.day, 'D')
print(R[(R.kind == 'CEC') & (R.date >= '2026-01-01')][['date', 'size', 'pred', 'actual']].to_string())
