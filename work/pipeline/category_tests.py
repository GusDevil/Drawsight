"""Test every forecasting method on every round type, walk-forward, the same way healthcare was tested, and pick each type's method.
Candidates (each uses only rounds published before the one it forecasts, and IRCC's actual round size, like the simulation's call):
  repeat_last        last cutoff of the same type
  mean_last3         mean of the last 3 cutoffs of the same type
  median_last4       median of the last 4
  last_size_adj      last cutoff, moved for the size difference with healthcare's measured size effect (-15.7 points per doubling x ln2)
  ensemble           the validated statistical ensemble (bt25 walk-forward files; CEC, French, PNP, healthcare only)
  simulation         the configured pool simulation replays (softer test, see category_bt.py)
  size_gap_eq        PNP: the size and gap equation (E1, pre-registered Dec 23 2026; size_gap_eq.py), a forward-scored challenger
  combo_pnp, combo_pnp_guard, combo_hc   pre-registered combinations (combos.py, Dec 24 2026), forward-scored challengers
Reported for healthcare, not in the method choice: equation (the healthcare equation model's walk-forward calls, bt3/hc_bt.py, rounds
#379-#441) and avg_sim_eq, the average of the simulation and that equation: the pair the published healthcare headline uses; also reported, not in
the common-round choice: the combinations.
Rounds scored: Apr 13 2025 to now; simulation-based calls from SIM_FROM (Jul 1 2025: the replays start Apr 13 and their first 11 weeks
are burn-in, as in run.score_from; the site's 95% tails use the same window, Dec 23 stats audit). Rule: the method with the lowest average miss on the rounds where
every candidate has a call. Types with fewer than 3 such rounds: no choice is possible; the site says so and uses the simulation if it
exists (it models the Nov 3 rule change; the simple rules cannot), with a margin pooled across all small categories.
Writes pipeline/category_tests.json. Usage: python3 category_tests.py"""
import json, os, sys, math, numpy as np, pandas as pd
W = os.environ.get('EE_WORK', '/home/claude/work'); P = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, P)
from category_replay import load_replays, load_challengers
import generated_methods as GM
import extreme_value as EV
import size_gap_eq as SG
import combos as CB
T = pd.read_csv(f'{W}/ee_model/data/ircc_rounds.csv', parse_dates=['date']).sort_values(['date', 'round']).reset_index(drop=True)
START = pd.Timestamp('2025-04-13')
SIM_FROM = pd.Timestamp('2025-07-01')
# the replays apply IRCC's Oct 19 occupation table (received Dec 8) and occ_delta (fitted to the Nov 22 table) from Oct 19, so their calls
# from Oct 20 to Dec 7 2026 knew later data: not scored (engine audit, Dec 23)
SIM_GAP = (pd.Timestamp('2026-10-20'), pd.Timestamp('2026-12-08'))
SLOPE = CB.SLOPE         # healthcare equation's size coefficient (points per unit of ln size)
sim = {}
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
sim, excluded = load_replays(f'{W}/sandbox/data', seeds)
if all(os.path.exists(f'{W}/sandbox/data/catbt_B_s{s}.json') for s in seeds):   # score what the site publishes: the mean of setups A and B
    # shortcut: both replayed at pile share 0 while the site also averages 0.17; matters only after Nov 3 2026, add it if those rounds diverge
    sim_b, excluded_b = load_replays(f'{W}/sandbox/data', seeds, prefix='catbt_B_')
    sim = {k: [(a + b) / 2 for a, b in zip(v, sim_b[k])] for k, v in sim.items() if k in sim_b}; excluded |= excluded_b
sim = {k: float(np.mean(v)) + 1 for k, v in sim.items()}     # +1: the simulation's standing bias correction
_cfg = f'{W}/sandbox/data/config_challengers.json'
chal = load_challengers(f'{W}/sandbox/data', json.load(open(_cfg)) if os.path.exists(_cfg) else None)
# shortcut: bt3/hc_bt.json is a Dec 1 2026 walk-forward (rounds to #441); later healthcare rounds are scored live from the pre-registered
# hc_model calls instead; rebuild it (bt3/hc_bt.py, needs the model store) to extend this test
HC_EQ = {int(k): float(v) for k, v in json.load(open(f'{W}/bt3/hc_bt.json'))['production']['wf'].items()} if os.path.exists(f'{W}/bt3/hc_bt.json') else {}
ens = {}
for f in (f'{W}/bt25/bt2025_withdata.csv', f'{W}/bt25/bt2026_withdata.csv'):
    for _, r in pd.read_csv(f).iterrows():
        if pd.notna(r.withdata): ens[int(r['round'])] = float(r.withdata)
HCF = pd.read_csv(f'{W}/bt3/hc_features_pool.csv', parse_dates=['date']).sort_values('date')
HCF = HCF[HCF.ver >= 2].dropna(subset=['ln_itas', 'ln_gap', 'prev_crs', 'crs'])
def slope_before(t):  # healthcare equation's size effect fitted only on rounds before t (no look-ahead); 0 until it can be fitted
    g = HCF[HCF.date < t]
    if len(g) < 5: return 0.0
    return float(np.linalg.lstsq(np.column_stack([np.ones(len(g)), g[['ln_itas', 'ln_gap', 'prev_crs']].values]), g.crs.values, rcond=None)[0][1])
assert abs(slope_before(pd.Timestamp('2026-09-05')) - SLOPE) < 0.5, 'full-history slope should match the published one'

