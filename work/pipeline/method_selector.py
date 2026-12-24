"""Find retrospective category-method candidates without automatically switching methods.

The comparison uses actual round sizes and some reconstructed model forecasts; it is not a prospective live trial.
Automatic promotion and rollback are paused until separately frozen, pre-draw paired forecasts can support them.
Candidates must beat the incumbent on at least MIN_PAIRED unambiguous rounds across MIN_YEARS and in every year.
Reads category_tests.json, category_methods.json and method_state.json; writes category_methods.json, method_state.json and, when
something happened, method_events_latest.json. Usage: python3 method_selector.py"""
import json
import math
import os
import statistics
import sys

from scipy import stats
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generated_methods as GM

HISTORY_ONLY = ('mean_last3', 'last_size_adj')
MODEL_BASED = ('simulation', 'ensemble', 'avg_sim_ens')
# Routable methods can be compared retrospectively; routing does not authorize automatic promotion.
ROUTABLE_BY_TYPE = {t: HISTORY_ONLY for t in ('PNP', 'Physicians', 'SeniorManagers', 'STEM', 'Education', 'Transport', 'Military', 'Researchers')}
ROUTABLE_BY_TYPE.update({t: MODEL_BASED for t in ('CEC', 'French', 'Trades')})
ROUTABLE_BY_TYPE['Healthcare'] = MODEL_BASED
# PNP's size and gap equation (size_gap_eq.py, pre-registered Dec 23 2026): scored each run; a pass only makes it a candidate
ROUTABLE_BY_TYPE['PNP'] = ROUTABLE_BY_TYPE['PNP'] + ('size_gap_eq',)
# pre-registered combinations (combos.py, Dec 24 2026), each routable only in its own category; a pass only makes it a candidate
ROUTABLE_BY_TYPE['PNP'] = ROUTABLE_BY_TYPE['PNP'] + ('combo_pnp', 'combo_pnp_guard')
ROUTABLE_BY_TYPE['Healthcare'] = ROUTABLE_BY_TYPE['Healthcare'] + ('combo_hc',)
# Generated methods (blends, bias fixes, recency, median of all) are nested walk-forward: each round's value uses only earlier rounds.
GENERATED_TYPES = ('CEC', 'French', 'Healthcare', 'PNP')
for _t in GENERATED_TYPES:
    ROUTABLE_BY_TYPE[_t] = tuple(ROUTABLE_BY_TYPE[_t]) + tuple(GM.names())
MIN_PAIRED = 8
MIN_YEARS = 2
MIN_GAIN = 0.10
# Many generated candidates are searched, so they must clear a higher retrospective bar.
GENERATED_GAIN = 0.15
# and the gain must be unlikely to be luck: one-sided Diebold-Mariano test on paired absolute misses
MAX_P = 0.10


def _clean(rows, *fields):
    out = []
    for row in rows:
        for f in fields:
            v = row.get(f)
            if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                break
        else:
            out.append(row)
    return out


def _unambiguous(rows):
    counts = Counter(r['date'] for r in rows)
    return [r for r in rows if counts[r['date']] == 1]


def _mae(rows, method):
    return statistics.mean(abs(r[method] - r['actual']) for r in rows)


def _gain(method):
    return GENERATED_GAIN if method in GM.names() else MIN_GAIN


def passes_bar(paired, incumbent, challenger):
    """Strict retrospective bar. paired: unambiguous rows holding both methods."""
    if len(paired) < MIN_PAIRED:
        return False
    years = sorted({r['date'][:4] for r in paired})
    if len(years) < MIN_YEARS:
        return False
    keep = 1 - _gain(challenger)
    if not _mae(paired, challenger) < _mae(paired, incumbent) * keep:
        return False
    return all(_mae(a, challenger) < _mae(a, incumbent) * keep
               for a in ([r for r in paired if r['date'][:4] == y] for y in years)) and dm_pvalue(paired, incumbent, challenger) < MAX_P


def dm_pvalue(paired, incumbent, challenger):
    """One-sided Diebold-Mariano p-value (Harvey-Leybourne-Newbold small-sample form, one step ahead) that the challenger's absolute
    misses are smaller than the incumbent's on the same rounds."""
    d = [abs(r[challenger] - r['actual']) - abs(r[incumbent] - r['actual']) for r in paired]
    n, sd = len(d), statistics.stdev(d)
    if sd == 0:
        return 0.0 if statistics.mean(d) < 0 else 1.0
    return float(stats.t.cdf(statistics.mean(d) / (sd / math.sqrt(n)) * math.sqrt((n - 1) / n), n - 1))


