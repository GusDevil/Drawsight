"""Trace healthcare-eligible counts above 500 through the forecast steps: old path (replay to Nov 26, simulate on) vs new path
(replay through IRCC's Dec 6 count and Dec 7 round)."""
import sys, json, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
C = {"lib_w": "/home/claude/work/sandbox/data/library_w1.npz", "nom_beta0": -1.0, "nom_in_boost": 5.0, "learn_nom": 0.0, "eta_band": 0.3}
mode = sys.argv[1]; prm = {**RN.PRM, **FINAL, **C}
P, _, _ = RN.run(prm, seed=7, verbose=False, end=('2026-11-26' if mode == 'old' else None))
t = E.day('2026-11-26') if mode == 'old' else E.day('2026-12-07')
def hc(tag, d):
    ix = P.ids(); s, cdn = P.score(d, ix, parts=True); el = P.eligible(d, 'Healthcare', ix, cdn); ph = P.eligible(d, 'Physicians', ix, cdn); fr = P.eligible(d, 'French', ix, cdn)
    print(mode, tag, 'hc 492-500', int((el & (s >= 492) & (s <= 500)).sum()), '| hc 501-600', int((el & (s >= 501) & (s <= 600)).sum()), '| hc 601+', int((el & (s > 600)).sum()),
          '| physicians', int(ph.sum()), '| French-eligible hc >500', int((el & fr & (s > 500)).sum()), '| French total', int(fr.sum()), flush=True)
hc('start', t)
for d, kind, size in ((E.day('2026-12-07'), 'PNP', None), (E.day('2026-12-09'), 'French', 5000), (E.day('2026-12-09'), 'Physicians', 250), (E.day('2026-12-10'), 'HC?', None)):
    if d <= t and mode == 'new': continue
    P.advance(t, d); t = d; hc(f'{E.D0 + __import__("pandas").Timedelta(days=d)} before {kind}', d)
    if kind == 'PNP': ix = P.ids(); k = int(P.nominated[ix].sum()); P.round(d, 'PNP', max(1, int(k * 0.95)))
    elif kind == 'Physicians':
        ix = P.ids(); s_, c_ = P.score(d, ix, parts=True); k = int(P.eligible(d, 'Physicians', ix, c_).sum())
        if k: P.round(d, 'Physicians', k)
    elif kind == 'French': P.round(d, 'French', size)
    hc(f'after {kind}', d)
