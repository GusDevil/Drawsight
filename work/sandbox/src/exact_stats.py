import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
P, snaps, rounds = RN.run(dict(RN.PRM, **FINAL), seed=7, verbose=False)
F = pd.DataFrame([dict(kind=r['kind'], **r.get('exact_fix', {})) for r in rounds if 'exact_fix' in r]).fillna(0)
print(F.groupby('kind')[['off', 'on', 'created', 'adjusted']].sum().astype(int).to_string())
ix = P.ids(); print('alive blocks', len(ix), '| with a nonzero offset', int((P.adj[ix] != 0).sum()), '| mean |offset| among them', round(float(np.abs(P.adj[ix][P.adj[ix] != 0]).mean()), 2) if (P.adj[ix] != 0).any() else 0)
