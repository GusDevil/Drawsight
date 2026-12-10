"""Iteration 3 (Dec 1, 2026): will healthcare run in a given draw week?  Walk-forward over every draw week (a week with any
IRCC round) from Jan 2025 to Nov 2026; each week predicted from earlier data only. Score: Brier (lower is better) and log loss.
Rule fixed in advance: replace the current week-call number only if a candidate beats it on BOTH scores."""
import json, subprocess, numpy as np, pandas as pd
from scipy import stats
R = pd.read_csv("/home/claude/ee_model/data/ircc_rounds.csv", parse_dates=["date"]).sort_values(["date", "round"])
R["week"] = R.date - pd.to_timedelta(R.date.dt.weekday, unit="D")
W = R[R.date >= "2023-01-01"].groupby("week").type.apply(set).sort_index()
HC = R[(R.type == "Healthcare") & (R.date >= "2023-01-01")].date.tolist()
exec(open("/home/claude/ee_model/live/week_call.py").read().split('if "--backtest" in sys.argv:')[0].replace("asof = pd.Timestamp(args[0]) if args else pd.Timestamp.today().normalize()", "asof = pd.Timestamp.today().normalize()"), globals())
def current(w):
    Wt = weeks_table(R[R.date < w]); return fit_predict(Wt)["Healthcare"]
def base_rate(w):
    past = W[(W.index < w) & (W.index >= pd.Timestamp("2025-01-01"))]
    return (sum("Healthcare" in s for s in past) + 0.5) / (len(past) + 1)
def gaps_before(w):
    d = [x for x in HC if x < w]; return np.diff(d).astype("timedelta64[D]").astype(float) if len(d) > 1 else np.array([]), (d[-1] if d else None)
def draw_week_rate(w):
    past = R[(R.date < w) & (R.date >= w - pd.Timedelta(days=364))]; return min(1.0, past.week.nunique() / 52)
def lognormal_hazard(w):
    g, last = gaps_before(w)
    if len(g) < 4 or last is None: return base_rate(w)
    mu, sd = np.mean(np.log(g)), np.std(np.log(g), ddof=1)
    d0 = (w - last).days; F = lambda x: stats.norm.cdf((np.log(max(x, 1e-9)) - mu) / sd)
    h = (F(d0 + 7) - F(d0)) / max(1 - F(d0), 1e-6)
    return float(np.clip(h / draw_week_rate(w), 0.01, 0.95))
def empirical_hazard(w, smooth=1.0):
    g, last = gaps_before(w)
    if last is None: return base_rate(w)
    d0 = (w - last).days; at_risk = np.sum(g >= d0); ev = np.sum((g >= d0) & (g < d0 + 7))
    h = (ev + smooth * base_rate(w) * 0.5) / (at_risk + smooth)
    return float(np.clip(h / draw_week_rate(w), 0.01, 0.95))
def blend(w): return 0.5 * current(w) + 0.5 * lognormal_hazard(w)
MODELS = {"current week-call model": current, "overall rate only": base_rate, "days since last healthcare round (lognormal gaps)": lognormal_hazard,
          "days since last (empirical gaps, smoothed)": empirical_hazard, "half current + half lognormal": blend}
TODAY = pd.Timestamp.today().normalize()
weeks = [w for w in W.index if pd.Timestamp("2025-01-01") <= w < TODAY - pd.Timedelta(days=4)]   # every completed draw week to date
rows = []
for w in weeks:
    y = float("Healthcare" in W[w]); r = dict(week=str(w.date()), y=y)
    for nm, f in MODELS.items(): r[nm] = f(w)
    rows.append(r)
D = pd.DataFrame(rows); out = {}
for nm in MODELS:
    p = D[nm].clip(0.01, 0.99); bs = np.mean((p - D.y) ** 2); ll = -np.mean(D.y * np.log(p) + (1 - D.y) * np.log(1 - p))
    out[nm] = dict(brier=float(bs), logloss=float(ll))
    print(f"{nm:52s} Brier {bs:.4f} | log loss {ll:.4f} | mean prob in healthcare weeks {D[D.y == 1][nm].mean():.2f}, other weeks {D[D.y == 0][nm].mean():.2f}")
print("draw weeks:", len(D), "healthcare weeks:", int(D.y.sum()))
nxt = TODAY + pd.Timedelta(days=(7 - TODAY.weekday()) % 7 or 7)
while ((nxt - pd.Timestamp("2026-11-23")).days // 7) % 2: nxt += pd.Timedelta(days=7)   # next draw-week Monday (14-day grid)
print(f"\nweek of {nxt.date()}:", {nm: round(f(nxt), 3) for nm, f in MODELS.items()})
g, last = gaps_before(nxt); print("healthcare gaps since 2023 (days):", g.astype(int).tolist(), "| days since last on Dec 7:", (nxt - last).days)
json.dump(out, open("/home/claude/bt3/iter3_timing.json", "w"), indent=1); D.to_csv("/home/claude/bt3/iter3_rows.csv", index=False)
