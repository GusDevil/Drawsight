"""Dec 9 ~01:35: program-blind healthcare factor per 50-point range for new profiles. f_h = IRCC healthcare count / model healthcare
count on Oct 19 (model replayed without the reset; both programs together, so the model's program-mix error before Oct 19 cannot inflate
it). Non-healthcare groups get the factor that keeps each cell's total. Reason: before the reset the model had 12% too few healthcare
at 451-500 and 7% too many at 401-450 (healthcare shifted down in score), consistent with its healthcare-round bias of -2.4.
Writes data/hc_range_fix_oct19.json in the new_grp_fix format (edges, F, S)."""
import json, numpy as np
D = '/home/claude/work/sandbox/data/'; T = json.load(open(D + 'occ_targets_oct19.json'))
M = np.mean([np.array(json.load(open(D + f'backcheck_base_s{s}.json'))['oct19']['M']) for s in (7, 11)], 0)
keys = ['1_0', '1_20', '1_40', '1_70', '0_0', '0_20', '0_40', '0_70']; K = len(T['ranges']); F = np.ones((K, 2, 8)); S = np.zeros((K, 2, 8)); fh = np.ones(K)
for k, rg in enumerate(T['ranges']):
    hi = 0.0
    for c, p in ((1, 'CEC'), (0, 'FSW')):
        ni = rg['n_file'] * (rg['cec_share'] if c else 1 - rg['cec_share']); d = dict(rg[p]) if isinstance(rg[p], list) else rg[p]
        sh = np.array([d[kk] for kk in keys]); hi += ni * sh[:4].sum() / max(sh.sum(), 1e-9); S[k, c] = (M[k, c] + 5) / (M[k, c].sum() + 40)
    hm = M[k, :, :4].sum()
    if hi >= 300 and hm >= 300: fh[k] = float(np.clip(hi / hm, 0.5, 2.0))
    for c in (0, 1):
        ph = S[k, c, :4].sum(); fn = (1 - fh[k] * ph) / (1 - ph); F[k, c, :4] = fh[k]; F[k, c, 4:] = fn
json.dump(dict(edges=T['edges'], F=F.round(4).tolist(), S=S.round(5).tolist(), fh=fh.round(3).tolist()), open(D + 'hc_range_fix_oct19.json', 'w'))
print('healthcare factor by range', dict(zip([r['lo'] for r in T['ranges']], fh.round(3))))
