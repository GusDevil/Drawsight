"""More fingerprints for the Nov 22 miss (Dec 3 audit): (1) more low-score in-Canada workers in listed occupations than the
sandbox assumes (relabel a share of unlisted in-Canada blocks at a score range to listed codes just before Nov 3);
(2) a generic entry surge (all classes) at 431-500; (3) fewer profile exits after the reform (people staying for the new points)."""
import sys, json, copy, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
prm = dict(RN.PRM, **FINAL)
P0, _, _ = RN.run(prm, seed=7, verbose=False, stop_before=E.day('2026-11-23'))
d23 = RN.load_events('2026-11-01')[0][0]; t28 = E.day('2026-10-28')
def play(pre=None, post=None, pp=None):
    P = copy.deepcopy(P0); P.rng = np.random.default_rng(1000)
    if pp: P.p.update(pp)
    P.advance(t28, E.NOV3)
    if pre: pre(P)
    P.nov3(E.NOV3)
    if post: post(P)
    P.advance(E.NOV3, d23); return P.bands(d23).astype(float)
base = play()
def relabel(lo, hi, share):
    def m(P):
        ix = P.ids(); s, cdn = P.score(E.NOV3, ix, parts=True)
        c = ix[P.incan[ix] & (cdn >= 1) & (P.tier[P.noc[ix]] == 0) & (s >= lo) & (s <= hi) & ~P.nominated[ix]]
        pick = c[P.rng.random(len(c)) < share]; lc = np.flatnonzero(P.tier > 0); w = P.base['in'][lc]
        P.noc[pick] = lc[P.rng.choice(len(lc), len(pick), p=w / w.sum())]; m.n = len(pick)
    return m
fps = {}
for lo, hi in ((351, 400), (401, 430), (431, 470)):
    f = relabel(lo, hi, 0.2); b = play(pre=f); fps[f'in-Canada {lo}-{hi}: 20% more listed'] = (b - base).tolist()
    print(f'relabel {lo}-{hi} n={f.n}', np.round((b - base)[2:14]).astype(int).tolist(), flush=True)
def gen_surge(n=1000, lo=431, hi=500):
    def m(P):
        bis = [i for i, bb in enumerate(E.BANDS[:E.NB - 1]) if bb[1] >= lo and bb[2] <= hi]
        for bi in bis: P.enter_band(bi, n // len(bis), E.NOV3 + 9, E.NOV3)
    return m
b = play(post=gen_surge()); fps['generic entrants 431-500 (+1,000)'] = (b - base).tolist(); print('generic', np.round((b - base)[2:14]).astype(int).tolist(), flush=True)
b = play(pp=dict(exit_rate=prm['exit_rate'] * 0.5)); fps['exit rate x0.5'] = (b - base).tolist(); print('exit x0.5', np.round((b - base)[2:14]).astype(int).tolist(), flush=True)
json.dump(fps, open('/home/claude/work/sandbox/data/nov22_relabel.json', 'w'))
