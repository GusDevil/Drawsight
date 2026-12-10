"""Calibrate the Nov 3 2026 transition to IRCC's Nov 22 snapshot (the only post-reform snapshot): replay to Oct 28 once, then try
variants of the unknowns (job-offer shares and rule, a one-off surge of new profiles) and score the predicted Nov 22 bands."""
import sys, json, copy, pickle, itertools, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
seed = int(sys.argv[1]); part = int(sys.argv[2]); nparts = int(sys.argv[3])
prm = dict(RN.PRM, **FINAL)
P0, snaps, rounds = RN.run(prm, seed=seed, verbose=False, stop_before=E.day('2026-11-23'))
ev = RN.load_events('2026-11-01'); d23, _, snap22, _ = ev[0]; t28 = E.day('2026-10-28')
grid = []
for oc, (mode, sh), surge in itertools.product((0.02, 0.049, 0.09), (('random', 0.019), ('random', 0.05), ('listed', 0.03), ('listed', 0.08), ('listed', 0.15)), (1.0, 1.25, 1.5)):
    grid.append(dict(offer_cec=oc, offer_mode_ab=mode, offer_abroad=sh if mode == 'random' else 0.019, offer_abroad_listed=sh if mode == 'listed' else 0.0, surge=surge))
out = []
for i, g in enumerate(grid):
    if i % nparts != part: continue
    P = copy.deepcopy(P0); P.p.update(g); P.p['surge_until'] = d23
    P.advance(t28, E.NOV3); P.nov3(E.NOV3); P.advance(E.NOV3, d23)
    pred = P.bands(d23).astype(float); err = pred - snap22
    ix = P.ids(); s, cdn = P.score(d23, ix, parts=True); el = P.eligible(d23, 'Healthcare', ix, cdn)
    w = slice(2, 14)   # bands 351-400 .. 501-600 (0-350 is noise; 601+ is nominations)
    out.append(dict(g, seed=seed, sse=float((err[w] ** 2).sum()), mae=float(np.abs(err[w]).mean()), err=err.astype(int).tolist(),
                    hc_gt491=int((el & (s > 491)).sum()), hc_476_491=int((el & (s >= 476) & (s <= 491)).sum())))
    print(json.dumps(out[-1]), flush=True)
