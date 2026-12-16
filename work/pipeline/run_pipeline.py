"""The machine: one run = check IRCC, learn from any new round, re-forecast, publish.
Usage: python3 run_pipeline.py [--force] [--refresh] [--no-sandbox] [--rounds-file FILE] [--site DIR]
  (default)      check the feed; refresh week views, and rebuild simulations when their schedule enters a new week
  --refresh      no new round needed: re-run the fast models (week call, healthcare equation), combine, publish (daily)
  --force        run everything as if a new round arrived (including the pool simulation)
  --no-sandbox   skip the 30-minute pool simulation (reuse the standing runs)
Guardrails (any of them puts the site in "under review"):
  G1 IRCC's band counts must add up (ingest.py check); otherwise the new rows are rolled back and nothing is learned.
  G2 every simulation run must finish; otherwise the previous standing runs are kept.
  G3 a type with 2 of its last 3 scored calls outside the stated range is flagged.
  G4 the healthcare headline moving more than 8 points without a new healthcare round is flagged.
Failed steps are flagged and retried; an unavailable healthcare combination is not exported or pre-registered.
The machine updates existing calibration and rule-effect parameters; weight proposals are not yet automatically promoted."""
import subprocess, json, os, sys, shutil, datetime, glob, re, csv
from zoneinfo import ZoneInfo
W = os.environ.get('EE_WORK', '/home/claude/work'); L = f'{W}/ee_model/live'; SBX = f'{W}/sandbox'; P = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, P)
from live_pool_snapshot import select as select_live_pool_snapshot
from scoring_comparability import comparable_forecasts
from simulation_capacity import validate_healthcare, validate_standing
from category_replay import load_replays
SITE = sys.argv[sys.argv.index('--site') + 1] if '--site' in sys.argv else os.environ.get('SITE_DIR', f'{W}/site')
NOW = lambda: datetime.datetime.now().strftime('%Y-%m-%dT%H:%M')
ST_F = f'{P}/machine_state.json'
st = json.load(open(ST_F)) if os.path.exists(ST_F) else {}
replay_retry = any(s.get('status') == 'failed' and
                   (s.get('step', '').startswith('replay s') or s.get('step') == 'method tests')
                   for s in st.get('steps', []))
if any(s.get('status') == 'failed' and s.get('step') != 'fetch' for s in st.get('steps', [])):
    st['pending_rebuild'] = True
if any(s.get('status') == 'failed' and s.get('step') == 'combine' for s in st.get('steps', [])):
    st['healthcare_combined_available'] = False
steps, review, log = [], [], []
def save_state():
    st.update(steps=steps, last_check=NOW())
    if review:
        st.update(status='review', review=review)
    json.dump(st, open(ST_F, 'w'), indent=1)
def run(name, cmd, cwd=L, timeout=1800):
    t0 = datetime.datetime.now()
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        out = (r.stdout or '') + (r.stderr or ''); ok = r.returncode == 0
    except subprocess.TimeoutExpired:
        out, ok = 'TIMEOUT', False
    except OSError as e:
        out, ok = str(e), False
    steps.append(dict(step=name, status='ok' if ok else 'failed', seconds=int((datetime.datetime.now() - t0).total_seconds()), tail=out[-400:]))
    if not ok:
        review.append(f'{name} step failed; see machine run log')
    print(f'[{name}] {"ok" if ok else "FAILED"}\n{out[-1500:]}'); sys.stdout.flush()
    return ok, out
def changelog(kind, title, text, direction='neutral'):
    with open(f'{P}/changelog.jsonl', 'a') as f: f.write(json.dumps(dict(at=NOW(), kind=kind, title=title, text=text, direction_for_491=direction)) + '\n')
def jl(p, d=None):
    try: return json.load(open(p))
    except Exception: return d
