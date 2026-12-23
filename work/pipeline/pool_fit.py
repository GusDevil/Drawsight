"""Pool fit: how closely the simulated pool matches IRCC's published pool.
For every IRCC snapshot, the simulation's one-step projection (built from data IRCC had published before it, except that the Oct 19 2026 occupation table
(received Dec 8) and occ_delta (fitted to Nov 22) act from Oct 19, so the Oct 26, Nov 23 and Dec 7 rows knew later data; averaged over
the standing seeds) is compared with IRCC's counts in its 15 score bands. Errors are also expressed in CRS points: the error in the
number of people above a score, divided by IRCC's number of people per point just below it (how far a cutoff would move).
Usage: python3 pool_fit.py <seed> [<seed> ...] -> pool_fit_latest.json"""
import json, os, sys
import numpy as np

W = os.environ.get('EE_WORK', '/home/claude/work')
P = os.path.dirname(os.path.abspath(__file__))
LOW = [0, 301, 351, 401, 411, 421, 431, 441, 451, 461, 471, 481, 491, 501, 601]   # lower edge of each band, engine order
EDGES = (451, 471, 491, 501)
SINCE = '2025-07-01'   # the replay's scoring window (run.py score_from)


def points(err, actual, edge):
    """Error in the count above `edge`, in CRS points at IRCC's density in the 10-point band just below it."""
    i = LOW.index(edge)
    return err[:, i:].sum(1) / (actual[:, i - 1] / 10.0)


def fit(snaps_by_seed):
    seeds = sorted(snaps_by_seed)
    dates = [s['date'] for s in snaps_by_seed[seeds[0]]]
    for s in seeds:
        if [x['date'] for x in snaps_by_seed[s]] != dates:
            raise ValueError(f'seed {s} replayed different snapshots')
    actual = np.array([x['actual'] for x in snaps_by_seed[seeds[0]]], float)
    pred = np.mean([[x['pred'] for x in snaps_by_seed[s]] for s in seeds], 0)
    naive = np.vstack([actual[:1], actual[:-1]])          # no-change baseline: IRCC's previous snapshot
    keep = np.array([d >= SINCE for d in dates]); keep[0] = False
    dates = [d for d, k in zip(dates, keep) if k]; actual, pred, naive = actual[keep], pred[keep], naive[keep]
    share = lambda x: x / x.sum(1, keepdims=True)
    tvd = 0.5 * np.abs(share(pred) - share(actual)).sum(1)
    tvd0 = 0.5 * np.abs(share(naive) - share(actual)).sum(1)
    pts = {e: points(pred - actual, actual, e) for e in EDGES}
    pts0 = {e: points(naive - actual, actual, e) for e in EDGES}
    r = lambda x, k=2: round(float(x), k)
    summary = lambda idx: dict(
        snapshots=int(idx.sum()), match_pct=r(100 * (1 - np.median(tvd[idx])), 2), baseline_match_pct=r(100 * (1 - np.median(tvd0[idx])), 2),
        points={str(e): dict(median=r(np.median(np.abs(pts[e][idx]))), p80=r(np.percentile(np.abs(pts[e][idx]), 80)),
                             bias=r(np.mean(pts[e][idx])), baseline_median=r(np.median(np.abs(pts0[e][idx])))) for e in EDGES})
    recent = np.arange(len(dates)) >= len(dates) - 8
    return dict(seeds=seeds, since=SINCE, edges=list(EDGES), all=summary(np.ones(len(dates), bool)), recent=summary(recent),
                rows=[dict(date=d, match_pct=r(100 * (1 - tvd[i])), points={str(e): r(pts[e][i]) for e in EDGES},
                           band_error=[int(round(v)) for v in (pred[i] - actual[i])]) for i, d in enumerate(dates)])


if __name__ == '__main__':
    seeds = [int(s) for s in sys.argv[1:]]
    snaps = {s: json.load(open(f'{W}/sandbox/data/poolfit_s{s}.json')) for s in seeds}
    with open(f'{P}/pool_fit_latest.json', 'w') as f:
        json.dump(fit(snaps), f, indent=1)
    print('pool fit', fit(snaps)['all'])
