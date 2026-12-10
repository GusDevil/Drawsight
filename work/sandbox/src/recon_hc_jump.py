"""Healthcare-eligible counts at Dec 6 just before and just after the sandbox reconciles to IRCC's Dec 6 count."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
C = {"lib_w": "/home/claude/work/sandbox/data/library_w1.npz", "nom_beta0": -1.0, "nom_in_boost": 5.0, "learn_nom": 0.0, "eta_band": 0.3}
P, _, _ = RN.run({**RN.PRM, **FINAL, **C}, seed=7, verbose=False, stop_before=E.day('2026-12-07'))
ev = RN.load_events('2026-12-01', '2100-01-01'); d7, kind, snap, rnd = ev[0]
t = d7; P.advance(E.day('2026-11-26'), t)
def hc(tag):
    ix = P.ids(); s, cdn = P.score(t, ix, parts=True); el = P.eligible(t, 'Healthcare', ix, cdn)
    r = {f'{lo}-{hi}': int((el & (s >= lo) & (s <= hi)).sum()) for lo, hi in ((471, 480), (481, 490), (491, 500), (501, 520), (521, 600), (601, 2000))}
    r['all'] = int(el.sum()); r['pool'] = len(ix); print(tag, r, flush=True); return r
a = hc('before reconcile'); P.snapshot(t, snap, E.day('2026-11-23')); b = hc('after reconcile')
json.dump(dict(before=a, after=b), open('/home/claude/work/sandbox/data/recon_hc_jump_dec6.json', 'w'), indent=1)
