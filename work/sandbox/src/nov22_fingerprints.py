"""Where does the Nov 22 miss come from? Start from the state just before the Nov 3 change (all IRCC data to Oct 28 matched),
switch candidate mechanisms on/off or scale them, and record each one's effect on the predicted Nov 22 bands. Then explain the
real miss (IRCC Nov 22 - sandbox prediction) as a non-negative mix of these fingerprints."""
import sys, json, copy, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
prm = dict(RN.PRM, **FINAL)
P0, snaps, rounds = RN.run(prm, seed=7, verbose=False, stop_before=E.day('2026-11-23'))
ev = RN.load_events('2026-11-01'); d23, _, snap22, _ = ev[0]; t28 = E.day('2026-10-28')
def play(mod=None, **pp):
    P = copy.deepcopy(P0); P.p.update(pp)
    if mod: mod(P, 'pre')
    P.advance(t28, E.NOV3); P.nov3(E.NOV3)
    if mod: mod(P, 'post')
    P.advance(E.NOV3, d23); return P.bands(d23).astype(float)
base = play(); miss = np.array(snap22, float) - base
out = dict(base=base.tolist(), actual=list(map(float, snap22)), miss=miss.tolist(), fp={})
def tier_up(P, when):    # unlisted in-Canada blocks treated as listed (+20) -- e.g. high-wage list broader in practice
    if when == 'pre':
        P.tier = P.tier.copy(); P.tier[P.tier == 0] = 0
def mk_lmif_scale(f):
    def m(P, when):
        if when == 'pre':
            ix = P.ids(); inc = ix[P.incan[ix]]; nl = inc[P.tier[P.noc[inc]] == 0]
            # move a fraction f of unlisted in-Canada blocks to a listed occupation of the same category group is complex; instead
            # give them +40 directly through an offer-like increment (same arithmetic as the occupation points)
            pick = P.rng.choice(nl, int(f * len(nl)), replace=False); P.offer[pick] = 40
    return m
def mk_offer_ab(f, pts):
    def m(P, when):
        if when == 'post':
            ix = P.ids(); ab = ix[~P.incan[ix] & (P.offer[ix] == 0)]; pick = P.rng.choice(ab, int(f * len(ab)), replace=False); P.offer[pick] = pts
    return m
def mk_offer_in(f, pts):
    def m(P, when):
        if when == 'post':
            ix = P.ids(); inc = ix[P.incan[ix] & (P.offer[ix] == 0)]; pick = P.rng.choice(inc, int(f * len(inc)), replace=False); P.offer[pick] = pts
    return m
def mk_entry(lo, hi, n):
    def m(P, when):
        if when == 'post':
            bi = [i for i, (_, a, b) in enumerate(E.BANDS) if a == lo][0]; P.enter_band(bi, n, E.NOV3 + 10, E.NOV3)
    return m
def mk_exit(lo, hi, n):
    def m(P, when):
        if when == 'post':
            ix = P.ids(); s = P.score(E.NOV3, ix); c = ix[(s >= lo) & (s <= hi)]; P.alive[P.rng.choice(c, min(n, len(c)), replace=False)] = False
    return m
FP = {'in-Canada unlisted +40 (5%)': mk_lmif_scale(0.05), 'abroad offer +50 (2%)': mk_offer_ab(0.02, 50), 'abroad offer +70 (2%)': mk_offer_ab(0.02, 70),
      'abroad offer +100 (2%)': mk_offer_ab(0.02, 100), 'in-Canada offer +20 (2%)': mk_offer_in(0.02, 20), 'in-Canada offer +50 (2%)': mk_offer_in(0.02, 50)}
for lo, hi in ((411, 420), (431, 440), (451, 460), (461, 470), (471, 480), (481, 490), (491, 500), (501, 600)):
    FP[f'+1,000 new profiles at {lo}-{hi}'] = mk_entry(lo, hi, 1000); FP[f'-1,000 exits at {lo}-{hi}'] = mk_exit(lo, hi, 1000)
for k, m in FP.items():
    out['fp'][k] = (play(m) - base).tolist(); print(k, np.round(out['fp'][k][2:14]).astype(int).tolist(), flush=True)
for k, pp in {'retest rate x2': dict(retest_rate=prm['retest_rate'] * 2), 'exit rate x1.5': dict(exit_rate=prm['exit_rate'] * 1.5), 'no LMIF gradient': dict(gamma_listed=0.0)}.items():
    out['fp'][k] = (play(None, **pp) - base).tolist(); print(k, np.round(out['fp'][k][2:14]).astype(int).tolist(), flush=True)
json.dump(out, open('/home/claude/work/sandbox/data/nov22_fingerprints.json', 'w'))
print('miss', np.round(miss[2:14]).astype(int).tolist())
