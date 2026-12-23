"""Run the sandbox through IRCC's history: snapshots reconciled, every round predicted first then assimilated."""
import json, numpy as np, pandas as pd, json, sys, time
sys.path.insert(0, '/home/claude/work/sandbox/src')
import engine as E
PRM = dict(recreate=0.6, exit_rate=0.10, retest_rate=0.15, nom_rate=30.0, nom_in_boost=2.0, learn_inflow=0.4, learn_curve=0.6, learn_nom=0.5,
           offer_cec=0.049, offer_abroad=0.019, win=30, win_strength=0.5, cap_nomination_additional=True)
def official_groups(snap):
    """An IRCC pool table published before the rounds feed carried them (data/official_pool_2015_2021.json) -> [(engine bands, count)]:
    the finest printed ranges, each group the engine bands its ranges cover (a coarse report reconciles only the totals it has).
    shortcut: 2015-2020 reports print a..a+49 and the engine uses a+1..a+50, so those ranges move up one point."""
    shift = 0 if snap['date'] in ('2017-06-01', '2021-12-01') else 1
    rg = []
    for k, n in snap['bands'].items():
        lo, hi = (int(k[1:]) + 1, 2000) if k[0] == '>' else ((0, int(k[1:]) - 1) if k[0] == '<' else map(int, k.split('-')))
        rg.append((lo + shift if lo else 0, min(hi + shift, 2000), n))
    rg = [r for r in rg if not any(o is not r and r[0] <= o[0] and o[1] <= r[1] for o in rg)]     # parents whose sub-bands are printed
    root = list(range(E.NB)); find = lambda b: b if root[b] == b else find(root[b])
    for lo, hi, n in rg:
        bs = [b for b in range(E.NB) if E.BLO[b] <= hi and E.BHI[b] >= lo]
        for b in bs[1:]: root[find(b)] = find(bs[0])
    g = {}
    for lo, hi, n in rg:
        r = find(next(b for b in range(E.NB) if E.BLO[b] <= hi and E.BHI[b] >= lo)); g[r] = g.get(r, 0) + n
    return [([b for b in range(E.NB) if find(b) == r], n) for r, n in sorted(g.items())]
def expand(groups, cur=None):
    """group totals -> a full band table, split inside each group like the sandbox's current bands (by width at the start)"""
    v = np.zeros(E.NB)
    for bs, n in groups:
        w = np.array([cur[b] for b in bs] if cur is not None else [E.BHI[b] - E.BLO[b] + 1 for b in bs], float)
        v[bs] = n * (w / w.sum() if w.sum() > 0 else np.full(len(bs), 1 / len(bs)))
    return np.round(v)
def official_inflow():
    """Time machine, before 2022: arrivals per year = IRCC's count of eligible profiles (Year-End Reports), spread over the engine's
    bands up to 600 like what that year's pool had to supply: IRCC's invitations by score (open data) plus the pool it kept (the
    official tables of that year, averaged). Above 600: nominations per year = IRCC's invitations scoring above 600 (Year-End Reports
    where given, else open data); to Nov 18 2016 they include the 600-point job offers, which the engine holds as nominations until
    the rule change.
    shortcut: a 50-point invitation range is split like the table's sub-bands (by width where a table has none)."""
    D = json.load(open('/home/claude/work/sandbox/data/official_pool_2015_2021.json'))
    ita = pd.read_pickle('/home/claude/work/sandbox/data/ODP-EE_candidates-ITA_score.pkl'); ita['T'] = pd.to_numeric(ita['T'], errors='coerce').fillna(0)
    R = pd.read_csv('/home/claude/work/ee_model/data/ircc_rounds.csv', parse_dates=['date']); out = {}
    for y, total in D['eligible_profiles'].items():
        tabs = [expand(official_groups(t)) for t in D['snapshots'] if f'{y}-01-01' <= t['date'] <= f'{int(y) + 1}-02-01']
        stock = np.mean(tabs, axis=0)[:E.NB - 1]
        a = ita[ita.EN_YEAR.astype(str) == y]; w = stock.copy()
        scale = R[R.date.dt.year == int(y)].itas.sum() / max(a['T'].sum(), 1)   # open data has 69-79% of the year's invitations: scale to the feed
        for rg, n in a.groupby(a.EN_ITA_SCORE.astype(str))['T'].sum().items():
            lo, hi = map(int, rg.replace('Score', '').split('-'))
            if lo > 600: continue
            bs = [b for b in range(E.NB - 1) if E.BLO[b] <= hi and E.BHI[b] >= lo]
            sw = np.array([max(stock[b], 1.0) for b in bs]); w[bs] += n * scale * sw / sw.sum()
        hi = a[a.EN_ITA_SCORE.astype(str).str.replace('Score', '').str.split('-').str[0].astype(int) > 600]['T'].sum()
        fr = D.get('french_profiles', {}).get(y)   # French share of the year's profiles (2017: from Jun 6, when French points began)
        out[y] = [total, list(w / w.sum()), float(D['invitations_above_600'].get(y, hi)),   # IRCC's count where a report gives one
                  fr / (total * (209 / 365 if y == '2017' else 1)) if fr else None]
    return out
