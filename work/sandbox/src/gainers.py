"""Who gained CRS points on Nov 3 2026, and where they sit: the sandbox's pool as of Nov 26 2026 (every band and round matched to
IRCC exactly up to that date). Pre-reform score = today's score without the Nov 3 occupation points and job-offer points."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E, tables as TB
from final_bt import FINAL
seed = int(sys.argv[1]); prm = dict(RN.PRM, **FINAL); prm.update(json.loads(sys.argv[2]) if len(sys.argv) > 2 else {})
P, snaps, rounds = RN.run(prm, seed=seed, verbose=False)
t = E.day('2026-11-26'); ix = P.ids(); s, cdn = P.score(t, ix, parts=True); nom = P.nominated[ix]
lm = np.where(P.incan[ix] & (cdn >= 1), P.tier[P.noc[ix]], 0); of = P.offer[ix].astype(int); pre = s - lm - of
gain = (lm > 0) | (of > 0); hc = P.eligible(t, 'Healthcare', ix, cdn); codes = np.array(P.codes)[P.noc[ix]]
keep = ~nom
def bands(v, m, edges=(0, 351, 401, 421, 441, 451, 461, 471, 476, 481, 486, 491, 492, 501, 511, 521, 541, 561, 601)):
    out = {}
    for a, b in zip(edges[:-1], edges[1:]):
        lab = f'{a}-{b - 1}' if b - a > 1 else f'{a}'
        out[lab] = int((m & (v >= a) & (v < b)).sum())
    out['601+'] = int((m & (v >= 601)).sum()); return out
R = dict(seed=seed)
for lab, m in (('pool', keep), ('healthcare', keep & hc)):
    g = m & gain
    R[lab] = dict(n=int(m.sum()), gainers=int(g.sum()), share=round(float(g.sum() / m.sum()), 3),
                  by_type={'+20': int((g & (lm == 20) & (of == 0)).sum()), '+40': int((g & (lm == 40) & (of == 0)).sum()), '+70': int((g & (lm == 70) & (of == 0)).sum()),
                           'offer only': int((g & (lm == 0) & (of > 0)).sum()), 'both': int((g & (lm > 0) & (of > 0)).sum())},
                  in_canada=int((g & P.incan[ix]).sum()), abroad=int((g & ~P.incan[ix]).sum()),
                  mean_gain=round(float((lm + of)[g].mean()), 1), pre_bands=bands(pre, g), post_bands=bands(s, g),
                  pre_q=[int(np.percentile(pre[g], q)) for q in (10, 25, 50, 75, 90)], post_q=[int(np.percentile(s[g], q)) for q in (10, 25, 50, 75, 90)],
                  crossed_491=int((g & (pre <= 491) & (s > 491)).sum()), above_491_now=int((m & (s > 491)).sum()), gainers_above_491=int((g & (s > 491)).sum()),
                  nongainers_bands=bands(s, m & ~gain))
# healthcare gainers by occupation
g = keep & hc & gain; rows = []
for c in pd.Series(codes[g]).value_counts().index[:15]:
    mm = g & (codes == c)
    rows.append(dict(code=c, n=int(mm.sum()), tier=int(P.tier[P.code_i[c]]), offer_only=int((mm & (lm == 0)).sum()), pre_med=int(np.median(pre[mm])), pre_p10=int(np.percentile(pre[mm], 10)),
                     pre_p90=int(np.percentile(pre[mm], 90)), post_med=int(np.median(s[mm])), above_491=int((mm & (s > 491)).sum()), crossed_491=int((mm & (pre <= 491) & (s > 491)).sum())))
R['hc_by_occupation'] = rows
# competition above 491, by kind
m = keep & hc & (s > 491)
R['hc_above_491_makeup'] = dict(total=int(m.sum()), gainers_crossed=int((m & gain & (pre <= 491)).sum()), gainers_already_above=int((m & gain & (pre > 491)).sum()),
                                no_gain=int((m & ~gain).sum()), in_canada=int((m & P.incan[ix]).sum()), abroad=int((m & ~P.incan[ix]).sum()), french=int((m & P.french[ix]).sum()))
R['ref_rank_nov26'] = int((keep & hc & ((s > 491) | ((s == 491) & (P.created[ix] < E.day('2026-01-02'))))).sum()) + 1
print(json.dumps(R))
