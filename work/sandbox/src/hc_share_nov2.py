"""Dec 8: healthcare share of each IRCC band (non-nominees) on Nov 2 2026, the day before the rescore, and of 441-475 (the pile the
pile_share scenarios set). Usage: hc_share_nov2.py <seed> '<prm json>' <tag>"""
import sys, json, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
seed, extra, tag = int(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3]; prm = {**RN.PRM, **FINAL, **extra}
P, _, _ = RN.run(prm, seed=seed, verbose=False, stop_before=E.NOV3); T = E.NOV3 - 1; P.advance(P._t_last, T)
ix = P.ids(); s, cdn = P.score(T, ix, parts=True); nm = ~P.nominated[ix]; hc = P.eligible(T, 'Healthcare', ix, cdn) & nm; inc = P.incan[ix] & (cdn >= 1)
R = dict(tag=tag, seed=seed)
for lab, lo, hi in (('441-475', 441, 475), ('451-475', 451, 475), ('476-490', 476, 490), ('476-500', 476, 500), ('491-500', 491, 500), ('451-500', 451, 500), ('401-450', 401, 450), ('501-550', 501, 550)):
    m = nm & (s >= lo) & (s <= hi); R[lab] = dict(n=int(m.sum()), hc=int((m & hc).sum()), share=round(float((m & hc).sum() / max(m.sum(), 1)), 4),
                                                   hc_cec=int((m & hc & inc).sum()), hc_fsw=int((m & hc & ~inc).sum()))
print(json.dumps(R))
