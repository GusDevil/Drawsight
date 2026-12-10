"""Healthcare-occupation invitees by round type and stream (sandbox, Apr 13 2025 - Aug 31 2026) vs IRCC (2025 + Jan-Aug 2026:
12,418 in Canada, 11,005 abroad, all rounds; healthcare-round ITAs in the same period ~22,500)."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E, tables as TB
from final_bt import FINAL
prm = dict(RN.PRM, **FINAL); prm.update(json.loads(sys.argv[2]) if len(sys.argv) > 2 else {})
rows = []
def hook(P, d, rec):
    if d > E.day('2026-08-31'): return
    inv = P._inv; s, cdn = P.score(d, inv, parts=True); nom = P.nominated[inv]
    hc = np.array([P.codes[c] in TB.HC_2025 for c in P.noc[inv]])
    cec = P.incan[inv] & (cdn >= 1) & ~nom
    rows.append(dict(kind=rec['kind'], hc_in=int((hc & cec).sum()), hc_ab=int((hc & ~cec & ~nom).sum()), hc_pnp=int((hc & nom).sum()), n=len(inv),
                     hc_in_501=int((hc & cec & (s >= 501)).sum())))
P, snaps, rounds = RN.run(prm, seed=int(sys.argv[1]), verbose=False, hooks=hook)
R = pd.DataFrame(rows).groupby('kind').sum(); print(R.to_string()); print('totals', R[['hc_in', 'hc_ab', 'hc_pnp']].sum().to_dict())
