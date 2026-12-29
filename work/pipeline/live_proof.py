"""Phase 7: prove each live method against "repeat the last cutoff", lock each week's forecasts, and score round size on its own.

1. Weekly lock. For every Toronto week (Monday 00:00) from LOCK_FROM, ee_model/live/locks/<monday>.json holds, for each round type and
   source, the latest forecast saved in forecast_history.jsonl before that Monday, plus each type's round-size chances computed only from
   rounds before that Monday. A lock is written once and never replaced; every later run recomputes it and flags any difference (the
   history was edited after the week began). Locks for weeks that began before this file existed are marked "backfilled": they are built
   from the append-only history, whose lines carry the machine's own save times, not from a lock written at the time.
2. Live proof. Every round since LOCK_FROM is scored from its week's lock, at IRCC's actual invitation size (straight line on log size
   between the two listed sizes around it; never extrapolated: a size outside the listed sizes is counted as a size the forecast did not
   cover). Every source is scored side by side. The baselines use only rounds before the lock: repeat_last (last cutoff of the type) and
   last_size_adj (that cutoff moved for size with the healthcare equation's size slope). Forecasts updated inside the week are scored too,
   separately ("latest before the round").
3. Gate (plan rule): a method is proven only when it beats repeat_last on past rounds (category_tests.json, IRCC's actual size) AND on at
   least MIN_LIVE locked live rounds. Nothing is switched here: the verdict is reported for review, every model keeps running.
4. Round size: the most likely size from the lock against IRCC's actual size, the chance it gave the actual size's nearest listed size, and
   the "repeat the last size" baseline. Scored separately from the cutoff.
Every summary gives the best, middle (median) and worst miss, not only the average.
Writes pipeline/live_proof_latest.json and new lock files. Usage: python3 live_proof.py"""
import datetime
import hashlib
import json
import math
import os
import statistics
import sys

import pandas as pd

P = os.path.dirname(os.path.abspath(__file__))
W = os.environ.get('EE_WORK', os.path.dirname(P))
sys.path.insert(0, P)
from size_model import size_probs  # noqa: E402

LOCK_FROM = pd.Timestamp('2026-10-26')   # the Monday of the first pre-registered forecasts (Oct 28, 2026)
MIN_LIVE = 3                             # the same 3-round floor category_tests.py uses before any choice
SLOPE = -15.658                          # combos.SLOPE: healthcare equation's size coefficient per unit of ln size
NEAR_SIZE = 0.25                         # a size forecast "near" the actual one: within 25% (size_model.py's own check)
SIZE_FREE = ('mean_last3',)              # methods that ignore the size: a one-size table holds their value at every size
FORMULA = ('repeat_last', 'mean_last3', 'last_size_adj')   # methods fixed by earlier rounds alone: scored exactly at IRCC's actual size


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(obj):
    return hashlib.sha256(canonical(obj).encode('utf-8')).hexdigest()


def made(entry):
    return pd.Timestamp(entry['made_at'])


def monday(day):
    day = pd.Timestamp(day).normalize()
    return day - pd.Timedelta(days=day.weekday())


def family(source):
    """'pool simulation (site headline)' and 'pool simulation' are the same model."""
    s = str(source).strip()
    while s.endswith(')') and ' (' in s:
        s = s[:s.rindex(' (')].strip()
    return s.lower()


def is_headline(entry):
    return bool(entry.get('primary')) or '(site headline)' in str(entry.get('source', ''))


def numeric_table(entry):
    """{size: point forecast} from by_size; 'any' -> size-independent. Scenario tables (cec_first/no_cec) are not scored here: which
    scenario applies is only known after later rounds, so they cannot count as a locked call."""
    table = entry.get('by_size')
    if not isinstance(table, dict) or not table:
        return None, False
    out = {}
    for key, value in table.items():
        point = value.get('forecast') if isinstance(value, dict) else value
        if not isinstance(point, (int, float)) or isinstance(point, bool) or not math.isfinite(point):
            continue
        if key == 'any':
            return {'any': float(point)}, True
        try:
            size = float(key)
        except ValueError:
            continue
        if size > 0:
            out[size] = float(point)
    return (out or None), False


