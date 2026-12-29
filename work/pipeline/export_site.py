"""Build the website's data files from the machine's current state. Usage: python3 export_site.py <site_dir> [--today YYYY-MM-DD] [--week-only | --rounds-only]
Reads only files the models already produce; writes <site_dir>/data/*.json. Never edits model files.
Every number the site shows comes from here, so the pages never compute forecasts themselves (they only filter and display)."""
import sys, os, json, glob, math, datetime, tempfile, itertools, numpy as np, pandas as pd

W = os.environ.get('EE_WORK', '/home/claude/work')
L = f'{W}/ee_model/live'; SB = f'{W}/sandbox/data'; PIPE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PIPE)
from live_pool_snapshot import FIELDS as SNAPSHOT_FIELDS, select as select_live_pool_snapshot
from simulation_capacity import validate_standing
SITE = sys.argv[1] if len(sys.argv) > 1 else f'{W}/site'
os.makedirs(SITE, exist_ok=True)
stage = tempfile.TemporaryDirectory(prefix='.data-stage-', dir=SITE)
OUT = f'{stage.name}/data'; os.makedirs(OUT)
TODAY = pd.Timestamp(sys.argv[sys.argv.index('--today') + 1]) if '--today' in sys.argv else pd.Timestamp(datetime.datetime.now().date())
NOW = datetime.datetime.now().strftime('%Y-%m-%dT%H:%M')
GRID = pd.Timestamp(json.load(open(f'{L}/config.json')).get('draw_grid_anchor', '2026-11-23'))
GRID_SINCE = pd.Timestamp(json.load(open(f'{L}/config.json')).get('draw_grid_since', '2025-01-06'))   # first week of the grid's fortnight

def jload(p, default=None):
    try: return json.load(open(p))
    except Exception: return default
def dump(name, obj):
    json.dump(obj, open(f'{OUT}/{name}', 'w'), separators=(',', ':'), default=lambda o: o.item() if hasattr(o, 'item') else str(o))
def r1(x): return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 1)

CT = json.load(open(f'{PIPE}/category_tests.json')) if os.path.exists(f'{PIPE}/category_tests.json') else {'types': {}, 'pooled_small': {}}
METHODS = json.load(open(f'{PIPE}/category_methods.json'))
# The forecast routing below is implemented per method; registry changes alone cannot switch a category to a method it cannot route.
# Registry entries must be supported by the forecast router; automatic switching is paused.
DEFAULT_METHODS = {
    'Healthcare': 'avg_sim_ens', 'CEC': 'simulation', 'French': 'avg_sim_ens',
    'PNP': 'mean_last3', 'Trades': 'simulation', 'Physicians': 'last_size_adj',
    'SeniorManagers': 'last_size_adj', 'STEM': 'last_size_adj', 'Education': 'last_size_adj',
    'Transport': 'last_size_adj', 'Military': 'last_size_adj', 'Researchers': 'last_size_adj',   # first round Dec 17 2026
    'General': None, 'FSW': None, 'FST': None, 'Agriculture': None,
}
from method_selector import ROUTABLE_BY_TYPE
if set(METHODS) != set(DEFAULT_METHODS) or any(
        METHODS[t] != DEFAULT_METHODS[t] and METHODS[t] not in ROUTABLE_BY_TYPE.get(t, ()) for t in DEFAULT_METHODS):
    raise ValueError('Category method registry does not match implemented forecast routing')
AUTO_NOTE = (' Method comparisons are retrospective and do not establish future accuracy; automatic method switching is paused.')
from size_model import size_probs
import generated_methods as GM
import ircc_calendar as IC
import extreme_value as EV
SMALL_RULE = 'Too few rounds to reliably compare methods for this category alone. Uses the last cutoff, moved for the difference in round size using healthcare\'s measured size effect. The pool simulation is shown for comparison when available but is not used in the headline.'
SMALL_MEAN = 'The mean of the last 3 cutoffs of this category.' + AUTO_NOTE + ' The size-moved last cutoff is shown beside it.'
def _small(tp): return SMALL_RULE if METHODS[tp] == 'last_size_adj' else SMALL_MEAN
def _pnp_text():
    swing = ' PNP cutoffs include the 600 nomination points and swing widely.'
    if METHODS['PNP'] == 'mean_last3':
        return 'Mean of the last 3 PNP cutoffs. Past comparisons vary by period and do not guarantee future accuracy.' + swing
    if METHODS['PNP'] == 'last_size_adj':
        return 'The last PNP cutoff, moved for the difference in round size.' + AUTO_NOTE + swing
    return _auto('PNP', '') + swing
def _auto(tp, text):
    names = {'simulation': 'the pool simulation', 'ensemble': 'the statistical ensemble', 'avg_sim_ens': 'the average of the pool simulation and the statistical ensemble'}
    name = names.get(METHODS[tp]) or f'the generated method "{METHODS[tp]}"'
    return text if METHODS[tp] == DEFAULT_METHODS[tp] else f'Uses {name}.' + AUTO_NOTE
# confidence: no 'high' until live calls made under the Nov 3 2026 rules back it; the tests behind the margins are retrospective
# and know IRCC's actual round size (independent audit, Dec 24 2026)
TYPES = {  # id: (name, kind, how we forecast it, confidence, chosen method in category_tests)
    'Healthcare': ('Healthcare and social services', 'category', _auto('Healthcare', 'An average of the pool simulation and an equation fitted to IRCC\'s healthcare rounds. Retrospective comparisons do not guarantee future accuracy.'), 'medium', METHODS['Healthcare']),
    'CEC': ('Canadian Experience Class', 'program', _auto('CEC', 'The pool simulation. Retrospective comparisons depend on the simulated pool and the historical rounds available.'), 'medium', METHODS['CEC']),
    'French': ('French-language proficiency', 'category', _auto('French', 'An average of the pool simulation and the statistical ensemble when both cover the same date and sizes; otherwise the statistical model is used.'), 'medium', METHODS['French']),
    'PNP': ('Provincial Nominee Program', 'program', _pnp_text(), 'medium', METHODS['PNP']),
    'Trades': ('Trades', 'category', _auto('Trades', 'The pool simulation when available. Few historical rounds are available for comparison, so the range is wide.'), 'low', METHODS['Trades']),
    'Physicians': ('Physicians with Canadian work experience', 'category', _small('Physicians'), 'low', METHODS['Physicians']),
    'SeniorManagers': ('Senior managers with Canadian work experience', 'category', _small('SeniorManagers'), 'low', METHODS['SeniorManagers']),
    'Researchers': ('Researchers with Canadian work experience', 'category', _small('Researchers'), 'low', METHODS['Researchers']),
    'STEM': ('STEM', 'category', _small('STEM'), 'low', METHODS['STEM']),
    'Education': ('Education', 'category', _small('Education'), 'low', METHODS['Education']),
    'Transport': ('Transport', 'category', _small('Transport'), 'low', METHODS['Transport']),
    'Military': ('Skilled military recruits', 'category', _small('Military'), 'low', METHODS['Military']),
    'General': ('General (all programs)', 'program', 'No general round since 2024.', 'none', METHODS['General']),
    'FSW': ('Federal Skilled Worker', 'program', 'Rare program-only rounds.', 'none', METHODS['FSW']),
    'FST': ('Federal Skilled Trades', 'program', 'Rare program-only rounds.', 'none', METHODS['FST']),
    'Agriculture': ('Agriculture and agri-food (retired in 2026)', 'category', 'Retired category.', 'none', METHODS['Agriculture']),
}
SMALL_TYPES = ('Physicians', 'SeniorManagers', 'STEM', 'Education', 'Transport', 'Military')
BANDS = [('dd1', '601-1200'), ('dd2', '501-600'), ('dd4', '491-500'), ('dd5', '481-490'), ('dd6', '471-480'), ('dd7', '461-470'), ('dd8', '451-460'),
         ('dd10', '441-450'), ('dd11', '431-440'), ('dd12', '421-430'), ('dd13', '411-420'), ('dd14', '401-410'), ('dd15', '351-400'), ('dd16', '301-350'), ('dd17', '0-300')]

# ---------------- rounds ----------------
T = pd.read_csv(f'{W}/ee_model/data/ircc_rounds.csv', parse_dates=['date', 'asof']).sort_values(['date', 'round'])
rounds = []
for _, r in T.iterrows():
    d = dict(n=int(r['round']), date=str(r.date.date()), type=r.type, name=r['name'], size=int(r.itas), cutoff=int(r.crs))
    if r.get('dd18', 0) and r.dd18 > 0:
        d['asof'] = str(r['asof'].date()) if pd.notna(r['asof']) else None
        d['pool'] = {b: int(r[k]) for k, b in BANDS}; d['pool_total'] = int(r.dd18)
    rounds.append(d)
dump('rounds.json', rounds)
last = rounds[-1]
pool_rounds = [x for x in rounds if 'pool' in x]

