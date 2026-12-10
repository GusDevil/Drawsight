"""Rebuild nov22/tight/hc_features.csv from the LIVE round file (ee_model/data/ircc_rounds.csv, which ingest.py updates), so the
self-improvement backtests see every new healthcare round (Dec 2, 2026). The old builder (nov22/tight/hc_feat.py) read a frozen copy
(rebuild/rounds_verified.csv). Columns match what bt3/hc_bt.py, iter1_level.py and hc_implied_share2.py use.
Usage: python3 build_hc_features.py [--check]   (--check: compare with the existing file and do not write)"""
import re, sys, numpy as np, pandas as pd
r = pd.read_csv("/home/claude/ee_model/data/ircc_rounds.csv", parse_dates=["date"]).sort_values(["date", "round"]).reset_index(drop=True)
h = r[(r.type == "Healthcare") & (r.date >= "2023-01-01")].reset_index(drop=True)
dist = r[r.dd18 > 0]
def ver(n):
    m = re.search(r"Version\s*(\d)", str(n)); return int(m.group(1)) if m else 1
rows = []
for i, x in h.iterrows():
    prev = h.iloc[i - 1] if i > 0 else None
    d_ = dist[dist.date < x.date].iloc[-1]
    since = r[(r.date > (prev.date if prev is not None else x.date - pd.Timedelta(days=180))) & (r.date < x.date)]
    cec = since[since.type.isin(["CEC", "General"])]
    rows.append(dict(round=int(x["round"]), date=x.date.date(), crs=int(x.crs), itas=int(x.itas), ln_itas=np.log(x.itas),
                     gap=(x.date - prev.date).days if prev is not None else 120, prev_crs=float(prev.crs) if prev is not None else np.nan,
                     ver=ver(x["name"]), near=d_.dd6 + d_.dd5 + d_.dd4, top=d_.dd2, total=d_.dd18,
                     cec_itas=float(cec.itas.sum()), cec_min=cec.crs.min() if len(cec) else np.nan,
                     cats_itas=float(since[~since.type.isin(["CEC", "General", "PNP", "French"])].itas.sum())))
F = pd.DataFrame(rows); F["ln_gap"] = np.log(F.gap); F["v3"] = (F.ver == 3).astype(float); F["v2"] = (F.ver == 2).astype(float)
F["near_k"] = F.near / 1000; F["ln_cec"] = np.log1p(F.cec_itas); F["cec_min"] = F.cec_min.fillna(F.cec_min.median())
OUT = "/home/claude/nov22/tight/hc_features.csv"
if "--check" in sys.argv:
    O = pd.read_csv(OUT)
    for c in ("round", "crs", "itas", "gap", "prev_crs", "ver", "cec_itas"):
        a, b = F[c].astype(float).values, O[c].astype(float).values
        same = len(a) == len(b) and np.allclose(np.nan_to_num(a, nan=-1), np.nan_to_num(b, nan=-1))
        print(f"{c:9s} {'MATCH' if same else 'DIFF'}" + ("" if same else f"  new {a.tolist()} old {b.tolist()}"))
else:
    F.to_csv(OUT, index=False); print(f"wrote {len(F)} healthcare rounds to {OUT}")
