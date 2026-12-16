"""Weekly self-review (Saturdays): re-test every method choice against its challengers with all rounds IRCC has published so far.
1. Healthcare: level equation (bt3/iter1_level.py), round size (iter2_size.py), timing (iter3_timing.py), after rebuilding the features.
2. Every round type: the pool simulation re-replays every round for the configured seeds, then pipeline/category_tests.py.
Rule (the same since Dec 1, 2026): a challenger is flagged only if it beats the method in use on BOTH tests (two walk-forward scores
for healthcare; both years for the round types) by a real margin (5% for errors, 0.01 for log scores, 1% for Brier/log loss).
Flags open a GitHub issue ("Method improvement found"). Nothing is switched automatically: a method change is a code change, and the
machine doesn't change its own code. Writes pipeline/self_review.json. Usage: python3 self_review.py"""
import json, os, shutil, subprocess, sys, datetime
from category_review import review_categories
W = os.environ.get('EE_WORK', '/home/claude/work'); B3 = f'{W}/bt3'; P = os.path.dirname(os.path.abspath(__file__))
ADOPTED = {'level': 'production (v2+ rounds, size+gap+previous cutoff)', 'size': 'same, half-life 2 years', 'timing': 'half current + half lognormal'}
log, flags, ran = [], [], {}
def run(cmd, cwd):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=3600)
        ran[' '.join(cmd[-2:])] = 'ok' if r.returncode == 0 else 'failed: ' + (r.stderr or r.stdout)[-300:]
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired) as e:
        ran[' '.join(cmd[-2:])] = 'failed: ' + str(e)[:300]
        return False
for f in ('iter1_level.json', 'iter2_size.json', 'iter3_timing.json'):
    if os.path.exists(f'{B3}/{f}'): shutil.copy(f'{B3}/{f}', f'{B3}/{f[:-5]}_prev.json')
for s in ('build_hc_features.py', 'hc_bt.py', 'iter1_level.py', 'iter2_size.py', 'iter3_timing.py'):
    run([sys.executable, s], B3)
def J(f):
    try: return json.load(open(f'{B3}/{f}'))
    except Exception: return {}
L1, L2, L3 = J('iter1_level.json'), J('iter2_size.json'), J('iter3_timing.json')
for name, data in (('level', L1), ('size', L2), ('timing', L3)):
    if ADOPTED[name] not in data:
        ran[f'{name} output'] = 'failed: adopted method is missing'
cur = L1.get(ADOPTED['level'])
if cur:
    for k, v in L1.items():
        if k == ADOPTED['level'] or k.startswith('benchmark'): continue
        if v.get('wf_common_mae') is not None and v.get('loo_mae') is not None and v['wf_common_mae'] < cur['wf_common_mae'] * 0.95 and v['loo_mae'] < cur['loo_mae'] * 0.95:
            flags.append(f'Healthcare level: "{k}" beats the equation in use on both scores (walk-forward {v["wf_common_mae"]:.2f} vs {cur["wf_common_mae"]:.2f}, leave-one-out {v["loo_mae"]:.2f} vs {cur["loo_mae"]:.2f})')
cur = L2.get(ADOPTED['size'])
if cur:
    for k, v in L2.items():
        if k != ADOPTED['size'] and v['group'] > cur['group'] + 0.01 and v['exact'] > cur['exact'] + 0.01:
            flags.append(f'Healthcare round size: "{k}" beats the method in use on both log scores ({v["group"]:.3f}/{v["exact"]:.3f} vs {cur["group"]:.3f}/{cur["exact"]:.3f})')
cur = L3.get(ADOPTED['timing'])
if cur:
    for k, v in L3.items():
        if k != ADOPTED['timing'] and v['brier'] < cur['brier'] * 0.99 and v['logloss'] < cur['logloss'] * 0.99:
            flags.append(f'Healthcare timing: "{k}" beats the method in use (Brier {v["brier"]:.4f} vs {cur["brier"]:.4f}, log loss {v["logloss"]:.4f} vs {cur["logloss"]:.4f})')
# every round type
standing_path = f'{W}/sandbox/data/standing.json'
if os.path.exists(standing_path):
    with open(standing_path, encoding='utf-8') as file:
        seeds = json.load(file).get('seeds', [7, 11])
else:
    with open(f'{P}/simulation_settings.json', encoding='utf-8') as file:
        seeds = json.load(file)['seeds']
