"""Fingerprint of a post-Nov-3 entry surge: in-Canada workers in high-wage (listed) occupations creating profiles after the
reform (pre-reform score in a range, plus their occupation points). Fit its size, with local exits, to the real Nov 22 miss."""
import sys, json, copy, numpy as np
from scipy.optimize import nnls
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
prm = dict(RN.PRM, **FINAL)
P0, snaps, rounds = RN.run(prm, seed=7, verbose=False, stop_before=E.day('2026-11-23'))
ev = RN.load_events('2026-11-01'); d23, _, snap22, _ = ev[0]; t28 = E.day('2026-10-28')
def play(mod=None):
    P = copy.deepcopy(P0); P.advance(t28, E.NOV3); P.nov3(E.NOV3)
    if mod: mod(P)
    P.advance(E.NOV3, d23); return P.bands(d23).astype(float), P
base, _ = play(); miss = np.array(snap22, float) - base
def surge(lo, hi, n=1000):
    def m(P):
        lib = P.lib; tm = lib.sample_score('in', P.rng.integers(lo, hi + 1, n), P.rng)
        new = P.add('in', tm, E.NOV3 + 9, P.rng.integers(E.NOV3, E.NOV3 + 19, n), settle=False)
        listed = np.flatnonzero(P.tier > 0); w = P.base['in'][listed]; P.noc[new] = listed[P.rng.choice(len(listed), n, p=w / w.sum())]
        P.cdn_start[new] = np.minimum(P.cdn_start[new], E.NOV3 - 400)
    return m
fps = {}
for lo, hi in ((390, 430), (420, 465), (440, 480)):
    b, P = play(surge(lo, hi)); fps[f'listed surge pre {lo}-{hi}'] = b - base
    print(f'listed surge pre {lo}-{hi}', np.round((b - base)[2:14]).astype(int).tolist(), flush=True)
# local exits (removal) at 351-400 and 411-430 as extra regressors
for lo, hi, bi in ((351, 400, 2), (411, 420, 4), (421, 430, 5)):
    v = np.zeros(len(base)); v[bi] = -1000; fps[f'exits {lo}-{hi}'] = v
W = slice(2, 14); names = list(fps); A = np.array([fps[k][W] for k in names]).T / 1000.0
coef, res = nnls(A, miss[W]); fit = A @ coef
print('miss  ', np.round(miss[W]).astype(int).tolist()); print('fit   ', np.round(fit).astype(int).tolist())
print('left  ', np.round(miss[W] - fit).astype(int).tolist(), '| sum|miss|', int(np.abs(miss[W]).sum()), '-> sum|left|', int(np.abs(miss[W] - fit).sum()))
print({k: int(round(c * 1000)) for k, c in zip(names, coef)})
json.dump(dict(miss=miss.tolist(), fps={k: v.tolist() for k, v in fps.items()}, coef=dict(zip(names, (coef * 1000).tolist()))), open('/home/claude/work/sandbox/data/nov22_surge.json', 'w'))