def standing_schedule_stale(standing, today):
    value = standing.get('schedule_as_of')
    if value is None:
        return True
    try:
        generated = datetime.date.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise ValueError('Invalid standing simulation schedule date') from error
    if generated > today:
        raise ValueError('Standing simulation schedule date is in the future')
    return generated - datetime.timedelta(days=generated.weekday()) != today - datetime.timedelta(days=today.weekday())
PY = [sys.executable, '-I']

# ---- 1. fetch + ingest (G1) ----
new_rounds = []
rf = sys.argv[sys.argv.index('--rounds-file') + 1] if '--rounds-file' in sys.argv else '/tmp/ee_new_rounds.txt'
provided_rounds = '--rounds-file' in sys.argv
feed_ok, feed_back, watcher_fallback = not (provided_rounds and st.get('fetch_failures', 0)), False, False
if not feed_ok:
    review.append('Direct IRCC feed has not recovered; supplied rounds do not verify feed freshness')
if '--rounds-file' not in sys.argv:
    ok, out = run('fetch', PY + [f'{P}/fetch_ircc.py', rf], cwd=P, timeout=420)
    if 'OFFICIAL CAPTURE FAILED:' in out:
        steps.append(dict(step='official_capture', status='failed', tail=out[-400:]))
        review.append('Official feed evidence capture failed; see machine run log')
    watcher_fallback = ok and out.startswith('WATCHER FALLBACK:')
    if ok and not watcher_fallback:
        feed_back = int(st.get('fetch_failures', 0)) > 0   # the feed answers again after failures: save that even if nothing else changed
        st['fetch_failures'] = 0; st.pop('feed_fail_since', None); st['last_feed_ok'] = NOW()
    else:
        # IRCC's feed did not answer. Count it (3 in a row opens an issue); a daily refresh still re-runs the models on the data we have.
        feed_ok = False
        st['fetch_failures'] = int(st.get('fetch_failures', 0)) + 1; st.setdefault('feed_fail_since', NOW())
        st['pending_rebuild'] = True
        if watcher_fallback:
            review.append('Direct IRCC feed unavailable; new watcher rows require review')
        if not watcher_fallback and not ('--refresh' in sys.argv or '--force' in sys.argv):
            save_state()
            exported, _ = run('export', PY + [f'{P}/export_site.py', SITE], cwd=P)
            if not exported:
                st['pending_rebuild'] = True
                save_state()
                sys.exit(1)
            sys.exit(0)
bk = {f: open(f).read() for f in (f'{W}/ee_model/data/ircc_rounds.csv', f'{W}/hist/ee_rounds_all.csv')}
ok, out = run('ingest', [sys.executable, 'ingest.py', rf]) if feed_ok or watcher_fallback or provided_rounds else (True, 'NO NEW ROUNDS (feed not reached; refreshing on the data we have)')
if 'WARNING' in out or not ok:
    for f, txt in bk.items(): open(f, 'w').write(txt)
    review.append('IRCC data did not add up: new round not used'); st['status'] = 'review'; st['review'] = review
    changelog('guard', 'New IRCC data held back', 'The band counts in IRCC\'s feed did not add up, so the new round was not used. It will be retried on the next run.')
    save_state(); exported, _ = run('export', PY + [f'{P}/export_site.py', SITE], cwd=P); sys.exit(0 if exported else 1)
with open(f'{W}/ee_model/data/ircc_rounds.csv', newline='', encoding='utf-8') as rounds_file:
    unmapped = [row for row in csv.DictReader(rounds_file) if row['type'].startswith('Other:')]
if unmapped:
    examples = ', '.join(f"#{row['round']} ({row['name']})" for row in unmapped[-3:])
    review.append(f'Unrecognized IRCC round type requires mapping and forecast review: {examples}')
