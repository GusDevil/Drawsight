"""Walk-forward test of the week-ahead calls: on each Monday of 2026, which round types run this week?
Uses only rounds before that Monday (2025 + earlier 2026)."""
import numpy as np, pandas as pd, json

D = pd.read_csv("draws_all.csv", parse_dates=["date"])
D["week"] = D.date - pd.to_timedelta(D.date.dt.weekday, unit="D")
TYPES = ["PNP", "CEC", "French", "Healthcare", "Trades", "Education", "Physicians", "SeniorManagers", "Transport", "Military"]
weeks_all = pd.date_range("2025-01-06", "2026-10-26", freq="W-MON")
draw_weeks = set(D.week)

def p_draw_week(monday):
    past = [w for w in weeks_all if w < monday]
    stats = {}
    last_dw = None
    for w in past:
        if last_dw is not None:
            k = min((w - last_dw).days // 7, 3)
            a, b = stats.get(k, (0, 0)); stats[k] = (a + (w in draw_weeks), b + 1)
        if w in draw_weeks: last_dw = w
    k = min((monday - last_dw).days // 7, 3)
    a, b = stats.get(k, (0, 0))
    return (a + 1) / (b + 2), k

def p_freq(monday, t, n=10):
    """Share of the last n draw weeks that had this type (Laplace-smoothed)."""
    hist = D[D.date < monday]
    dws = sorted(set(hist.week))[-n:]
    hit = sum(((hist.week == w) & (hist.type == t)).any() for w in dws)
    return (hit + 1) / (len(dws) + 2)

def p_type_given_draw(monday, t):
    hist = D[D.date < monday]
    dws = sorted(set(hist.week))[-20:]
    if t in ("PNP", "CEC"):
        hit = sum(((hist.week == w) & (hist.type == t)).any() for w in dws)
        return (hit + 1) / (len(dws) + 2)
    h = hist[hist.type == t]
    if len(h) == 0: return 0.0
    s = (monday - h.date.iloc[-1]).days
    # gaps in days between consecutive rounds of this type (weeks are what matter)
    gaps = h.date.diff().dt.days.dropna().values
    if len(gaps) == 0: return 0.15        # drawn once before: no rhythm yet
    at_risk = gaps[gaps >= s - 3]
    if len(at_risk) == 0: return 0.5      # longer than any past gap: overdue, coin flip
    return float(np.mean(at_risk <= s + 6))

rows = []
for monday in pd.date_range("2026-01-05", "2026-10-26", freq="W-MON"):
    pdw, k = p_draw_week(monday)
    probs = {t: pdw * p_type_given_draw(monday, t) for t in TYPES}
    probs_f = {t: pdw * p_freq(monday, t) for t in TYPES}
    actual = sorted(set(D[(D.week == monday)].type))
    rows.append(dict(week=monday.strftime("%Y-%m-%d"), p_draw_week=round(pdw, 2), weeks_since=k,
                     probs={t: round(float(v), 2) for t, v in probs.items() if v >= 0.05},
                     probs_f={t: round(float(v), 2) for t, v in probs_f.items() if v >= 0.05}, actual=actual))

# scoring
def scoreit(key):
    score = {t: dict(hit=0, miss=0, false=0, brier=0.0, n_actual=0) for t in TYPES}
    for r in rows:
        for t in TYPES:
            p = r[key].get(t, 0.0); y = t in r["actual"]; call = p >= 0.5
            sc = score[t]; sc["n_actual"] += int(y)
            sc["hit"] += int(call and y); sc["miss"] += int((not call) and y); sc["false"] += int(call and not y)
            sc["brier"] = round(sc["brier"] + (p - y) ** 2, 3)
    return score
S1, S2 = scoreit("probs"), scoreit("probs_f")
wk_draw = [r for r in rows if r["actual"]]
dw_hit = sum(r["p_draw_week"] >= 0.5 for r in wk_draw); dw_false = sum(r["p_draw_week"] >= 0.5 for r in rows if not r["actual"])
print("draw weeks", len(wk_draw), "of", len(rows), "called", dw_hit, "false alarms", dw_false)
for t in TYPES: print(f"{t:15s} rhythm {S1[t]}  | frequency {S2[t]}")
json.dump(dict(rows=rows, rhythm=S1, freq=S2, draw_weeks=len(wk_draw), weeks=len(rows), dw_hit=dw_hit, dw_false=dw_false), open("cal_rows.json", "w"), indent=1)
