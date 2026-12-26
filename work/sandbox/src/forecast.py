"""Play the next rounds forward from the sandbox's state after the last IRCC round."""
import os, sys, json, hashlib, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), '..', '..', 'pipeline')); import ircc_calendar as IC
from simulation_capacity import SIZES
FR_MODE = 'fortnight'
# Monday of a draw week on IRCC's 14-day grid; run_pipeline moves it in config when IRCC's draw weeks move to the other fortnight
GRID_ANCHOR = json.load(open(os.path.join(os.path.dirname(os.path.realpath(__file__)), '..', '..', 'ee_model', 'live', 'config.json'))).get(
    'draw_grid_anchor', '2026-11-23')
def supported_cutoff(pool, day, kind, size, eligible):
    if size > eligible:
        raise ValueError(f'{kind}: requested {size} invitations but only {eligible} simulated candidates are eligible')
    return pool.predict(day, kind, size)

def cutoffs_for_scores(scores, sizes):
    ordered = np.sort(scores)
    return {str(size): int(ordered[-size]) for size in sizes}

def counts_near(scores, by_size, w=15):
    """eligible candidates at or above each whole score from the lowest recorded cutoff - w to the highest + w
    (lo, then one count per point), so published cutoffs between the simulated sizes can be checked against the pool"""
    if not len(scores) or not by_size: return None
    cuts = [int(c) for c in by_size.values()]; lo, hi = min(cuts) - w, max(cuts) + w
    ordered = np.sort(scores)
    return dict(lo=lo, n=[int(len(ordered) - np.searchsorted(ordered, c, side='left')) for c in range(lo, hi + 1)])

def supported_scenarios(pool, day, kind, scheduled_size, sizes, eligible):
    if scheduled_size > eligible:
        raise ValueError(f'{kind}: requested {scheduled_size} invitations but only {eligible} simulated candidates are eligible')
    sizes = [size for size in sizes if size <= eligible]
    if not sizes:
        return {}
    ix = pool.ids(); scores, cdn = pool.score(day, ix, parts=True)
    return cutoffs_for_scores(scores[pool.eligible(day, kind, ix, cdn)], sizes)

def _open_day(d, history, today):
    # IRCC draws Mon-Fri, never on a federal holiday or in the Christmas break. A weekend date moves to the coming week;
    # the date then goes on the type's usual weekday that week (or the next open day when that day is closed)
    d = pd.Timestamp(d).normalize()
    if d.weekday() >= 5: d += pd.Timedelta(days=7 - d.weekday())
    mon = d - pd.Timedelta(days=d.weekday())
    p = IC.place_in_week(mon.date(), list(history), today.date())
    p = pd.Timestamp(p) if p is not None else d
    while not IC.is_draw_day(p): p += pd.Timedelta(days=1)
    return p
def _slot_days(mon, R, OFF):
    # one open day per round, at its usual weekday; a closed day moves later in the week, else to the last open day
    openers = [pd.Timestamp(d) for d in IC.open_days(mon.date())]
    out = []
    for t in R:
        want = mon + pd.Timedelta(days=OFF[t]); later = [d for d in openers if d >= want and d not in out]
        out.append(later[0] if later else (openers[-1] if openers else None))
    return out
def recent_sizes(T, last):
    """French gap (days) and size, and CEC size, from IRCC's rounds of the 12 months to the last round (Dec 23 2026; were typed
    24 / 5,000 / 3,000). Mean French gap, median sizes; the typed values only stand in when the rounds file has too few rounds."""
    y = T[T.date > last - pd.Timedelta(days=365)] if 'itas' in T else T.iloc[:0]
    fr, ce = y[y.type == 'French'], y[y.type == 'CEC']
    gap = int(round(fr.date.diff().dt.days.mean())) if len(fr) > 2 else 24
    return gap, int(fr.itas.median()) if len(fr) else 5000, int(ce.itas.median()) if len(ce) else 3000