new_rounds = re.findall(r'^\s*(\d+)\s', out, re.M) if 'NO NEW ROUNDS' not in out else []
today = datetime.datetime.now(ZoneInfo('America/Toronto')).date()
os.environ['DRAWSIGHT_SCHEDULE_AS_OF'] = today.isoformat()
standing = jl(f'{SBX}/data/standing.json', {}) or {}
with open(f'{P}/simulation_settings.json', encoding='utf-8') as settings_file:
    simulation_seeds = json.load(settings_file)['seeds']
if (not isinstance(simulation_seeds, list) or not simulation_seeds
        or any(type(seed) is not int or seed < 0 for seed in simulation_seeds)
        or len(set(simulation_seeds)) != len(simulation_seeds)):
    raise ValueError('Simulation seeds must be a nonempty list of unique non-negative integers')
seeds_changed = standing.get('seeds', [7, 11]) != simulation_seeds
try:
    load_replays(f'{SBX}/data', simulation_seeds)
    replay_stale = False
except (OSError, ValueError) as error:
    print(f'Category replays require a capacity-verified rebuild: {error}')
    replay_stale = True
schedule_stale = standing_schedule_stale(standing, today)
try:
    validate_standing(standing, f'{SBX}/data')
    capacity_stale = False
except ValueError as error:
    print(f'Standing simulations require a capacity-verified rebuild: {error}')
    capacity_stale = True
live_snapshot = select_live_pool_snapshot(f'{P}/pool_observations.json', f'{W}/ee_model/data/ircc_rounds.csv')
snapshot_hash = live_snapshot['snapshot_sha256'] if live_snapshot else None
snapshot_pending = standing.get('pool_observation_sha256') != snapshot_hash
direct_feed_fresh = not provided_rounds and feed_ok and not watcher_fallback
if direct_feed_fresh:
    scored, _ = run('score', PY + ['score.py'])
    if not scored:
        st['pending_rebuild'] = True
        save_state()
        sys.exit(1)
if 'NO NEW ROUNDS' in out and not ('--force' in sys.argv or '--refresh' in sys.argv or st.get('pending_rebuild') or schedule_stale or snapshot_pending or seeds_changed or capacity_stale or replay_stale):
    if feed_back or review:
        save_state()
        if review:
            exported, _ = run('export', PY + [f'{P}/export_site.py', SITE], cwd=P)
            if not exported:
                st['pending_rebuild'] = True
                save_state()
                sys.exit(1)
    if not review:
        exported, _ = run('export week', PY + [f'{P}/export_site.py', SITE, '--week-only'], cwd=P)
        if not exported:
            st['pending_rebuild'] = True
            save_state()
            sys.exit(1)
    print('NO NEW ROUNDS'); sys.exit(0)

prev = jl(f'{SBX}/data/scenarios_final_current.json', {}); prev_k = (jl(f'{L}/hc_latest.json', {}) or {}).get('rule_effect_scale_kappa', {}).get('mean')
import pandas as pd
T = pd.read_csv(f'{W}/ee_model/data/ircc_rounds.csv', parse_dates=['date']).sort_values(['date', 'round'])
last = T.iloc[-1]
fresh = T[T['round'] > int(st.get('last_round_seen', last['round']))]

# ---- 2. learn ----
if len(fresh):
    if not direct_feed_fresh:
        run('score', PY + ['score.py', '--skip-weekcalls'])
    run('learn_cec', PY + ['learn_cec.py'])
run('calibrate', PY + ['calibrate.py'])
# ---- 3. calendar for the main model (same rules as the simulation's calendar) ----
try:
    sys.path.insert(0, f'{SBX}/src'); import forecast as FC, engine as E
    ev = FC.schedule_auto(True); day = lambda d: str((E.D0 + pd.Timedelta(days=int(d))).date())
    nxt = {}
    for d, k, _ in ev:
        k2 = {'HC?': 'Healthcare'}.get(k, k)
        if k2 not in nxt: nxt[k2] = day(d)
    cfg = jl(f'{L}/config.json'); cfg['next_dates'] = {k: nxt[k] for k in ('CEC', 'French', 'Healthcare', 'PNP', 'Physicians') if k in nxt}
    cfg['next_dates_note'] = f'Set automatically {NOW()} from the round calendar (forecast.py schedule_auto).'
    json.dump(cfg, open(f'{L}/config.json', 'w'), indent=1)
