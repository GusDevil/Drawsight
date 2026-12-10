"""Are the blocks built right? Compare the sandbox's invitees' attributes (age group, education, Canadian education) with IRCC's
open data on invitees, by program and year (shares; IRCC's file covers ~65% of ITAs, 2026 = Jan-Sep)."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
rows = []
def hook(P, d, rec):
    inv = P._inv
    if not len(inv): return
    s, cdn = P.score(d, inv, parts=True); nom = P.nominated[inv]; cec = P.incan[inv] & (cdn >= 1) & ~nom
    prog = np.where(nom, 'PNP', np.where(cec, 'CEC', 'FSW')); age = ((d - P.birth[inv]) / 365.25).astype(int)
    for i in range(len(inv)):
        rows.append((str((E.D0 + pd.Timedelta(days=int(d))).date()), rec['kind'], prog[i], age[i], int(P.edu[inv[i]]), int(P.cedu[inv[i]]), bool(P.french[inv[i]]), int(s[i] - 600 * nom[i])))
P, snaps, rounds = RN.run(dict(RN.PRM, **FINAL), seed=int(sys.argv[1]) if len(sys.argv) > 1 else 7, verbose=False, hooks=hook)
S = pd.DataFrame(rows, columns=['date', 'kind', 'prog', 'age', 'edu', 'cedu', 'fr', 'score']); S.to_pickle('/home/claude/work/sandbox/data/sandbox_invitees.pkl')
print('saved', len(S))
