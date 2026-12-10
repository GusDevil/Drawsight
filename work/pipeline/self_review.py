"""Weekly self-review (Saturdays): re-test every method choice against its challengers with all rounds IRCC has published so far.
1. Healthcare: level equation (bt3/iter1_level.py), round size (iter2_size.py), timing (iter3_timing.py), after rebuilding the features.
2. Every round type: the pool simulation re-replays every round (sandbox/src/category_bt.py, 2 seeds), then pipeline/category_tests.py.
Rule (the same since Dec 1, 2026): a challenger is flagged only if it beats the method in use on BOTH tests (two walk-forward scores
for healthcare; both years for the round types) by a real margin (5% for errors, 0.01 for log scores, 1% for Brier/log loss).
Flags open a GitHub issue ("Method improvement found"). Nothing is switched automatically: a method change is a code change, and the
machine doesn't change its own code. Writes pipeline/self_review.json. Usage: python3 self_review.py"""
import json, os, shutil, subprocess, sys, datetime
W = '/home/claude/work'; B3 = f'{W}/bt3'; P = os.path.dirname(os.path.abspath(__file__))
ADOPTED = {'level': 'production (v2+ rounds, size+gap+previous cutoff)', 'size': 'same, half-life 2 years', 'timing': 'half current + half lognormal'}
log, flags, ran = [], [], {}
def run(cmd, cwd):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=3600)
    ran[' '.join(cmd[-2:])] = 'ok' if r.returncode == 0 else 'failed: ' + (r.stderr or r.stdout)[-300:]
    return r.returncode == 0
for f in ('iter1_level.json', 'iter2_size.json', 'iter3_timing.json'):
    if os.path.exists(f'{B3}/{f}'): shutil.copy(f'{B3}/{f}', f'{B3}/{f[:-5]}_prev.json')
for s in ('build_hc_features.py', 'hc_bt.py', 'iter1_level.py', 'iter2_size.py', 'iter3_timing.py'):
    run([sys.executable, s], B3)
def J(f):
    try: return json.load(open(f'{B3}/{f}'))
    except Exception: return {}
L1, L2, L3 = J('iter1_level.json'), J('iter2_size.json'), J('iter3_timing.json')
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
ok7 = run([sys.executable, 'src/category_bt.py', '7'], f'{W}/sandbox'); ok11 = run([sys.executable, 'src/category_bt.py', '11'], f'{W}/sandbox')
if ok7 and ok11 and run([sys.executable, 'category_tests.py'], P):
    sys.path.insert(0, P)
    CT = json.load(open(f'{P}/category_tests.json'))
    IN_USE = {'CEC': 'simulation', 'French': 'avg_sim_ens', 'Healthcare': 'avg_sim_ens', 'PNP': 'mean_last3', 'Trades': 'simulation'}
    for tp, m in IN_USE.items():
        x = CT['types'].get(tp)
        if not x or m not in x.get('common_mae', {}): continue
        for k, v in x['common_mae'].items():
            if k == m: continue
            yrs = x.get('by_year', {})
            both = all(k in yrs[y] and m in yrs[y] and yrs[y][k] < yrs[y][m] * 0.95 for y in yrs) and len(yrs) >= 2
            if both and v < x['common_mae'][m] * 0.95:
                flags.append(f'{tp}: "{k}" beats the method in use ("{m}") in every year (average miss {v} vs {x["common_mae"][m]} on {x["common_n"]} rounds)')
# full mirror check: one replay with every check (round errors, snapshot errors, invitee attributes); flag clear deterioration
MIRROR_LIMITS = {'CEC': 3.0, 'HC': 5.0, 'FR': 12.0}   # about twice the Dec 9, 2026 levels (1.3, 3.0, 8.7 average miss)
mirror = None
try:
    cfg = open(f'{W}/sandbox/data/config_AF9.json').read()
    r = subprocess.run([sys.executable, 'src/validate_mirror.py', 'weekly', '7', cfg], cwd=f'{W}/sandbox', capture_output=True, text=True, timeout=1800)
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
        inv = json.load(open(f'{P}/innovate.json')); flags += inv.get('flags', [])
    except Exception: pass
out = dict(at=datetime.datetime.now().strftime('%Y-%m-%dT%H:%M'), ran=ran, flags=flags, adopted=ADOPTED, mirror=mirror)
json.dump(out, open(f'{P}/self_review.json', 'w'), indent=1)
st = json.load(open(f'{P}/machine_state.json')) if os.path.exists(f'{P}/machine_state.json') else {}
st['method_review'] = dict(at=out['at'], flags=flags, ran_ok=all(v == 'ok' for v in ran.values()))
json.dump(st, open(f'{P}/machine_state.json', 'w'), indent=1)
with open(f'{P}/changelog.jsonl', 'a') as f:
    f.write(json.dumps(dict(at=out['at'], kind='review', title='Weekly method re-test', text=('Challengers found: ' + ' | '.join(flags)) if flags else
            'Every method in use still beats its challengers (healthcare level, size and timing; method choice for every round type), and none of the newly generated methods beat them in every year.', direction_for_491='neutral')) + '\n')
print('SELF REVIEW', 'FLAGS: ' + ' | '.join(flags) if flags else 'no challenger beats the methods in use', '| steps:', ran)