def at_size(entry, size, extrapolate=False):
    """(value, status): 'ok' (listed or between two listed sizes), 'any' (size-independent), 'outside' (IRCC's size is not covered).
    With extrapolate=True an uncovered size gets the straight line on log size through the two nearest listed sizes, status
    'extrapolated': an assumption, reported apart and never used by the gate."""
    table, any_size = numeric_table(entry)
    if not table:
        return None, 'none'
    if any_size:
        return table['any'], 'any'
    if len(table) == 1 and family(entry.get('source', '')).split(' ')[0] in SIZE_FREE:
        return next(iter(table.values())), 'any'
    sizes = sorted(table)
    if size in table:
        return table[size], 'ok'
    if len(sizes) >= 2 and sizes[0] < size < sizes[-1]:
        hi = next(s for s in sizes if s > size)
        lo = max(s for s in sizes if s < size)
    elif extrapolate and len(sizes) >= 2:
        lo, hi = (sizes[0], sizes[1]) if size < sizes[0] else (sizes[-2], sizes[-1])
    else:
        return None, 'outside'
    k = (math.log(size) - math.log(lo)) / (math.log(hi) - math.log(lo))
    return table[lo] + (table[hi] - table[lo]) * k, ('ok' if sizes[0] < size < sizes[-1] else 'extrapolated')


def build_lock(history, rounds, week_start, types):
    """Latest entry per (type, source) made before week_start, plus each type's size chances from rounds before week_start."""
    week_start = pd.Timestamp(week_start)
    latest = {}
    for entry in history:
        if entry.get('type') not in types or made(entry) >= week_start:
            continue
        key = (entry['type'], str(entry.get('source', '')))
        if key not in latest or made(entry) >= made(latest[key]):
            latest[key] = entry
    entries = [latest[k] for k in sorted(latest)]
    sizes = {}
    past = rounds[rounds.date < week_start]
    for tp in sorted({e['type'] for e in entries}):
        grid = set()
        for e in entries:
            if e['type'] == tp:
                table, any_size = numeric_table(e)
                if table and not any_size:
                    grid |= {int(s) for s in table}
        probs = size_probs(list(past[past.type == tp].itas), sorted(grid)) if grid else None
        if probs:
            sizes[tp] = {str(z): round(p, 4) for z, p in sorted(probs.items())}
    body = dict(week_start=str(week_start.date()), entries=entries, size_probs=sizes)
    return dict(body, sha256=digest(body))


def ensure_locks(history, rounds, lock_dir, now, types, backfill_before=None):
    """Write each missing lock once; recompute every existing one and report a mismatch. Returns (locks by week, mismatches)."""
    os.makedirs(lock_dir, exist_ok=True)
    locks, mismatches = {}, []
    week = LOCK_FROM
    while week <= now:
        path = os.path.join(lock_dir, f'{week.date()}.json')
        fresh = build_lock(history, rounds, week, types)
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                saved = json.load(f)
            body = {k: saved[k] for k in ('week_start', 'entries', 'size_probs')}
            if digest(body) != saved.get('sha256'):
                raise ValueError(f'lock {path} does not match its own hash')
            if fresh['sha256'] != saved['sha256']:
                mismatches.append(dict(week_start=str(week.date()), saved=saved['sha256'], recomputed=fresh['sha256']))
            locks[week] = saved
        else:
            fresh['locked_at'] = now.strftime('%Y-%m-%dT%H:%M')
            fresh['backfilled'] = bool(backfill_before is not None and week < backfill_before)
            tmp = f'{path}.tmp'
            with open(tmp, 'x', encoding='utf-8') as f:   # create-only
                json.dump(fresh, f, indent=1, allow_nan=False)
                f.write('\n')
            os.replace(tmp, path)
            locks[week] = fresh
        week += pd.Timedelta(days=7)
    return locks, mismatches


