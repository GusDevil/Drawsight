"""All 1-3 mechanism combinations (old + new fingerprints) vs the Nov 22 miss, leave-one-band-out CV (noise floor from nov22_combos)."""
import json, itertools, numpy as np
from scipy.optimize import nnls
D = '/home/claude/work/sandbox/data/'
fp = json.load(open(D + 'nov22_fingerprints.json')); su = json.load(open(D + 'nov22_surge.json')); rl = json.load(open(D + 'nov22_relabel.json'))
nz = json.load(open(D + 'nov22_combos.json'))
miss = np.array(fp['miss'], float)[2:14]
mech = {k: np.array(v[2:14]) for k, v in fp['fp'].items() if 'profiles at' not in k and 'exits at' not in k}
mech.update({k: np.array(v[2:14]) for k, v in su['fps'].items() if k.startswith('listed')})
mech.update({k: np.array(v[2:14]) for k, v in rl.items()})
names = list(mech); out = []
for r in (1, 2, 3):
    for c in itertools.combinations(names, r):
        A = np.array([mech[k] for k in c]).T / 1000.0
        coef, _ = nnls(A, miss); res = miss - A @ coef; cv = []
        for b in range(12):
            m = np.ones(12, bool); m[b] = False; cb, _ = nnls(A[m], miss[m]); cv.append(miss[b] - A[b] @ cb)
        out.append(dict(combo=list(c), scale=[round(x, 2) for x in coef], fit_rmse=float(np.sqrt(np.mean(res ** 2))), cv_rmse=float(np.sqrt(np.mean(np.square(cv)))), res=res.round().tolist()))
out.sort(key=lambda o: o['cv_rmse'])
print('mechanisms', len(names), 'combinations', len(out), '| no-mechanism RMSE', round(float(np.sqrt(np.mean(miss ** 2)))), '| noise RMSE', round(nz['noise_rmse']))
for o in out[:15]: print(round(o['cv_rmse']), round(o['fit_rmse']), o['combo'], o['scale'])
print('best single:'); [print(' ', round(o['cv_rmse']), o['combo'], o['scale']) for o in sorted([o for o in out if len(o['combo']) == 1], key=lambda o: o['cv_rmse'])[:6]]
json.dump(dict(n_mech=len(names), n_combos=len(out), base_rmse=float(np.sqrt(np.mean(miss ** 2))), noise_rmse=nz['noise_rmse'], top=out[:40], singles=sorted([o for o in out if len(o['combo']) == 1], key=lambda o: o['cv_rmse']), mech=names), open(D + 'nov22_combos2.json', 'w'), indent=1)
