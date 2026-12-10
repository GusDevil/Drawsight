"""Week-ahead calls: current frequency rule vs a 'one main category slot per draw week' rule.
Both walk-forward from earlier weeks only. Dev = Jan-Jun 2026 weeks, holdout = Jul-Oct 2026 weeks."""
import numpy as np, pandas as pd, json
import importlib.util, sys
spec = importlib.util.spec_from_file_location("cal", "calendar_bt.py")
src = open("calendar_bt.py").read()
src = src[:src.index("rows = []")]
ns = {}; exec(src, ns)
D, TYPES, p_draw_week, p_freq = ns["D"], ns["TYPES"], ns["p_draw_week"], ns["p_freq"]
MAIN = ["Healthcare", "Trades", "Education"]

def due_prob(monday, t):
    h = D[(D.date < monday) & (D.type == t)]
    if len(h) < 3: return 0.05
    gaps = h.date.diff().dt.days.dropna().values[-3:]
    m = float(np.median(gaps)); s = (monday - h.date.iloc[-1]).days + 3
    return 0.5 if s >= 0.9 * m else 0.05

def slot_probs(monday):
    pdw, _ = p_draw_week(monday)
    hist = D[D.date < monday]
    pc = {t: due_prob(monday, t) for t in MAIN}
    pmain = min(0.9, sum(pc.values()))
    # French share in recent draw weeks that had no main-category round
    dws = sorted(set(hist.week))
    free = [w for w in dws if not ((hist.week == w) & hist.type.isin(MAIN)).any()][-10:]
    fF = (sum(((hist.week == w) & (hist.type == "French")).any() for w in free) + 1) / (len(free) + 2)
    out = {"PNP": pdw * p_freq(monday, "PNP"), "CEC": pdw * p_freq(monday, "CEC"), "French": pdw * fF * (1 - pmain)}
    for t in MAIN: out[t] = pdw * pc[t]
    # physicians: share of earlier healthcare weeks that also had a physicians round
    hw = sorted(set(hist[hist.type == "Healthcare"].week))
    ph = [w for w in hw if ((hist.week == w) & (hist.type == "Physicians")).any()]
    if (hist.type == "Physicians").any():
        out["Physicians"] = out["Healthcare"] * (len(ph) + 1) / (len([w for w in hw if w >= hist[hist.type == "Physicians"].week.min()]) + 2)
    else:
        out["Physicians"] = 0.0
    for t in ["SeniorManagers", "Transport", "Military"]: out[t] = pdw * p_freq(monday, t)
    return out

def freq_probs(monday):
    pdw, _ = p_draw_week(monday)
    return {t: pdw * p_freq(monday, t) for t in TYPES}

rows = []
for monday in pd.date_range("2026-01-05", "2026-10-26", freq="W-MON"):
    actual = set(D[D.week == monday].type)
    rows.append(dict(week=monday, actual=actual, freq=freq_probs(monday), slot=slot_probs(monday)))

def score(key, sub):
    res = {}
    for t in TYPES:
        hit = miss = fa = 0; br = 0.0; right = 0
        for r in sub:
            p = r[key].get(t, 0.0); y = t in r["actual"]; c = p >= 0.5
            hit += c and y; miss += (not c) and y; fa += c and (not y); br += (p - y) ** 2; right += (c == y)
        res[t] = dict(hit=hit, miss=miss, fa=fa, brier=round(br, 2), weeks_right=right, n=len(sub))
    return res
dev = [r for r in rows if r["week"] < pd.Timestamp(2026, 7, 1)]; hold = [r for r in rows if r["week"] >= pd.Timestamp(2026, 7, 1)]
summary = {}
for key in ("freq", "slot"):
    for lab, sub in (("all", rows), ("dev", dev), ("hold", hold)):
        s = score(key, sub); summary[f"{key}_{lab}"] = s
        tot_b = sum(v["brier"] for v in s.values())
        cats = ["French", "Healthcare", "Trades", "Physicians", "SeniorManagers", "Transport", "Military", "Education"]
        ch = sum(s[t]["hit"] for t in cats); cn = sum(s[t]["hit"] + s[t]["miss"] for t in cats); cf = sum(s[t]["fa"] for t in cats)
        pairs_right = sum(v["weeks_right"] for v in s.values()); pairs = sum(v["n"] for v in s.values())
        print(f"{key:5s} {lab:5s} Brier {tot_b:6.2f} | category rounds caught {ch}/{cn}, false alarms {cf} | week-type calls right {pairs_right}/{pairs} = {pairs_right/pairs:.1%}")
        if lab == "all":
            for t in ["PNP", "CEC", "French", "Healthcare", "Physicians", "Trades"]: print("     ", t, s[t])
json.dump({k: v for k, v in summary.items()}, open("cal_improve.json", "w"), indent=1, default=int)
for r in rows:
    sp = {t: round(v, 2) for t, v in r["slot"].items() if v >= 0.25}
    print(r["week"].date(), sorted(r["actual"]), sp)
