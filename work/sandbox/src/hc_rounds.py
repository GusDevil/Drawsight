import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
prm = dict(RN.PRM, eta_cec=1.4, om_cec=0.6, eta_fr=1.4, om_fr=0.6, eta_cat=1.4, om_cat=0.6, win=30, learn_inflow=0.25, shrink=0.04)
rows = []
def hook(P, d, rec):
    pass
P, snaps, rounds = RN.run(prm, seed=int(sys.argv[1]), verbose=False)
R = pd.DataFrame(rounds); R['date'] = pd.Timestamp('2024-01-01') + pd.to_timedelta(R.day, 'D')
print(R[R.kind == 'Healthcare'][['date', 'size', 'pred', 'actual']].to_string())
R.to_csv(f'/home/claude/work/sandbox/data/rounds_seed{sys.argv[1]}.csv', index=False)
