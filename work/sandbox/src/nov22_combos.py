"""Every combination of structural mechanisms (1-3 at a time) fitted to the Nov 22 miss, with leave-one-band-out cross-validation,
against the simulation's own noise floor (same Oct 28 state, different random draws)."""
import sys, json, copy, itertools, numpy as np
from scipy.optimize import nnls
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
D = '/home/claude/work/sandbox/data/'
fp = json.load(open(D + 'nov22_fingerprints.json')); su = json.load(open(D + 'nov22_surge.json'))
miss = np.array(fp['miss'], float); miss = miss[2:14] if len(miss) == 15 else miss
# noise floor: rerun the no-change base 6 times with fresh random draws
prm = dict(RN.PRM, **FINAL)
P0, _, _ = RN.run(prm, seed=7, verbose=False, stop_before=E.day('2026-11-23'))
d23 = RN.load_events('2026-11-01')[0][0]; t28 = E.day('2026-10-28')
B = []
for s in range(6):
    P = copy.deepcopy(P0); P.rng = np.random.default_rng(1000 + s); P.advance(t28, E.NOV3); P.nov3(E.NOV3); P.advance(E.NOV3, d23)
    B.append(P.bands(d23)[2:14].astype(float))
B = np.array(B); sd = B.std(0, ddof=1); print('noise SD by band', np.round(sd).astype(int).tolist(), '| mean', int(sd.mean()), flush=True)
mech = {k: np.array(v[2:14]) for k, v in fp['fp'].items() if 'profiles at' not in k and 'exits at' not in k}
mech.update({k: np.array(v[2:14]) for k, v in su['fps'].items() if k.startswith('listed')})
names = list(mech); out = []
for r in (1, 2, 3):
    for c in itertools.combinations(names, r):
        A = np.array([mech[k] for k in c]).T / 1000.0
        coef, _ = nnls(A, miss); res = miss - A @ coef
        cv = []
        for b in range(12):
            m = np.ones(12, bool); m[b] = False; cb, _ = nnls(A[m], miss[m]); cv.append(miss[b] - A[b] @ cb)
        out.append(dict(combo=c, coef=(coef * 1000).round().tolist(), sse=float((res ** 2).sum()), cv_rmse=float(np.sqrt(np.mean(np.square(cv)))),
                        res=res.round().tolist()))
base_rmse = float(np.sqrt(np.mean(miss ** 2))); noise_rmse = float(np.sqrt(np.mean(sd ** 2)))
out.sort(key=lambda o: o['cv_rmse'])
print('no-mechanism RMSE', round(base_rmse), '| noise RMSE', round(noise_rmse))
for o in out[:12]: print(round(o['cv_rmse']), round(np.sqrt(o['sse'] / 12)), o['combo'], o['coef'])
best1 = sorted([o for o in out if len(o['combo']) == 1], key=lambda o: o['cv_rmse'])[:5]
print('best single mechanisms:'); [print(' ', round(o['cv_rmse']), o['combo'], o['coef']) for o in best1]
json.dump(dict(noise_sd=sd.tolist(), base_rmse=base_rmse, noise_rmse=noise_rmse, combos=out[:60], n_combos=len(out)), open(D + 'nov22_combos.json', 'w'))
print('combos tested', len(out))