def round_table_groups(x):
    """A pool table from IRCC's round pages before 2022, when IRCC's rounds feed carried none (data/pre2022_round_tables.csv:
    third-party copy of IRCC round pages, consistent with IRCC totals: sizes and cutoffs match IRCC's rounds data, totals within 0.6%
    of the Year-End Reports) -> [(engine bands, count)]. Before Feb 14 2020 IRCC printed 451-600 as one range."""
    name = [b[0] for b in E.BANDS]; has = lambda c: c in x and pd.notna(x[c]); comb = ['dd8', 'dd7', 'dd6', 'dd5', 'dd4', 'dd2']
    g = [([i], float(x[b])) for i, b in enumerate(name) if has(b) and not (b in comb and not all(has(c) for c in comb))]
    if not all(has(c) for c in comb): g.append(([name.index(c) for c in comb], float(x['r451_600'])))
    return g
def load_events(start, end='2026-12-31', live_snapshot=None, round_tables=None):
    """Snapshots become usable only when IRCC publishes them, i.e. with the first round that carries them.
    For each round: advance -> PREDICT (only earlier-published snapshots used) -> reconcile any snapshot published with this round
    (it describes the pool before this round) -> learn the real cutoff -> invite."""
    r = pd.read_csv('/home/claude/work/ee_model/data/ircc_rounds.csv', parse_dates=['date', 'asof'])
    r = r[(r.date >= start) & (r.date <= end)].sort_values(['date', 'round'])
    seen = set(); ev = []; last = None; feed = []; prev = None   # prev: date of the last replayed round
    rt = pd.read_csv(round_tables, parse_dates=['asof']).drop_duplicates('round').set_index('round') if round_tables else None
    for _, x in r.iterrows():
        snap = None
        a = x['asof']; tab = tuple(x[b[0]] for b in E.BANDS)
        if sum(tab) == 0 and rt is not None and int(x['round']) in rt.index:   # time machine: a table from IRCC's round page
            g = round_table_groups(rt.loc[int(x['round'])]); a = rt.loc[int(x['round']), 'asof']; key = tuple(n for _, n in g)
            if a not in seen and key != last and (prev is None or a >= prev): seen.add(a); last = key; snap = g   # old round pages: stale ones skipped
            ev.append((E.day(x.date), 'round', snap, (x.type, int(x.itas), int(x.crs), int(x['round'])))); prev = x.date; continue
        # skip all-zero tables (some 2022 rows) and tables IRCC republished unchanged under a new date (rounds 220, 252, 387): applying
        # one again after the round it preceded would put back everyone that round invited
        if pd.notna(a) and a not in seen and sum(tab) > 0 and tab != last:
            seen.add(a); last = tab; snap = np.array(tab, float)
            if prev is not None and a < prev:
                # a table taken before rounds already replayed (2025-11-24 after the Nov 25 PNP round, 2026-04-12, 2026-05-24; all PNP)
                # still counts their invitees, so reconciling to it would put them back (audit): take PNP invitees out of 601+, which is
                # where all of them sit; shortcut: a table followed by another round type is skipped (none so far)
                later = [e[3] for e in ev if e[1] == 'round' and e[0] > E.day(a)]
                if all(t == 'PNP' for t, *_ in later): snap[-1] = max(0.0, snap[-1] - sum(n for _, n, *_ in later))   # 779/325/332 less 777/324/334
                else: snap = None
            if snap is not None: feed.append(E.day(x.date))
        if x.type == 'Military':
            if snap is not None: ev.append((E.day(x.date), 'snap_only', snap, None))
            continue
        ev.append((E.day(x.date), 'round', snap, (x.type, int(x.itas), int(x.crs), int(x['round'])))); prev = x.date
    first_feed = min(feed, default=None)   # IRCC's rounds feed (round-page tables before it don't end the official tables)
    off = [] if pd.Timestamp(start) >= pd.Timestamp('2022-01-19') else [   # IRCC's feed carries pool tables from Jan 19 2022
        s for s in json.load(open('/home/claude/work/sandbox/data/official_pool_2015_2021.json'))['snapshots']
        if pd.Timestamp(start) <= pd.Timestamp(s['date']) <= pd.Timestamp(end) and (first_feed is None or E.day(s['date']) < first_feed)]
    if off:   # replays from before 2022 (time machine): IRCC's published tables; a table dated on a round day comes first
        ev += [(E.day(s['date']), 'snap_only', official_groups(s), 'official') for s in off]
        ev.sort(key=lambda e: (e[0], e[1] != 'snap_only'))
    if live_snapshot is not None:
        day = E.day(live_snapshot['as_of'])
        if not ev or day <= ev[0][0] or day > E.day(end):
            raise ValueError('Live pool snapshot is outside the replay window')
        if any(d == day and kind == 'round' for d, kind, _, _ in ev):
            raise ValueError('Pool snapshot and round on the same day have unknown order')
        ev = [(d, kind, None if d >= day else snap, payload)
              for d, kind, snap, payload in ev if not (d >= day and kind == 'snap_only')]
        ev.append((day, 'snap_only', np.array(live_snapshot['counts'], float), 'live_pool_snapshot'))
        ev.sort(key=lambda event: event[0])
    return ev
