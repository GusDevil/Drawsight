"""Score every round not yet scored against forecasts made BEFORE it (forecast_history.jsonl).
Usage: python3 score.py [--skip-weekcalls]

Which forecast counts (the "primary" one, written to accuracy_log.csv):
  1. the latest entry for that type marked "primary": true, made before the round; otherwise
  2. the latest non-baseline entry for that type.
Every other source is scored too (latest entry per source) and written to accuracy_all.csv, so models can be compared.

Accepted forecast formats inside "by_size" (all old formats still work):
  {"forecast": x, "low": a, "high": b}           low/high = stated range (level in entry["level"], default 0.9)
  {"forecast": x, "p10_p90": [a, b], ...}         80% range
  x                                               point only
Scenario entries ("cec_first"/"no_cec" instead of "by_size", healthcare only): the scenario that actually happened is scored
(cec_first = a post-Nov 3 CEC round ran after the forecast was made and before the healthcare round).
Healthcare entries with "p491" (before Dec 23 2026) are also scored as a probability (Brier) for "a CRS of 491 was invited" (cutoff
<= 490; 491 = half). Entries with a whole-point cutoff distribution ("pmf", from Dec 23) are scored with the ranked probability score
(CRPS for whole points: it covers every score's chance at once, and for a point forecast it equals the absolute miss, so it reads like
the MAE) and the log score of the actual cutoff; written to cutoff_dist_log.csv.
Week calls in the standard format (type "weekcall", "week_start", "probs") are scored with a Brier score once the week is over.
Only score weekly outcomes after checking the direct official feed; use --skip-weekcalls otherwise.
"""
import datetime, json, os, sys
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
B = os.environ.get("EE_BASE", "/home/claude"); L = f"{B}/ee_model/live"
T = pd.read_csv(f"{B}/ee_model/data/ircc_rounds.csv", parse_dates=["date"]).sort_values(["date", "round"])
H = [json.loads(l) for l in open(f"{L}/forecast_history.jsonl") if l.strip()]
CFG = json.load(open(f"{L}/config.json"))
st = json.load(open(f"{L}/state.json"))
RESCORE = pd.Timestamp(CFG.get("rescore_date", "2026-11-03"))
LOG, ALL, PLOG, WLOG = (f"{L}/{f}" for f in ("accuracy_log.csv", "accuracy_all.csv", "p491_log.csv", "weekcall_log.csv"))
DLOG = f"{L}/cutoff_dist_log.csv"
def crps(pmf, actual):
    """ranked probability score of a whole-point cutoff distribution {score: p} for the actual cutoff (points)"""
    ks = sorted(int(k) for k in pmf); lo, hi = min(ks[0], actual) - 1, max(ks[-1], actual) + 1
    F = np.cumsum([pmf.get(str(k), 0.0) for k in range(lo, hi + 1)]); O = np.arange(lo, hi + 1) >= actual
    return float(((F - O) ** 2).sum())
assert abs(crps({"500": 1.0}, 497) - 3) < 1e-9 and abs(crps({"490": 0.5, "492": 0.5}, 491) - 0.5) < 1e-9   # point forecast = |miss|
def read(p): return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()

def made(h): return pd.Timestamp(h["made_at"])
def week_has_ended(end, now):
    return now.astimezone(ZoneInfo("America/Toronto")).date() > end.date()
def norm(v, level):
    """-> dict(forecast, low, high, level, p491) from any accepted format"""
    if not isinstance(v, dict): return dict(forecast=float(v), low=np.nan, high=np.nan, level=np.nan, p491=np.nan)
    f = float(v["forecast"])
    if "low" in v and "high" in v: lo, hi, lv = float(v["low"]), float(v["high"]), level
    elif "p10_p90" in v: lo, hi, lv = float(v["p10_p90"][0]), float(v["p10_p90"][1]), 0.8
    else: lo, hi, lv = np.nan, np.nan, np.nan
    return dict(forecast=f, low=lo, high=hi, level=lv, p491=float(v.get("p491", np.nan)), pmf=v.get("pmf"))
