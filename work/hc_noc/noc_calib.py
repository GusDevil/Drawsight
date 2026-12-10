"""Recalibrate the 37-NOC mock to the published anchors:
 A1 inland share of invitees near the cutoff ~57% (IRCC, 2025 healthcare invitees);
 A2 2024 ITAs roughly equal for nurse aides (1,946), GPs (1,841), RNs (1,776) (IRCC 2024 year-end report);
 A3 healthcare ~10% of the pool (~21,500 of 228,724), 2025-26 rounds of 2,500-4,000 cutting at 462-476.
Near-cutoff presence = pool count x residence factor x education factor (TEER 1 professionals score higher)."""
import pandas as pd, numpy as np
from scipy.optimize import minimize
exec(open("noc_model.py").read().split("df = pd.DataFrame")[0])
df = pd.DataFrame(rows, columns=["noc", "title", "level", "share", "inland_pct", "q"])
TEER = {c: (1 if c[1] in "01" and c[:2] in ("30", "31", "41") else (2 if c[:2] in ("32", "42") else 3)) for c in df.noc}
TEER["41301"] = 1; TEER["41300"] = 1; TEER["42201"] = 2
df["teer"] = df.noc.map(TEER)
def build(x):
    r, gp, na, aT1, bT3 = x
    d = df.copy()
    d.loc[d.noc == "31102", "share"] = gp; d.loc[d.noc == "33102", "share"] = na
    d["share"] = d.share / d.share.sum() * 100
    tf = d.teer.map({1: aT1, 2: 1.0, 3: bT3})
    inl = d.inland_pct / 100
    d["near"] = d.share * (inl * r + (1 - inl)) * tf
    d["near_in"] = d.share * inl * r * tf
    return d
def loss(x):
    d = build(x); n = d.set_index("noc").near
    inl = d.near_in.sum() / d.near.sum()
    l = (inl - 0.57) ** 2 * 100
    l += (n["33102"] / n["31102"] - 1946 / 1841) ** 2 + (n["31301"] / n["31102"] - 1776 / 1841) ** 2
    l += 0.02 * ((x[3] - 1.25) ** 2 + (x[4] - 0.75) ** 2)          # weak priors on education factors
    return l
x0 = [1.2, 10.0, 15.0, 1.25, 0.75]
res = minimize(loss, x0, bounds=[(0.6, 2.0), (6, 16), (8, 20), (1.0, 1.6), (0.5, 1.0)], method="L-BFGS-B")
r, gp, na, aT1, bT3 = res.x
d = build(res.x)
print("fit:", dict(residence_factor=round(r, 2), GP_share=round(gp, 1), nurse_aide_share=round(na, 1), TEER1=round(aT1, 2), TEER3=round(bT3, 2)), "loss", round(res.fun, 5))
T = 21500
d["total"] = (T * d.share / 100).round(-1).astype(int)
d["inland"] = (d.total * d.inland_pct / 100).round(-1).astype(int); d["outland"] = d.total - d.inland
d["gain"] = (d.inland * d.q).round(-1).astype(int)
d["near_pct"] = (d.near / d.near.sum() * 100).round(1)
inl_near = d.near_in.sum() / d.near.sum()
gain_near = (d.near_in * d.q).sum() / d.near.sum()
print("pool", d.total.sum(), "inland", d.inland.sum(), f"{d.inland.sum()/d.total.sum():.0%}", "| near-cutoff inland", round(inl_near, 3))
print("listed share of pool", round(d[d.level != 'not listed'].share.sum(), 1), "| near cutoff", round(d[d.level != 'not listed'].near_pct.sum(), 1))
print("gainers: pool", d.gain.sum(), f"({d.gain.sum()/d.total.sum():.1%})", "| near cutoff", round(gain_near, 3), "+ job offers ~2% ->", round(gain_near + 0.02, 3))
print(d.set_index("noc").loc[["33102", "31102", "31301"], "near_pct"])
d.sort_values("total", ascending=False).to_csv("healthcare_pool_by_noc_mock.csv", index=False)
print(d.sort_values("total", ascending=False)[["noc", "title", "level", "total", "inland", "outland", "gain", "near_pct"]].to_string(index=False))
