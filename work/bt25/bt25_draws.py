"""Walk-forward backtest of every 2025 Express Entry round, draw-history models only.
Each 2025 round's forecast uses only rounds before its date (full history from 2015), the actual round type and date,
and either the actual size ('known') or the previous same-type size ('blind').
Methods: repeat last; simple average (level + flow + repeat); median of last 4 (PNP); adaptive meta-ensemble (learn/unlearn,
policy-event resets, run walk-forward over all rounds since 2015)."""
import numpy as np, pandas as pd, json, sys
sys.path.insert(0, "/home/claude/bt")
R = pd.read_csv("/home/claude/hist/ee_rounds_all.csv", parse_dates=["date"]).sort_values(["date", "rnum"]).reset_index(drop=True)
src = open("/home/claude/bt/improve_cat.py").read().split("MODELS = {")[0]
ns = {}; exec(src.replace('D = pd.read_csv("draws_all.csv", parse_dates=["date"])', ''), ns)
naive, flow, level, med4 = ns["naive"], ns["flow"], ns["level"], ns["med4"]
def avg3(prev, g, n):
    v = [f(prev, g, n) for f in (level, flow, naive)]; v = [x for x in v if x is not None]
    return float(np.mean(v))
M = pd.read_pickle("/home/claude/hist/meta_runs.pkl")
rows = []
for k, r in R[R.date.dt.year == 2025].iterrows():
    prev = R[(R.type == r.type) & (R.date < r.date)]
    row = dict(round=int(r["round"]), date=str(r.date.date()), type=r.type, itas=int(r.itas), actual=int(r.crs))
    if len(prev) == 0:
        row["note"] = "first round of a new category: nothing to go on"; rows.append(row); continue
    g = (r.date - prev.date.iloc[-1]).days; n0 = int(prev.itas.iloc[-1])
    row.update(gap=g, prev_size=n0, prev_cut=int(prev.crs.iloc[-1]), prev_date=str(prev.date.iloc[-1].date()))
    for name, f in (("repeat", naive), ("avg3", avg3), ("med4", med4)):
        row[name] = round(float(f(prev, g, r.itas)), 1); row[name + "_b"] = round(float(f(prev, g, n0)), 1)
    m = M[(M.date == r.date) & (M.type == r.type) & (M.actual == r.crs)]
    if len(m) and pd.notna(m.meta.iloc[0]):
        row.update(meta=round(float(m.meta.iloc[0]), 1), meta_b=round(float(m.meta_b.iloc[0]), 1), meta_q90=round(float(m.meta_q.iloc[0]), 1))
    rows.append(row)
D = pd.DataFrame(rows); D.to_csv("bt25_draws.csv", index=False)
pd.set_option("display.width", 220)
print(D[["round", "date", "type", "itas", "actual", "repeat", "avg3", "med4", "meta", "meta_q90"]].to_string(index=False))
