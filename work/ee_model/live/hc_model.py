"""Healthcare cutoff model (primary healthcare forecast). Usage: python3 hc_model.py [as_of YYYY-MM-DD] [--nolog]

Validated level model (IRCC healthcare rounds, 2025-Version 2 onward; nested leave-one-out MAE 3.1 incl. model selection,
strict walk-forward MAE 2.5, vs 7.0 / 5.8 for the old size+gap model):
    cutoff_nochange = a + b*ln(size) + c*ln(days since last healthcare round) + d*(previous healthcare cutoff, in no-change units)
Nov 3, 2026 rule change: cutoff = cutoff_nochange + kappa * RuleEffect(size, scenario) + noise
  RuleEffect(size, scenario): structural simulation (hc_rule_effect.json), relative to IRCC's usual practice of a CEC round in the
    healthcare week. Scenario "cec_first" = a post-Nov 3 CEC round runs before the healthcare round; "no_cec" = none does.
    If no post-Nov 3 CEC round has run yet, the two are mixed with config p_cec_before_hc.
  kappa: scale of the rule effect. Prior N(mu, sd) with sd = config kappa_prior_sd (0.30 since the Dec 2 review; was 0.15); mu = 1, or the value learn_cec.py sets after the first post-Nov 3 CEC round.
    Each post-Nov 3 healthcare round then updates kappa (Bayesian), and previous cutoffs are converted to no-change units, so the
    model never double counts or mean-reverts the rule change away.
  noise: leave-one-out residual size of the level model, inflated by config hc_selection_inflation (nested test incl. model selection), small-sample sigma uncertainty,
    times the live calibration factor from calibrate.py.
Round size: recency-weighted shares of small/mid/large among healthcare, STEM, trades and education rounds with the same launch
  status (iteration 2, Dec 1, 2026); sizes within a group from healthcare rounds since 2023. Barely predictable (see code comment).
Writes live/hc_latest.json and logs a primary "Healthcare" entry (80% ranges) to forecast_history.jsonl."""
import sys, os, json, numpy as np, pandas as pd
B = os.environ.get("EE_BASE", "/home/claude"); L = f"{B}/ee_model/live"
args = [a for a in sys.argv[1:] if not a.startswith("--")]; NOLOG = "--nolog" in sys.argv
asof = pd.Timestamp(args[0]) if args else pd.Timestamp.today().normalize()
CFG = json.load(open(f"{L}/config.json"))
RE = json.load(open(f"{L}/hc_rule_effect.json"))
CAL = json.load(open(f"{L}/calibration.json")) if os.path.exists(f"{L}/calibration.json") else {}
T = pd.read_csv(f"{B}/ee_model/data/ircc_rounds.csv", parse_dates=["date"]).sort_values(["date", "round"])
T = T[T.date <= asof]
RESCORE = pd.Timestamp(CFG.get("rescore_date", "2026-11-03"))
rng = np.random.default_rng(int(asof.strftime("%Y%m%d")))
P_CEC_FIRST = float(CFG.get("p_cec_before_hc", 0.73))
SIZES_OUT = [1000, 2500, 3000, 3500, 4000, 5000]

# ---------------- rule effect sampler
RS = sorted(int(s) for s in RE["cec_first"]); PCT = np.array(RE["percentiles"]) / 100
BYD = {pd.Timestamp(k): v for k, v in RE.get("by_date", {}).items()}   # v7b (Dec 2 19:40): effect simulated per round date
def re_table(scen, date=None):
    if date is None or not BYD: return RE[scen]
    k = min(BYD, key=lambda x: abs((x - pd.Timestamp(date)).days)); return BYD[k][scen]
def re_quant(scen, size, q, date=None):
    """interpolate the rule-effect quantile q for any size (log-size interpolation between simulated sizes); date picks the nearest simulated round date"""
    tab = re_table(scen, date)
    s = min(max(size, RS[0]), RS[-1]); i = np.searchsorted(RS, s)
    def at(z): return np.interp(q, PCT, tab[str(int(round(z)))])
    if RS[min(i, len(RS) - 1)] == s: return at(s)
    a, b = RS[i - 1], RS[i]; w = (np.log(s) - np.log(a)) / (np.log(b) - np.log(a))
    return (1 - w) * at(a) + w * at(b)
def re_median(scen, size): return float(re_quant(scen, size, 0.5))

