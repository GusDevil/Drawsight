import pandas as pd, numpy as np, json, sys
D = pd.read_csv("bt_draws_2023_2026.csv", parse_dates=["date"])
D["year"] = D.date.dt.year
METHODS = ["repeat", "avg3", "med4", "meta"]
def pick(type_, before_year):
    """Method choice made at the start of the test year: lowest MAE on that type's earlier test rounds (2023 on)."""
    h = D[(D.type == type_) & (D.year < before_year) & D["repeat"].notna()]
    if len(h) < 3: return "meta"
    return min(METHODS, key=lambda m: (h[m].fillna(h["repeat"]) - h.actual).abs().mean())
def stats(e):
    e = np.asarray(e, float); e = e[~np.isnan(e)]
    if len(e) == 0: return None
    return dict(n=int(len(e)), mae=round(float(np.abs(e).mean()), 1), within3=round(float(np.mean(np.abs(e) <= 3)) * 100), within5=round(float(np.mean(np.abs(e) <= 5)) * 100),
                within10=round(float(np.mean(np.abs(e) <= 10)) * 100), bias=round(float(e.mean()), 1), worst=int(round(np.abs(e).max())))
out = {}
for yr in (2025, 2026):
    Y = D[(D.year == yr) & D["repeat"].notna()].copy()
    choice = {t: pick(t, yr) for t in Y.type.unique()}
    Y["model"] = [r[choice[r.type]] if pd.notna(r[choice[r.type]]) else r["repeat"] for _, r in Y.iterrows()]
    Y["model_b"] = [r[choice[r.type] + "_b"] if pd.notna(r.get(choice[r.type] + "_b")) else r.repeat_b for _, r in Y.iterrows()]
    res = dict(choice=choice, n_rounds=int((D.year == yr).sum()), n_scored=int(len(Y)))
    for col in METHODS + ["model"]:
        res[col] = dict(all=stats(Y[col].fillna(Y["repeat"]) - Y.actual), exPNP=stats(Y[Y.type != "PNP"][col].fillna(Y["repeat"]) - Y[Y.type != "PNP"].actual))
        res[col + "_blind"] = dict(all=stats(Y[col + "_b"].fillna(Y.repeat_b) - Y.actual), exPNP=stats(Y[Y.type != "PNP"][col + "_b"].fillna(Y.repeat_b) - Y[Y.type != "PNP"].actual))
    res["by_type"] = {t: {m: stats(g[m].fillna(g["repeat"]) - g.actual) for m in METHODS + ["model"]} for t, g in Y.groupby("type")}
    cov = Y[Y.meta.notna()]; res["meta_90_coverage"] = round(float(np.mean((cov.meta - cov.actual).abs() <= cov.meta_q90)) * 100)
    out[yr] = res
    Y.to_csv(f"bt{yr}_scored.csv", index=False)
json.dump(out, open("scores_draws.json", "w"), indent=1, default=str)
for yr, r in out.items():
    print(f"=== {yr}: {r['n_scored']} of {r['n_rounds']} rounds scored; method chosen per type beforehand: {r['choice']}")
    for m in METHODS + ["model"]:
        print(f"  {m:7s} known: all {r[m]['all']}\n          ex-PNP {r[m]['exPNP']}\n          blind ex-PNP {r[m + '_blind']['exPNP']}")
    print('  meta 90% range coverage', r['meta_90_coverage'])
    for t, v in r['by_type'].items(): print('   ', t, {m: (v[m]['mae'], v[m]['within5']) for m in v if v[m]})
