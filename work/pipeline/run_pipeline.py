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
import subprocess, json, os, sys, shutil, datetime, glob, re, csv, hashlib, signal, tempfile
from zoneinfo import ZoneInfo
W = os.environ.get('EE_WORK', '/home/claude/work'); L = f'{W}/ee_model/live'; SBX = f'{W}/sandbox'; P = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, P)
from live_pool_snapshot import select as select_live_pool_snapshot
from scoring_comparability import comparable_forecasts
from simulation_capacity import validate_healthcare, validate_standing
from category_replay import ReplayCancelled, ReplayProcesses, load_replays, run_jobs, run_replays, validate_replay_seeds
from adaptive_simulation import (
    compatible_model_identity, compatible_pending_identity, input_identity, precision_identity,
    precision_outputs_match_standing, run_adaptive, simulation_output_hashes,
)
from simulation_precision import validate_settings
SITE = sys.argv[sys.argv.index('--site') + 1] if '--site' in sys.argv else os.environ.get('SITE_DIR', f'{W}/site')
NOW = lambda: datetime.datetime.now().strftime('%Y-%m-%dT%H:%M')
ST_F = f'{P}/machine_state.json'
st = json.load(open(ST_F)) if os.path.exists(ST_F) else {}
prior_failures = any(s.get('status') == 'failed' for s in st.get('steps', []))
replay_retry = bool(st.get('pending_category_replays')) or any(s.get('status') == 'failed' and
                   (s.get('step', '').startswith('replay s') or s.get('step') == 'method tests')
                   for s in st.get('steps', []))
if replay_retry:
    st.update(pending_category_replays=True, pending_rebuild=True, status='review')
if any(s.get('status') == 'failed' and s.get('step') != 'fetch' for s in st.get('steps', [])):
    st['pending_rebuild'] = True
if any(s.get('status') == 'failed' and s.get('step') == 'combine' for s in st.get('steps', [])):
    st['healthcare_combined_available'] = False
steps, review, log = [], [], []
def save_state():
    st.update(steps=steps, last_check=NOW())
    if review:
        st.update(status='review', review=review)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=P, delete=False) as target:
            name = target.name
            json.dump(st, target, indent=1)
            target.flush()
            os.fsync(target.fileno())
        os.replace(name, ST_F)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)