# ---------------- healthcare rounds, version 2+ (the comparable category definition)
Hc = T[(T.type == "Healthcare") & (T.date >= "2025-05-01")].reset_index(drop=True)
allH = T[T.type == "Healthcare"].reset_index(drop=True)
def prev_of(d):
    p = allH[allH.date < d]; return p.iloc[-1]
cec_post = T[(T.type == "CEC") & (T.date >= RESCORE)]
def scenario_for(d, d_prev):
    """scenario that applied to a past healthcare round on date d"""
    return "cec_first" if ((cec_post.date >= max(d_prev, RESCORE)) & (cec_post.date <= d)).any() else "no_cec"

# ---------------- fit: pre-change rounds define the no-change level model; post-change rounds update kappa
learn = CFG.get("cec_learning") or {}
mu0, sd0 = float(learn.get("kappa_prior_mean", 1.0)), float(CFG.get("kappa_prior_sd", 0.30))   # Dec 2 review: was 0.15
rows = []
for r in Hc.itertuples():
    p = prev_of(r.date)
    rows.append(dict(date=r.date, crs=float(r.crs), itas=float(r.itas), gap=(r.date - p.date).days, prev=float(p.crs), prev_date=p.date, prev_itas=float(p.itas),
                     post=r.date >= RESCORE, prev_post=p.date >= RESCORE, scen=scenario_for(r.date, p.date) if r.date >= RESCORE else None,
                     prev_scen=scenario_for(p.date, prev_of(p.date).date) if p.date >= RESCORE else None))
R = pd.DataFrame(rows)
def design(df, prev_nc): return np.column_stack([np.ones(len(df)), np.log(df.itas), np.log(df.gap), prev_nc])
kappa_m, kappa_sd = mu0, sd0
for _ in range(8):   # fixed point: no-change units depend on kappa, kappa depends on residuals
    off = lambda size, scen: kappa_m * re_median(scen, size)
    prev_nc = np.array([r.prev - (off(r.prev_itas, r.prev_scen) if r.prev_post else 0.0) for r in R.itertuples()])
    pre = ~R.post.values
    X = design(R, prev_nc); y = R.crs.values.astype(float)
    beta = np.linalg.lstsq(X[pre], y[pre], rcond=None)[0]
    Xp, yp = X[pre], y[pre]
    loo = [yp[j] - Xp[j] @ np.linalg.lstsq(np.delete(Xp, j, 0), np.delete(yp, j), rcond=None)[0] for j in range(len(yp))]
    sigma = float(np.sqrt(np.mean(np.square(loo)))) * float(CFG.get("hc_selection_inflation", 1.26))
    prec, num = 1 / sd0 ** 2, mu0 / sd0 ** 2
    for j in np.where(R.post.values)[0]:
        m = re_median(R.scen[j], R.itas[j]); v = sigma ** 2 + ((re_quant(R.scen[j], R.itas[j], .84) - re_quant(R.scen[j], R.itas[j], .16)) / 2) ** 2
        resid = y[j] - X[j] @ beta; prec += m * m / v; num += m * resid / v
    new_m, kappa_sd = num / prec, float(np.sqrt(1 / prec))
    if abs(new_m - kappa_m) < 1e-4: kappa_m = new_m; break
    kappa_m = new_m
n_pre, n_post = int(pre.sum()), int(R.post.sum())

# ---------------- target round
last = allH.iloc[-1]
gaps_hist = allH[allH.date >= "2025-01-01"].date.diff().dt.days.dropna()
MIN_GAP, MED_GAP = int(gaps_hist.min()), float(gaps_hist.median())
anchor = pd.Timestamp(CFG.get("draw_grid_anchor", "2026-11-23"))
def grid_thursdays(after, n):
    k = int(np.floor((after - anchor).days / 14)) + 1
    return [anchor + pd.Timedelta(days=14 * (k + i) + 3) for i in range(n)]
nd = CFG.get("next_dates", {}).get("Healthcare")
target = pd.Timestamp(nd) if nd and pd.Timestamp(nd) > asof and (pd.Timestamp(nd) - last.date).days >= MIN_GAP else None
if target is None:   # first draw-week Thursday at least the median recent healthcare gap after the last healthcare round
    target = next(d for d in grid_thursdays(asof, 30) if (d - last.date).days >= MED_GAP)