def _summary(paired, incumbent, challenger):
    return {'paired_rounds': len(paired), 'incumbent_mae': round(_mae(paired, incumbent), 2),
            'challenger_mae': round(_mae(paired, challenger), 2)}


def evaluate(tests, methods, state, now):
    """Returns (methods, state, events). Inputs are not modified."""
    methods = dict(methods)
    state = json.loads(json.dumps(state or {}))
    state.setdefault('types', {})
    events = []
    for tp, routable in ROUTABLE_BY_TYPE.items():
        current = methods.get(tp)
        result = (tests.get('types') or {}).get(tp)
        if current not in routable or not result or not result.get('rows'):
            continue
        s = state['types'].setdefault(tp, {})
        all_rows = [dict(r) for r in sorted(result['rows'], key=lambda r: (r['date'], r['round']))]
        if tp in GENERATED_TYPES:
            for name in GM.names():
                for r, p in GM.nested_pairs(all_rows, name):
                    r[name] = float(p)
        rows = sorted(_unambiguous(all_rows), key=lambda r: (r['date'], r['round']))
        if not rows:
            continue
        latest = max(r['round'] for r in rows)

        # Preserve any existing probation for review; reconstructed results cannot decide a rollback.
        if s.get('probation'):
            continue
        cand = s.get('candidate')
        if cand and cand['method'] == current:
            cand = s['candidate'] = None
        if cand:
            paired = _clean(rows, 'actual', current, cand['method'])
            if not passes_bar(paired, current, cand['method']):
                s['candidate'] = None
                events.append({'kind': 'candidate_dropped', 'category': tp, 'method': cand['method'],
                               'text': f'{tp}: candidate "{cand["method"]}" no longer beats "{current}" by the strict bar and was dropped.'})
                cand = None
            else:
                continue

        best = None
        for method in routable:
            if method == current:
                continue
            paired = _clean(rows, 'actual', current, method)
            if passes_bar(paired, current, method):
                gain = _mae(paired, method)
                if best is None or gain < best[0]:
                    best = (gain, method, paired)
        if best:
            _, method, paired = best
            s['candidate'] = {'method': method, 'since_round': latest, 'at': now, **_summary(paired, current, method)}
            events.append({'kind': 'candidate', 'category': tp, 'method': method,
                           'text': f'{tp}: "{method}" beats "{current}" by the strict bar ({s["candidate"]["challenger_mae"]} vs '
                                   f'{s["candidate"]["incumbent_mae"]} average miss on {len(paired)} retrospective rounds). '
                                   'No automatic switch: frozen pre-draw paired evidence is required.'})
    return methods, state, events


def _write(path, obj):
    tmp = f'{path}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, indent=1, allow_nan=False)
        f.write('\n')
    os.replace(tmp, path)


def main(directory):
    import datetime
    now = datetime.datetime.now().strftime('%Y-%m-%dT%H:%M')
    load = lambda name, default: json.load(open(f'{directory}/{name}', encoding='utf-8')) if os.path.exists(f'{directory}/{name}') else default
    tests = load('category_tests.json', None)
    methods = load('category_methods.json', None)
    if tests is None or methods is None:
        raise SystemExit('method selector needs category_tests.json and category_methods.json')
    state = load('method_state.json', {})
    new_methods, new_state, events = evaluate(tests, methods, state, now)
    if new_methods != methods:
        _write(f'{directory}/category_methods.json', new_methods)
    _write(f'{directory}/method_state.json', new_state)
    events_path = f'{directory}/method_events_latest.json'
    if events:
        _write(events_path, {'at': now, 'events': events})
    elif os.path.exists(events_path):
        os.remove(events_path)
    switched = [e for e in events if e['kind'] in ('promoted', 'rolled_back')]
    print(f'METHOD SELECTOR: {len(events)} events, {len(switched)} switches')
    for e in events:
        print(' -', e['text'])


if __name__ == '__main__':
    main(os.path.dirname(os.path.abspath(__file__)))