def snapshot_locks(history, rounds, lock_dir, now, types, snapshot=None, standing_sha=None):
    """The week's pool-snapshot lock (owner, 2026-12-29): once the forecasts are recalculated with a new IRCC pool snapshot, they become the
    week's locked forecast, timestamped and written once (<monday>_snapshot_<as_of>.json). Recalculated means the standing simulations
    carry this snapshot (standing_sha) and a forecast was saved after it was observed. The Monday lock stays on record. Returns
    ({monday: [locks]}, mismatches); every saved one is checked against its own hash and recomputed like the Monday locks."""
    os.makedirs(lock_dir, exist_ok=True)
    if snapshot and standing_sha == snapshot['snapshot_sha256']:
        seen = pd.Timestamp(snapshot['observed_at']).tz_convert('America/Toronto').tz_localize(None)
        week = monday(seen)
        path = os.path.join(lock_dir, f"{week.date()}_snapshot_{snapshot['as_of']}.json")
        if not os.path.exists(path) and week >= LOCK_FROM and any(made(e) > seen for e in history):
            body = build_lock(history, rounds, now, types)
            body = dict(week_start=str(week.date()), basis='pool_snapshot', cutoff=now.strftime('%Y-%m-%dT%H:%M'),
                        snapshot={k: snapshot[k] for k in ('as_of', 'snapshot_sha256', 'observed_at')},
                        entries=body['entries'], size_probs=body['size_probs'])
            with open(path, 'x', encoding='utf-8') as f:   # create-only, never replaced
                json.dump(dict(body, sha256=digest(body), locked_at=body['cutoff']), f, indent=1, allow_nan=False)
                f.write('\n')
    locks, mismatches = {}, []
    for name in sorted(os.listdir(lock_dir)):
        if '_snapshot_' not in name or not name.endswith('.json'): continue
        with open(os.path.join(lock_dir, name), encoding='utf-8') as f:
            saved = json.load(f)
        body = {k: saved[k] for k in ('week_start', 'basis', 'cutoff', 'snapshot', 'entries', 'size_probs')}
        if digest(body) != saved.get('sha256'):
            raise ValueError(f'lock {name} does not match its own hash')
        fresh = build_lock(history, rounds, pd.Timestamp(saved['cutoff']), types)
        if digest(fresh['entries']) != digest(saved['entries']):
            mismatches.append(dict(week_start=saved['week_start'], saved=saved['sha256'], recomputed=fresh['sha256'], basis='pool_snapshot'))
        locks.setdefault(pd.Timestamp(saved['week_start']), []).append(saved)
    return locks, mismatches


def official_lock(locks, snaps, day):
    """The lock a round is scored from: the week's latest pool-snapshot lock made before the round's day, else the Monday lock."""
    week, day = monday(day), pd.Timestamp(day).normalize()
    before = [x for x in snaps.get(week, []) if pd.Timestamp(x['cutoff']).normalize() < day]
    return max(before, key=lambda x: x['cutoff']) if before else locks.get(week)


def baselines(rounds, tp, before, size):
    prev = rounds[(rounds.type == tp) & (rounds.date < before)]
    if not len(prev):
        return {}
    last = float(prev.crs.iloc[-1])
    out = dict(repeat_last=last, last_size_adj=last + SLOPE * math.log(size / max(1.0, float(prev.itas.iloc[-1]))))
    if len(prev) >= 3:
        out['mean_last3'] = float(prev.crs.tail(3).mean())
    return out


def score_rounds(rounds, history, locks, start, snaps=None):
    """One row per (round, source, basis) where basis is 'locked' (week lock) or 'latest' (latest saved before the round's day)."""
    rows = []
    for r in rounds[rounds.date >= start].itertuples():
        week = monday(r.date)
        lock = official_lock(locks, snaps or {}, r.date)
        if lock is None:
            continue
        actual, size = float(r.crs), float(r.itas)
        locked = [e for e in lock['entries'] if e['type'] == r.type]
        latest = {}
        for e in history:
            if e.get('type') == r.type and made(e) < r.date:
                k = str(e.get('source', ''))
                if k not in latest or made(e) >= made(latest[k]):
                    latest[k] = e
        for basis, entries, before in (('locked', locked, week), ('latest', list(latest.values()), r.date)):
            base = baselines(rounds, r.type, before, size)
            common = dict(round=int(r.round), date=str(r.date.date()), type=r.type, size=int(size), actual=int(actual), basis=basis,
                          lock_basis=lock.get('basis', 'week_start') if basis == 'locked' else None,
                          **{f'{k}_miss': round(v - actual, 1) for k, v in base.items()})
            if not entries:
                rows.append(dict(common, source=None, family=None, headline=False, status='no forecast'))
                continue
            for e in entries:
                value, status = at_size(e, size)
                ext, ext_status = at_size(e, size, extrapolate=True) if status == 'outside' else (None, None)
                rows.append(dict(common, source=str(e.get('source', ''))[:80], family=family(e.get('source', '')), headline=is_headline(e),
                                 display_only=bool(e.get('display_only')), baseline_only=bool(e.get('baseline_only')), made_at=e['made_at'],
                                 status=status, forecast=None if value is None else round(value, 1),
                                 miss=None if value is None else round(value - actual, 1),
                                 extrapolated_miss=None if ext_status != 'extrapolated' else round(ext - actual, 1)))
    return rows


