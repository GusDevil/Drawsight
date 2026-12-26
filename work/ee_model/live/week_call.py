"""Which round types will run in the next Express Entry draw week? Usage: python3 week_call.py [as_of YYYY-MM-DD] [--nolog] [--backtest]

Model (per round type, IRCC rounds since Jan 2025, draw weeks only):
  P(type runs in a draw week) = smoothed share of past draw weeks in which it ran, given how many draw weeks have passed since it last
  ran (buckets 1, 2, 3-4, 5-8, 9+), shrunk toward the type's overall rate (prior strength A). 2026 weeks count double (recent practice).
  "any_other_category" = a category not in the list runs (e.g. Agriculture, a new 2027 category).
Next draw week = next Monday on the 14-day grid (config draw_grid_anchor) after as_of.
Writes live/weekcall_latest.json and logs {"type": "weekcall", "week_start", "probs"} to forecast_history.jsonl (scored by score.py)."""
import sys, os, json, numpy as np, pandas as pd
B = os.environ.get("EE_BASE", "/home/claude"); L = f"{B}/ee_model/live"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
asof = pd.Timestamp(args[0]) if args else pd.Timestamp.today().normalize()
CFG = json.load(open(f"{L}/config.json"))
T = pd.read_csv(f"{B}/ee_model/data/ircc_rounds.csv", parse_dates=["date"]).sort_values(["date", "round"])
T = T[T.date <= asof]   # a past-dated run sees only rounds published by its as-of date
TYPES = ["PNP", "CEC", "French", "Healthcare", "Physicians", "STEM", "Trades", "Education", "SeniorManagers", "Transport", "Military",
         "Researchers"]   # every category the site forecasts (Researchers: first round Dec 17 2026)
A = float(CFG.get("weekcall_prior_strength", 3.0))
BUCKETS = [(1, 1), (2, 2), (3, 4), (5, 8), (9, 999)]
def bucket(k): return next(i for i, (a, b) in enumerate(BUCKETS) if a <= k <= b)

def weeks_table(R):
    # from Jan 2024 (was Jan 2025): walk-forward, each week from earlier weeks only, Brier 0.0931 vs 0.1006 over 2025-26 and better
    # in each year (2025 0.0826 vs 0.0957, 2026 0.1045 vs 0.1059)
    R = R[R.date >= "2024-01-01"].copy(); R["week"] = R.date - pd.to_timedelta(R.date.dt.weekday, unit="D")
    W = R.groupby("week").type.apply(set).sort_index()
    return W
def fit_predict(W_train, extra_k=1):
    """probabilities for the draw week after the last week in W_train; extra_k = draw weeks between last training week and target"""
    weeks = list(W_train.index); probs = {}
    wt = np.array([2.0 if w.year >= 2026 else 1.0 for w in weeks])
    for t in TYPES:
        y = np.array([t in W_train[w] for w in weeks], float)
        base = (np.sum(wt * y) + 0.5) / (np.sum(wt) + 1.0)
        # k for each training week = draw weeks since t last ran before that week
        ks, last = [], None
        for i, w in enumerate(weeks):
            ks.append(999 if last is None else i - last)
            if y[i]: last = i
        ks = np.array(ks); kb = np.array([bucket(k) for k in ks])
        k_now = 999 if last is None else (len(weeks) - 1 - last) + extra_k
        b = bucket(k_now); m = kb == b
        probs[t] = float((np.sum(wt[m] * y[m]) + A * base) / (np.sum(wt[m]) + A))
    others = sum(1 for w in weeks if W_train[w] - set(TYPES))
    probs["any_other_category"] = float((others + 0.5) / (len(weeks) + 1.0))
    return probs