gap = (target - last.date).days
GAP_RANGE = (int(gaps_hist.min()), int(allH.date.diff().dt.days.dropna().max()))   # ln(gap) is only trusted inside the observed range
last_post = last.date >= RESCORE
prev_nc_t = float(last.crs) - (kappa_m * re_median(scenario_for(last.date, prev_of(last.date).date), last.itas) if last_post else 0.0)
cec_since_last = ((cec_post.date > last.date) & (cec_post.date <= asof)).any()
p_first = 1.0 if cec_since_last else P_CEC_FIRST
# Dec 2 19:45: the chance that NO CEC round runs before a later healthcare round shrinks with each extra two weeks
# (config p_cec_pause_continue_2wk, default 0.7: the pause since Oct 15 is already the longest in the data). Was a flat p_first.
PAUSE_K = float(CFG.get("p_cec_pause_continue_2wk", 0.7))
def p_first_at(d):
    if cec_since_last: return 1.0
    extra = max(0.0, (pd.Timestamp(d) - target).days / 14.0)
    return 1.0 - (1.0 - P_CEC_FIRST) * PAUSE_K ** extra

# ---------------- round size (iteration 2, Dec 1, 2026; bt3/iter2_size.py)
# Walk-forward on the 13 healthcare rounds since Feb 2024 (average log probability of the size IRCC chose; higher is better):
#   groups / exact sizes: OLD launch-context shares -1.083 / -2.231 | uniform -1.099 / -2.197 | NEW -1.027 / -2.175
#   (recency half-life 3 rounds: -1.026 / -2.174, a tie). Small gain on few rounds: size remains IRCC's choice, barely predictable.
# NEW: group shares (small <=1500 / mid 2000-3000 / large >=3500) from healthcare, STEM, trades and education rounds since 2023
#   with the same launch status (first 2 rounds of a category version or not), each weighted 0.5^(age in years / 2), +1 prior
#   per group; exact sizes within a group from healthcare rounds since 2023 (+0.25 smoothing).
import re
def ver(n):
    m = re.search(r"Version\s*(\d)", str(n)); return int(m.group(1)) if m else 1
ALLR = pd.read_csv(f"{B}/ee_model/data/ircc_rounds.csv", parse_dates=["date"])
CR = ALLR[(ALLR.date >= "2023-01-01") & ALLR.type.isin(["Healthcare", "STEM", "Trades", "Education"]) & (ALLR.date <= asof)].copy()
CR["ver"] = CR.name.map(ver); CR["nth"] = CR.groupby(["type", "ver"]).cumcount() + 1; CR["launch"] = CR.nth <= 2
H3 = CR[CR.type == "Healthcare"].copy()
def grp(s): return "small" if s <= 1500 else "mid" if s <= 3000 else "large"
target_launch = int(CFG.get("hc_next_is_launch", 0)) == 1 or (H3.ver.iloc[-1] < int(CFG.get("hc_current_version", H3.ver.iloc[-1])))
same = CR[CR.launch == target_launch]
gw = {g: 1.0 for g in ("small", "mid", "large")}
for d_, s_ in zip(same.date, same.itas): gw[grp(s_)] += 0.5 ** (((asof - d_).days / 365.0) / 2.0)
gt = sum(gw.values())
CAND = [500, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 5000]
size_p = {}
for g in ("small", "mid", "large"):
    cands = [c for c in CAND if grp(c) == g]
    w = {c: 0.25 for c in cands}
    for s in H3[H3.itas.map(grp) == g].itas:
        dmin = min(abs(z - s) for z in cands); near_ = [z for z in cands if abs(z - s) == dmin]
        for z in near_: w[z] += 1.0 / len(near_)          # Dec 2 review: 3,750 was snapped to 3,500 only
    t = sum(w.values())
    for c in cands: size_p[c] = gw[g] / gt * w[c] / t
group_p = {g: round(gw[g] / gt, 3) for g in gw}

# ---------------- predictive simulation
cal = CAL.get("Healthcare", {}).get("hc_model", {}).get("factor", 1.0)
N = 40000
sig = sigma * cal * np.sqrt(max(n_pre - 4, 1) / rng.chisquare(max(n_pre - 4, 1), N))
kap = rng.normal(kappa_m, kappa_sd, N)
def sim(size, scen, g=None, date=None):
    g = gap if g is None else g; date = target if date is None else date
    lvl = beta @ [1, np.log(size), np.log(float(np.clip(g, *GAP_RANGE))), prev_nc_t]
    return lvl + kap * re_quant(scen, size, rng.uniform(0.005, 0.995, N), date) + rng.normal(0, 1, N) * sig, lvl
