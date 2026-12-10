import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E, tables as TB
prm = dict(RN.PRM, eta_cec=1.4, om_cec=0.6, eta_fr=1.4, om_fr=0.6, eta_cat=1.4, om_cat=0.6, win=30, learn_inflow=0.25, shrink=0.04)
out = []
def hook(P, d, rec):
    if d >= E.day('2026-11-20'):
        ix = P.ids(); s, cdn = P.score(d, ix, parts=True)
        for k in ('STEM', 'Healthcare', 'CEC'):
            el = P.eligible(d, k, ix, cdn); out.append((str(pd.Timestamp('2024-01-01') + pd.Timedelta(days=int(d)))[:10], rec.get('kind') if isinstance(rec, dict) else None, k, int((el & (s > 491)).sum()), int((el & (s >= 547)).sum())))
P, snaps, rounds = RN.run(prm, seed=int(sys.argv[1]) if len(sys.argv) > 1 else 7, verbose=False, hooks=hook)
R = pd.DataFrame(rounds); R['date'] = pd.Timestamp('2024-01-01') + pd.to_timedelta(R.day, 'D')
print(R[R.date >= '2026-08-25'][['date', 'kind', 'size', 'pred', 'actual']].to_string() if 'size' in R else R[R.date >= '2026-08-25'].to_string())
for o in out: print(o)