# ---------------- accuracy: live + backtest ----------------
acc_all = pd.read_csv(f'{L}/accuracy_all.csv') if os.path.exists(f'{L}/accuracy_all.csv') else pd.DataFrame()
acc_log = pd.read_csv(f'{L}/accuracy_log.csv') if os.path.exists(f'{L}/accuracy_log.csv') else pd.DataFrame()
bt = pd.concat([pd.read_csv(f'{W}/bt25/bt2025_withdata.csv'), pd.read_csv(f'{W}/bt25/bt2026_withdata.csv')])
bt['date'] = pd.to_datetime(bt.date); bt['err'] = bt.withdata - bt.actual
def margin(tp):
    """Margin of error of the method this type uses, from the walk-forward tests (category_tests.json): 80% of misses were within p80."""
    m = TYPES[tp][4]
    if not m: return dict(p80=None, mae=None, n=0, within5=None)
    if m in GM.names():
        rows = sorted(CT['types'].get(tp, {}).get('rows', []), key=lambda r: (r['date'], r['round']))
        errs = [abs(p - r['actual']) for r, p in GM.nested_pairs(rows, m)]
        strict = (CT['types'].get(tp, {}).get('methods', {}).get('ensemble') or {}).get('p80')
        if len(errs) >= 3:
            p80 = GM.aci80(errs)   # nested pairs are in date order
            return dict(p80=max(p80, strict) if strict else p80, mae=float(np.mean(errs)), n=len(errs), within5=float(np.mean([e <= 5 for e in errs])),
                        basis='nested walk-forward of this generated method, at least the strict ensemble range')
        return dict(p80=strict, mae=None, n=len(errs), within5=None, basis='too few rounds to test this method: the strict ensemble range')
    own = CT['types'].get(tp, {}).get('methods', {}).get(m)
    pooled = CT.get('pooled_small', {}).get(m)
    if tp in SMALL_TYPES or not own or own['n'] < 3:
        if eb80(tp, m) is not None:
            return dict(p80=eb80(tp, m), mae=pooled['mae'], n=pooled['n'], within5=None, basis='this category shrunk toward all small categories')
        if pooled: return dict(p80=pooled['p80'], mae=pooled['mae'], n=pooled['n'], within5=None, basis='pooled across small categories')
    if tp == 'Trades' and own and pooled_ls():
        return dict(p80=max(own['p80'], pooled_ls()['p80']), mae=own['mae'], n=own['n'], within5=own.get('within5'), basis='own rounds, widened to the small-category range')
    if tp == 'Healthcare' and m == 'avg_sim_ens':
        # the published healthcare headline is simulation + equation model; test that pair where its walk-forward calls exist (data audit)
        pair = CT['types'].get(tp, {}).get('methods', {}).get('avg_sim_eq')
        if pair and pair['n'] >= 3: own = pair
        strict = CT['types'].get(tp, {}).get('methods', {}).get('ensemble') or own
        return dict(p80=max(own['p80'], strict['p80']), mae=own['mae'], n=own['n'], within5=own.get('within5'),
                    basis=('simulation + equation model, the published pair' if own is pair else 'two-model average') + '; range at least the strict walk-forward one')
    if m in ('simulation', 'avg_sim_ens'):
        # the simulation's test is softer (its settings were tuned on data up to Dec 6, 2026): never state a margin narrower than the
        # strictly walk-forward-tested ensemble's on the same type
        strict = CT['types'].get(tp, {}).get('methods', {}).get('ensemble')
        if strict and strict['p80'] > own['p80']:
            return dict(p80=strict['p80'], mae=own['mae'], n=own['n'], within5=own.get('within5'), basis='at least the strict walk-forward range of the statistical ensemble')
    return dict(p80=own['p80'], mae=own['mae'], n=own['n'], within5=own.get('within5'), basis='walk-forward on this type')
NU = 3.0   # the small-category average counts as 3 rounds of the category's own evidence
# Major Express Entry rule changes (combos.RULE_CHANGES: IRCC's effective dates). Across all 462 rounds since 2015, misses in a type's first 3 rounds after a change
# were 1.2-1.6x their usual size, and 80% margins covered only 68% of them; x1.6 restored 82% (other rounds: 83%).
from combos import RULE_CHANGES
AFTER_CHANGE = 1.6
def after_change(tp):
    """The latest rule change, if this type's next round is among its first 3 after it."""
    last = max(d for d in RULE_CHANGES if pd.Timestamp(d) <= TODAY)
    return last if int(((T.type == tp) & (T.date >= last) & (T.date <= TODAY)).sum()) < 3 else None
def eb80(tp, m):
    """80% margin for a category with few rounds, by partial pooling (empirical Bayes): its own squared misses plus the small-category
    average worth NU rounds, as a normal range. Walk-forward on 9 small-category rounds: all 9 covered, average 46 vs 60 points for
    pooled conformal. None without pooled data."""
    pooled = CT.get('pooled_small', {}).get(m) or {}; own = CT['types'].get(tp, {}).get('methods', {}).get(m) or {}
    if pooled.get('ms') is None: return None
    n = own.get('n', 0) if own.get('ms') is not None else 0
    return round(1.2816 * math.sqrt((own.get('ms', 0) * n + NU * pooled['ms']) / (n + NU)), 1)
def pooled_ls(): return CT.get('pooled_small', {}).get('last_size_adj')
def _misses(tp):
    """Signed walk-forward misses (call - actual) of this type's headline method, in date order, as (date, miss). Simulation-based calls
    count from category_tests' sim_from (the replays' burn-in is left out of the 80% tests and of these tails alike)."""
    m = TYPES[tp][4]
    if not m: return []
    rows = sorted(CT['types'].get(tp, {}).get('rows', []), key=lambda r: (r['date'], r['round']))
    if m in GM.names(): return [(r['date'], p - r['actual']) for r, p in GM.nested_pairs(rows, m)]
    return [(r['date'], r[m] - r['actual']) for r in rows if isinstance(r.get(m), (int, float))]
def _units(tp):
    """Misses in units of their own 80% adaptive conformal margin (comparable across types), or [] with under 3 misses."""
    e = _misses(tp); q = GM.aci([abs(x) for _, x in e], 0.8) if len(e) >= 3 else 0
    return [(d, x / q) for d, x in e] if q else []
def tail95(tp):
    """Signed misses in units of the 80% margin and the ratio of the 95% to the 80% adaptive conformal margin, from this type's own
    walk-forward misses when it has at least 19 (the smallest n with a 95% rank); otherwise from every type's misses pooled in date
    order, each in units of its own 80% margin and centred on their median. None if the type has no tested method."""
    if not TYPES[tp][4]: return None
    own = _units(tp); pooled = len(own) < 19
    u = sorted((x for t in TYPES for x in _units(t)), key=lambda dx: dx[0]) if pooled else own
    if len(u) < 19: return None
    a = [abs(x) for _, x in u]; mid = float(np.median([x for _, x in u])) if pooled else 0.0   # other types' bias is not this one's: keep only their spread
    ratio = max(GM.aci(a, 0.95) / GM.aci(a, 0.8), 1.0)
    return dict(ratio=ratio, units=band_units([x - mid for _, x in u], ratio), n=len(u), pooled=pooled)
def band_units(units, ratio):
    """Past misses rescaled so the stated ranges hold what they say: 80% of them inside +-1 (the 80% range) and 95% inside +-ratio
    (the 95% planning range). In units of the adaptive conformal margin, 84-90% fell inside the 80% range and 98-100% inside the 95%
    (stats audit Dec 23), so chances read off them were too sure. Piecewise linear in |miss|, sign kept."""
    a = np.abs(units); q80, q95 = (float(np.quantile(a, q, method='inverted_cdf')) for q in (0.8, 0.95))   # at least 80% / 95% at or inside
    if q80 <= 0: return list(units)
    def one(x):
        ax = abs(x)
        y = ax / q80 if ax <= q80 else 1 + (ax - q80) / (q95 - q80) * (ratio - 1) if ax <= q95 else ratio * ax / q95   # q95 > q80 here
        return math.copysign(y, x)
    return [one(x) for x in units]
def score_chance(row, units):
    """P(cutoff <= score) on a 5-point grid (10 if wide) for one forecast row: the row's cutoff minus each past miss scaled to the row's
    80% half-range; ties count half and (k + 1/2) / (n + 1) keeps every score off 0% and 100%. Same rule as the site's calculator."""
    half = (row['high'] - row['low']) / 2; v = np.array([row['cutoff'] - u * half for u in units])
    lo, hi = math.floor((row['low95'] - 5) / 5) * 5, math.ceil((row['high95'] + 5) / 5) * 5; step = 5 if hi - lo <= 200 else 10
    scores = list(range(int(lo), int(hi) + 1, step))
    return dict(size=row['size'], scores=scores, p=[round(float(((v < x).sum() + 0.5 * (v == x).sum() + 0.5) / (len(v) + 1)), 3) for x in scores])
MARGIN = {t: margin(t) for t in TYPES}

# ---------------- forecasts ----------------
H = jload(f'{L}/hc_latest.json', {}); NR = jload(f'{L}/forecasts_latest.json', {}).get('types', {})
WC = jload(f'{L}/weekcall_latest.json', {}); SC = jload(f'{SB}/scenarios_final_current.json', {})
machine_state = jload(f'{PIPE}/machine_state.json', {})
# seed-to-seed noise of the standing simulation (Monte Carlo error of the seed mean) where it is above its precision target, by (category, size);
# shortcut: the largest over models, settings and dates, so a few dates can get a slightly wider margin than they need
NOISE = {}
for k, v in (jload(f'{PIPE}/simulation_precision_latest.json', {}).get('metrics') or {}).items():
    if k.startswith('category_cutoff:') and v['mcse'] > v['tolerance']:
        tp_, z_ = k.rsplit('_', 1)[1].split(':')
        NOISE[(tp_, int(z_))] = max(NOISE.get((tp_, int(z_)), 0), v['mcse'])
SIM_WEIGHT = {'Pool simulation': 1.0, 'Two-model average': 0.5}   # share of the simulation in each family's number
if not machine_state.get('healthcare_combined_available', True):
    SC = {}
elif SC:
    try:
        validate_standing(SC.get('standing'), SB)
    except ValueError as error:
        print(f'Skipping unverified healthcare combination: {error}', file=sys.stderr)
        SC = {}
    else:
        SC['dates'] = [d for d in SC.get('dates', sorted(SC.get('final', {}))) if pd.Timestamp(d) >= TODAY]