def table_for(h, rnd):
    """the by-size table this entry offers for round rnd (resolves scenario entries)"""
    if "by_size" in h and isinstance(h["by_size"], dict) and h["by_size"]: return h["by_size"], ""
    if "cec_first" in h and "no_cec" in h:
        cec_ran = ((T.type == "CEC") & (T.date >= max(made(h).normalize(), RESCORE)) & (T.date <= rnd.date)).any()
        return (h["cec_first"], "cec_first") if cec_ran else (h["no_cec"], "no_cec")
    return None, ""
def value(h, rnd):
    tab, scen = table_for(h, rnd)
    if not tab: return None
    keys = list(tab); k = "any" if "any" in keys else min(keys, key=lambda x: abs(float(x) - rnd.itas))
    out = norm(tab[k], float(h.get("level", 0.9))); out["size_used"] = k; out["scenario"] = scen
    return out
def candidates(t, d):
    return [h for h in H if h["type"] == t and made(h) < d and value(h, ROUND) is not None]
rows, allrows, prows, drows = [], [], [], []
for ROUND in T[T["round"] > st["last_scored_round"]].itertuples():
    r = ROUND
    row = dict(round=int(r.round), date=str(r.date.date()), type=r.type, size=int(r.itas), actual=int(r.crs))
    C = candidates(r.type, r.date)
    prim = [h for h in C if h.get("primary")] or [h for h in C if not h.get("baseline_only", False) and not h.get("display_only", False)]
    if prim:
        h = max(prim, key=made); v = value(h, r); e = v["forecast"] - r.crs
        row.update(forecast=v["forecast"], low=v["low"], high=v["high"], size_used=v["size_used"], error=round(e, 1), within5=bool(abs(e) <= 5),
                   in_range=bool(v["low"] <= r.crs <= v["high"]) if not np.isnan(v["low"]) else None, source=h["source"][:80], made_at=h["made_at"], scenario=v["scenario"])
    base = [h for h in C if h.get("baseline_only", False)]
    if base:
        h = max(base, key=made); v = value(h, r); row.update(baseline_forecast=v["forecast"], baseline_error=round(v["forecast"] - r.crs, 1))
    latest = {}
    for h in C: latest[h["source"][:80]] = max(h, latest.get(h["source"][:80], h), key=made)
    for src, h in latest.items():
        v = value(h, r); e = v["forecast"] - r.crs
        allrows.append(dict(round=int(r.round), date=str(r.date.date()), type=r.type, size=int(r.itas), actual=int(r.crs), source=src, made_at=h["made_at"],
                            primary=bool(h.get("primary", False)), baseline=bool(h.get("baseline_only", False)), size_used=v["size_used"], scenario=v["scenario"],
                            forecast=v["forecast"], low=v["low"], high=v["high"], level=v["level"], error=round(e, 1), cal=float(h.get("calibration_factor", 1.0)),
                            in_range=bool(v["low"] <= r.crs <= v["high"]) if not np.isnan(v["low"]) else None))
        if r.type == "Healthcare" and not np.isnan(v["p491"]):
            outcome = 1.0 if r.crs <= 490 else 0.5 if r.crs == 491 else 0.0
            prows.append(dict(round=int(r.round), source=src, made_at=h["made_at"], size_used=v["size_used"], p491=v["p491"], outcome=outcome, brier=round((v["p491"] - outcome) ** 2, 4)))
        if isinstance(v.get("pmf"), dict) and v["pmf"]:
            drows.append(dict(round=int(r.round), type=r.type, source=src, made_at=h["made_at"], size_used=v["size_used"], actual=int(r.crs),
                              crps=round(crps(v["pmf"], int(r.crs)), 3), p_actual=round(v["pmf"].get(str(int(r.crs)), 0.0), 4),
                              log_score=round(float(-np.log(max(v["pmf"].get(str(int(r.crs)), 0.0), 1e-4))), 3)))
    rows.append(row); print("SCORED", row)
