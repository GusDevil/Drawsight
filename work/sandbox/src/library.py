"""Template library: millions of candidate profiles (attributes + exact CRS). New sandbox blocks are drawn from it,
conditioned on their CRS band and class (in Canada / abroad x French / not). IRCC snapshots constrain band totals,
not the unknown distribution within each band. Profile attributes and the class mix remain modeled."""
import numpy as np, sys
sys.path.insert(0, '/home/claude/work/recon'); from crs import crs
EP_IN = [.02, .10, .18, .25, .25, .18, .02]; EP_AB = [.01, .04, .08, .40, .12, .30, .05]
def gen(n, incan, french, rng):
    age = np.clip(np.round(rng.normal(29.5 if incan else 31.5, 5.0 if incan else 5.5, n)), 18, 50).astype(int)
    edu = rng.choice(7, n, p=EP_IN if incan else EP_AB)
    cedu = rng.choice([0, 15, 30], n, p=[.30, .45, .25] if incan else [.95, .03, .02])
    mu = (8.4 if incan else 8.0) - (0.6 if french else 0)
    lat = rng.normal(mu, 1.1, n)[:, None] + np.array([.35, 0, -.35, .1]) + rng.normal(0, .5, (n, 4))
    clb = np.clip(np.round(lat), 0, 12).astype(int)
    floor = 5 if incan else 7
    cdn = rng.choice([1, 2, 3, 4, 5], n, p=[.52, .26, .12, .06, .04]) if incan else np.where(rng.random(n) < .05, 1, 0)
    frn = np.array([0, 1, 3])[rng.choice(3, n, p=[.45, .30, .25] if incan else [0, .25, .75])]
    sp = rng.random(n) < (0.35 if incan else 0.55)
    sp_edu = rng.choice(7, n, p=[.05, .10, .15, .45, .10, .13, .02])
    sp_clb = np.where((rng.random(n) < .5)[:, None], np.clip(np.round(rng.normal(7, 1, n)[:, None] + rng.normal(0, .5, (n, 4))), 0, 12), 0).astype(int)
    sp_cdn = rng.choice([0, 1, 2, 3], n, p=[.5, .3, .15, .05]) if incan else np.zeros(n, int)
    sib = rng.random(n) < (0.05 if incan else 0.04)
    if french:
        fr_bonus = np.where(clb.min(1) >= 5, 50, 25); fr2 = rng.choice([12, 18, 24], n, p=[.4, .35, .25])
        fr2 = np.where(sp, np.minimum(fr2, 22), fr2)
    else:
        fr_bonus = np.zeros(n, int); fr2 = np.where(rng.random(n) < .03, 6, 0)
    keep = clb.min(1) >= floor
    P = crs(age, edu, clb, cdn, frn, sp, sp_edu, sp_clb, sp_cdn, cedu, sib, fr_bonus)
    tot = (P['total'] + fr2).astype(int)
    D = dict(age=age, edu=edu, cedu=cedu, clb=clb, cdn=cdn, frn=frn, sp=sp, sp_edu=sp_edu, sp_clb=sp_clb, sp_cdn=sp_cdn, sib=sib,
             frb=fr_bonus, fr2=fr2, crs=tot)
    return {k: v[keep] for k, v in D.items()}
def build(seed=1, n_main=1_500_000, n_fr=400_000):
    rng = np.random.default_rng(seed); L = {}
    for name, incan, fr, n in (('in', True, False, n_main), ('ab', False, False, n_main), ('in_fr', True, True, n_fr), ('ab_fr', False, True, n_fr)):
        D = gen(n, incan, fr, rng); o = np.argsort(D['crs'], kind='stable')
        L[name] = {k: v[o] for k, v in D.items()}
    return L
if __name__ == '__main__':
    import time; t = time.time(); L = build()
    np.savez_compressed('/home/claude/work/sandbox/data/library.npz', **{f'{c}__{k}': v for c, D in L.items() for k, v in D.items()})
    for c, D in L.items():
        s = D['crs']; print(c, len(s), 'p5/50/95', np.percentile(s, [5, 50, 95]).astype(int), 'share 471-500 %.3f 501+ %.3f' % (((s >= 471) & (s <= 500)).mean(), (s >= 501).mean()))
    print('built in', round(time.time() - t, 1), 's')
