"""From IRCC's ee_rounds_123_en.json: every round's published pool distribution -> snapshots table (band x date),
plus the draw list for Jun 2024 - Dec 2025. Checks every row's internal sums before using it."""
import json, sys, pandas as pd, numpy as np
path = sys.argv[1]
J = json.load(open(path, encoding="utf-8-sig"))
rows = J["rounds"] if isinstance(J, dict) and "rounds" in J else J
num = lambda v: float(str(v).replace(",", "").strip() or "nan")
recs, bad = [], []
for r in rows:
    try:
        n = int(str(r["drawNumber"]).strip("ab")) if str(r["drawNumber"]).strip("ab").isdigit() else None
        dd = [num(r.get(f"dd{i}", "nan")) for i in range(1, 19)]
        asof = pd.to_datetime(r.get("drawDistributionAsOn", ""), errors="coerce")
        recs.append(dict(round=n, date=pd.to_datetime(r["drawDate"]), name=r.get("drawName", ""), itas=num(r["drawSize"]), crs=num(r["drawCRS"]), asof=asof, **{f"dd{i+1}": dd[i] for i in range(18)}))
    except Exception as e:
        bad.append((r.get("drawNumber"), str(e)))
T = pd.DataFrame(recs).sort_values("date")
# internal checks: 451-500 = sum of its five 10-point bands; 401-450 likewise; total = sum of major bands
T["chk_451"] = T.dd3 - T[[f"dd{i}" for i in range(4, 9)]].sum(axis=1)
T["chk_401"] = T.dd9 - T[[f"dd{i}" for i in range(10, 15)]].sum(axis=1)
T["chk_tot"] = T.dd18 - T[["dd1", "dd2", "dd3", "dd9", "dd15", "dd16", "dd17"]].sum(axis=1)
T.to_csv("ircc_rounds_with_distributions.csv", index=False)
w = T[(T.date >= "2024-06-01") & (T.date <= "2025-12-31") & T["asof"].notna()]
print("rounds parsed", len(T), "bad", bad[:5], "| Jun 2024-Dec 2025 with distributions", len(w))
print("sum-check failures:", int(((w.chk_451.abs() > 1) | (w.chk_401.abs() > 1) | (w.chk_tot.abs() > 1)).sum()))
# cross-check against my round list
R = pd.read_csv("/home/claude/hist/ee_rounds_all.csv", parse_dates=["date"])
m = w.merge(R, left_on=["date", "crs"], right_on=["date", "crs"], how="left", suffixes=("", "_mine"))
print("rounds not matching my list (date+cutoff):", int(m.round_mine.isna().sum()) if "round_mine" in m else int(m["type"].isna().sum()))
BANDS = [("0-300", 0, 300, "dd17"), ("301-350", 301, 350, "dd16"), ("351-400", 351, 400, "dd15"), ("401-410", 401, 410, "dd14"), ("411-420", 411, 420, "dd13"),
         ("421-430", 421, 430, "dd12"), ("431-440", 431, 440, "dd11"), ("441-450", 441, 450, "dd10"), ("451-460", 451, 460, "dd8"), ("461-470", 461, 470, "dd7"),
         ("471-480", 471, 480, "dd6"), ("481-490", 481, 490, "dd5"), ("491-500", 491, 500, "dd4"), ("501-600", 501, 600, "dd2"), ("601-1200", 601, 1200, "dd1")]
snaps = w.drop_duplicates("asof").sort_values("asof")
S = pd.DataFrame({"band": [b[0] for b in BANDS], "lo": [b[1] for b in BANDS], "hi": [b[2] for b in BANDS]})
for _, s in snaps.iterrows(): S[s["asof"].strftime("%Y-%m-%d")] = [int(s[b[3]]) for b in BANDS]
S.to_csv("snapshots_all.csv", index=False)
d = R[(R.date >= "2024-06-01") & (R.date <= "2025-12-31")][["date", "type", "itas", "crs"]]
d.to_csv("draws_all.csv", index=False)
print("snapshots", len(snaps), snaps["asof"].min().date(), "->", snaps["asof"].max().date(), "| draws", len(d))