except Exception as e:
    steps.append(dict(step='calendar', status='failed', tail=str(e)[:300]))
    review.append('calendar step failed; see machine run log')
# ---- 4. fast models ----
run('next_round', [sys.executable, 'next_round.py'], timeout=600)
run('week_call', PY + ['week_call.py']); run('hc_model', PY + ['hc_model.py'], timeout=1200)
# ---- 5. pool simulation (G2) ----
standing_files = glob.glob(f"{SBX}/data/{standing.get('A', 'none')}_s*_p*_*.json")
standing_dates = {}
for f in standing_files:
    standing_dates = (jl(f, {}) or {}).get('by_date') or {}
    if standing_dates:
        break
simulation_expired = not any(pd.Timestamp(d).normalize() >= pd.Timestamp(today) for d in standing_dates)
simulation_needed = bool(len(fresh) or '--force' in sys.argv or simulation_expired or schedule_stale or snapshot_pending or seeds_changed or capacity_stale)
simulation_ok = not (simulation_needed and '--no-sandbox' in sys.argv)
if not simulation_ok:
    review.append('Required simulation skipped: healthcare combination unavailable')
if simulation_needed and '--no-sandbox' not in sys.argv:
    pre = f'r{int(last["round"])}{datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M%S%f")}'
    cfgs = {'A': ('config_AF9.json', '[0, 0.17]'), 'B': ('config_BF9.json', '[0, 0.17]'), 'worst': ('config_corner_worst9.json', '[0]'), 'best': ('config_corner_best9.json', '[0.17]')}
    ok_all = True; new_st = dict(jl(f'{SBX}/data/standing.json', {}))
    for k, (cf, piles) in cfgs.items():
        extra = open(f'{SBX}/data/{cf}').read()
        previous_snapshot_env = os.environ.pop('DRAWSIGHT_LIVE_POOL_SNAPSHOT', None)
        if live_snapshot:
            os.environ['DRAWSIGHT_LIVE_POOL_SNAPSHOT'] = json.dumps(
                {'as_of': live_snapshot['as_of'], 'counts': live_snapshot['counts']})
        try:
            ok, _ = run(f'simulation {k}', [sys.executable, 'src/run_fc.py', f'{pre}{k}', extra, str(os.cpu_count() or 2), piles, json.dumps(simulation_seeds), 'auto'], cwd=SBX, timeout=5400)
        finally:
            os.environ.pop('DRAWSIGHT_LIVE_POOL_SNAPSHOT', None)
            if previous_snapshot_env is not None:
                os.environ['DRAWSIGHT_LIVE_POOL_SNAPSHOT'] = previous_snapshot_env
        files = [f'{SBX}/data/{pre}{k}_s{seed}_p{pile}_{scenario}.json'
                 for seed in simulation_seeds for pile in json.loads(piles) for scenario in ('cec', 'nocec')]
        good = []
        for f in files:
            result = jl(f) or {}
            try:
                validate_healthcare(result)
            except ValueError as error:
                print(f'Invalid simulation output {f}: {error}')
                continue
            if not snapshot_hash or result.get('live_pool_snapshot_sha256') == snapshot_hash:
                good.append(f)
        if not ok or len(good) != len(files): ok_all = False
        else: new_st[k] = f'{pre}{k}'
    if ok_all:
        old_st = jl(f'{SBX}/data/standing.json', {})
        new_st['note'] = f'Set automatically {NOW()} after round #{int(last["round"])}.'; new_st.pop('alt', None); new_st['w_hist'] = 1.0
        new_st['schedule_as_of'] = today.isoformat()
        new_st['seeds'] = simulation_seeds
        if snapshot_hash:
            new_st['pool_observation_sha256'] = snapshot_hash
        else:
            new_st.pop('pool_observation_sha256', None)
        new_st['previous'] = {k: old_st.get(k) for k in ('A', 'B', 'worst', 'best')}
        json.dump(new_st, open(f'{SBX}/data/standing.json', 'w'), indent=1)
        # keep the standing runs and the ones before them; delete older automatic runs (r<round><time><setup>_*) to keep the repo small
        keep = {new_st[k] for k in ('A', 'B', 'worst', 'best')} | {v for v in new_st['previous'].values() if v}
        for f in glob.glob(f'{SBX}/data/r[0-9]*_s*_p*_*.*'):
            pref = os.path.basename(f).split('_s')[0]
            if pref not in keep: os.remove(f)
    else:
        simulation_ok = False
        review.append('Simulation run incomplete: previous runs kept')