# Tie at exactly 491 (Dec 2, 2026): IRCC invites candidates at the cutoff score whose profile was submitted before the round's
# tie-break time. Reference profile: config "profile_created". Gap between round date and tie-break time
# in the 10 healthcare rounds since May 2025 (IRCC, via news reports of each round): config "hc_tiebreak_lag_days".
# P(win the tie) = share of those gaps no longer than (round date - profile date), smoothed (+0.5 / +1). Was a flat 0.5.
PROFILE = pd.Timestamp(CFG.get("profile_created"))
TIE_LAGS = np.array(CFG.get("hc_tiebreak_lag_days", []), float)
def p_tie(d):
    if not len(TIE_LAGS): return 0.5
    return float((np.sum(TIE_LAGS <= (pd.Timestamp(d) - PROFILE).days) + 0.5) / (len(TIE_LAGS) + 1))
PT = p_tie(target)
def p491(c, pt=None):
    c = np.round(c); pt = PT if pt is None else pt
    return float((c <= 490).mean() + pt * (c == 491).mean())
res = {}
for size in sorted(set(SIZES_OUT) | set(CAND)):
    a, lvl = sim(size, "cec_first"); b, _ = sim(size, "no_cec")
    mix = np.where(rng.uniform(size=N) < p_first, a, b)
    q = np.percentile(mix, [10, 25, 50, 75, 90])
    res[size] = dict(forecast=int(round(q[2])), low=int(round(q[0])), high=int(round(q[4])), p25=int(round(q[1])), p75=int(round(q[3])), p491=round(p491(mix), 3),
                     cec_first=dict(forecast=int(round(np.median(a))), p10_p90=[int(round(x)) for x in np.percentile(a, [10, 90])], p491=round(p491(a), 3)),
                     no_cec=dict(forecast=int(round(np.median(b))), p10_p90=[int(round(x)) for x in np.percentile(b, [10, 90])], p491=round(p491(b), 3)),
                     no_change_level=round(float(lvl), 1))
p491_if_hc = sum(size_p[c] * res[c]["p491"] for c in CAND)
# the same forecast for each of the next draw weeks (healthcare timing is uncertain): size-weighted median and 491 odds
by_week = {}
week_offset = asof.weekday() + 1 if asof.weekday() <= 4 else 4
for d in grid_thursdays(asof - pd.Timedelta(days=week_offset), 6):
    g = (d - last.date).days
    if g < MIN_GAP: continue
    pw, meds = 0.0, {}
    for c in CAND:
        a, _ = sim(c, "cec_first", g, d); b, _ = sim(c, "no_cec", g, d)
        mix = np.where(rng.uniform(size=N) < p_first_at(d), a, b); pw += size_p[c] * p491(mix, p_tie(d))
        if c in (2500, 3500, 4000): meds[str(c)] = int(round(np.median(mix)))
    by_week[str(d.date())] = dict(days_since_last=g, p_cec_first=round(p_first_at(d), 2), forecast_2500_3500_4000=meds, p491_if_healthcare=round(pw, 3), p_win_tie_at_491=round(p_tie(d), 2))
wk = json.load(open(f"{L}/weekcall_latest.json")) if os.path.exists(f"{L}/weekcall_latest.json") else {}
if str(wk.get("as_of", "")) > str(asof.date()): wk = {}   # a past-dated run must not use a week call made after its as-of date
p_hc_week = wk.get("probs", {}).get("Healthcare")
out = dict(as_of=str(asof.date()), target_date=str(target.date()), p_win_tie_at_491=round(PT, 2), profile_created=str(PROFILE.date()), days_since_last_healthcare=gap, last_healthcare=dict(date=str(last.date.date()), size=int(last.itas), cutoff=int(last.crs)),
           level_model=dict(coef=[round(float(x), 3) for x in beta], n_rounds_fit=n_pre, loo_rmse_inflated=round(sigma, 2), calibration_factor=round(cal, 2)),
           rule_effect_scale_kappa=dict(mean=round(float(kappa_m), 3), sd=round(float(kappa_sd), 3), post_change_healthcare_rounds_used=n_post, cec_learning=learn or None),
           p_cec_first=round(p_first, 2), size_groups=group_p, next_is_launch_round=bool(target_launch), size_probs={str(c): round(p, 3) for c, p in size_p.items()},
           by_size={str(s): res[s] for s in SIZES_OUT}, p491_if_healthcare=round(p491_if_hc, 3), by_week=by_week,
           p_healthcare_next_draw_week=p_hc_week, week_start=wk.get("week_start"),
           p491_invited_next_draw_week=None)
