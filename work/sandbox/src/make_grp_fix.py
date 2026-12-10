"""Dec 9: F = IRCC Oct 19 share / model's own pre-reset share, per 50-point range x program x 8 occupation groups (from oct19_backcheck
base runs, seeds 7 and 11). Pseudo-count 5 per group; F clipped to [1/3, 3]; ranges with fewer than 200 IRCC people in a program -> F 1.
Writes data/new_grp_fix_oct19.json (edges, F, S = model share used as the draw mix)."""
import json, numpy as np
D = '/home/claude/work/sandbox/data/'; T = json.load(open(D + 'occ_targets_oct19.json'))
M = np.mean([np.array(json.load(open(D + f'backcheck_base_s{s}.json'))['oct19']['M']) for s in (7, 11)], 0)
keys = ['1_0', '1_20', '1_40', '1_70', '0_0', '0_20', '0_40', '0_70']; K = len(T['ranges']); F = np.ones((K, 2, 8)); S = np.zeros((K, 2, 8))
for k, rg in enumerate(T['ranges']):
    for c, p in ((1, 'CEC'), (0, 'FSW')):
        ni = rg['n_file'] * (rg['cec_share'] if c else 1 - rg['cec_share']); d = dict(rg[p]) if isinstance(rg[p], list) else rg[p]
        sh = np.array([d[kk] for kk in keys]); I = ni * sh / max(sh.sum(), 1e-9)
        si = (I + 5) / (I.sum() + 40); sm = (M[k, c] + 5) / (M[k, c].sum() + 40); S[k, c] = sm
        if ni >= 200 and M[k, c].sum() >= 200: F[k, c] = np.clip(si / sm, 1 / 3, 3)
json.dump(dict(edges=T['edges'], F=F.round(4).tolist(), S=S.round(5).tolist()), open(D + 'new_grp_fix_oct19.json', 'w'))
np.set_printoptions(precision=2, suppress=True, linewidth=160)
for k in range(5, 9): print(T['ranges'][k]['lo'], 'CEC', F[k, 1], ' FSW', F[k, 0])