if (not isinstance(seeds, list) or not seeds or any(type(seed) is not int or seed < 0 for seed in seeds)
        or len(set(seeds)) != len(seeds)):
    raise ValueError('Simulation seeds must be a nonempty list of unique non-negative integers')
replay_results = [run([sys.executable, 'src/category_bt.py', str(seed)], f'{W}/sandbox') for seed in seeds]
category_review = {"status": "unavailable", "checked": [], "skipped": [],
                   "reason": "Category replay or method tests did not complete."}
if all(replay_results) and run([sys.executable, 'category_tests.py'], P):
    try:
        with open(f'{P}/category_tests.json', encoding='utf-8') as f:
            CT = json.load(f)
        with open(f'{P}/category_methods.json', encoding='utf-8') as f:
            methods = json.load(f)
        category_review = review_categories(CT, methods)
        flags += category_review.pop('flags')
        category_review['status'] = 'ok'
    except (OSError, ValueError, TypeError, KeyError) as e:
        ran['category review'] = 'failed: ' + str(e)[:200]
        category_review['reason'] = 'Category review failed; see step details.'
# full mirror check: one replay with every check (round errors, snapshot errors, invitee attributes); flag clear deterioration
MIRROR_LIMITS = {'CEC': 3.0, 'HC': 5.0, 'FR': 12.0}   # about twice the Dec 9, 2026 levels (1.3, 3.0, 8.7 average miss)
mirror = None
try:
    cfg = open(f'{W}/sandbox/data/config_AF9.json').read()
    r = subprocess.run([sys.executable, 'src/validate_mirror.py', 'weekly', '7', cfg], cwd=f'{W}/sandbox', capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        raise RuntimeError(f"Mirror check exited with status {r.returncode}")
    line = [l for l in r.stdout.splitlines() if l.strip().startswith('{')][-1]
    mirror = json.loads(line); ran['mirror check'] = 'ok'
    for k, lim in MIRROR_LIMITS.items():
        if mirror.get(k, {}).get('mae') is not None and mirror[k]['mae'] > lim:
            flags.append(f'Mirror check: {k} average miss {mirror[k]["mae"]} is above its limit {lim} (Dec 9, 2026 level x2)')
    if mirror.get('mape') is not None and mirror['mape'] > 0.025:
        flags.append(f'Mirror check: score-band snapshots off by {mirror["mape"]:.1%} (limit 2.5%)')
except Exception as e:
    ran['mirror check'] = 'failed: ' + str(e)[:200]
# generate and test new methods (nested walk-forward); winners are flagged, never adopted automatically
if run([sys.executable, 'innovate.py'], P):
    try:
        inv = json.load(open(f'{P}/innovate.json'))
        if not isinstance(inv, dict) or not isinstance(inv.get('flags', []), list):
            raise ValueError('invalid innovation report')
        flags += inv.get('flags', [])
    except (OSError, ValueError, TypeError) as e:
        ran['innovate output'] = 'failed: ' + str(e)[:200]
ran_ok = all(v == 'ok' for v in ran.values())
out = dict(at=datetime.datetime.now().strftime('%Y-%m-%dT%H:%M'), ran=ran, flags=flags, adopted=ADOPTED,
           mirror=mirror, category_review=category_review, complete=ran_ok)
json.dump(out, open(f'{P}/self_review.json', 'w'), indent=1)
st = json.load(open(f'{P}/machine_state.json')) if os.path.exists(f'{P}/machine_state.json') else {}
st['method_review'] = dict(at=out['at'], flags=flags, ran_ok=ran_ok)
json.dump(st, open(f'{P}/machine_state.json', 'w'), indent=1)
with open(f'{P}/changelog.jsonl', 'a') as f:
    text = ('Challengers found: ' + ' | '.join(flags)) if flags else 'No challenger met the review rule in completed comparisons.'
    if not ran_ok:
        text += ' Review incomplete: one or more steps failed.'
    text += f" Category coverage: {len(category_review['checked'])} checked, {len(category_review['skipped'])} not checked; see the review report."
    f.write(json.dumps(dict(at=out['at'], kind='review', title='Weekly method re-test', text=text, direction_for_491='neutral')) + '\n')
print('SELF REVIEW', 'FLAGS: ' + ' | '.join(flags) if flags else 'no challenger met the review rule in completed comparisons',
      '| steps:', ran, '| category coverage:', category_review)
if not ran_ok:
    sys.exit(1)
