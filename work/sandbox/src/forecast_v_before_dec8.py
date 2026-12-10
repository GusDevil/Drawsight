"""Play the next rounds forward from the sandbox's Nov 26, 2026 state, with the owner's own block inside it."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
SIZES = (1000, 2000, 2500, 3000, 3500, 4000, 4500, 5000)
def schedule(cec=True):
    D = E.day; ev = []
    for pnp, cecd, fr, hc in (('2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10'), ('2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24'),
                              ('2027-01-04', '2027-01-05', '2027-01-06', '2027-01-07'), ('2027-01-18', '2027-01-19', '2027-01-20', '2027-01-21')):
        ev.append((D(pnp), 'PNP', None))
        if cec: ev.append((D(cecd), 'CEC', 3000))
        ev.append((D(fr), 'French', 5000))
        ev.append((D(hc) - 1, 'Physicians', 250))
        ev.append((D(hc), 'HC?', None))
    return ev
def one(prm, seed, cec=True):
    P, snaps, rounds = RN.run(prm, seed=seed, verbose=False)
    t = E.day('2026-11-26')
    ref = P.add_person(t, E.day('2026-01-02'), age=28, edu=3, clb=np.array([10, 9, 10, 10]), cdn_start=E.day('2025-02-15'), frn=3, noc='0000')
    P.frozen = {int(ref)}
    s_ref = int(P.score(t, np.array([ref]))[0]); out = dict(ref_score_now=s_ref, by_date={})
    ix = P.ids(); sc, cdn = P.score(t, ix, parts=True); el = P.eligible(t, 'Healthcare', ix, cdn) & (ix != ref)
    out['hc_bands_nov26'] = {f'{a}-{b}': int((el & (sc >= a) & (sc <= b)).sum()) for a, b in ((451, 475), (476, 491), (492, 500), (501, 520), (521, 600), (601, 2000))}
    out['pile_info'] = getattr(P, 'pile_info', None)
    out['hc_share_451_475_nov26'] = round(float(el[(sc >= 451) & (sc <= 475)].mean()), 3)
    for d, kind, size in schedule(cec):
        P.advance(t, d); t = d
        if kind == 'PNP':
            ix = P.ids(); k = int(P.nominated[ix].sum()); P.round(d, 'PNP', max(1, int(k * 0.95)))
        elif kind == 'HC?':
            res = {}
            for z in SIZES:
                pos, sc = P.rank_of(d, 'Healthcare', ref); cut = P.predict(d, 'Healthcare', z)
                res[str(z)] = dict(cutoff=cut, invited=bool(pos is not None and pos <= z), rank=pos)
            res['ref_score'] = int(P.score(d, np.array([ref]))[0])
            res['hc_above_491'] = int((sc > 491).sum()); res['hc_at_491'] = int((sc == 491).sum())
            res['n_eq'] = {str(x): int((sc == x).sum()) for x in range(480, 501)}; res['n_gt500'] = int((sc > 500).sum())
            out['by_date'][str((E.D0 + pd.Timedelta(days=d)).date())] = res
        elif kind == 'Physicians':
            ix = P.ids(); sc_, cdn_ = P.score(d, ix, parts=True); k = int(P.eligible(d, 'Physicians', ix, cdn_).sum())
            if k: P.round(d, 'Physicians', k)
        else:
            P.round(d, kind, size)
    return out
if __name__ == '__main__':
    prm = json.loads(sys.argv[1]) if len(sys.argv) > 1 else RN.PRM
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 7; cec = (sys.argv[3] == 'cec') if len(sys.argv) > 3 else True
    o = one(dict(RN.PRM, **prm), seed, cec); print(json.dumps(o))