if os.path.exists(f'{P}/method_events_latest.json'): os.remove(f'{P}/method_events_latest.json')
# ---- 5b. method tests with the new round (every type; margins learn from the newest misses) ----
if len(fresh) or seeds_changed or replay_retry or replay_stale:
    replay_results = [run(f'replay s{seed}', [sys.executable, 'src/category_bt.py', str(seed)], cwd=SBX, timeout=1800)[0]
                      for seed in simulation_seeds]
    tests_ok = run('method tests', PY + [f'{P}/category_tests.py'], cwd=P)[0] if all(replay_results) else False
    if not tests_ok:
        st.update(status='review', pending_rebuild=True, last_run=NOW())
        save_state()
        print('Category replay comparison failed; no forecasts will be published.')
        sys.exit(1)
    category_ok, _ = run('category review', PY + [f'{P}/category_review.py'], cwd=P)
    if category_ok:
        with open(f'{P}/category_review_latest.json', encoding='utf-8') as f:
            category_report = json.load(f)
        if category_report['flags']:
            changelog('review', 'Category challengers need review',
                      'Retrospective comparisons only; automatic method switching is paused pending frozen pre-draw paired evidence. ' + ' | '.join(category_report['flags']))
    selector_ok, _ = run('method selector', PY + [f'{P}/method_selector.py'], cwd=P)
    if selector_ok:
        ev = jl(f'{P}/method_events_latest.json', {}).get('events', [])
        for e in ev:
            changelog('method', {'promoted': 'Forecast method switched', 'rolled_back': 'Forecast method switched back',
                                 'confirmed': 'Switched method confirmed'}.get(e['kind'], 'Method candidate update'), e['text'])
# ---- 6. combine, weights, publish ----
weights_ok, _ = run('learn_weights', PY + [f'{P}/learn_weights.py'], cwd=P)
if weights_ok:
    st['weights'] = json.load(open(f'{P}/approved_model_weights.json'))
    save_state()
failed_steps = {s['step'] for s in steps if s['status'] == 'failed'}
combine_ready = simulation_ok and not failed_steps.intersection({'calendar', 'week_call', 'calibrate', 'hc_model', 'learn_weights'})
combined = run('combine', [sys.executable, 'src/combine_auto.py'], cwd=SBX)[0] if combine_ready else False
if not combine_ready:
    review.append('Healthcare combination unavailable because an input step failed')
st['healthcare_combined_available'] = combined
st['status'] = 'review' if review else 'ok'; st['review'] = review
save_state()
exported, _ = run('export', PY + [f'{P}/export_site.py', SITE], cwd=P)
# ---- 7. guardrails G3, G4 ----
if os.path.exists(f'{L}/accuracy_log.csv'):
    a = pd.read_csv(f'{L}/accuracy_log.csv').dropna(subset=['forecast', 'in_range'])
    if len(a):
        a = comparable_forecasts(a)
    for tp, g in a.groupby('type'):
        g = g.tail(3)
        if len(g) >= 2 and (~g.in_range.astype(bool)).sum() >= 2: review.append(f'{tp}: 2 of the last 3 calls outside the stated range')