# ---- week calls: preserve saved probabilities, but revise outcomes if later rounds arrive
weeks = []
latest_call = {}
if "--skip-weekcalls" not in sys.argv:
    for h in H:   # the call that counts = the latest one made before its week began
        if h["type"] == "weekcall" and made(h) < pd.Timestamp(h["week_start"]):
            if h["week_start"] not in latest_call or made(h) >= made(latest_call[h["week_start"]]): latest_call[h["week_start"]] = h
now = datetime.datetime.now(datetime.timezone.utc)
existing_weeks = read(WLOG)
for h in latest_call.values():
    ws = pd.Timestamp(h["week_start"]); we = ws + pd.Timedelta(days=6)
    if not week_has_ended(we, now): continue
    week_start = h["week_start"]
    if week_start in st.get("weekcalls_scored", []):
        if existing_weeks.empty or "week_start" not in existing_weeks:
            raise ValueError(f"Missing saved scores for week {week_start}")
        saved = existing_weeks[existing_weeks.week_start.astype(str) == week_start].to_dict("records")
        if not saved:
            raise ValueError(f"Missing saved scores for week {week_start}")
    else:
        saved = [dict(week_start=week_start, made_at=h["made_at"], type=k, p=p) for k, p in h["probs"].items()]
        if not saved:
            raise ValueError(f"No saved probabilities for week {week_start}")
        st.setdefault("weekcalls_scored", []).append(week_start)
    ran = set(T[(T.date >= ws) & (T.date <= we)].type)
    listed = [row["type"] for row in saved if row["type"] != "any_other_category"]
    for row in saved:
        k, p = row["type"], float(row["p"])
        y = float(bool(ran - set(listed) - {"PNP", "CEC", "French"})) if k == "any_other_category" else float(k in ran)
        row.update(happened=y, brier=round((p - y) ** 2, 4))
        weeks.append(row)
    print("WEEK CALL SCORED", week_start, sorted(ran))
def append(p, new):
    if new: d = pd.concat([read(p), pd.DataFrame(new)]); d.to_csv(p, index=False)
append(LOG, rows); append(ALL, allrows); append(PLOG, prows); append(DLOG, drows)
if weeks:
    updated = {row["week_start"] for row in weeks}
    old = existing_weeks[~existing_weeks.week_start.astype(str).isin(updated)] if len(existing_weeks) else existing_weeks
    pd.concat([old, pd.DataFrame(weeks)]).to_csv(WLOG, index=False)
if rows: st["last_scored_round"] = int(max(r["round"] for r in rows))
json.dump(st, open(f"{L}/state.json", "w"), indent=1)
log = read(LOG)
if len(log) and "error" in log:
    s = log[log.error.notna()]; e = s.error.astype(float); ex = s[s.type != "PNP"].error.astype(float)
    ir = s.in_range.dropna().astype(str).str.lower().eq("true")
    print(f"LIVE ACCURACY: {int((e.abs() <= 5).sum())}/{len(e)} within 5 ({(e.abs() <= 5).mean():.0%}); excluding PNP {int((ex.abs() <= 5).sum())}/{len(ex)}"
          f" ({(ex.abs() <= 5).mean() if len(ex) else float('nan'):.0%}); inside stated range {int(ir.sum())}/{len(ir)}")
else:
    print("LIVE ACCURACY: no scored rounds yet")
w = read(WLOG)
if len(w): print(f"WEEK CALLS: {len(w)} probabilities scored, mean Brier {w.brier.mean():.3f} (always-50% would score 0.250)")
p = read(PLOG)
if len(p): print(f"491 CALLS: {len(p)} scored, mean Brier {p.brier.mean():.3f}")
