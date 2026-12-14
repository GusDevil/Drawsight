"""Automatic method switching for PNP, the small categories (history-only methods) and CEC, French and Trades (model-based methods).

The machine may switch a category between the methods listed in ROUTABLE_BY_TYPE. Every switch must pass, in order:
  1. Strict bar: on at least MIN_PAIRED unambiguous paired rounds spanning at least MIN_YEARS years, the challenger's average miss
     is at least MIN_GAIN lower than the method in use overall AND in every year.
  2. Live trial: the first time a challenger passes it becomes a candidate and records the latest round seen. These methods use only
     earlier rounds, so rounds after that point are true out-of-sample. After TRIAL_ROUNDS such rounds the candidate must still pass
     the bar and have a lower average miss than the method in use on those rounds.
  3. Probation: after a switch the previous method keeps being scored. After ROLLBACK_CHECK rounds, if the new method misses more
     than the previous one, the switch is reverted. After PROBATION_ROUNDS rounds without a rollback the switch is confirmed.
After a rollback the category waits COOLDOWN_ROUNDS rounds. Every event is returned for the changelog and a GitHub issue.
Reads category_tests.json, category_methods.json and method_state.json; writes category_methods.json, method_state.json and, when
something happened, method_events_latest.json. Usage: python3 method_selector.py"""
import json
import math
import os
import statistics
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generated_methods as GM

HISTORY_ONLY = ('mean_last3', 'last_size_adj')
MODEL_BASED = ('simulation', 'ensemble', 'avg_sim_ens')
# Methods each category may switch between. History-only methods use just earlier rounds, so rounds after a candidate appears are
# out-of-sample. Model-based methods are re-run on each new round, so their test rows are a weaker (mixed-vintage) guide; the same
# bar, trial and automatic rollback apply and the rollback is what protects against that weakness.
ROUTABLE_BY_TYPE = {t: HISTORY_ONLY for t in ('PNP', 'Physicians', 'SeniorManagers', 'STEM', 'Education', 'Transport', 'Military')}
ROUTABLE_BY_TYPE.update({t: MODEL_BASED for t in ('CEC', 'French', 'Trades')})
ROUTABLE_BY_TYPE['Healthcare'] = MODEL_BASED
# Generated methods (blends, bias fixes, recency, median of all) are nested walk-forward: each round's value uses only earlier rounds.
GENERATED_TYPES = ('CEC', 'French', 'Healthcare', 'PNP')
for _t in GENERATED_TYPES:
    ROUTABLE_BY_TYPE[_t] = tuple(ROUTABLE_BY_TYPE[_t]) + tuple(GM.names())
MIN_PAIRED = 8
MIN_YEARS = 2
MIN_GAIN = 0.10
TRIAL_ROUNDS = 3
# many generated candidates are searched, so they must clear a higher bar and a longer live trial
GENERATED_GAIN = 0.15
GENERATED_TRIAL_ROUNDS = 4
ROLLBACK_CHECK = 3
PROBATION_ROUNDS = 6
COOLDOWN_ROUNDS = 3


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


def _trial(method):
    return GENERATED_TRIAL_ROUNDS if method in GM.names() else TRIAL_ROUNDS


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
               for a in ([r for r in paired if r['date'][:4] == y] for y in years))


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

        prob = s.get('probation')
        if prob:
            post = _clean([r for r in rows if r['round'] > prob['since_round']], 'actual', prob['method'], prob['previous'])
            if len(post) >= ROLLBACK_CHECK and _mae(post, prob['method']) > _mae(post, prob['previous']):
                methods[tp] = prob['previous']
                s['probation'] = None
                s['cooldown_after_round'] = latest
                s['candidate'] = None
                events.append({'kind': 'rolled_back', 'category': tp, 'from': prob['method'], 'to': prob['previous'],
                               'text': f'{tp}: switched back from "{prob["method"]}" to "{prob["previous"]}" because the new method missed more '
                                       f'({_mae(post, prob["method"]):.1f} vs {_mae(post, prob["previous"]):.1f} on {len(post)} rounds since the switch).'})
            elif len(post) >= PROBATION_ROUNDS:
                s['probation'] = None
                events.append({'kind': 'confirmed', 'category': tp, 'to': prob['method'],
                               'text': f'{tp}: "{prob["method"]}" kept after {len(post)} rounds on probation '
                                       f'({_mae(post, prob["method"]):.1f} vs {_mae(post, prob["previous"]):.1f} for the previous method).'})
            continue

        after = s.get('cooldown_after_round')
        if after is not None:
            if len([r for r in rows if r['round'] > after]) < COOLDOWN_ROUNDS:
                continue
            s['cooldown_after_round'] = None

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
                post = [r for r in paired if r['round'] > cand['since_round']]
                if len(post) >= _trial(cand['method']):
                    if _mae(post, cand['method']) < _mae(post, current):
                        methods[tp] = cand['method']
                        s['probation'] = {'method': cand['method'], 'previous': current, 'since_round': latest, 'at': now}
                        s['candidate'] = None
                        events.append({'kind': 'promoted', 'category': tp, 'from': current, 'to': cand['method'],
                                       'text': f'{tp}: switched from "{current}" to "{cand["method"]}". It beat the old method by at least '
                                               f'{_gain(cand["method"]):.0%} overall and in every year ({_summary(paired, current, cand["method"])["challenger_mae"]} vs '
                                               f'{_summary(paired, current, cand["method"])["incumbent_mae"]} average miss on {len(paired)} rounds) and '
                                               f'stayed ahead on {len(post)} later rounds ({_mae(post, cand["method"]):.1f} vs {_mae(post, current):.1f}). '
                                               'It reverts automatically if it then does worse.'})
                    else:
                        s['candidate'] = None
                        events.append({'kind': 'candidate_dropped', 'category': tp, 'method': cand['method'],
                                       'text': f'{tp}: candidate "{cand["method"]}" did not stay ahead of "{current}" on the {len(post)} live trial rounds and was dropped.'})
                    continue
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
                                   f'{s["candidate"]["incumbent_mae"]} average miss on {len(paired)} rounds). It now needs to stay ahead '
                                   f'for {_trial(method)} more rounds before the machine switches.'})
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
