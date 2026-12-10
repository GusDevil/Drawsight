import sys, json, itertools, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN
i = int(sys.argv[1]); seed = int(sys.argv[2])
G = list(itertools.product([0.4, 0.8, 1.2, 1.6], [0.3, 0.6, 0.9]))     # one (eta, om) pair applied to all three groups; groups chosen separately
eta, om = G[i]
prm = dict(RN.PRM, eta_cec=eta, om_cec=om, eta_fr=eta, om_fr=om, eta_cat=eta, om_cat=om, win=30, learn_inflow=0.25)
P, snaps, rounds = RN.run(prm, verbose=False, seed=seed)
R = pd.DataFrame(rounds); R['err'] = R.pred - R.actual; R['date'] = pd.Timestamp('2024-01-01') + pd.to_timedelta(R.day, 'D')
out = {}
for half, (a, b) in (('fit', ('2025-07-01', '2026-03-31')), ('test', ('2026-04-01', '2026-12-31'))):
    g = R[(R.date >= a) & (R.date <= b)]
    out[half] = {k: round(float(x.err.abs().mean()), 2) for k, x in g.groupby('kind') if k in ('CEC', 'French', 'Healthcare')}
json.dump(dict(i=i, eta=eta, om=om, seed=seed, **out), open(f'/home/claude/work/sandbox/data/g2_{i}_{seed}.json', 'w')); print(i, eta, om, out)