def spread(misses):
    a = [abs(m) for m in misses]
    if not a:
        return None
    return dict(n=len(a), mae=round(statistics.mean(a), 1), best=round(min(a), 1), middle=round(statistics.median(a), 1),
                worst=round(max(a), 1), within5=round(sum(x <= 5 for x in a) / len(a), 2))


def headline_rows(rows, basis='locked'):
    """The headline per round: the latest headline entry in the lock; a round with none is 'no headline'."""
    by_round = {}
    for row in rows:
        if row['basis'] != basis or not row.get('headline'):
            continue
        cur = by_round.get(row['round'])
        if cur is None or row['made_at'] > cur['made_at']:
            by_round[row['round']] = row
    return by_round


def gate(tests, methods, rows):
    """Per type: the live method against repeat_last on past rounds and on locked live rounds."""
    out = {}
    heads = headline_rows(rows)
    types = sorted({r['type'] for r in rows} | {t for t, m in methods.items() if m})
    for tp in types:
        method = methods.get(tp)
        res = dict(method=method)
        bt = [r for r in ((tests.get('types') or {}).get(tp) or {}).get('rows', []) if method in r and 'repeat_last' in r]
        if method and bt:
            res['past'] = dict(method=spread([r[method] - r['actual'] for r in bt]), repeat_last=spread([r['repeat_last'] - r['actual'] for r in bt]))
        rounds_live = sorted({r['round'] for r in rows if r['type'] == tp and r['basis'] == 'locked'})
        if method in FORMULA:
            # the method is a fixed formula of earlier rounds, so its value at IRCC's actual size is known exactly from the lock's data
            base = {r['round']: r for r in rows if r['type'] == tp and r['basis'] == 'locked'}
            live = [dict(round=n, miss=r[f'{method}_miss'], repeat_last_miss=r['repeat_last_miss']) for n, r in sorted(base.items())
                    if r.get(f'{method}_miss') is not None and r.get('repeat_last_miss') is not None]
            uncovered, no_head, basis = [], [], 'formula from rounds before the lock'
        else:
            live = [h for h in heads.values() if h['type'] == tp and h['status'] in ('ok', 'any') and h.get('repeat_last_miss') is not None]
            uncovered = sorted(h['round'] for h in heads.values() if h['type'] == tp and h['status'] == 'outside')
            no_head = sorted(set(rounds_live) - {h['round'] for h in heads.values() if h['type'] == tp})
            basis = 'locked headline at the actual size'
        res['live'] = dict(basis=basis, headline=spread([h['miss'] for h in live]), repeat_last=spread([h['repeat_last_miss'] for h in live]),
                           rounds=[h['round'] for h in live], size_not_covered=uncovered, no_locked_headline=no_head)
        past_ok = bool(res.get('past') and res['past']['method']['mae'] < res['past']['repeat_last']['mae'])
        n_live = len(live)
        live_ok = bool(n_live and res['live']['headline']['mae'] < res['live']['repeat_last']['mae'])
        if not method:
            verdict = 'no method'
        elif not res.get('past'):
            verdict = 'no past test against repeat_last'
        elif res['past']['method']['n'] < MIN_LIVE:
            verdict = f"too few past rounds ({res['past']['method']['n']})"
        elif not past_ok:
            verdict = f"fails on past rounds ({res['past']['method']['mae']} vs repeat_last {res['past']['repeat_last']['mae']})"
        elif n_live < MIN_LIVE:
            verdict = f'not proven yet: {n_live} of {MIN_LIVE} locked live rounds' + (' (behind repeat_last so far)' if n_live and not live_ok else '')
        else:
            verdict = 'proven' if live_ok else 'fails on live rounds'
        res['verdict'] = verdict
        res['proven'] = verdict == 'proven'
        res['formula_methods'] = formula_check(tests, rows, tp)
        out[tp] = res
    return out