def run(name, cmd, cwd=L, timeout=1800, command_runner=None):
    t0 = datetime.datetime.now()
    try:
        r = (command_runner or subprocess.run)(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        out = (r.stdout or '') + (r.stderr or ''); ok = r.returncode == 0
    except subprocess.TimeoutExpired:
        out, ok = 'TIMEOUT', False
    except ReplayCancelled as e:
        out, ok = str(e), False
    except OSError as e:
        out, ok = str(e), False
    steps.append(dict(step=name, status='ok' if ok else 'failed', seconds=int((datetime.datetime.now() - t0).total_seconds()), tail=out[-400:]))
    if not ok:
        review.append(f'{name} step failed; see machine run log')
    print(f'[{name}] {"ok" if ok else "FAILED"}\n{out[-1500:]}'); sys.stdout.flush()
    return ok, out
def run_group(name, cmd, cwd=L, timeout=1800):
    t0 = datetime.datetime.now()
    process = None
    try:
        process = subprocess.Popen(
            cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, start_new_session=True,
        )
        try:
            stdout, stderr = process.communicate(timeout=timeout)
            out, ok = (stdout or '') + (stderr or ''), process.returncode == 0
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                stdout, stderr = process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                stdout, stderr = process.communicate()
            out, ok = (stdout or '') + (stderr or '') + '\nTIMEOUT', False
    except OSError as error:
        out, ok = str(error), False
    steps.append(dict(step=name, status='ok' if ok else 'failed',
                      seconds=int((datetime.datetime.now() - t0).total_seconds()), tail=out[-400:]))
    if not ok:
        review.append(f'{name} step failed; see machine run log')
    print(f'[{name}] {"ok" if ok else "FAILED"}\n{out[-1500:]}'); sys.stdout.flush()
    return ok, out
def changelog(kind, title, text, direction='neutral'):
    with open(f'{P}/changelog.jsonl', 'a') as f: f.write(json.dumps(dict(at=NOW(), kind=kind, title=title, text=text, direction=direction)) + '\n')
def jl(p, d=None):
    try: return json.load(open(p))
    except Exception: return d
def sha256_file(path):
    with open(path, 'rb') as source:
        return hashlib.sha256(source.read()).hexdigest()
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
            if st.get('pending_category_replays'):
                print('Category replay validation is pending; no forecasts will be published.')
                sys.exit(1)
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
    save_state()
    if st.get('pending_category_replays'):
        print('Category replay validation is pending; no forecasts will be published.')
        sys.exit(1)
    exported, _ = run('export', PY + [f'{P}/export_site.py', SITE], cwd=P); sys.exit(0 if exported else 1)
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
    simulation_settings = json.load(settings_file)
simulation_initial_seeds, adaptive_settings = validate_settings(simulation_settings)
precision_settings_sha256 = hashlib.sha256(
    json.dumps(simulation_settings, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
).hexdigest()
standing_precision = standing.get('simulation_precision', {})
precision_report = jl(f'{P}/simulation_precision_latest.json', {})
report_file_matches_standing = (
    isinstance(standing_precision, dict)
    and standing_precision.get('report_sha256') == sha256_file(f'{P}/simulation_precision_latest.json')
    if os.path.isfile(f'{P}/simulation_precision_latest.json') else False
)
report_matches_standing = report_file_matches_standing and precision_outputs_match_standing(
    precision_report, standing, f'{SBX}/data')
schedule_stale = standing_schedule_stale(standing, today)
try:
    validate_standing(standing, f'{SBX}/data')
    capacity_stale = False
except ValueError as error:
    print(f'Standing simulations require a capacity-verified rebuild: {error}')
    capacity_stale = True
live_snapshot = select_live_pool_snapshot(f'{P}/pool_observations.json', f'{W}/ee_model/data/ircc_rounds.csv')
snapshot_hash = live_snapshot['snapshot_sha256'] if live_snapshot else None
current_identity = input_identity(W, simulation_settings, snapshot_hash, today.isoformat())
precision_stale = (
    not isinstance(standing_precision, dict)
    or standing_precision.get('settings_sha256') != precision_settings_sha256
    or not report_matches_standing
    or standing_precision.get('status') not in (
        'sampled_mcse_target_met', 'sampled_mcse_target_met_with_unresolved_zeros'
    ) + (('continue_sampling',) if adaptive_settings.get('fixed_seeds') else ())
    or standing_precision.get('seeds') != standing.get('seeds')
    or not compatible_model_identity(precision_report.get('input_identity'), current_identity)
)
simulation_seeds = standing.get('seeds', simulation_initial_seeds) if not precision_stale else simulation_initial_seeds
seeds_changed = precision_stale
try:
    load_replays(f'{SBX}/data', simulation_seeds)
    replay_stale = False
except (OSError, ValueError) as error:
    print(f'Category replays require a capacity-verified rebuild: {error}')
    replay_stale = True
snapshot_pending = standing.get('pool_observation_sha256') != snapshot_hash
direct_feed_fresh = not provided_rounds and feed_ok and not watcher_fallback
if direct_feed_fresh:
    scored, _ = run('score', PY + ['score.py'])
    if not scored:
        st['pending_rebuild'] = True
        save_state()
        sys.exit(1)
st.pop('rejected_simulation', None)   # fixed batches are published now; drop the old rejection marker
# Phase 7: lock the week's forecasts (once, at the first run of each Toronto week), score live rounds at IRCC's actual size against
# repeat-last, and score round size on its own. Cheap; runs on every check so a new week is locked even without a new round.
proof_ok, proof_out = run('live proof', PY + [f'{P}/live_proof.py'], cwd=P, timeout=300)
for flag in (line[6:] for line in proof_out.splitlines() if line.startswith('FLAG: ')):
    if flag not in st.get('live_proof_flags', []):
        st.setdefault('live_proof_flags', []).append(flag)
        changelog('review', 'Forecast check flagged', f'{flag}. It is flagged for review.')
if 'NO NEW ROUNDS' in out and not ('--force' in sys.argv or '--refresh' in sys.argv or st.get('pending_rebuild') or schedule_stale or snapshot_pending or seeds_changed or capacity_stale or replay_stale or replay_retry):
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
# ---- 1b. draw-week grid: follow IRCC when its draw weeks move to the other fortnight (as over the 2024 and 2025 New Year breaks) ----
if len(fresh):
    import draw_grid as DG
    with open(f'{L}/config.json') as f: grid_cfg = json.load(f)
    moved = DG.follow(T.date, grid_cfg.get('draw_grid_anchor', '2026-11-23'))
    if moved:
        print(f"GRID MOVED {grid_cfg.get('draw_grid_anchor')} -> {moved}"); grid_cfg['draw_grid_anchor'] = moved
        grid_cfg['draw_grid_since'] = str((pd.Timestamp(moved) - pd.Timedelta(days=14)).date())   # the first week of the new fortnight
        with open(f'{L}/config.json', 'w') as f: json.dump(grid_cfg, f, indent=1)
        st['grid_moved'] = dict(to=moved, at=NOW())

# ---- 2. learn ----
if len(fresh):
    if not direct_feed_fresh:
        run('score', PY + ['score.py', '--skip-weekcalls'])
    run('learn_cec', PY + ['learn_cec.py'])
run('calibrate', PY + ['calibrate.py'])
# ---- 3. calendar for the main model (same rules as the simulation's calendar) ----
calendar_ok = False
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
    calendar_ok = True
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
simulation_needed = bool(len(fresh) or '--force' in sys.argv or simulation_expired or schedule_stale or snapshot_pending or seeds_changed or capacity_stale or st.get('pending_simulation'))
simulation_ok = not (simulation_needed and '--no-sandbox' in sys.argv)
if not simulation_ok:
    review.append('Required simulation skipped: healthcare combination unavailable')
if simulation_needed and '--no-sandbox' not in sys.argv:
    current_identity = input_identity(W, simulation_settings, snapshot_hash, today.isoformat())
    pending = st.get('pending_simulation')
    if (isinstance(pending, dict)
            and isinstance(pending.get('prefix'), str)
            and re.fullmatch(r'r[0-9]{21,}', pending['prefix'])
            and (pending.get('input_identity') == current_identity
                 or (calendar_ok and compatible_pending_identity(
                     pending.get('input_identity'), current_identity, FC.schedule_auto)))):
        pre = pending['prefix']
        if pending['input_identity'] != current_identity:
            dates = pending.setdefault('equivalent_schedule_dates', [])
            for value in (pending['input_identity']['schedule_as_of'], today.isoformat()):
                if value not in dates:
                    dates.append(value)
            pending['input_identity'] = current_identity
            save_state()
    else:
        pre = f'r{int(last["round"])}{datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M%S%f")}'
        st['pending_simulation'] = {'prefix': pre, 'input_identity': current_identity}
        save_state()
    prefixes = {kind: f'{pre}{kind}' for kind in ('A', 'B', 'worst', 'best')}
    cfgs = {
        'A': ('config_AF9.json', '[0, 0.17]'),
        'B': ('config_BF9.json', '[0, 0.17]'),
        'worst': ('config_corner_worst9.json', '[0]'),
        'best': ('config_corner_best9.json', '[0.17]'),
    }

    def run_seed(model, seed, remaining):
        config, piles = cfgs[model]
        extra = open(f'{SBX}/data/{config}', encoding='utf-8').read()
        previous_snapshot_env = os.environ.pop('DRAWSIGHT_LIVE_POOL_SNAPSHOT', None)
        if live_snapshot:
            os.environ['DRAWSIGHT_LIVE_POOL_SNAPSHOT'] = json.dumps(
                {'as_of': live_snapshot['as_of'], 'counts': live_snapshot['counts']})
        try:
            name = f'simulation {model} seed {seed}'
            ok, _ = run_group(
                name,
                [sys.executable, 'src/run_fc.py', prefixes[model], extra,
                 str(os.cpu_count() or 2), piles, json.dumps([seed]), 'auto'],
                cwd=SBX, timeout=max(1, min(5400, int(remaining))),
            )
            if ok:
                for step in steps:
                    if step['step'] == name and step['status'] == 'failed':
                        step['status'] = 'recovered'
                failure = f'{name} step failed; see machine run log'
                review[:] = [item for item in review if item != failure]
            return ok
        finally:
            os.environ.pop('DRAWSIGHT_LIVE_POOL_SNAPSHOT', None)
            if previous_snapshot_env is not None:
                os.environ['DRAWSIGHT_LIVE_POOL_SNAPSHOT'] = previous_snapshot_env

    outcome = run_adaptive(
        W, f'{SBX}/data', prefixes, simulation_settings, snapshot_hash, run_seed,
    )
    simulation_ok = outcome['status'] == 'complete'
    if outcome['status'] == 'precision_not_met':
        st['rejected_simulation'] = {'input_identity': current_identity, 'prefix': pre}
    else:
        st.pop('rejected_simulation', None)
    if outcome.get('precision'):
        precision_report = dict(outcome['precision'])
        precision_report.update(input_identity=current_identity, prefix=pre)
        if st['pending_simulation'].get('equivalent_schedule_dates'):
            precision_report['equivalent_schedule_dates'] = st['pending_simulation']['equivalent_schedule_dates']
        if simulation_ok:
            precision_report['simulation_outputs_sha256'] = simulation_output_hashes(
                f'{SBX}/data', prefixes, outcome['seeds'])
            report_path = f'{P}/simulation_precision_latest.json'
            with open(report_path, 'w', encoding='utf-8') as report_file:
                json.dump(precision_report, report_file, indent=1, allow_nan=False)
        else:
            precision_report['outcome'] = outcome['status']
            with open(f'{P}/simulation_precision_pending.json', 'w', encoding='utf-8') as report_file:
                json.dump(precision_report, report_file, indent=1, allow_nan=False)
    else:
        pending_report = f'{P}/simulation_precision_pending.json'
        if os.path.exists(pending_report):
            os.remove(pending_report)
    if simulation_ok:
        st.update(pending_category_replays=True, pending_rebuild=True, status='review')
        save_state()
        simulation_seeds = outcome['seeds']
        new_st = dict(jl(f'{SBX}/data/standing.json', {}))
        for key in prefixes:
            new_st[key] = prefixes[key]
        new_st['note'] = f'Set automatically {NOW()} after round #{int(last["round"])}.'; new_st.pop('alt', None); new_st['w_hist'] = 1.0
        new_st['schedule_as_of'] = today.isoformat()
        new_st['seeds'] = simulation_seeds
        new_st['simulation_precision'] = precision_identity(simulation_settings, outcome['precision'])
        new_st['simulation_precision']['report_sha256'] = sha256_file(
            f'{P}/simulation_precision_latest.json')
        if snapshot_hash:
            new_st['pool_observation_sha256'] = snapshot_hash
        else:
            new_st.pop('pool_observation_sha256', None)
        new_st['previous'] = {k: standing.get(k) for k in ('A', 'B', 'worst', 'best')}
        with open(f'{SBX}/data/standing.json', 'w', encoding='utf-8') as standing_file:
            json.dump(new_st, standing_file, indent=1)
        st.pop('pending_simulation', None)
        # keep the standing runs and the ones before them; delete older automatic runs (r<round><time><setup>_*) to keep the repo small
        keep = {new_st[k] for k in ('A', 'B', 'worst', 'best')} | {v for v in new_st['previous'].values() if v}
        for f in glob.glob(f'{SBX}/data/r[0-9]*_s*_p*_*.*'):
            pref = os.path.basename(f).split('_s')[0]
            if pref not in keep: os.remove(f)
    else:
        review.append(
            f'Simulation {outcome["status"]}; precision target not met, previous standing forecasts retained'
        )
        st['pending_rebuild'] = True
        st['status'] = 'review'
        save_state()
if os.path.exists(f'{P}/method_events_latest.json'): os.remove(f'{P}/method_events_latest.json')
# ---- 5b. method tests with the new round (every type; margins learn from the newest misses) ----
if simulation_ok and (simulation_needed or replay_retry or replay_stale):
    st.update(pending_category_replays=True, pending_rebuild=True, status='review')
    save_state()
    try:
        validate_replay_seeds(simulation_seeds)
    except ValueError as error:
        review.append(f'Category replays could not start: {error}')
        st.update(status='review', pending_rebuild=True, last_run=NOW())
        save_state()
        sys.exit(1)
    replay_processes = ReplayProcesses()
    cores = os.cpu_count() or 2   # replays are independent single-core processes: one per core (Dec 23; was 2, then B and challengers 1 at a time)
    def replay(name, args):
        return run(name, [sys.executable, 'src/category_bt.py'] + args, cwd=SBX, timeout=1800, command_runner=replay_processes.run)[0]
    replay_results = run_replays(simulation_seeds, lambda seed: replay(f'replay s{seed}', [str(seed)]),
                                 cancel=replay_processes.cancel, handle_termination=True, workers=cores)
    if all(replay_results):   # setup B too: the site averages setups A and B, so the tests score that average
        replay_results = run_replays(simulation_seeds, lambda seed: replay(f'replay B s{seed}', [str(seed), 'B']),
                                     cancel=replay_processes.cancel, handle_termination=True, workers=cores)
    challengers = jl(f'{SBX}/data/config_challengers.json', {}) if all(replay_results) else {}
    jobs = [(name, seed) for name in challengers.get('challengers', {}) for seed in challengers['seeds']]
    if jobs:   # forward tests of other settings, scored only on rounds after registration
        run_jobs(jobs, lambda job: replay(f'challenger {job[0]} s{job[1]}', [str(job[1]), job[0]]),
                 cancel=replay_processes.cancel, handle_termination=True, workers=cores)
    tests_ok = run('method tests', PY + [f'{P}/category_tests.py'], cwd=P)[0] if all(replay_results) else False
    if not tests_ok:
        st.update(status='review', pending_rebuild=True, last_run=NOW())
        save_state()
        print('Category replay comparison failed; no forecasts will be published.')
        sys.exit(1)
    st.pop('pending_category_replays', None)
    save_state()
    run('pool fit', PY + [f'{P}/pool_fit.py'] + [str(seed) for seed in simulation_seeds], cwd=P)
    pending_report = f'{P}/simulation_precision_pending.json'
    if os.path.exists(pending_report):
        os.remove(pending_report)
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
if st.get('pending_category_replays'):
    st.update(status='review', pending_rebuild=True, last_run=NOW())
    save_state()
    print('Category replay validation is pending; no forecasts will be published.')
    sys.exit(1)
# ---- 6. combine, weights, publish ----
weights_ok, _ = run('learn_weights', PY + [f'{P}/learn_weights.py'], cwd=P)
if weights_ok:
    st['weights'] = json.load(open(f'{P}/approved_model_weights.json'))
    save_state()
failed_steps = {s['step'] for s in steps if s['status'] == 'failed'}
blocking_steps = failed_steps.intersection({'calendar', 'week_call', 'calibrate', 'hc_model', 'learn_weights'})
combine_ready = simulation_ok and not blocking_steps
combined = run('combine', [sys.executable, 'src/combine_auto.py'], cwd=SBX)[0] if combine_ready else False
if blocking_steps:
    review.append(
        'Healthcare combination unavailable because required input steps failed: '
        + ', '.join(sorted(blocking_steps))
    )
if combine_ready or 'pending_simulation' not in st:
    st['healthcare_combined_available'] = combined
elif 'healthcare_combined_available' not in st:
    st['healthcare_combined_available'] = False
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
                  'healthcare cutoff up' if b0['cut3500'] > a0['cut3500'] else 'healthcare cutoff down' if b0['cut3500'] < a0['cut3500'] else 'neutral')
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
        if snapshot_hash:   # the forecasts recalculated with the week's pool snapshot become its locked forecast now, not on the next run
            run('live proof', PY + [f'{P}/live_proof.py'], cwd=P, timeout=300)
        if os.environ.get('PREREGISTRATION_MARKER'):
            with open(os.environ['PREREGISTRATION_MARKER'], 'w', encoding='utf-8') as marker:
                marker.write('preregistered\n')
else:
    print('PREREGISTRATION SKIPPED: pipeline inputs or guardrails need review')
print('MACHINE RUN DONE', 'REVIEW: ' + '; '.join(review) if review else 'all checks passed')
