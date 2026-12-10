"""Dec 9 08:45 (owner: CEC round of 2,500-6,000 before the healthcare round). One replay per config/seed/pile (standing configs, through
IRCC's last round), then for each CEC size: CEC round Wed Dec 9, physicians round Thu Dec 10 (all eligible, as IRCC does), healthcare
Fri Dec 11. Records the CEC cutoff, healthcare cutoffs by size (+1 backtest correction added later), healthcare candidates above 491
and the line position of a 491 (raw and with the +1 correction). Usage: cec_size_scan.py <cfg> <seed> <pile>"""
import sys, json, copy, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
cfg, seed, pile = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
prm = {**RN.PRM, **FINAL, **json.load(open(f'/home/claude/work/sandbox/data/{cfg}.json')), 'pile_share': pile}
P0, _, _ = RN.run(prm, seed=seed, verbose=False)
t0 = E.day(str(pd.read_csv('/home/claude/work/ee_model/data/ircc_rounds.csv').date.max())[:10])
ref = P0.add_person(t0, E.day('2026-01-02'), age=28, edu=3, clb=np.array([10, 9, 10, 10]), cdn_start=E.day('2025-02-15'), frn=3, noc='0000'); P0.frozen = {int(ref)}
dC, dP, dH = E.day('2026-12-09'), E.day('2026-12-10'), E.day('2026-12-11'); out = dict(cfg=cfg, seed=seed, pile=pile, res={})
for N in (0, 2500, 3000, 3500, 4000, 5000, 6000):
    P = copy.deepcopy(P0); t = t0; r = {}
    P.advance(t, dC); t = dC
    if N:
        r['cec_cutoff'] = int(P.predict(t, 'CEC', N)); P.round(t, 'CEC', N)
    P.advance(t, dP); t = dP
    ix = P.ids(); s_, c_ = P.score(t, ix, parts=True); k = int(P.eligible(t, 'Physicians', ix, c_).sum()); r['phys'] = k
    if k: P.round(t, 'Physicians', k)
    P.advance(t, dH); t = dH
    ix = P.ids(); sc, cdn = P.score(t, ix, parts=True); el = P.eligible(t, 'Healthcare', ix, cdn) & (ix != ref) & ~P.nominated[ix]; s = sc[el]
    pos, _ = P.rank_of(t, 'Healthcare', ref); above = int((s > 491).sum()); n491 = int((s == 491).sum()); n490 = int((s == 490).sum())
    frac = (pos - 1 - above) / max(n491, 1) if pos else 0.0
    r.update(hc_above_491=above, rank=int(pos) if pos else None, rank_c1=round(above + n491 + frac * n490 + 1), ref=int(P.score(t, np.array([ref]))[0]),
             hc_cut={str(z): int(P.predict(t, 'Healthcare', z)) for z in (2500, 3000, 3500, 4000)})
    out['res'][str(N)] = r
print(json.dumps(out))
