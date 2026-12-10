"""Who did the Dec 6 reconcile add at 501-600? Healthcare share of (a) blocks already at 501-600 before IRCC's Dec 6 count, (b) blocks the
reconcile would add there (generic entrants at the learned mix), and the healthcare tilt by score."""
import sys, json, copy, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
C = {"lib_w": "/home/claude/work/sandbox/data/library_w1.npz", "nom_beta0": -1.0, "nom_in_boost": 5.0, "learn_nom": 0.0, "eta_band": 0.3}
P, _, _ = RN.run({**RN.PRM, **FINAL, **C}, seed=7, verbose=False, stop_before=E.day('2026-12-07'))
t = E.day('2026-12-06'); P.advance(E.day('2026-11-26'), t)
def hc_share(ix):
    s, cdn = P.score(t, ix, parts=True); el = P.eligible(t, 'Healthcare', ix, cdn); return float(el.mean()), s
ix = P.ids(); sh, s = hc_share(ix)
out = {}
for lo, hi in ((471, 480), (481, 490), (491, 500), (501, 520), (521, 600)):
    m = (s >= lo) & (s <= hi); out[f'pool {lo}-{hi}'] = round(float(P.eligible(t, 'Healthcare', ix[m], P.score(t, ix[m], parts=True)[1]).mean()), 3)
bi = [i for i, b in enumerate(E.BANDS) if b[1] == 501][0]
Q = copy.deepcopy(P); new = Q.enter_band(bi, 1382, t, t - 14); s2, c2 = Q.score(t, new, parts=True)
out['reconcile adds at 501-600 (1,382 generic)'] = round(float(Q.eligible(t, 'Healthcare', new, c2).mean()), 3)
out['of which in Canada'] = round(float(Q.incan[new].mean()), 3)
out['pool 501-600 in Canada'] = round(float(P.incan[ix[(s >= 501) & (s <= 600)]].mean()), 3)
out['healthcare tilt at 480/490/500/510/530/560'] = [round(float(P.tilt['Healthcare'][x]), 2) for x in (480, 490, 500, 510, 530, 560)]
print(json.dumps(out, indent=1)); json.dump(out, open('/home/claude/work/sandbox/data/recon_hc_share_dec6.json', 'w'), indent=1)
