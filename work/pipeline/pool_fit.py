"""Pool fit: how closely the simulated pool matches IRCC's published pool.
For every IRCC snapshot, the simulation's one-step projection (built from data IRCC had published before it, except that the Oct 19 2026 occupation table
(received Dec 8) and occ_delta (fitted to Nov 22) act from Oct 19, so the Oct 26, Nov 23 and Dec 7 rows knew later data; averaged over
the standing seeds) is compared with IRCC's counts in its 15 score bands. Errors are also expressed in CRS points: the error in the
number of people above a score, divided by IRCC's number of people per point just below it (how far a cutoff would move).
Also scores who the replays invite, by category eligibility, against IRCC's published counts (category_shares).
Usage: python3 pool_fit.py <seed> [<seed> ...] -> pool_fit_latest.json"""
import json, os, sys
import numpy as np
import pandas as pd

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


CATS = ('Healthcare', 'Trades', 'STEM', 'Transport', 'Agriculture', 'Education', 'French')


def category_shares(replays, ircc, rounds):
    """Category eligibility of the replays' invitations against IRCC's counts of invitations to category-eligible candidates; both
    leave PNP invitations out. replays: catshare files ({year: {first, last, rounds: {round type: {n, union, eligible}}}}), one per
    replay; ircc: the 'itas' table of ircc_category_itas.json; rounds: IRCC's rounds (date, type, itas), the share's base.
    other_rounds: a category's share of the invitations in the year's other rounds (its own rounds invite only eligible candidates);
    union: share eligible for at least one category; overlap: category memberships per eligible invitee. A year the replays cover only
    in part is compared with IRCC's whole year and flagged."""
    out = {}
    for year, counts in sorted(ircc.items()):
        reps = [r[year] for r in replays if year in r]
        if not reps or len(reps) < len(replays):
            continue
        yr = rounds[rounds.date.dt.year == int(year)]; by_type = yr.groupby('type').itas.sum()
        non_pnp = float(yr.itas.sum() - by_type.get('PNP', 0))
        cats = [c for c in CATS if counts.get(c) is not None]
        rows = [v for r in reps for k, v in r['rounds'].items() if k != 'PNP']
        n = lambda skip=None: sum(v['n'] for r in reps for k, v in r['rounds'].items() if k not in ('PNP', skip))
        other = {}
        for c in cats:
            own = float(by_type.get(c, 0)); ircc_share = (counts[c] - own) / (non_pnp - own)
            sim = sum(v['eligible'].get(c, 0) for r in reps for k, v in r['rounds'].items() if k not in ('PNP', c)) / max(n(c), 1)
            other[c] = dict(sim=round(sim, 4), ircc=round(ircc_share, 4), ratio=round(sim / ircc_share, 2) if ircc_share > 0 else None)
        union = sum(v['union'] for v in rows)
        first, last = max(r['first'] for r in reps), min(r['last'] for r in reps)
        out[year] = dict(rounds_from=first, rounds_to=last, partial=bool(first > f'{year}-01-15' or last < f'{year}-12-15'),
                         replays=len(reps), invitations=round(n() / len(reps)), other_rounds=other,
                         union=dict(sim=round(union / max(n(), 1), 4), ircc=round(counts['Total'] / non_pnp, 4)),
                         overlap=dict(sim=round(sum(v['eligible'].get(c, 0) for v in rows for c in cats) / max(union, 1), 3),
                                      ircc=round(sum(counts[c] for c in cats) / counts['Total'], 3)))
    return out


if __name__ == '__main__':
    seeds = [int(s) for s in sys.argv[1:]]
    snaps = {s: json.load(open(f'{W}/sandbox/data/poolfit_s{s}.json')) for s in seeds}
    result = fit(snaps)
    shares = [f'{W}/sandbox/data/catshare_{setup}s{s}.json' for s in seeds for setup in ('', 'B_')]   # setups A and B, as published
    if all(os.path.exists(f) for f in shares):
        result['category_shares'] = category_shares([json.load(open(f)) for f in shares], json.load(open(f'{P}/ircc_category_itas.json'))['itas'],
                                                    pd.read_csv(f'{W}/ee_model/data/ircc_rounds.csv', parse_dates=['date']))
    with open(f'{P}/pool_fit_latest.json', 'w') as f:
        json.dump(result, f, indent=1)
    print('pool fit', result['all'], '| category shares', {y: v['other_rounds'] for y, v in result.get('category_shares', {}).items()})