def run(prm=PRM, start='2025-04-13', end=None, seed=7, score_from='2025-07-01', verbose=True, stop_before=None, hooks=None,
        live_snapshot=None):
    if prm.get('official_inflow') is True: prm = dict(prm, official_inflow=official_inflow())
    rng = np.random.default_rng(seed); lib = E.Library(w=prm.get('lib_w')); P = E.Pool(lib, dict(prm), rng)
    ev = load_events(start, end or '2100-01-01', live_snapshot=live_snapshot, round_tables=prm.get('round_tables')); snaps, rounds = [], []; t0 = time.time()   # Dec 8: replay every published round (was fixed at Nov 26)
    d0, _, snap0, rd0 = ev[0]; assert snap0 is not None
    if isinstance(snap0, list): snap0 = expand(snap0)
    t = d0
    for bi in range(E.NB - 1): P.enter_band(bi, int(snap0[bi]), t, t - 365)
    P.nominate(int(snap0[-1]), t); P.snapshot(t, snap0, None)
    t_prev_ev = t; t_prev = t; nov3_done = False; first = True
    rule_days = [x for x in (E.D161119, E.MAR25) if x > t]   # rule changes inside the replay (time machine)
    occ_T = json.load(open(prm['occ_recon'])) if prm.get('occ_recon') else None; occ_day = E.day(occ_T['date']) if occ_T else None
    cr = prm.get('cat_recon') or []; cr = [cr] if isinstance(cr, str) else cr   # one file or several (IRCC Year-End Reports: Jan 8 2024, Dec 1 2024)
    cat_Ts = sorted(((E.day(T['date']), T) for T in map(lambda f: json.load(open(f)), cr) if E.day(T['date']) >= d0), key=lambda x: x[0]); P.cat_log = {}   # counts dated before the start don't apply
    for d, kind, snap, payload in ev:
        if occ_T is not None and d > occ_day and t_prev_ev <= occ_day:          # Dec 8: IRCC occupation x program table (Oct 19 2026)
            P.advance(t_prev_ev, occ_day); P.occ_recon(occ_day, occ_T); t_prev_ev = occ_day; occ_T = None
        while cat_Ts and d > cat_Ts[0][0] and t_prev_ev <= cat_Ts[0][0]:          # IRCC category counts (Year-End Reports)
            cday, T = cat_Ts.pop(0); P.advance(t_prev_ev, cday)
            P.cat_log[T['date']] = P.cat_recon(cday, {k: v for k, v in T['counts'].items() if k != 'French'}); t_prev_ev = cday   # French: a stream, not relabelled
        while rule_days and d >= rule_days[0]:
            P.advance(t_prev_ev, rule_days[0]); P.rule_change(rule_days[0]); t_prev_ev = rule_days.pop(0)
        P._t_last = t_prev_ev
        if stop_before is not None and d >= stop_before: break
        if not nov3_done and d >= E.NOV3:
            P.advance(t_prev_ev, E.NOV3)
            if prm.get('pile_share'): P.pile_info = P.set_pile_share(E.NOV3 - 1, prm['pile_share'])
            P.nov3(E.NOV3); t_prev_ev = E.NOV3; nov3_done = True
        P.advance(t_prev_ev, d); t_prev_ev = d
        if kind == 'round' and not first:
            typ, n, c, rid = payload
            pred = P.predict(d, typ, n)                          # prediction only: earlier-published information
        else:
            pred = None
        if isinstance(snap, list): snap = expand(snap, P.bands(d))
        if snap is not None and not first:
            sp, corr = P.snapshot(d, snap, t_prev); t_prev = d
            if kind == 'snap_only' and payload == 'live_pool_snapshot' and not np.array_equal(P.bands(d), snap):
                raise ValueError('Live pool snapshot did not reconcile to all observed bands')
            snaps.append(dict(day=d, pred=sp.tolist(), actual=snap.tolist(), corr=corr.tolist()))
        if kind == 'round':
            typ, n, c, rid = payload
            rec = P.round(d, typ, n, c); rec['round'] = rid; rec['pred'] = pred if pred is not None else rec['pred']; rounds.append(rec)
            if hooks: hooks(P, d, rec)
        first = False
    P._t_last = t_prev_ev
    if verbose: print('run time', round(time.time() - t0, 1), 's; blocks created', P.n, 'alive', int(P.alive[:P.n].sum()))
    return P, snaps, rounds