def formula_check(tests, rows, tp):
    """The same gate for each fixed-formula method of this type, side by side, so an alternative that passes is visible."""
    out = {}
    bt_rows = ((tests.get('types') or {}).get(tp) or {}).get('rows', [])
    base = {r['round']: r for r in rows if r['type'] == tp and r['basis'] == 'locked'}
    for m in FORMULA[1:]:
        bt = [r for r in bt_rows if m in r and 'repeat_last' in r]
        live = [r for r in base.values() if r.get(f'{m}_miss') is not None and r.get('repeat_last_miss') is not None]
        past = dict(method=spread([r[m] - r['actual'] for r in bt]), repeat_last=spread([r['repeat_last'] - r['actual'] for r in bt])) if bt else None
        lv = dict(method=spread([r[f'{m}_miss'] for r in live]), repeat_last=spread([r['repeat_last_miss'] for r in live]),
                  rounds=sorted(r['round'] for r in live)) if live else None
        passes = bool(past and lv and past['method']['n'] >= MIN_LIVE and past['method']['mae'] < past['repeat_last']['mae']
                      and lv['method']['n'] >= MIN_LIVE and lv['method']['mae'] < lv['repeat_last']['mae'])
        out[m] = dict(past=past, live=lv, passes=passes)
    return out


def coverage(rounds, methods, start):
    """Round types IRCC ran since start that have no forecasting method (General, a program-only round, a new category): flag them."""
    ran = rounds[rounds.date >= start]
    return [dict(round=int(r.round), date=str(r.date.date()), type=r.type, name=str(getattr(r, 'name', '')))
            for r in ran.itertuples() if not methods.get(r.type)]


def side_by_side(rows, basis='locked', extrapolated=False):
    """Every model family against repeat_last on the same rounds (paired), per type. extrapolated=True also counts misses at sizes the
    forecast did not list (straight line on log size): an assumption, shown apart."""
    out = {}
    for tp in sorted({r['type'] for r in rows}):
        fams = {}
        for r in rows:
            if r['type'] != tp or r['basis'] != basis or r.get('family') is None or r.get('repeat_last_miss') is None:
                continue
            miss = r['miss'] if r['status'] in ('ok', 'any') else r.get('extrapolated_miss') if extrapolated else None
            if miss is None:
                continue
            fams.setdefault(r['family'], {})[r['round']] = (miss, r['repeat_last_miss'])
        out[tp] = {f: dict(model=spread([m for m, _ in v.values()]), repeat_last=spread([b for _, b in v.values()]),
                           beats_repeat_last=sum(abs(m) < abs(b) for m, b in v.values()), rounds=sorted(v))
                   for f, v in sorted(fams.items())}
    return out


def size_scores(rounds, locks, start, snaps=None):
    rows = []
    for r in rounds[rounds.date >= start].itertuples():
        week = monday(r.date)
        lock = official_lock(locks, snaps or {}, r.date)
        probs = (lock or {}).get('size_probs', {}).get(r.type)
        prev = rounds[(rounds.type == r.type) & (rounds.date < week)]
        last = float(prev.itas.iloc[-1]) if len(prev) else None
        row = dict(round=int(r.round), date=str(r.date.date()), type=r.type, actual=int(r.itas),
                   repeat_last_size=None if last is None else int(last),
                   repeat_last_near=None if last is None else abs(math.log(last / r.itas)) <= math.log(1 + NEAR_SIZE))
        if probs:
            sizes = {int(k): v for k, v in probs.items()}
            top = max(sizes, key=sizes.get)
            nearest = min(sizes, key=lambda z: abs(math.log(z / r.itas)))
            row.update(most_likely=top, most_likely_near=abs(math.log(top / r.itas)) <= math.log(1 + NEAR_SIZE),
                       actual_listed=int(r.itas) in sizes, p_nearest_listed=round(sizes[nearest], 3), nearest_listed=nearest,
                       log_score=round(-math.log(max(sizes[nearest], 1e-4)), 3))
        rows.append(row)
    scored = [r for r in rows if 'most_likely' in r]
    summary = dict(rounds=len(rows), with_size_forecast=len(scored),
                   most_likely_near=round(sum(r['most_likely_near'] for r in scored) / len(scored), 2) if scored else None,
                   repeat_last_near=round(sum(bool(r['repeat_last_near']) for r in scored) / len(scored), 2) if scored else None,
                   actual_size_listed=round(sum(r['actual_listed'] for r in scored) / len(scored), 2) if scored else None)
    return rows, summary


