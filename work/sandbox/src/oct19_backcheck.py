"""Dec 9 ~01:15 (owner: work back from the Oct 19 table). Replays WITHOUT the Oct 19 reset and measures, on Sep 8 and Oct 19, what the model's
own processes (mostly its new-profile occupation draw) had built: healthcare-list primary occupations in total, and the mix of the 8 groups
(healthcare yes/no x Nov 3 tier 0/20/40/70) per IRCC 50-point range x program (CEC / not). Compare with IRCC's Oct 19 table and Sep 8 total.
Usage: oct19_backcheck.py <seed> '<prm json>' <tag>  -> data/backcheck_<tag>_s<seed>.json"""
import sys, json, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
seed, base, tag = int(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3]
prm = {**RN.PRM, **FINAL, **base}; prm.pop('occ_recon', None); prm.pop('occ_delta', None)
T = json.load(open('/home/claude/work/sandbox/data/occ_targets_oct19.json')); edges = np.array(T['edges'])
def measure(P, t):
    ix = P.ids(); s, cdn = P.score(t, ix, parts=True); nmn = ~P.nominated[ix]; s = s - 600 * P.nominated[ix]
    hcm = P.catmask[('Healthcare', '2026')]; tb = np.select([P.tier >= 55, P.tier >= 30, P.tier > 0], [70, 40, 20], 0)
    g = (~hcm[P.noc[ix]]).astype(int) * 4 + np.searchsorted([0, 20, 40, 70], tb[P.noc[ix]]); cec = (P.incan[ix] & (cdn >= 1)).astype(int)
    k = np.clip(np.searchsorted(edges, s, side='right') - 1, 0, len(edges) - 2)
    M = np.zeros((len(edges) - 1, 2, 8)); np.add.at(M, (k[nmn], cec[nmn], g[nmn]), 1)
    return dict(hc_total=int(hcm[P.noc[ix]].sum()), hc_total_nonnom=int((hcm[P.noc[ix]] & nmn).sum()), n=int(len(ix)), M=M.tolist())
out = {}
for lab, day in ((('oct19', '2026-10-20'),) if len(sys.argv) > 4 and sys.argv[4] == 'fast' else (('sep8', '2026-09-09'), ('oct19', '2026-10-20'))):
    P, _, R = RN.run(dict(prm), seed=seed, verbose=False, stop_before=E.day(day)); out[lab] = measure(P, P._t_last)
    if lab == 'oct19':
        out['rounds'] = [dict(day=int(r['day']), kind=r['kind'], size=int(r['size']), pred=int(r['pred']), actual=int(r['actual'])) for r in R
                         if r['kind'] != 'PNP' and r.get('actual') is not None and r.get('pred') is not None and r['day'] >= E.day('2025-07-01')]
json.dump(out, open(f'/home/claude/work/sandbox/data/backcheck_{tag}_s{seed}.json', 'w'))
print(tag, seed, {k: v['hc_total'] for k, v in out.items() if k != 'rounds'})
