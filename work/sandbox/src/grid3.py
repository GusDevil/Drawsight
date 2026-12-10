import sys, json, itertools, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
i = int(sys.argv[1]); seed = int(sys.argv[2])
G = list(itertools.product([0.6, 1.0, 1.4], [0.3, 0.6], [0.04, 0.12]))
eta, om, lam = G[i]
prm = dict(RN.PRM, eta_cec=eta, om_cec=om, eta_fr=eta, om_fr=om, eta_cat=eta, om_cat=om, win=30, learn_inflow=0.25, shrink=lam)
diag = {}
def hook(P, d, rec):
    if rec['kind'] == 'Healthcare':
        ix = P.ids(); s, cdn = P.score(d, ix, parts=True); el = P.eligible(d, 'Healthcare', ix, cdn)
        diag[str(d)] = int((el & (s >= 450) & (s <= 474)).sum()) / 25.0      # healthcare per point at 450-474 after the round
P, snaps, rounds = RN.run(prm, verbose=False, seed=seed, hooks=hook)
R = pd.DataFrame(rounds); R['err'] = R.pred - R.actual; R['date'] = pd.Timestamp('2024-01-01') + pd.to_timedelta(R.day, 'D')
out = {}
for half, (a, b) in (('fit', ('2025-07-01', '2026-03-31')), ('test', ('2026-04-01', '2026-12-31'))):
    g = R[(R.date >= a) & (R.date <= b)]
    out[half] = {k: round(float(x.err.abs().mean()), 2) for k, x in g.groupby('kind') if k in ('CEC', 'French', 'Healthcare')}
t = E.day('2026-11-26'); ix = P.ids(); s, cdn = P.score(t, ix, parts=True); el = P.eligible(t, 'Healthcare', ix, cdn)
out['hc_above491_nov26'] = int((el & (s > 491)).sum()); out['hc_per_point_450_474'] = diag
out['tilt_hc'] = [round(float(P.tilt['Healthcare'][x]), 2) for x in (420, 450, 470, 490, 510, 540)]
json.dump(dict(i=i, eta=eta, om=om, lam=lam, seed=seed, **out), open(f'/home/claude/work/sandbox/data/g3_{i}_{seed}.json', 'w')); print(i, eta, om, lam, out['fit'], out['test'], out['hc_above491_nov26'])