cur = jl(f'{SBX}/data/scenarios_final_current.json', {})
if prev.get('final') and cur.get('final'):
    d0p, d0c = sorted(prev['final'])[0], sorted(cur['final'])[0]
    jump = cur['final'][d0c]['cut3500'] - prev['final'][d0p]['cut3500']
    hc_new = (fresh.type == 'Healthcare').any() if len(fresh) else False
    if abs(jump) > 8 and not hc_new: review.append(f'Healthcare headline moved {jump:+.1f} points without a healthcare round')
# ---- 8. changelog ----
if len(fresh):
    acc = pd.read_csv(f'{L}/accuracy_log.csv') if os.path.exists(f'{L}/accuracy_log.csv') else pd.DataFrame()
    for _, r in fresh.iterrows():
        x = acc[acc['round'] == r['round']] if len(acc) and 'round' in acc.columns else acc.iloc[0:0]
        call = f" Our saved call: {x.iloc[0].forecast:.1f} (range {x.iloc[0].low:.0f}-{x.iloc[0].high:.0f}), miss {x.iloc[0].error:+.1f}." if len(x) and pd.notna(x.iloc[0].get('forecast')) else ' No saved call to score.'
        changelog('data', f'Round #{int(r["round"])} added: {r["type"]}, {pd.Timestamp(r["date"]).date()}', f'{int(r["itas"]):,} invited, cutoff {int(r["crs"])}.{call}')
    k = (jl(f'{L}/hc_latest.json', {}) or {}).get('rule_effect_scale_kappa', {}).get('mean')
    if prev.get('final') and cur.get('final'):
        a0, b0 = prev['final'][sorted(prev['final'])[0]], cur['final'][sorted(cur['final'])[0]]
        changelog('learned', 'Forecasts updated', f'Healthcare at 3,500 for the next possible round: {a0["cut3500"]} -> {b0["cut3500"]}. Rule-effect scale {prev_k} -> {k}. ' + ('; '.join(review) if review else 'All checks passed.'),
                  'against a 491' if b0['cut3500'] > a0['cut3500'] else 'for a 491' if b0['cut3500'] < a0['cut3500'] else 'neutral')
    if simulation_ok and not any(s['status'] == 'failed' and s['step'] != 'fetch' for s in steps):
        st['last_round_seen'] = int(last['round'])
st['status'] = 'review' if review else 'ok'; st['review'] = review; st['last_run'] = NOW()
st['pending_rebuild'] = not feed_ok or not simulation_ok or any(s['status'] == 'failed' and s['step'] != 'fetch' for s in steps)
save_state()
exported, _ = run('export', PY + [f'{P}/export_site.py', SITE], cwd=P)    # final export with the new state and changelog
if not exported:
    st['pending_rebuild'] = True
    save_state()
    sys.exit(1)
if not review and not any(s['status'] == 'failed' for s in steps):
    preregistered, _ = run('preregister', PY + [f'{P}/prereg_models.py'], cwd=P)
    if not preregistered:
        st['pending_rebuild'] = True
        save_state()
        exported, _ = run('export', PY + [f'{P}/export_site.py', SITE], cwd=P)
        if not exported:
            save_state()
            sys.exit(1)
    else:
        save_state()
        if os.environ.get('PREREGISTRATION_MARKER'):
            with open(os.environ['PREREGISTRATION_MARKER'], 'w', encoding='utf-8') as marker:
                marker.write('preregistered\n')
else:
    print('PREREGISTRATION SKIPPED: pipeline inputs or guardrails need review')
print('MACHINE RUN DONE', 'REVIEW: ' + '; '.join(review) if review else 'all checks passed')