rows = []
for i, r in T.iterrows():
    if r.date < START: continue
    prev = T[(T.type == r.type) & (T.date < r.date)]
    c = dict(round=int(r['round']), date=str(r.date.date()), type=r.type, size=int(r.itas), actual=int(r.crs))
    if len(prev):
        c['repeat_last'] = float(prev.crs.iloc[-1])
        c['last_size_adj'] = float(prev.crs.iloc[-1] + slope_before(r.date) * math.log(r.itas / max(1, prev.itas.iloc[-1])))
    if len(prev) >= 3: c['mean_last3'] = float(prev.crs.tail(3).mean())
    if len(prev) >= 4: c['median_last4'] = float(prev.crs.tail(4).median())
    if int(r['round']) in ens: c['ensemble'] = ens[int(r['round'])]
    if r.type == 'PNP' and len(prev) >= 12: c['ev_min'] = EV.quantiles(prev.crs, prev.itas, r.itas, ps=(0.5,))[0]   # lowest-nominee model
    if r.type == 'PNP' and (v := SG.call(prev, r.itas, r.date)) is not None: c['size_gap_eq'] = v
    if int(r['round']) in sim and r.date >= SIM_FROM and not SIM_GAP[0] <= r.date < SIM_GAP[1]: c['simulation'] = sim[int(r['round'])]
    if 'simulation' in c and 'ensemble' in c: c['avg_sim_ens'] = (c['simulation'] + c['ensemble']) / 2
    if 'simulation' in c and 'last_size_adj' in c: c['avg_sim_size'] = (c['simulation'] + c['last_size_adj']) / 2
    if r.type == 'Healthcare' and int(r['round']) in HC_EQ:
        c['equation'] = HC_EQ[int(r['round'])]
        if 'simulation' in c: c['avg_sim_eq'] = (c['simulation'] + c['equation']) / 2   # the published healthcare headline pair
    if r.type == 'PNP' and (v := CB.pnp(c)) is not None:
        c['combo_pnp'] = v; c['combo_pnp_guard'] = CB.pnp(c, guard=CB.guard_active(prev.date, r.date))
    if r.type == 'Healthcare' and (v := CB.hc(c)) is not None: c['combo_hc'] = v
    for name, calls in chal.items():
        if int(r['round']) in calls: c[f'challenger:{name}'] = calls[int(r['round'])]
    rows.append(c)
R = pd.DataFrame(rows)
METHODS = ['repeat_last', 'mean_last3', 'median_last4', 'last_size_adj', 'ensemble', 'simulation', 'avg_sim_ens', 'avg_sim_size', 'ev_min', 'size_gap_eq'] + [f'challenger:{n}' for n in chal]
REPORTED = ['equation', 'avg_sim_eq', 'combo_pnp', 'combo_pnp_guard', 'combo_hc']   # scored and routable, not in the common-round choice
SMALL = ['STEM', 'Trades', 'Education', 'Transport', 'Physicians', 'SeniorManagers', 'Military', 'Agriculture']
out = dict(made_at=pd.Timestamp.now().strftime('%Y-%m-%dT%H:%M'), window_from=str(START.date()), sim_from=str(SIM_FROM.date()), types={},
           excluded_infeasible_simulation_rounds=sorted(excluded),
           note=__doc__.split('\n')[0] + ' Simulation rows requiring more eligible candidates than any seed had are excluded; this realized-size subset can be biased.')
pooled = {m: [] for m in METHODS}
for tp, g in R.groupby('type'):
    have = [m for m in METHODS + REPORTED if m in g and g[m].notna().any()]
    res = {}
    for m in have:
        e = (g[m] - g.actual).dropna()
        res[m] = dict(n=int(len(e)), mae=round(float(e.abs().mean()), 1), within5=round(float((e.abs() <= 5).mean()), 2), bias=round(float(e.mean()), 1),
                      p80=round(GM.aci80(list(e.abs())), 1), ms=round(float((e ** 2).mean()), 1))   # e is in date order
        if tp in SMALL: pooled[m] += list(e.abs())
    # common rounds: where every available method made a call (methods needing 3-4 earlier rounds are dropped if that leaves < 3 rounds)
    cand = [m for m in have if m in METHODS]
    common = g.dropna(subset=cand) if cand else g.iloc[0:0]
    while len(common) < 3 and len(cand) > 2:
        drop = max(cand, key=lambda m: g[m].isna().sum()); cand.remove(drop); common = g.dropna(subset=cand)
    cm = {m: round(float((common[m] - common.actual).abs().mean()), 1) for m in cand} if len(common) else {}
    best = min(cm, key=cm.get) if len(common) >= 3 else None
    by_year = {str(y): {m: round(float((gy[m] - gy.actual).abs().mean()), 1) for m in cand if gy[m].notna().any()} for y, gy in common.assign(y=pd.to_datetime(common.date).dt.year).groupby('y')} if len(common) else {}
    out['types'][tp] = dict(n_rounds=int(len(g)), methods=res, common_n=int(len(common)), common_mae=cm, best=best, by_year=by_year,
                            rows=[{k: (round(v, 1) if isinstance(v, float) else v) for k, v in x.items() if not (isinstance(v, float) and math.isnan(v))} for x in g.to_dict('records')])
out['pooled_small'] = {m: dict(n=len(v), mae=round(float(np.mean(v)), 1), p80=round(GM.conformal80(v), 1), ms=round(float(np.mean(np.square(v))), 1)) for m, v in pooled.items() if v}
json.dump(out, open(f'{P}/category_tests.json', 'w'), indent=1)
for tp, x in sorted(out['types'].items(), key=lambda kv: -kv[1]['n_rounds']):
    print(f"{tp:15s} rounds {x['n_rounds']:3d} common {x['common_n']:3d} best {str(x['best']):14s} " + ' '.join(f"{m}={v}" for m, v in x['common_mae'].items()))
print('pooled small categories:', out['pooled_small'])