CAL = jload(f'{L}/calibration.json', {}); CFG = jload(f'{L}/config.json', {})
STAND = jload(f'{SB}/standing.json', {})
def sandbox_other():
    """CEC / French / PNP cutoffs the sandbox expects in its future schedule (runs of the standing setups A and B)."""
    out = {}; runs = 0
    seeds = STAND.get('seeds', [7, 11])
    if (not isinstance(seeds, list) or not seeds
            or any(type(seed) is not int or seed < 0 for seed in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError('Standing simulation seeds must be a nonempty list of unique non-negative integers')
    for key, seed, pile in itertools.product(('A', 'B'), seeds, ('0', '0.17')):
        f = f"{SB}/{STAND.get(key, 'none')}_s{seed}_p{pile}_cec.json"
        runs += 1
        o = jload(f)
        if not isinstance(o, dict):
            print(f'Skipping missing or invalid standing simulation {f}', file=sys.stderr)
            continue
        for k, v in (o.get('other') or {}).items():
            eligible = v.get('n_eligible')
            if type(eligible) is not int or eligible < 0:
                print(f'Skipping {k} in {f}: eligible count is missing or invalid', file=sys.stderr)
                continue
            for z, c in v['by_size'].items():
                if int(z) > eligible:
                    print(f'Skipping {k} size {z} in {f}: exceeds {eligible} eligible candidates', file=sys.stderr)
                    continue
                out.setdefault(k, {}).setdefault(z, []).append(c)
    return {k: {z: r1(np.mean(c) + 1) for z, c in v.items() if len(c) == runs}
            for k, v in out.items()}   # +1: the sandbox's measured bias on recent rounds
SBO = sandbox_other()
HIST_SIZES = {t: int(T[(T.type == t) & (T.date >= '2026-01-01')].itas.median()) for t in TYPES if ((T.type == t) & (T.date >= '2026-01-01')).any()}

def hc_by_size(date_key):
    """Healthcare: combined central by size + an 80% range: the main model's range around its own centre, moved to the combined
    centre and widened to cover the two corner setups."""
    fin = SC.get('final', {}).get(date_key, {})
    rows = []
    # sizes IRCC may use but the main model doesn't list: interpolate its forecast and range on log size (straight line beyond the ends)
    mb = {int(k): v for k, v in H.get('by_size', {}).items()}; ks = sorted(mb)
    def interp(z, key):
        xs = np.log(ks); ys = [mb[k][key] for k in ks]; x = math.log(z)
        if x < xs[0]: return ys[0] + (ys[1] - ys[0]) / (xs[1] - xs[0]) * (x - xs[0])
        if x > xs[-1]: return ys[-1] + (ys[-1] - ys[-2]) / (xs[-1] - xs[-2]) * (x - xs[-1])
        return float(np.interp(x, xs, ys))
    # the equation model's own values for this date (its latest run lists 2,500 / 3,500 / 4,000 for each later date); its level is additive in
    # ln(days since the last round), so at other sizes the date moves it by the average shift seen at the listed sizes
    dm = {int(k): v for k, v in SC.get('main', {}).get(date_key, {}).get('cut', {}).items()}
    same_date = date_key == H.get('target_date') or SC.get('main', {}).get(date_key, {}).get('main_date') == min(H.get('by_week', {}) or [None])
    shifts = [dm[k] - mb[k]['forecast'] for k in dm if k in mb]
    shift = 0.0 if same_date or not shifts else float(np.mean(shifts))
    for z, p in sorted(((int(k), v) for k, v in H.get('size_probs', {}).items()), key=lambda x: x[0]):
        zs = str(z); m = H.get('by_size', {}).get(zs)
        if m is None and len(ks) > 1: m = dict(forecast=round(interp(z, 'forecast')), low=round(interp(z, 'low')), high=round(interp(z, 'high')), interpolated=True)
        if m is not None and not same_date:
            if z in dm: d = dm[z] - m['forecast']; m = dict(m, forecast=dm[z])
            else: d = shift; m = dict(m, forecast=round(m['forecast'] + shift, 1), interpolated=True)
            m['low'], m['high'] = m['low'] + d, m['high'] + d
        c = fin.get('by_size', {}).get(zs)
        if c is None and m: c = m['forecast']
        if c is None: continue
        lo, hi = (c - 6, c + 6) if not m else (c + (m['low'] - m['forecast']), c + (m['high'] - m['forecast']))
        for corner in ('corner_worst', 'corner_best'):
            v = SC.get(corner, {}).get(date_key, {}).get('cut', {}).get(zs)
            if v is not None: lo, hi = min(lo, v), max(hi, v)
        rows.append(dict(size=z, p_size=round(p, 3), cutoff=r1(c), low=int(math.floor(lo)), high=int(math.ceil(hi)), interpolated=bool(m and m.get('interpolated')),
                         main=m['forecast'] if m else None, sandbox=r1((SC['A_F'][date_key]['cut'][zs] + SC['B_F'][date_key]['cut'][zs]) / 2) if zs in SC.get('A_F', {}).get(date_key, {}).get('cut', {}) else None))
    return rows
def nr_by_size(tp, extra_center=None):
    v = NR.get(tp, {}); rows = []
    bs = v.get('by_size')
    if bs:
        for z, x in sorted(bs.items(), key=lambda kv: float(kv[0]) if kv[0].replace('.', '').isdigit() else 0):
            if not z.replace('.', '').isdigit(): continue
            rows.append(dict(size=int(float(z)), cutoff=r1(x['forecast']), low=x.get('low'), high=x.get('high'), statistical=r1(x['forecast'])))
    elif 'forecast' in v:
        rows.append(dict(size=HIST_SIZES.get(tp), cutoff=r1(v['forecast']), low=v.get('low'), high=v.get('high'), statistical=r1(v['forecast'])))
    return rows

def next_sandbox(tp):
    ks = sorted(k for k in SBO if k.endswith('_' + tp)); return (ks[0][:10], SBO[ks[0]]) if ks else (None, None)

def add_experimental_blend(tp, f):
    source = f.get('source')
    if source in ('combined', 'average') or not f.get('date'):
        return
    if source == 'sandbox':
        components = ('sandbox', 'statistical')
    elif source == 'mean_last3':
        components = ('cutoff', 'statistical')
    elif source == 'last_size_adj':
        components = ('cutoff', 'sandbox')
    else:
        return
    if tp in ('CEC', 'PNP') and NR.get(tp, {}).get('date') != f['date']:
        return
    for row in f.get('rows', []):
        values = [row.get(k) for k in components]
        if all(isinstance(v, (int, float)) and math.isfinite(v) for v in values):
            row['experimental_blend'] = r1(sum(values) / len(values))
    if any('experimental_blend' in row for row in f.get('rows', [])):
        rescore_date = pd.Timestamp(CFG.get('rescore_date', '2026-11-03'))
        f['blend_baseline'] = bool(NR.get(tp, {}).get('warning')) if tp in ('CEC', 'PNP') else False
        f['blend_baseline'] = f['blend_baseline'] or not bool(((T.type == tp) & (T.date >= rescore_date)).any())

def models_at(tp, f, date_key=None):
    """Available models at the headline size (most likely size, else typical size)."""
    rows = f.get('rows') or []
    if not rows: return None, []
    if any(r.get('p_size') is not None for r in rows): top = max(rows, key=lambda r: r.get('p_size') or 0)
    else:
        t = f.get('typical_size') or 3000; top = min(rows, key=lambda r: abs(math.log(r['size'] / t)))
    src = f.get('source'); out = []
    head_fam = {'combined': 'Two-model average', 'average': 'Two-model average', 'sandbox': 'Pool simulation', 'last_size_adj': 'Size-moved last cutoff',
                'mean_last3': 'Mean of last 3', 'statistical': 'Statistical model', 'generated': 'Generated method'}.get(src, 'Headline')
    stat_fam = 'Size-moved last cutoff' if (src in ('last_size_adj', 'sandbox') or (src == 'mean_last3' and tp in SMALL_TYPES)) and tp not in ('CEC', 'French', 'PNP') else 'Statistical model'
    hm, hb, hl = margin_for(tp, head_fam, stated=(top['high'] - top['low']) / 2 if top.get('high') is not None else None)
    out.append(dict(family=head_fam, value=top['cutoff'], margin=hm, basis=hb, live=hl, headline=True))
    if top.get('sandbox') is not None and head_fam != 'Pool simulation':
        mm, mb, ml = margin_for(tp, 'Pool simulation'); note = 'not used: missed badly in tests' if tp in ('PNP', 'Physicians', 'SeniorManagers') else ''
        out.append(dict(family='Pool simulation', value=top['sandbox'], margin=mm, basis=mb, live=ml, note=note))
    if top.get('main') is not None:
        mm, mb, ml = margin_for(tp, 'Equation model', stated=None)
        hcm = H.get('by_size', {}).get(str(top['size']))   # its stated range at this size (the latest run states ranges for its own date; later dates move the centre, not the width)
        st = (hcm['high'] - hcm['low']) / 2 if hcm else None
        out.append(dict(family='Equation model', value=top['main'], margin=r1(st) if st else mm, basis='its stated range' if st else mb, live=ml))
    if top.get('statistical') is not None:
        fam = stat_fam
        if fam != head_fam:
            mm, mb, ml = margin_for(tp, fam)
            out.append(dict(family=fam, value=top['statistical'], margin=mm, basis=mb, live=ml))
    if top.get('ev_min') is not None:
        mm, mb, ml = margin_for(tp, 'Lowest-nominee model')
        out.append(dict(family='Lowest-nominee model', value=top['ev_min'], margin=mm, basis=mb, live=ml,
                        note='PNP rounds invite every nominee, so the cutoff is the lowest nominee\'s score: extreme-value model by round size. '
                             'Shown beside the headline until it beats it beyond luck.'))
    if top.get('mean_last3') is not None:
        mm, mb, ml = margin_for(tp, 'Mean of last 3')
        out.append(dict(family='Mean of last 3', value=top['mean_last3'], margin=mm, basis=mb, live=ml))
    if top.get('experimental_blend') is not None:
        out.append(dict(family='Experimental equal-weight blend', value=top['experimental_blend'], margin=None,
                        note='Equal-weight average of two standard models; excludes the experimental challenger. '
                             + ('A no-change baseline; ' if f.get('blend_baseline') else '')
                             + 'future accuracy and range are unverified.'))
    for key, fam in (('sandbox', 'Pool simulation'),
                     ('statistical', stat_fam),
                     ('experimental_blend', 'Experimental equal-weight blend')):
        if fam != head_fam and not any(m['family'] == fam for m in out) and any(r.get(key) is not None for r in rows):
            out.append(dict(family=fam, value=None, margin=None, note='Not available at this invitation size.'))
    sources = {
        'Pool simulation': 'pool simulation (site headline)' if src == 'sandbox' else 'pool simulation',
        'Statistical model': 'next_round',
        'Size-moved last cutoff': 'last_size_adj (site headline)' if src == 'last_size_adj' else 'size-moved last cutoff',
        'Mean of last 3': 'mean_last3 (site headline)' if src == 'mean_last3' else 'mean of last 3',
        'Generated method': f'{METHODS[tp]} (site headline)',
        'Two-model average': 'combined (site headline)' if tp == 'Healthcare' else 'average (site headline)',
        'Experimental equal-weight blend': 'experimental equal-weight blend (display only)',
        'Lowest-nominee model': 'lowest-nominee extreme-value model (display only)',
    }
    for model in out:
        if model['value'] is not None and model['family'] in sources:
            model['source'] = sources[model['family']]
        n = SIM_WEIGHT.get(model['family'], 0) * NOISE.get((tp, int(top['size'])), 0)
        if n and model.get('margin') is not None:   # added in quadrature at the 80% level (z = 1.2816), like the margin itself
            model['margin'] = r1(math.hypot(model['margin'], 1.2816 * n))
            model['basis'] = f"{model['basis']}, plus simulation noise (±{r1(n)} points)"
        if after_change(tp) and model.get('margin') is not None:
            model['margin'] = r1(model['margin'] * AFTER_CHANGE)
            model['basis'] = f"{model['basis']}, x{AFTER_CHANGE} for the first 3 rounds after the {pd.Timestamp(after_change(tp)):%b %-d, %Y} rule change"
    return top['size'], out
MAX_SIZE = 8000
EXTRA_SIZES = (4000, 5000, 6000, 7000, 8000)
def extend_sizes(f):
    """Extrapolate only headlines that do not depend on simulated pool capacity."""
    if f.get('source') not in ('statistical', 'last_size_adj', 'mean_last3'): return
    rows = [r for r in f.get('rows', []) if r.get('size')]
    if len(rows) < 2: return
    rows.sort(key=lambda r: r['size']); a, b = rows[-2], rows[-1]
    for z in EXTRA_SIZES:
        if z <= b['size'] or z > MAX_SIZE: continue
        k = (math.log(z) - math.log(b['size'])) / (math.log(b['size']) - math.log(a['size']))
        ext = lambda key: r1(b[key] + (b[key] - a[key]) * k) if isinstance(a.get(key), (int, float)) and isinstance(b.get(key), (int, float)) else None
        c = ext('cutoff'); half = (b['high'] - b['low']) / 2
        f['rows'].append(dict(size=z, cutoff=c, low=int(math.floor(c - half)), high=int(math.ceil(c + half)), sandbox=None,
                              statistical=ext('statistical'), interpolated=True, extrapolated=True))
def extend_down(tp, f):
    """Add the type's recent real round sizes that lie below the listed sizes (French #460 used 3,000 when only 4,000+ was listed),
    extrapolated on log size from the two smallest rows and flagged as extrapolated. Smaller rounds need fewer eligible candidates,
    so the simulation's pool capacity is not a concern below its sizes."""
    rows = sorted([r for r in f.get('rows', []) if r.get('size')], key=lambda r: r['size'])
    if len(rows) < 2: return
    a, b = rows[1], rows[0]
    for z in sorted({int(x) for x in T[T.type == tp].itas.tail(3) if 500 <= x < b['size']}):
        k = (math.log(z) - math.log(b['size'])) / (math.log(b['size']) - math.log(a['size']))
        ext = lambda key: r1(b[key] + (b[key] - a[key]) * k) if isinstance(a.get(key), (int, float)) and isinstance(b.get(key), (int, float)) else None
        c = ext('cutoff'); half = (b['high'] - b['low']) / 2
        f['rows'].append(dict(size=z, cutoff=c, low=int(math.floor(c - half)), high=int(math.ceil(c + half)), sandbox=ext('sandbox'),
                              statistical=ext('statistical'), interpolated=True, extrapolated=True))
    f['rows'].sort(key=lambda r: r['size'])
def _shift(r, v):
    d = v - r['cutoff']; r['cutoff'] = r1(v); r['low'] = int(math.floor(r['low'] + d)); r['high'] = int(math.ceil(r['high'] + d))
def apply_method(tp, f):
    """Healthcare's non-default methods and every generated method: replace the headline cutoff row by row; rows lacking an input keep their value."""
    m = METHODS[tp]; rows = f.get('rows') or []
    if not rows: return
    if tp == 'Healthcare' and m in ('simulation', 'ensemble'):
        key = 'sandbox' if m == 'simulation' else 'statistical'
        done = 0
        for r in rows:
            if isinstance(r.get(key), (int, float)): _shift(r, r[key]); done += 1
        if done: f['source'] = 'sandbox' if m == 'simulation' else 'statistical'
        return
    if m not in GM.names(): return
    hist = sorted(CT['types'].get(tp, {}).get('rows', []), key=lambda r: (r['date'], r['round']))
    sub = T[T.type == tp]
    if not hist or not len(sub): return
    last_c, last_z, mean3 = float(sub.crs.iloc[-1]), float(sub.itas.iloc[-1]), float(sub.crs.tail(3).mean())
    done = 0
    for r in rows:
        base = {'repeat_last': last_c, 'mean_last3': mean3, 'last_size_adj': last_c + SLOPE * math.log(r['size'] / last_z)}
        if isinstance(r.get('sandbox'), (int, float)): base['simulation'] = r['sandbox']
        if isinstance(r.get('statistical'), (int, float)): base['ensemble'] = r['statistical']
        v = GM.predict(m, hist, base)
        if v is not None and math.isfinite(v): _shift(r, v); done += 1
    if done: f['source'] = 'generated'
def type_forecast(tp):
    f = _type_forecast(tp)
    nd = NR.get(tp, {}).get('date'); nd = nd if nd and pd.Timestamp(nd) >= TODAY else None   # timing model: CEC, French, healthcare, PNP
    if f and f.get('date') and (pd.Timestamp(f['date']) < TODAY or (not nd and tp != 'Healthcare')):
        # never a day already gone; and a forward run's date is the day it was computed for, not a timing forecast, so a type without a
        # timing model shows no date (Dec 23 morning: "around Dec 23" on 7 categories with a 2-22% chance of a round in the next draw week)
        f['date'] = nd
    if f and f.get('rows'): apply_method(tp, f)
    if f and f.get('rows') and not any(r.get('p_size') is not None for r in f['rows']):
        # headline size = the typical size of this type's 2026 rounds (the median), else its last round's size
        sub = T[T.type == tp]; s26 = sub[sub.date >= '2026-01-01']
        typ = int(s26.itas.median()) if len(s26) else (int(sub.itas.iloc[-1]) if len(sub) else None)
        if typ: f['typical_size'] = typ
    if f and tp in ('CEC', 'French'): extend_sizes(f); extend_down(tp, f)
    if f and len(f.get('rows') or []) > 1 and not any(r.get('p_size') is not None for r in f['rows']):
        # IRCC picks the size: give every listed size a chance from this type's own recent rounds (Healthcare has its own model)
        probs = size_probs(list(T[T.type == tp].itas), [r['size'] for r in f['rows']])
        if probs:
            for r in f['rows']: r['p_size'] = round(probs[int(r['size'])], 3)
    if f and f.get('rows'):
        add_experimental_blend(tp, f)
        z, ms = models_at(tp, f); f['models_size'] = z; f['models'] = ms
        # the headline's band uses the same margin as its line in the table (one number, one meaning)
        hm = ms[0]['margin'] if ms else None
        if hm is not None and f.get('source') != 'combined':
            for r in f['rows']: r['low'] = int(math.floor(r['cutoff'] - hm)); r['high'] = int(math.ceil(r['cutoff'] + hm))
        tl = tail95(tp)
        if tl:   # 95% planning range = the 80% range widened by the 95/80 ratio of the same misses (so it carries every widening of the 80%)
            for r in f['rows']:
                h = (r['high'] - r['low']) / 2 * tl['ratio']
                r['low95'] = min(r['low'], int(math.floor(r['cutoff'] - h))); r['high95'] = max(r['high'], int(math.ceil(r['cutoff'] + h)))
            f['range95'] = dict(ratio=round(tl['ratio'], 2), n=tl['n'], basis=f"the 80% range x {tl['ratio']:.2f}, the ratio of the 95% to the 80% "
                                f"adaptive conformal margins of {tl['n']} walk-forward misses" + (' of all categories (each in units of its own 80% '
                                'margin), because this one has fewer than 19' if tl['pooled'] else ' of this category'))
            f['miss_units'] = [round(u, 3) for u in sorted(tl['units'])]
            top = next((r for r in f['rows'] if r['size'] == z), None)
            if top: f['score_chance'] = dict(score_chance(top, tl['units']), basis='share of past misses, scaled to this round\'s 80% range, '
                                             'that put the cutoff at or below each score; (k + 1/2) / (n + 1)')
    return f
def _type_forecast(tp):
    """Next-round forecast for one type, by the method the walk-forward tests chose: list of {size, cutoff, low, high} + the other models beside it."""
    m = MARGIN.get(tp, {}); half = m.get('p80') or 10
    if tp == 'Healthcare':
        dates = SC.get('dates', sorted(SC.get('final', {})))
        nd = NR.get(tp, {}).get('date'); later = [d for d in dates if nd and d >= nd]   # the scenario for the timing model's next draw week
        d0 = (later or dates)[0] if dates and SC.get('final') else None
        rows = hc_by_size(d0) if d0 else []
        if d0 and NR.get(tp, {}).get('date') == d0:
            stat = {r['size']: r['cutoff'] for r in nr_by_size(tp)}
            for row in rows:
                row['statistical'] = stat.get(row['size'])
        return dict(date=d0, rows=rows, source='combined')
    dk, sb = next_sandbox(tp); stat = {r['size']: r for r in nr_by_size(tp)}
    def pick(sim, ens):
        """Headline value and source for the method in use; the other model is shown beside it. Falls back to the simulation if one is missing."""
        m = METHODS[tp]
        if m == 'ensemble' and ens is not None: return ens, 'statistical'
        if m == 'avg_sim_ens' and ens is not None and sim is not None: return (sim + ens) / 2, 'average'
        if sim is not None: return sim, 'sandbox'
        return ens, 'statistical'
    if tp in ('CEC', 'Trades') and sb:
        if not dk or dk != NR.get(tp, {}).get('date'):
            stat = {}
        rows, srcs = [], []
        for z, c in sorted(sb.items(), key=lambda kv: int(kv[0])):
            st = stat.get(int(z), {}).get('cutoff')
            if tp == 'Trades' and st is None: st = r1(float(T[T.type == tp].crs.iloc[-1]) + SLOPE * math.log(int(z) / float(T[T.type == tp].itas.iloc[-1])))
            v, src = pick(c, st); srcs.append(src)
            rows.append(dict(size=int(z), cutoff=r1(v), low=int(math.floor(v - half)), high=int(math.ceil(v + half)), sandbox=c, statistical=st))
        return dict(date=dk, rows=rows, source=max(set(srcs), key=srcs.count))
    if tp == 'French' and stat:
        stat_date = NR.get(tp, {}).get('date')
        sb = SBO.get(f'{stat_date}_{tp}') if stat_date else None
        complete = sb is not None and all(str(z) in sb for z in stat)
        rows, srcs = [], []
        for z, r in sorted(stat.items()):
            sv = sb.get(str(z)) if sb else None
            c, src = pick(sv if complete else None, r['cutoff']); srcs.append(src)
            rows.append(dict(size=z, cutoff=r1(c), low=int(math.floor(c - half)), high=int(math.ceil(c + half)), sandbox=sv, statistical=r['cutoff']))
        return dict(date=NR.get(tp, {}).get('date'), rows=rows, source=max(set(srcs), key=srcs.count))
    sub = T[T.type == tp]
    if not len(sub): return dict(date=None, rows=[], source='none')
    last_c, last_z = float(sub.crs.iloc[-1]), float(sub.itas.iloc[-1])
    if tp == 'PNP':
        mean3 = float(sub.crs.tail(3).mean()); z4 = int(sub.itas.tail(4).median())
        st = NR.get(tp, {}).get('forecast')   # the statistical model beside it (its PNP forecast does not depend on size)
        date = NR.get(tp, {}).get('date')
        # size-moved last cutoff (Dec 29 2026, Phase 7 repeat-last check): it depends on size, so list the sizes PNP rounds use;
        # the mean of the last 3 stays beside it
        lsa = METHODS['PNP'] == 'last_size_adj'
        rows = []
        for z in (sorted({int(last_z), z4, 250, 500, 750, 1000, 1500, 2000, 3000}) if lsa else [z4]):
            h = last_c + SLOPE * math.log(z / last_z) if lsa else mean3
            rows.append(dict(size=z, cutoff=r1(h), low=int(math.floor(h - half)), high=int(math.ceil(h + half)),
                             statistical=r1(st) if st is not None else None, ev_min=r1(EV.quantiles(sub.crs, sub.itas, z, ps=(0.5,))[0]),
                             sandbox=sb.get(str(z)) if sb and dk == date else None, mean_last3=r1(mean3) if lsa else None))
        return dict(date=date, rows=rows, source='last_size_adj' if lsa else 'mean_last3')
    # small categories: last cutoff moved for size (pooled best); the simulation beside it
    s26 = sub[sub.date >= '2026-01-01']; typ = int(s26.itas.median()) if len(s26) else int(last_z)
    sizes = sorted({int(last_z), typ, 250, 500, 1000, 1500, 2000, 3000} if tp not in ('Physicians', 'Military') else {int(last_z)})
    use_mean = METHODS[tp] == 'mean_last3' and len(sub) >= 3
    mean3 = float(sub.crs.tail(3).mean()) if use_mean else None
    rows = []
    for z in sizes:
        c = last_c + SLOPE * math.log(z / last_z)
        h = mean3 if use_mean else c
        rows.append(dict(size=z, cutoff=r1(h), low=int(math.floor(h - half)), high=int(math.ceil(h + half)),
                         sandbox=(sb or {}).get(str(z)), statistical=r1(c)))
    return dict(date=dk, rows=rows, source='mean_last3' if use_mean else 'last_size_adj', typical_size=int(last_z))
SLOPE = -15.658
# ---------------- week ----------------
def monday(d): d = pd.Timestamp(d); return (d - pd.Timedelta(days=d.weekday())).normalize()
def grid_week(d):
    return ((monday(d) - GRID).days // 7) % 2 == 0
def between_weeks(mon):
    """Weeks off the draw-week grid since its fortnight began, before this one, and how many had a round (a fact shown in such
    weeks; per-category chances for them scored no better than none over 2025-26, so none are given)."""
    ws = [w for w in pd.date_range(monday(GRID_SINCE), mon - pd.Timedelta(days=7), freq='7D') if not grid_week(w)]
    ran = {monday(d) for d in T.date}
    return dict(since=str(monday(GRID_SINCE).date()), weeks=len(ws), with_rounds=sum(w in ran for w in ws))
H_ALL = [json.loads(l) for l in open(f'{L}/forecast_history.jsonl') if l.strip()]
def weekcall_for(mon):
    c = [h for h in H_ALL if h.get('type') == 'weekcall' and h.get('week_start') == str(mon.date()) and pd.Timestamp(h['made_at']) < mon]
    return max(c, key=lambda h: pd.Timestamp(h['made_at'])) if c else None
WD = T[T.date >= '2025-01-01'].assign(wd=lambda x: x.date.dt.weekday)
def later_share(tp, wd_today, mon):
    g = WD[WD.type == tp].wd
    if len(g) < 5: g = WD[~WD.type.isin(['PNP', 'CEC', 'French'])].wd
    return IC.later_open_share(list(g), mon, wd_today)   # closed days left in the week count for nothing (Dec 23 audit)
def family(src, primary):
    sl = str(src).lower()
    if sl == 'experimental equal-weight blend (display only)': return 'Experimental equal-weight blend'
    if 'pool simulation' in sl: return 'Pool simulation'
    if sl.startswith('average'): return 'Two-model average'
    if sl.startswith('last_size_adj') or sl.startswith('size-moved last cutoff'): return 'Size-moved last cutoff'
    if sl.startswith('mean_last3'): return 'Mean of last 3'
    if sl.startswith('combined (site headline)'): return 'Headline (two models combined)'
    if 'site headline' in sl: return 'Headline'
    if sl == 'hc_model': return 'Equation model'
    if sl.startswith('next_round') or sl == 'statistical': return 'Statistical model'
    if sl.startswith('size and gap equation'): return 'Size and gap equation'
    if sl.startswith('pnp combination with rule-change guard'): return 'PNP combination (rule-change guard)'
    if sl.startswith('pnp combination'): return 'PNP combination'
    if sl.startswith('healthcare combination'): return 'Healthcare combination'
    if primary: return 'Main model (headline at the time)'
    return 'Other saved model'
FAM_ORDER = ['Pool simulation', 'Headline (two models combined)', 'Two-model average', 'Headline', 'Main model (headline at the time)', 'Equation model', 'Statistical model', 'Size-moved last cutoff', 'Mean of last 3', 'Size and gap equation', 'PNP combination', 'PNP combination (rule-change guard)', 'Healthcare combination', 'Experimental equal-weight blend', 'Other saved model']
def models_for(n):
    if not len(acc_all): return []
    x = acc_all[(acc_all['round'] == n) & acc_all.forecast.notna()]
    out = []
    for _, r in x.iterrows():
        prim = str(r.get('primary')) in ('True', 'true', '1')
        out.append(dict(family=family(r.source, prim), label=str(r.source).split(' (')[0].split(':')[0][:70], source=str(r.source), made_at=str(r.made_at),
                        size_used=str(r.size_used), forecast=r1(r.forecast), low=r1(r.low) if pd.notna(r.low) else None, high=r1(r.high) if pd.notna(r.high) else None,
                        margin=r1(SAVED_MARGIN.get((r.source, str(r.made_at), r.type))),
                        error=r1(r.error), in_range=(None if pd.isna(r.get('in_range')) else str(r.get('in_range')) in ('True', 'true', '1')), primary=prim,
                        conditional_scenario=(None if 'scenario' not in acc_all.columns else
                                              bool(pd.notna(r.scenario) and str(r.scenario).strip())),
                        baseline=str(r.get('baseline')) in ('True', 'true', '1')))
    prim = [m for m in out if m['family'] == 'Main model (headline at the time)']
    if len(prim) > 1:
        latest = max(prim, key=lambda m: m['made_at'])
        for m in prim:
            if m is not latest: m['family'] = 'Other saved model'; m['label'] = m['label'] + ' (earlier headline)'
    out.sort(key=lambda m: (FAM_ORDER.index(m['family']), m['made_at']))
    return out
FH = {}; SAVED_MARGIN = {}
for h in H_ALL:
    if h.get('margin') is not None: SAVED_MARGIN[(h.get('source'), str(h.get('made_at')), h.get('type'))] = h['margin']
    if isinstance(h.get('by_size'), dict): FH[(h.get('source'), str(h.get('made_at')), h.get('type'))] = h['by_size']
def at_size(by_size, z):
    """A saved forecast's cutoff at round size z: exact, interpolated on log size, or extended with the slope of its two nearest saved sizes."""
    pts = []
    for k, v in by_size.items():
        if not str(k).replace('.', '').isdigit(): continue
        f = v.get('forecast') if isinstance(v, dict) else v
        lo = v.get('low') if isinstance(v, dict) else None; hi = v.get('high') if isinstance(v, dict) else None
        if f is not None: pts.append((float(k), float(f), lo, hi))
    if not pts: return None
    pts.sort(); xs = [math.log(p[0]) for p in pts]; x = math.log(z)
    def lin(i, j, k):
        a, b = pts[i], pts[j]
        if a[k] is None or b[k] is None: return None
        return a[k] + (b[k] - a[k]) / (xs[j] - xs[i]) * (x - xs[i]) if xs[j] != xs[i] else a[k]
    for p in pts:
        if p[0] == z: return dict(value=p[1], low=p[2], high=p[3], how='exact')
    if len(pts) == 1: return None
    if x < xs[0]: i, j, how = 0, 1, 'extended'
    elif x > xs[-1]: i, j, how = len(pts) - 2, len(pts) - 1, 'extended'
    else:
        j = next(k for k in range(len(xs)) if xs[k] >= x); i, how = j - 1, 'interpolated'
    return dict(value=lin(i, j, 1), low=lin(i, j, 2), high=lin(i, j, 3), how=how)
def p80_of(tp, method):
    v = CT['types'].get(tp, {}).get('methods', {}).get(method)
    return v['p80'] if v else None
def matched(rnd):
    """The best 3-4 models for this round, each at IRCC's actual size, with its margin and miss. The rest stay in 'models' (details)."""
    z, act, tp = rnd['size'], rnd['cutoff'], rnd['type']
    out = {}
    for m in models_for(rnd['n']):
        if m['conditional_scenario'] is not False: continue
        fam = m['family']
        if fam == 'Other saved model' or fam in out: continue
        bs = FH.get((m['source'], m['made_at'], tp)) or next((v for (src, mt, ty), v in FH.items() if ty == tp and mt == m['made_at'] and str(src).startswith(m['source'].strip()[:60])), None)
        r = at_size(bs, z) if bs else None
        if r is None:
            if m['size_used'] in (str(z), 'any', str(float(z))): r = dict(value=m['forecast'], low=m['low'], high=m['high'], how='exact')
            else: continue
        marg = (r['high'] - r['low']) / 2 if r.get('low') is not None and r.get('high') is not None else None
        saved = SAVED_MARGIN.get((m['source'], m['made_at'], tp))
        if saved is not None: marg, basis = saved, 'stated before the round'
        elif fam == 'Pool simulation': marg = max(p80_of(tp, 'simulation') or 0, p80_of(tp, 'ensemble') or 0) or None; basis = 'typical miss in tests'
        elif fam == 'Statistical model': marg = p80_of(tp, 'ensemble') or marg; basis = 'typical miss in tests'
        else: basis = 'its stated range' if marg else ''
        out[fam] = dict(family=fam, value=r1(r['value']), how=r['how'], margin=r1(marg) if marg else None, margin_basis=basis, made_at=m['made_at'], label=m['label'],
                        error=r1(r['value'] - act), in_margin=(abs(r['value'] - act) <= marg) if marg else None, conditional_scenario=False)
        if m.get('baseline'): out[fam]['baseline'] = True   # the model itself warned before the round: no-change baseline, blind to the Nov 3 rules
    sim, main = out.get('Pool simulation'), out.get('Main model (headline at the time)') or out.get('Headline (two models combined)') or out.get('Equation model')
    if sim and main and 'Headline (two models combined)' not in out:
        v = (sim['value'] + main['value']) / 2; mg = max(p80_of(tp, 'avg_sim_ens') or 0, p80_of(tp, 'ensemble') or 0) or None   # never narrower than the strict test
        out['Two-model average'] = dict(family='Two-model average', value=r1(v), how='average of two models', margin=r1(mg) if mg else None,
                                        margin_basis='typical miss in tests' if mg else '', made_at=max(sim['made_at'], main['made_at']), label='average of the two models',
                                        error=r1(v - act), in_margin=(abs(v - act) <= mg) if mg else None, conditional_scenario=False)
    order = ['Pool simulation', 'Headline (two models combined)', 'Main model (headline at the time)', 'Two-model average', 'Equation model', 'Statistical model', 'Size-moved last cutoff', 'Mean of last 3']
    return [out[k] for k in order if k in out][:4]
FAM_METHOD = {'Pool simulation': 'simulation', 'Statistical model': 'ensemble', 'Two-model average': 'avg_sim_ens', 'Size-moved last cutoff': 'last_size_adj',
              'Mean of last 3': 'mean_last3', 'Lowest-nominee model': 'ev_min'}
LIVE_MISS = {}
def collect_live():
    for x in rounds:
        if x['date'] < '2026-11-03': continue
        for m in matched(x):
            LIVE_MISS.setdefault(x['type'], {}).setdefault(m['family'], []).append(abs(m['error']))
def shown_margin(tp, f):
    """the type's margin as published: the headline band's own margin when there is a forecast, so the stated margin and the band agree"""
    m = dict(MARGIN.get(tp) or {})
    top = ((f or {}).get('models') or [None])[0]
    if top and top.get('margin') is not None: m.update(p80=top['margin'], basis=top.get('basis') or m.get('basis'))
    return m
def margin_for(tp, family, stated=None):
    """Projected margin of one model: its typical miss in walk-forward tests (simulation-based ones never narrower than the strict test),
    or its own stated range, and never narrower than its typical live miss since the Nov 3 rule change. Returns (margin, basis, live misses)."""
    m = FAM_METHOD.get(family); base, basis = None, ''
    if family == 'Generated method':
        base, basis = MARGIN[tp].get('p80'), 'typical miss in tests'
    elif m:
        own = p80_of(tp, m)
        pooled = tp in SMALL_TYPES or own is None or (CT['types'].get(tp, {}).get('methods', {}).get(m, {}).get('n', 0) < 3)
        if pooled:
            own = eb80(tp, m) or (CT.get('pooled_small', {}).get(m) or {}).get('p80', own)
        # simulation-based: never narrower than the best strictly walk-forward-tested method for this type (pooled for small types)
        strict = None
        if m in ('simulation', 'avg_sim_ens'):
            meths = CT['types'].get(tp, {}).get('methods', {})
            sp = [v['p80'] for k, v in meths.items() if k in ('repeat_last', 'mean_last3', 'median_last4', 'last_size_adj', 'ensemble') and v.get('n', 0) >= 3]
            strict = min(sp) if sp and tp not in SMALL_TYPES else (eb80(tp, 'last_size_adj') or (CT.get('pooled_small', {}).get('last_size_adj') or {}).get('p80'))
        base = max([v for v in (own, strict) if v is not None], default=None); basis = 'typical miss in tests' + (' of all small categories' if pooled else '')
    if base is None and stated is not None: base, basis = stated, 'its stated range'
    live = LIVE_MISS.get(tp, {}).get(family, [])
    if live:
        lp = GM.conformal80(live)
        if base is None or lp > base: base, basis = lp, f'saved or reconstructed forecast errors since Nov 3 ({len(live)})'
    return (r1(base) if base is not None else None), basis, [r1(v) for v in live]
def our_call(rnd):
    """What we said before this round (primary forecast scored by score.py), if anything."""
    if not len(acc_log): return None
    x = acc_log[acc_log['round'] == rnd['n']]
    if not len(x) or pd.isna(x.iloc[0].get('forecast')): return None
    x = x.iloc[0]
    if 'scenario' not in acc_log.columns or (pd.notna(x.scenario) and str(x.scenario).strip()): return None
    return dict(forecast=r1(x.forecast), low=r1(x.low), high=r1(x.high), size_used=str(x.size_used), error=r1(x.error), in_range=bool(x.in_range),
                made_at=str(x.made_at), source=str(x.source), conditional_scenario=False)
def calendar_fix(e, mon):
    # keep forecast dates on an open Mon-Fri day of the right week; weeks with closed days lower the chance of a draw. The cutoffs stay
    # those of the day they were computed for, named in values_for when it is not the day shown (Dec 23 audit: the simulation's Jan 5
    # CEC value was shown as today's)
    dates = list(T[T.type == e['type']].date)
    f = e.get('forecast')
    if f and f.get('date'):
        d = IC.place_in_week(mon, dates, TODAY)
        if d and str(d) != f['date']: f['values_for'] = f.get('values_for') or f['date']; f['date'] = str(d)
    k = IC.open_share(mon, dates, TODAY)
    if k < 1:
        e['holiday_factor'] = round(k, 2)
        if e.get('s_later') is None: e['p_now'] = round(e['p_now'] * k, 3)   # an in-week chance already carries it (build_week)
def hc_week(e, mon):
    """Healthcare: the combined scenario dated in week mon (one per draw week), with its models and margin; unchanged if there is none"""
    d = [x for x in SC.get('dates', []) if monday(x) == mon]
    if not d: return
    e['forecast'] = dict(date=d[0], rows=hc_by_size(d[0]), source='combined')
    z, ms = models_at('Healthcare', e['forecast'], date_key=d[0]); e['forecast']['models_size'] = z; e['forecast']['models'] = ms
    e['margin'] = shown_margin('Healthcare', e['forecast'])
def build_week(mon, live=True):
    fri = mon + pd.Timedelta(days=4); sun = mon + pd.Timedelta(days=6)
    happened = [x for x in rounds if mon <= pd.Timestamp(x['date']) <= sun]
    for x in happened: x['ours'] = our_call(x); x['models'] = models_for(x['n']); x['matched'] = matched(x)
    call = weekcall_for(mon)
    ran = {x['type'] for x in happened}
    in_progress = mon <= TODAY <= sun
    wd = min(TODAY.weekday(), 4) if in_progress else -1
    exp = []
    if call:
        for tp, p0 in sorted(call['probs'].items(), key=lambda kv: -kv[1]):
            if tp == 'any_other_category' or tp in ran: continue
            if TODAY > fri: p_now = 0.0
            elif in_progress:   # the week's chance net of its closed days, then the share of its open days still to come
                s = later_share(tp, wd, mon); q = p0 * IC.open_share(mon, list(T[T.type == tp].date), TODAY); p_now = q * s / (1 - q + q * s)
            else: p_now = p0
            s_used = round(later_share(tp, wd, mon), 3) if in_progress and TODAY <= fri else None
            f = type_forecast(tp) if live else None
            exp.append(dict(type=tp, name=TYPES.get(tp, (tp,))[0], p_before_week=round(p0, 3), p_now=round(p_now, 3), s_later=s_used, forecast=f,
                            margin=shown_margin(tp, f), confidence=TYPES.get(tp, ('', '', '', 'low'))[3], method=TYPES.get(tp, ('', '', ''))[2]))
    for e in exp:
        if e['type'] == 'Healthcare' and live: hc_week(e, mon)
        if TODAY <= fri: calendar_fix(e, mon)
    return dict(monday=str(mon.date()), friday=str(fri.date()), grid_week=grid_week(mon), in_progress=in_progress, closed_days=IC.week_notes(mon),
                happened=happened, expected=exp, call_made_at=call['made_at'] if call else None,
                between=None if grid_week(mon) else between_weeks(mon))
collect_live()
this_mon = monday(TODAY)
cur = build_week(this_mon)
# the next draw week too (from the latest week call, which looks one draw week ahead)
nxt = None
if WC.get('week_start') and pd.Timestamp(WC['week_start']) > this_mon:
    nm = pd.Timestamp(WC['week_start'])
    nxt = dict(monday=str(nm.date()), friday=str((nm + pd.Timedelta(days=4)).date()), call_made_at=WC.get('as_of'),
               expected=[dict(type=t, name=TYPES.get(t, (t,))[0], p_before_week=round(p, 3), p_now=round(p, 3), forecast=f,
                              margin=shown_margin(t, f), confidence=TYPES.get(t, ('', '', '', 'low'))[3])
                         for t, p in sorted(WC['probs'].items(), key=lambda kv: -kv[1]) if t != 'any_other_category'
                         for f in [type_forecast(t) if t != 'Healthcare' else None]])
    for e in nxt['expected']:
        if e['type'] == 'Healthcare': hc_week(e, nm)
if nxt:
    for e in nxt['expected']:
        calendar_fix(e, nm)
    nxt['closed_days'] = IC.week_notes(nm)
def hc_timing(pw, weeks):
    """Chance the next healthcare round falls in each listed week, as one chain: the week pages' chance for the weeks they show (week call,
    in-week update, open days) and the healthcare model's own week-by-week chance for the rest; pw = its p_round_in_week (week -> chance
    the next round falls then, 'later' = none of them), weeks = {Monday: chance a round runs that week}. Dec 23 audit: the forecasts
    table showed 10.3% for this week (a flat x0.4) where the week page showed 11.8%."""
    keys = [k for k in pw if k != 'later']; out, surv, surv_m = {}, 1.0, 1.0
    for k in keys:
        h = weeks.get(str(monday(k).date()))
        if h is None: h = pw[k] / surv_m if surv_m > 1e-9 else 0.0   # the model's chance that week, given none before it
        surv_m -= pw[k]; h = min(max(h, 0.0), 1.0); out[k] = round(surv * h, 3); surv *= 1 - h
    if keys: out['later'] = round(surv, 3)
    return out
def week_lock(wk):
    """The week's locked forecast (owner, 2026-12-29): the latest pool-snapshot lock, else the Monday lock, with when and why it was locked;
    a type saved again after the lock is marked updated, so a change is never silent (the locked version stays in the lock file)."""
    if not wk: return
    d, mon = f'{L}/locks', wk['monday']
    names = sorted(n for n in (os.listdir(d) if os.path.isdir(d) else []) if n.startswith(mon) and n.endswith('.json'))
    locks = [json.load(open(f'{d}/{n}')) for n in names]
    if not locks: return
    lk = max(locks, key=lambda x: x.get('cutoff') or x['week_start'])
    cutoff = lk.get('cutoff') or f"{lk['week_start']}T00:00"
    wk['lock'] = dict(locked_at=lk.get('locked_at', cutoff), basis=lk.get('basis', 'week_start'), snapshot_as_of=(lk.get('snapshot') or {}).get('as_of'))
    for e in wk.get('expected', []):
        later = [h['made_at'] for h in H_ALL if h.get('type') == e['type'] and h['made_at'] > cutoff and (h.get('primary') or '(site headline)' in str(h.get('source', '')))]
        if later: e['updated_after_lock'] = max(later)
week_lock(cur); week_lock(nxt)
HC_WEEKS = {wk['monday']: e['p_now'] for wk in (cur, nxt) if wk for e in wk['expected'] if e['type'] == 'Healthcare'}
dump('week.json', dict(made_at=NOW, today=str(TODAY.date()), this_week=cur, next_week=nxt,
                       note='IRCC does not announce round dates in advance. Rounds listed under "Happened" are confirmed by IRCC. Everything else is a forecast.'))

# ---------------- forecasts page ----------------
fc = {}
for tp in TYPES:
    sub = T[T.type == tp]
    if not len(sub) and tp != 'Researchers': continue
    lastr = sub.iloc[-1] if len(sub) else None
    nx = type_forecast(tp) if TYPES[tp][3] not in ('none',) else None
    fc[tp] = dict(name=TYPES[tp][0], kind=TYPES[tp][1], method=TYPES[tp][2], confidence=TYPES[tp][3], margin=shown_margin(tp, nx), method_id=TYPES[tp][4],
                  tests=CT['types'].get(tp),
                  last=dict(n=int(lastr['round']), date=str(lastr.date.date()), size=int(lastr.itas), cutoff=int(lastr.crs)) if lastr is not None else None,
                  rounds_2026=int(((T.type == tp) & (T.date >= '2026-01-01')).sum()), p_next_draw_week=WC.get('probs', {}).get(tp),
                  next=nx,
                  history=[dict(date=str(r.date.date()), size=int(r.itas), cutoff=int(r.crs)) for _, r in sub[sub.date >= '2024-01-01'].iterrows()])
def tests_note(tp):
    """Says when the methods built on the statistical ensemble have no walk-forward round since the Nov 3 2026 rule change although this
    type has had rounds since (bt25 ends before it): their test margins then rest on earlier rounds only. None otherwise."""
    rows = CT['types'].get(tp, {}).get('rows', []); rs = str(CFG.get('rescore_date', '2026-11-03'))
    has = lambda r, m: isinstance(r.get(m), (int, float))
    if not any(r['date'] >= rs for r in rows): return None
    stale = [m for m in ('ensemble', 'avg_sim_ens') if any(has(r, m) for r in rows) and not any(has(r, m) and r['date'] >= rs for r in rows)]
    if not stale: return None
    last = max(r['round'] for r in rows if any(has(r, m) for m in stale))
    return (f"No round since the Nov 3, 2026 rule change is in the backtests of the statistical ensemble"
            f"{' or of the average built on it' if 'avg_sim_ens' in stale else ''} (they end at round #{last}), so those tested margins rest on "
            f"earlier rounds only.")
for tp in fc: fc[tp]['tests_note'] = tests_note(tp)
_pair = CT['types'].get('Healthcare', {}).get('methods', {}).get('avg_sim_eq')
if 'Healthcare' in fc and _pair:   # the comparison table's simulation + ensemble row is not the published pair: say which is, and its test
    fc['Healthcare']['method_id'] = 'avg_sim_eq'
    fc['Healthcare']['tests_note'] = ' '.join(x for x in (fc['Healthcare']['tests_note'], f"The published healthcare forecast averages the pool simulation and the equation model; that pair missed by {_pair['mae']} points on average on the {_pair['n']} rounds where both have walk-forward calls (not in this table, which needs every method).") if x)
hc = dict(
    as_of=H.get('as_of'), last=H.get('last_healthcare'), days_since_last=H.get('days_since_last_healthcare'),
    size_probs=H.get('size_probs'), by_week=[dict(date=d, **SC['final'][d], main_date=SC['main'][d].get('main_date'), pcf=SC.get('pcf', {}).get(d),
                                                 main=SC['main'][d], A=SC['A_F'][d], B=SC['B_F'][d], worst=SC['corner_worst'][d], best=SC['corner_best'][d])
                                            for d in SC.get('dates', [])],
    p_round_in_week=hc_timing(H.get('next_healthcare_round', {}).get('p_round_in_week') or {}, HC_WEEKS),
    level_model=H.get('level_model'), kappa=H.get('rule_effect_scale_kappa'), by_size_main=H.get('by_size'),
    tie_lags_days=CFG.get('hc_tiebreak_lag_days'),   # days from each past healthcare round back to its tie-break time (IRCC feed)
    combined_made_at=SC.get('made_at'))
dump('forecasts.json', dict(made_at=NOW, generated_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                            types=fc, healthcare=hc, week_call=WC, pooled_small=CT.get('pooled_small')))

# ---------------- scorecard ----------------
def bt_summary(g):
    e = g.err.dropna()
    return dict(n=int(len(e)), mae=r1(e.abs().mean()) if len(e) else None, within5=round(float((e.abs() <= 5).mean()), 2) if len(e) else None,
                bias=r1(e.mean()) if len(e) else None, p80=r1(np.percentile(e.abs(), 80)) if len(e) else None)
btsum = {str(y): {t: bt_summary(g) for t, g in bt[bt.year == y].groupby('type')} for y in sorted(bt.year.unique())}
live_rows = []
if len(acc_log):
    for _, x in acc_log.iterrows():
        live_rows.append({k: (None if (isinstance(v, float) and math.isnan(v)) else v) for k, v in x.to_dict().items()})
wcl = pd.read_csv(f'{L}/weekcall_log.csv').to_dict('records') if os.path.exists(f'{L}/weekcall_log.csv') else []
bt_rows = [dict(n=int(r['round']), date=str(r.date.date()), type=r.type, size=int(r.itas), actual=int(r.actual), forecast=r1(r.withdata), error=r1(r.err))
           for _, r in bt.iterrows() if pd.notna(r.withdata)]
RB = {x['n']: x for x in rounds}
dump('scorecard.json', dict(made_at=NOW, live=live_rows, matched_by_round={str(int(n)): matched(RB[int(n)]) for n in sorted(set(acc_all['round'])) if int(n) in RB} if len(acc_all) else {}, models_by_round={str(int(n)): models_for(int(n)) for n in sorted(set(acc_all['round'])) } if len(acc_all) else {}, backtest_summary=btsum, backtest=bt_rows, weekcalls=wcl, calibration=CAL,
                            notes=['Live calls are scored only against forecasts published before the round.',
                                   'Backtests are retrospective, not records of live calls. Historical publication times and some input vintages have not been independently verified.']))

# ---------------- look-back (wayback) ----------------
weeks = {}
for x in rounds:
    d = pd.Timestamp(x['date'])
    if d < pd.Timestamp('2025-01-01'): continue
    mon = monday(d)
    if mon + pd.Timedelta(days=6) < TODAY:
        weeks.setdefault(str(mon.date()), []).append(x['n'])
for h in H_ALL:
    if h.get('type') != 'weekcall' or not h.get('week_start'): continue
    mon = pd.Timestamp(h['week_start'])
    if mon.weekday() == 0 and mon + pd.Timedelta(days=6) < TODAY and pd.Timestamp(h['made_at']) < mon:
        weeks.setdefault(str(mon.date()), [])
bt_by_round = {r['n']: r for r in bt_rows}
live_by_round = {int(r['round']): r for r in live_rows if r.get('forecast') is not None}
wb = []
for mon, ns in sorted(weeks.items()):
    items = []
    for n in ns:
        x = next(r for r in rounds if r['n'] == n)
        it = dict(n=n, date=x['date'], type=x['type'], size=x['size'], cutoff=x['cutoff'],
                  models=models_for(n), matched=matched(x), ours=our_call(x))
        if n in live_by_round:
            lr = live_by_round[n]; it['live'] = dict(forecast=lr['forecast'], low=lr.get('low'), high=lr.get('high'), made_at=lr.get('made_at'), error=lr.get('error'), size_used=lr.get('size_used'))
        if n in bt_by_round: it['backtest'] = dict(forecast=bt_by_round[n]['forecast'], error=bt_by_round[n]['error'])
        items.append(it)
    call = weekcall_for(pd.Timestamp(mon))
    wb.append(dict(monday=mon, rounds=items, week_call=dict(made_at=call['made_at'], probs=call['probs']) if call else None))
# forecasts logged for weeks still to come or in progress are part of the archive too (pre-registered)
logged = [dict(made_at=h['made_at'], type=h['type'], source=h.get('source'), primary=bool(h.get('primary')),
               by_size={k: (v.get('forecast') if isinstance(v, dict) else v) for k, v in (h.get('by_size') or {}).items()} if isinstance(h.get('by_size'), dict) else None,
               expected_date=h.get('expected_date'), probs=h.get('probs'), week_start=h.get('week_start')) for h in H_ALL]
dump('wayback.json', dict(made_at=NOW, weeks=wb, logged=logged))

# ---------------- pool ----------------
lastpool = pool_rounds[-1]
series = [dict(date=x['asof'] or x['date'], total=x['pool_total'], **{b: x['pool'][b] for _, b in BANDS}) for x in pool_rounds if x['date'] >= '2023-01-01']
dedup = {}
for s in series: dedup[s['date']] = s
snapshot = select_live_pool_snapshot(f'{PIPE}/pool_observations.json', f'{W}/ee_model/data/ircc_rounds.csv',
                                     require_round_order=False)
if snapshot and pd.Timestamp(snapshot['observed_at']).tz_convert('America/Toronto').date() <= TODAY.date():
    values = dict(zip(SNAPSHOT_FIELDS, snapshot['counts']))
    bands = {name: values[field] for field, name in BANDS}
    lastpool = dict(asof=snapshot['as_of'], n=None, pool=bands, pool_total=sum(snapshot['counts']))
    dedup[snapshot['as_of']] = dict(date=snapshot['as_of'], total=lastpool['pool_total'], **bands)
FIT = jload(f'{PIPE}/pool_fit_latest.json', None)
if FIT:   # the replay uses each table at the first round that carries it; the page names IRCC's own snapshot (as-of) date
    ASOF = {x['date']: x['asof'] for x in pool_rounds if x.get('asof')}
    for r in FIT.get('rows', []): r['asof'] = ASOF.get(r['date'], r['date'])
try:   # does each published cutoff fit the simulated pool it came from? (diagnostic only; reads what was published above)
    import coherence as COH
    COHERENCE = COH.check(fc, SC, STAND, SB) if SC.get('final') else None
except Exception as error:
    print(f'Skipping the coherence check: {error}', file=sys.stderr); COHERENCE = None
if FIT is not None and COHERENCE: FIT['coherence'] = COHERENCE
dump('pool.json', dict(latest=dict(asof=lastpool.get('asof'), round=lastpool['n'], bands=lastpool['pool'], total=lastpool['pool_total']),
                       bands=[b for _, b in BANDS], series=[dedup[day] for day in sorted(dedup)], fit=FIT))

# ---------------- machine (self-learning state) ----------------
state = machine_state
changelog = [json.loads(l) for l in open(f'{PIPE}/changelog.jsonl')] if os.path.exists(f'{PIPE}/changelog.jsonl') else []
changelog = [{**c, 'direction': c.get('direction', 'neutral')} for c in changelog]
kap = H.get('rule_effect_scale_kappa', {})
INV = jload(f'{PIPE}/innovate.json', {}); SR = jload(f'{PIPE}/self_review.json', {})
dump('machine.json', dict(made_at=NOW, state=state, innovate=INV, self_review=SR, changelog=sorted(changelog, key=lambda c: c.get('at', ''), reverse=True),
     learned=dict(kappa=kap.get('mean'), kappa_sd=kap.get('sd'), cec_learning=kap.get('cec_learning'), calibration=CAL,
                  hc_level_model=H.get('level_model'), weights=state.get('weights'), sandbox_bias_correction=1, hc_bias=CFG.get('hc_bias'),
                  p_cec_before_hc=CFG.get('p_cec_before_hc'), standing=STAND)))

# ---------------- reference lists for the calculator ----------------
for f in ('categories_2026.json', 'highwage_2026.json', 'noc_2021.json'):
    if os.path.exists(f'{PIPE}/{f}'): json.dump(json.load(open(f'{PIPE}/{f}')), open(f'{OUT}/{f}', 'w'), separators=(',', ':'))
status = state.get('status', 'ok')
dump('meta.json', dict(updated=NOW, today=str(TODAY.date()), last_round=dict(n=last['n'], date=last['date'], type=last['type'], size=last['size'], cutoff=last['cutoff']),
                       pool_asof=lastpool.get('asof'), status=status, review=state.get('review', []), last_check=state.get('last_check', NOW),
                       fetch_failures=int(state.get('fetch_failures', 0)), feed_fail_since=state.get('feed_fail_since'), last_feed_ok=state.get('last_feed_ok')))
output_files = sorted(glob.glob(f'{OUT}/*.json'))
if '--week-only' in sys.argv:
    output_files = [path for path in output_files if os.path.basename(path) in ('week.json', 'wayback.json', 'scorecard.json')]
elif '--rounds-only' in sys.argv:   # the quick round job (quick_round.py): the new round and its score, before the long run re-forecasts
    output_files = [path for path in output_files if os.path.basename(path) in ('rounds.json', 'scorecard.json', 'meta.json')]
for path in output_files:
    with open(path, encoding='utf-8') as handle:
        json.load(handle)
destination = f'{SITE}/data'
os.makedirs(destination, exist_ok=True)
for path in output_files:
    os.replace(path, f'{destination}/{os.path.basename(path)}')
stage.cleanup()
print('export ok:', destination, '| week', cur['monday'], 'happened', [x['type'] for x in cur['happened']], 'expected', [(e['type'], e['p_now']) for e in cur['expected'][:6]])