def main():
    L = f'{W}/ee_model/live'
    rounds = pd.read_csv(f'{W}/ee_model/data/ircc_rounds.csv', parse_dates=['date']).sort_values(['date', 'round']).reset_index(drop=True)
    with open(f'{L}/forecast_history.jsonl', encoding='utf-8') as f:
        history = [json.loads(line) for line in f if line.strip()]
    with open(f'{P}/category_methods.json', encoding='utf-8') as f:
        methods = json.load(f)
    tests = {}
    if os.path.exists(f'{P}/category_tests.json'):
        with open(f'{P}/category_tests.json', encoding='utf-8') as f:
            tests = json.load(f)
    types = set(methods) | set(rounds.type) | {'weekcall'}   # week calls too: the chance of a round each week
    now = pd.Timestamp(datetime.datetime.now())
    lock_dir = f'{L}/locks'
    first_lock = not os.path.isdir(lock_dir) or not os.listdir(lock_dir)
    locks, mismatches = ensure_locks(history, rounds, lock_dir, now, types, backfill_before=monday(now) if first_lock else None)
    ledger = f'{P}/pool_observations.json'
    obs = (json.load(open(ledger, encoding='utf-8')).get('observations') or [None])[-1] if os.path.exists(ledger) else None
    standing = f'{W}/sandbox/data/standing.json'
    standing_sha = json.load(open(standing, encoding='utf-8')).get('pool_observation_sha256') if os.path.exists(standing) else None
    snaps, snap_mismatches = snapshot_locks(history, rounds, lock_dir, now, types, obs, standing_sha)
    mismatches += snap_mismatches
    rows = score_rounds(rounds, history, locks, LOCK_FROM, snaps)
    size_rows, size_summary = size_scores(rounds, locks, LOCK_FROM, snaps)
    report = dict(made_at=now.strftime('%Y-%m-%dT%H:%M'), lock_from=str(LOCK_FROM.date()), min_live=MIN_LIVE,
                  note=__doc__.split('\n')[0], lock_mismatches=mismatches,
                  gate=gate(tests, methods, rows), side_by_side=side_by_side(rows), side_by_side_latest=side_by_side(rows, 'latest'),
                  side_by_side_extrapolated=side_by_side(rows, 'latest', extrapolated=True),
                  round_size=dict(summary=size_summary, rounds=size_rows),
                  coverage_flags=coverage(rounds, methods, LOCK_FROM), rows=rows)
    tmp = f'{P}/live_proof_latest.json.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=1, allow_nan=False)
        f.write('\n')
    os.replace(tmp, f'{P}/live_proof_latest.json')
    for tp, g in report['gate'].items():
        lh, lr = g['live']['headline'], g['live']['repeat_last']
        print(f"{tp:15s} {g['verdict']}" + (f"  live {lh['mae']} vs repeat_last {lr['mae']} on {lh['n']}" if lh else ''))
    print(f"ROUND SIZE: {size_summary}")
    for flag in report['coverage_flags']:
        print(f"FLAG: round #{flag['round']} on {flag['date']} is type {flag['type']}, which has no forecasting method")
    for m in mismatches:   # reported, not fatal: a failed step would make every later run rebuild the simulations
        print(f"FLAG: saved forecasts for the week of {m['week_start']} changed after that week's lock")


if __name__ == '__main__':
    main()