if "--backtest" in sys.argv:
    W = weeks_table(T); weeks = list(W.index)
    rows = []
    for i, w in enumerate(weeks):
        if w < pd.Timestamp("2026-01-01"): continue
        p = fit_predict(W.iloc[:i])
        base = {t: (sum(t in W.iloc[j] for j in range(i)) + 0.5) / (i + 1.0) for t in TYPES}
        for t in TYPES:
            y = float(t in W.iloc[i]); rows.append(dict(week=w, type=t, p=p[t], base=base[t], y=y))
    d = pd.DataFrame(rows)
    d["bs"] = (d.p - d.y) ** 2; d["bs_base"] = (d.base - d.y) ** 2; d["bs_half"] = (0.5 - d.y) ** 2
    print(f"Walk-forward over {d.week.nunique()} draw weeks of 2026 ({len(d)} type-week probabilities):")
    print(f"  model Brier {d.bs.mean():.4f} | overall-rate-only {d.bs_base.mean():.4f} | always 50% {d.bs_half.mean():.4f}")
    print(d.groupby("type")[["bs", "bs_base"]].mean().round(4).to_string())
    sys.exit(0)

anchor = pd.Timestamp(CFG.get("draw_grid_anchor", "2026-11-23"))
k = int(np.floor((asof - anchor).days / 14)) + 1
week_start = anchor + pd.Timedelta(days=14 * k)
if (week_start - asof).days > 14: week_start -= pd.Timedelta(days=14)
W = weeks_table(T[T.date < week_start])
extra = 1
probs = {t: round(v, 3) for t, v in fit_predict(W, extra).items()}
# Healthcare (iteration 3, Dec 1, 2026; bt3/iter3_timing.py): half this model + half a days-since-last hazard from a lognormal fit to
# healthcare gaps since 2023, divided by the share of weeks that are draw weeks. Walk-forward over 48 draw weeks (Jan 2025-Nov 2026):
# Brier 0.164 vs 0.169 for this model alone and 0.179 for the overall rate; log loss 0.512 vs 0.529 / 0.557. Timing stays barely predictable.
from scipy import stats as _st
_hc = T[(T.type == "Healthcare") & (T.date >= "2023-01-01") & (T.date < week_start)].date.tolist()
_g = np.diff(_hc).astype("timedelta64[D]").astype(float)
_mu, _sd = np.mean(np.log(_g)), np.std(np.log(_g), ddof=1); _d0 = (week_start - _hc[-1]).days
_F = lambda x: _st.norm.cdf((np.log(max(x, 1e-9)) - _mu) / _sd)
_past = T[(T.date < week_start) & (T.date >= week_start - pd.Timedelta(days=364))]
_dwr = min(1.0, (_past.date - pd.to_timedelta(_past.date.dt.weekday, unit="D")).nunique() / 52)
_h = float(np.clip((_F(_d0 + 7) - _F(_d0)) / max(1 - _F(_d0), 1e-6) / _dwr, 0.01, 0.95))
hc_parts = dict(week_model=probs["Healthcare"], days_since_hazard=round(_h, 3), days_since_last=_d0)
probs["Healthcare"] = round(0.5 * probs["Healthcare"] + 0.5 * _h, 3)
out = dict(as_of=str(asof.date()), week_start=str(week_start.date()), probs=probs,
           method="smoothed share of draw weeks by draw-weeks-since-last (2025-26, 2026 double weight); Healthcare = half that + half days-since-last lognormal hazard (bt3/iter3_timing.py)", healthcare_parts=hc_parts)
if "--nolog" not in sys.argv: json.dump(out, open(f"{L}/weekcall_latest.json", "w"), indent=1)   # Dec 2 review: --nolog used to overwrite this
if "--nolog" not in sys.argv:
    rec = dict(made_at=pd.Timestamp.now().strftime("%Y-%m-%dT%H:%M") if not args else str(asof.date()), source="week_call", type="weekcall", week_start=out["week_start"],
               expected_date=out["week_start"], probs=probs)
    open(f"{L}/forecast_history.jsonl", "a").write(json.dumps(rec) + "\n")
print(json.dumps(out, indent=1))