def scores(rounds, snaps, score_from='2025-07-01'):
    t0 = E.day(score_from); R = pd.DataFrame(rounds); R = R[R.day >= t0]
    R['err'] = R.pred - R.actual; out = {}
    for k, g in R.groupby('kind'):
        out[k] = dict(n=len(g), mae=round(float(g.err.abs().mean()), 1),
                      bias=round(float(g.err.mean()), 1), within5=round(float((g.err.abs() <= 5).mean()), 2),
                      exact_count=int((g.err.abs() == 0).sum()),
                      within1_count=int((g.err.abs() <= 1).sum()),
                      within1=round(float((g.err.abs() <= 1).mean()), 2))
    S = [s for s in snaps if s['day'] >= t0]
    pe = np.array([np.array(s['pred'][:-1]) for s in S]); ac = np.array([np.array(s['actual'][:-1]) for s in S])
    out['snap_band_mape'] = [round(float(x), 3) for x in np.mean(np.abs(pe - ac) / np.maximum(ac, 1), 0)]
    return out, R
if __name__ == '__main__':
    t0 = time.time(); P, snaps, rounds = run(); print('elapsed', round(time.time() - t0))
    out, R = scores(rounds, snaps)
    print(json.dumps(out, indent=0))
    pd.DataFrame(rounds).to_csv('/home/claude/work/sandbox/data/run_rounds.csv', index=False)
    json.dump(snaps, open('/home/claude/work/sandbox/data/run_snaps.json', 'w'))
