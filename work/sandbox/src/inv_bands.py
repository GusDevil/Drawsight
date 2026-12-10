import sys, numpy as np, pandas as pd, json
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
prm = dict(RN.PRM, eta_cec=1.4, om_cec=0.6, eta_fr=1.4, om_fr=0.6, eta_cat=1.4, om_cat=0.6, win=30, learn_inflow=0.25, shrink=0.04)
if len(sys.argv) > 2: prm.update(json.loads(sys.argv[2]))
B = (('461-470', 461, 470), ('471-480', 471, 480), ('481-490', 481, 490), ('491-500', 491, 500), ('501+', 501, 5000))
out = []
def hook(P, d, rec):
    if rec['kind'] != 'Healthcare': return
    inv = P._inv; s = P.score(d, inv)
    out.append(dict(date=str((E.D0 + pd.Timedelta(days=int(d))).date()), cut=rec['actual'], n=len(inv), **{b: int(((s >= lo) & (s <= hi)).sum()) for b, lo, hi in B}))
P, snaps, rounds = RN.run(prm, seed=int(sys.argv[1]) if len(sys.argv) > 1 else 7, verbose=False, hooks=hook)
print(pd.DataFrame(out).to_string(index=False))