def schedule_auto(cec=True, today=None):
    """FR_MODE 'auto' (Dec 9 2026, site build): the 'hist' schedule built from the data instead of typed dates.
    French: every recent_sizes() gap after the last French round (3 rounds). Draw weeks: the next 4 weeks on the 14-day grid that still have a
    healthcare day ahead. Inside a week: PNP Mon, CEC Tue, physicians Wed, healthcare Thu. In the week already under way, round types
    that already ran that week are skipped and the rest go on available days in that order.
    A week where healthcare already ran is skipped. With fewer days left than rounds, PNP and CEC are dropped first."""
    T = pd.read_csv('/home/claude/work/ee_model/data/ircc_rounds.csv', parse_dates=['date'])
    last = T.date.max()
    if today is None:
        today = os.environ.get('DRAWSIGHT_SCHEDULE_AS_OF')
    today = (pd.Timestamp.now(tz='America/Toronto').tz_localize(None).normalize()
             if today is None else pd.Timestamp(today).normalize())
    start = max(last + pd.Timedelta(days=1), today)
    D = E.day; ev = []; fr_gap, fr_size, cec_size = recent_sizes(T, last)
    fl = T[T.type == 'French'].date.max(); k = 1
    while sum(1 for e in ev if e[1] == 'French') < 3:
        fd = fl + pd.Timedelta(days=fr_gap * k); k += 1
        fd = _open_day(fd, T[T.type == 'French'].date, today)
        if fd >= start: ev.append((D(str(fd.date())), 'French', fr_size))
    g0 = pd.Timestamp(GRID_ANCHOR); w = g0 + pd.Timedelta(days=14 * max(0, (start - g0).days // 14)); weeks = 0
    while weeks < 4:
        mon, fri = w, w + pd.Timedelta(days=4)
        done = set(T[(T.date >= mon) & (T.date <= last)].type)
        if fri >= start and 'Healthcare' not in done:
            R = [t for t in ('PNP', 'CEC', 'Physicians', 'HC?') if t not in done and (cec or t != 'CEC')]
            if mon >= start:   # week not started: fixed weekday slots (Mon PNP, Tue CEC, Wed physicians, Thu healthcare)
                OFF = {'PNP': 0, 'CEC': 1, 'Physicians': 2, 'HC?': 3}; days = _slot_days(mon, R, OFF)
            else:            # week under way: the remaining rounds on the next days
                days = [d for d in pd.date_range(start, fri) if IC.is_draw_day(d)]
                while len(days) < len(R) and len(R) > 2: R.pop(0)
                if len(days) < len(R): R = ['HC?']
            for t, d in zip(R, days):
                if d is None: continue
                ev.append((D(str(d.date())), t, {'PNP': None, 'CEC': cec_size, 'Physicians': 250, 'HC?': None}[t]))
            weeks += 1
        w += pd.Timedelta(days=14)
    return sorted(ev, key=lambda e: e[0])
def schedule(cec=True):
    if FR_MODE == 'auto': return schedule_auto(cec)
    """FR_MODE 'fortnight' (old): a 5,000 French round every fortnight, the day before each possible healthcare round. FR_MODE 'hist'
    (Dec 9, data-backed): since 2024 a French round came in the week before a healthcare round 1 time in 13 (0 of 10 since 2025);
    2026 French rounds came every 24.3 days on average (sizes ~5,000), last Nov 25 -> French rounds Dec 19, Jan 12, Feb 5.
    Physicians rounds came in the week before all 3 healthcare rounds of 2026: kept."""
    D = E.day; ev = []
    if FR_MODE == 'hist':
        for fd in ('2026-12-19', '2027-01-12', '2027-02-05'): ev.append((D(fd), 'French', 5000))
    # Dec 9 11:50: CEC #458 (6,000 at 550) ran Wed Dec 9 with no physicians round yet -> this week's physicians Thu Dec 10, healthcare Fri Dec 11
    for pnp, cecd, fr, hc in (('2026-12-07', '2026-12-08', '2026-12-09', '2026-12-11'), ('2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24'),
                              ('2027-01-04', '2027-01-05', '2027-01-06', '2027-01-07'), ('2027-01-18', '2027-01-19', '2027-01-20', '2027-01-21')):
        ev.append((D(pnp), 'PNP', None))
        if cec: ev.append((D(cecd), 'CEC', 3000))
        if FR_MODE != 'hist': ev.append((D(fr), 'French', 5000))
        ev.append((D(hc) - 1, 'Physicians', 250))
        ev.append((D(hc), 'HC?', None))
    return sorted(ev, key=lambda e: e[0])
def one(prm, seed, cec=True):
    live = os.environ.get('DRAWSIGHT_LIVE_POOL_SNAPSHOT')
    P, snaps, rounds = RN.run(prm, seed=seed, verbose=False, live_snapshot=json.loads(live) if live else None)
    last_round = E.day(str(pd.read_csv('/home/claude/work/ee_model/data/ircc_rounds.csv').date.max())[:10])
    t = t_last = max(last_round, P._t_last)
    out = dict(by_date={})   # no individual profile is added to the pool (DrawSight serves every candidate; chances are per score, combine_auto)
    if live:
        canonical = json.dumps(json.loads(live), sort_keys=True, separators=(',', ':')).encode()
        out['live_pool_snapshot_sha256'] = hashlib.sha256(canonical).hexdigest()
    out['pile_info'] = getattr(P, 'pile_info', None)
    for d, kind, size in schedule(cec):
        if d <= t_last: continue      # already happened and replayed from IRCC's data (compare with the last IRCC round, not the moving t)
        P.advance(t, d); t = d
        if kind == 'PNP':
            ix = P.ids(); k = int(P.nominated[ix].sum()); size = max(1, k)   # every nominee: IRCC's 2026 sizes were a median 100.6% of the 601+ count (was 95%)
            s_, cdn_ = P.score(d, ix, parts=True); el_ = s_[P.eligible(d, 'PNP', ix, cdn_)]
            if len(el_):
                bs = cutoffs_for_scores(el_, sorted({z for z in (100, 250, 500, 750, 1000, 1500, 2000) if z <= len(el_)} | {len(el_)}))
                out.setdefault('pools', {})[str((E.D0 + pd.Timedelta(days=d)).date()) + '_PNP'] = dict(kind='PNP', by_size=bs, run_size=size, n_eligible=len(el_), counts=counts_near(el_, bs))
            supported_cutoff(P, d, 'PNP', size, k); P.round(d, 'PNP', size)
        elif kind == 'HC?':
            # Dec 9 2026 (site build): what the simulation expects for every small category in this draw week, before healthcare runs
            dk = str((E.D0 + pd.Timedelta(days=d)).date())
            for ck in ('STEM', 'Trades', 'Education', 'Transport', 'SeniorManagers', 'Researchers'):
                try:
                    ix = P.ids(); sc_, cdn_ = P.score(d, ix, parts=True); el_ = P.eligible(d, ck, ix, cdn_); k = int(el_.sum())
                    zs = [z for z in (100, 250, 500, 1000, 1500, 2000, 3000) if z <= k]
                    bs = cutoffs_for_scores(sc_[el_], zs)
                    out.setdefault('other', {})[dk + '_' + ck] = dict(kind=ck, by_size=bs, n_eligible=k, counts=counts_near(sc_[el_], bs))
                except Exception as ex:
                    raise RuntimeError(f'Category forecast failed for {ck} on {dk}') from ex
            res = {}
            ix = P.ids(); s_, cdn_ = P.score(d, ix, parts=True); sc = s_[P.eligible(d, 'Healthcare', ix, cdn_)]
            for z in SIZES:
                if z > len(sc):
                    raise ValueError(f'Healthcare: requested {z} invitations but only {len(sc)} simulated candidates are eligible')
            cutoffs = cutoffs_for_scores(sc, SIZES)
            for z in SIZES:
                cut = cutoffs[str(z)]
                res[str(z)] = dict(cutoff=cut)
            res['n_eligible'] = len(sc); res['counts'] = counts_near(sc, cutoffs)
            out['by_date'][str((E.D0 + pd.Timedelta(days=d)).date())] = res
        elif kind == 'Physicians':
            ix = P.ids(); sc_, cdn_ = P.score(d, ix, parts=True); k = int(P.eligible(d, 'Physicians', ix, cdn_).sum())
            out.setdefault('phys_k', {})[str((E.D0 + pd.Timedelta(days=d)).date())] = k   # Dec 9: eligible physicians invited (IRCC: ~265, 215-315 this week)
            if k: out.setdefault('other', {})[str((E.D0 + pd.Timedelta(days=d)).date()) + '_Physicians'] = dict(kind='Physicians', by_size={str(k): supported_cutoff(P, d, 'Physicians', k, k)}, n_eligible=k)
            if k:
                ph = sc_[P.eligible(d, 'Physicians', ix, cdn_)]; bs = cutoffs_for_scores(ph, [z for z in (50, 100, 150, 200, 250) if z <= k] + [k])
                out.setdefault('pools', {})[str((E.D0 + pd.Timedelta(days=d)).date()) + '_Physicians'] = dict(kind='Physicians', by_size=bs, n_eligible=k, counts=counts_near(ph, bs))
            if k: P.round(d, 'Physicians', k)
        else:
            # Dec 9 2026 (site build): record what the sandbox expects for CEC / French / PNP rounds before running them
            dk = str((E.D0 + pd.Timedelta(days=d)).date())
            if kind in ('CEC', 'French'):
                ix = P.ids(); s_, cdn_ = P.score(d, ix, parts=True); el_ = P.eligible(d, kind, ix, cdn_); k = int(el_.sum())
                zs = (1500, 2000, 2500, 3000, 4000, 5000, 6000, 7000, 8000) if kind == 'CEC' else (2000, 3000, 4000, 5000, 6000, 7000, 8000)
                bs = supported_scenarios(P, d, kind, size, zs, k)
                out.setdefault('other', {})[dk + '_' + kind] = dict(kind=kind, by_size=bs, run_size=size, n_eligible=k, counts=counts_near(s_[el_], bs))
            P.round(d, kind, size)
    return out
if __name__ == '__main__':
    prm = json.loads(sys.argv[1]) if len(sys.argv) > 1 else RN.PRM
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 7; cec = (sys.argv[3] == 'cec') if len(sys.argv) > 3 else True
    FR_MODE = sys.argv[4] if len(sys.argv) > 4 else 'fortnight'
    o = one(dict(RN.PRM, **prm), seed, cec); print(json.dumps(o))