_nw = [k for k in by_week if wk.get("week_start") and str((pd.Timestamp(k) - pd.Timedelta(days=pd.Timestamp(k).weekday())).date()) == wk["week_start"]]
if _nw and p_hc_week is not None: out["p491_invited_next_draw_week"] = round(by_week[_nw[0]]["p491_if_healthcare"] * p_hc_week, 3)
# ---------------- the NEXT healthcare round, whenever it comes (Dec 2 review, finding 1): weight each draw week's 491 odds by the chance
# that the next healthcare round falls in it. Week 1: week_call. Later draw weeks (every other week): hazard of a lognormal fit to
# healthcare gaps since 2023 over the 14 days around the grid Thursday; weeks with closed days x the site's open-day share
# (ircc_calendar.open_share, as on the week pages; was a flat x0.4 for Dec 20 - Jan 3, Dec 23 audit). After the last listed week, the
# remainder takes the last week's odds (an upper bound).
from scipy import stats as _st
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "pipeline")); import ircc_calendar as _IC
_hcdates = list(T[T.type == "Healthcare"].date)
_hcd = T[(T.type == "Healthcare") & (T.date >= "2023-01-01")].date.values
_gg = np.diff(_hcd).astype("timedelta64[D]").astype(float); _mu, _sd = np.mean(np.log(_gg)), np.std(np.log(_gg), ddof=1)
_F = lambda x: _st.norm.cdf((np.log(max(x, 1e-9)) - _mu) / _sd)
# Dec 8 fix: match week calls to their own draw week. When as_of falls inside a draw week that has started, use the week call
# made BEFORE that week began (the scored one), not the call for the following week.
WC = {}
for _l in open(f"{L}/forecast_history.jsonl"):
    try: _r = json.loads(_l)
    except Exception: continue
    if _r.get("type") == "weekcall" and str(_r.get("made_at", ""))[:10] < _r.get("week_start", "") and str(_r.get("made_at", ""))[:10] <= str(asof.date()):
        WC[_r["week_start"]] = _r["probs"].get("Healthcare")
if wk.get("week_start") and p_hc_week is not None: WC[wk["week_start"]] = p_hc_week
surv, p_next, timing = 1.0, 0.0, {}
for k, (dk, v) in enumerate(by_week.items()):
    gd, dd = v["days_since_last"], pd.Timestamp(dk)
    mon = str((dd - pd.Timedelta(days=dd.weekday())).date())
    h = WC.get(mon) if WC.get(mon) is not None else (_F(gd + 7) - _F(gd - 7)) / max(1 - _F(gd - 7), 1e-6)
    h *= _IC.open_share(pd.Timestamp(mon), _hcdates, asof)
    h = float(np.clip(h, 0, 0.95)); pk = surv * h; timing[dk] = round(pk, 3); p_next += pk * v["p491_if_healthcare"]; surv *= 1 - h
p_next += surv * list(by_week.values())[-1]["p491_if_healthcare"]; timing["later"] = round(surv, 3)
out["next_healthcare_round"] = dict(p491_invited=round(p_next, 3), p_round_in_week=timing,
                                    note="chance a 491 is invited in the next healthcare round, whenever it comes; p491_if_healthcare assumes it runs on target_date")
if NOLOG: print("(--nolog: hc_latest.json and forecast_history.jsonl left unchanged)")
else: json.dump(out, open(f"{L}/hc_latest.json", "w"), indent=1)
if not NOLOG:
    rec = dict(made_at=pd.Timestamp.now().strftime("%Y-%m-%dT%H:%M") if not args else str(asof.date()), source="hc_model", type="Healthcare", primary=True, level=0.8,
               expected_date=out["target_date"], by_size={k: {kk: v[kk] for kk in ("forecast", "low", "high", "p25", "p75", "p491")} for k, v in out["by_size"].items()},
               size_probs=out["size_probs"], p491_if_healthcare=out["p491_if_healthcare"], p_cec_first=out["p_cec_first"], kappa=out["rule_effect_scale_kappa"],
               calibration_factor=round(cal, 3))   # calibrate.py undoes it, so the next factor is measured on the raw spread
    open(f"{L}/forecast_history.jsonl", "a").write(json.dumps(rec) + "\n")
print(json.dumps(out, indent=1))
