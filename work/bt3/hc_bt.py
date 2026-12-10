"""Healthcare backtest of the production level model (Dec 1, 2026): walk-forward vs in-sample, round by round, with the
round's actual size and date; plus a test of whether IRCC's pool snapshots add information.
Production spec (fit on list-version 2+ rounds, May 2025 on):  crs = a + b ln(itas) + c ln(gap) + d prev_crs.
New candidate feature (from IRCC snapshots, available before the round): growth of the WHOLE pool above the previous healthcare
cutoff since the previous healthcare round, ln( G_now(c_prev) / G_then(c_prev) ).  G_now = latest snapshot published before the
round (minus rounds since); G_then = snapshot published with the previous healthcare round."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "/home/claude/bt3"); import poolshare as PS
F = pd.read_csv("/home/claude/nov22/tight/hc_features.csv", parse_dates=["date"])
T = PS.T.set_index("round")
grow = []
for i, r in F.iterrows():
    if i == 0: grow.append(np.nan); continue
    p = F.iloc[i - 1]; rp = T.loc[int(p["round"])]
    g_then = PS.pool_at(rp.date, "own", rp["asof"])[0]
    g_now = PS.pool_at(r.date, "avail")[0]
    grow.append(np.log(PS.G(g_now, p.crs) / PS.G(g_then, p.crs)))
F["ln_grow"] = grow
F.to_csv("/home/claude/bt3/hc_features_pool.csv", index=False)
def fit(X, y):
    A = np.column_stack([np.ones(len(X)), X]); return np.linalg.lstsq(A, y, rcond=None)[0]
def pr(b, X): return np.column_stack([np.ones(len(X)), X]) @ b
SPEC = {"production": ["ln_itas", "ln_gap", "prev_crs"], "production+pool growth": ["ln_itas", "ln_gap", "prev_crs", "ln_grow"],
        "pool growth instead of gap": ["ln_itas", "ln_grow", "prev_crs"]}
V = F[F.ver >= 2].reset_index(drop=True); y = V.crs.values.astype(float)
out = {}
for nm, cols in SPEC.items():
    X = V[cols].values.astype(float)
    ins = y - pr(fit(X, y), X)
    loo = np.array([y[i] - pr(fit(np.delete(X, i, 0), np.delete(y, i)), X[i:i + 1])[0] for i in range(len(y))])
    wf = {int(V["round"][i]): float(pr(fit(X[:i], y[:i]), X[i:i + 1])[0]) for i in range(len(y)) if i >= len(cols) + 2}
    wfe = np.array([wf[k] - y[list(V["round"]).index(k)] for k in wf])
    out[nm] = dict(insample_mae=float(np.mean(abs(ins))), loo_mae=float(np.mean(abs(loo))), wf_mae=float(np.mean(abs(wfe))), wf_n=len(wfe),
                   coef=[round(float(v), 3) for v in fit(X, y)], insample=dict(zip(V["round"].astype(int).tolist(), (y - ins).round(1).tolist())),
                   loo=dict(zip(V["round"].astype(int).tolist(), (y - loo).round(1).tolist())), wf={k: round(v, 1) for k, v in wf.items()})
    print(f"{nm:28s} in-sample MAE {out[nm]['insample_mae']:.2f} | leave-one-out {out[nm]['loo_mae']:.2f} | walk-forward {out[nm]['wf_mae']:.2f} (n={len(wfe)}) | coef {out[nm]['coef']}")
print(V[["round", "date", "itas", "crs", "gap", "prev_crs", "ln_grow"]].assign(grow_pct=(np.exp(V.ln_grow) - 1).round(3)).to_string())
json.dump(out, open("/home/claude/bt3/hc_bt.json", "w"), indent=1, default=str)
