"""Iteration 1 (Dec 1, 2026): can the healthcare cutoff-given-size model be beaten?
Every candidate predicts each IRCC healthcare round from its ACTUAL size and date, using only earlier rounds (walk-forward), and
separately leave-one-out (every other round, before and after). Rule fixed in advance: a candidate replaces production only if
it beats it on BOTH tests and on the common walk-forward set; with this few rounds, small differences are noise."""
import numpy as np, pandas as pd, json, itertools
F = pd.read_csv("/home/claude/bt3/hc_features_pool.csv", parse_dates=["date"]).reset_index(drop=True)
F["v23"] = (F.ver >= 2).astype(float); F["v3"] = (F.ver >= 3).astype(float)
F["prev_itas"] = F.itas.shift(1); F["ln_rel"] = np.log(F.itas / F.prev_itas)
F["ln_cec"] = np.log1p(F.cec_itas)
y = F.crs.values.astype(float)
def ols(X, yy, w=None, lam=0.0):
    A = np.column_stack([np.ones(len(X)), X]); W = np.ones(len(yy)) if w is None else w
    P = lam * np.eye(A.shape[1]); P[0, 0] = 0
    return np.linalg.solve(A.T @ (A * W[:, None]) + P + 1e-9 * np.eye(A.shape[1]), A.T @ (W * yy))
def pred(b, x): return float(np.r_[1, x] @ b)
# candidate = (rows allowed in training, columns, options)
C = {
 "production (v2+ rounds, size+gap+previous cutoff)": dict(rows="v2", cols=["ln_itas", "ln_gap", "prev_crs"]),
 "all rounds since 2023 + list-version offsets": dict(rows="all", cols=["ln_itas", "ln_gap", "prev_crs", "v23", "v3"]),
 "all rounds + one offset for v2+": dict(rows="all", cols=["ln_itas", "ln_gap", "prev_crs", "v23"]),
 "production, recent rounds weighted more (half-life 4 rounds)": dict(rows="v2", cols=["ln_itas", "ln_gap", "prev_crs"], hl=4),
 "production, shrunk (ridge)": dict(rows="v2", cols=["ln_itas", "ln_gap", "prev_crs"], lam=2.0),
 "production + CEC invitations since last healthcare round": dict(rows="v2", cols=["ln_itas", "ln_gap", "prev_crs", "ln_cec"]),
 "size+gap only (no previous cutoff)": dict(rows="v2", cols=["ln_itas", "ln_gap"]),
 "previous cutoff + size change only": dict(rows="v2", cols=["prev_crs", "ln_rel"]),
 "benchmark: repeat previous healthcare cutoff": dict(bench="repeat"),
 "benchmark: mean of last 3 healthcare cutoffs": dict(bench="mean3"),
}
def rows_ok(spec, idx):
    if spec.get("rows") == "v2": return [j for j in idx if F.ver[j] >= 2]
    return [j for j in idx if j >= 1]           # first round has no previous cutoff
def fit_predict(spec, train, i):
    if "bench" in spec:
        prev = [j for j in range(i) if j < i]
        if spec["bench"] == "repeat": return y[i - 1]
        return float(np.mean(y[max(0, i - 3):i]))
    tr = rows_ok(spec, train); cols = spec["cols"]
    if len(tr) < len(cols) + 2: return None
    X = F.loc[tr, cols].values.astype(float); yy = y[tr]
    if np.linalg.matrix_rank(np.column_stack([np.ones(len(X)), X])) < len(cols) + 1: return None
    w = None
    if spec.get("hl"): w = 0.5 ** ((max(tr) - np.array(tr)) / spec["hl"])
    return pred(ols(X, yy, w, spec.get("lam", 0.0)), F.loc[i, cols].values.astype(float))
TEST = [i for i in range(len(F)) if F.ver[i] >= 2]
res = {}
for nm, spec in C.items():
    wf = {i: fit_predict(spec, list(range(i)), i) for i in TEST}
    loo = {i: fit_predict(spec, [j for j in range(len(F)) if j != i], i) if "bench" not in spec else wf[i] for i in TEST}
    res[nm] = dict(wf=wf, loo=loo)
common = [i for i in TEST if all(res[n]["wf"][i] is not None for n in res)]
print("walk-forward rounds common to all candidates:", [int(F["round"][i]) for i in common], "\n")
out = {}
for nm, r in res.items():
    e_wf = np.array([r["wf"][i] - y[i] for i in common]); e_loo = np.array([r["loo"][i] - y[i] for i in TEST if r["loo"][i] is not None])
    allwf = np.array([r["wf"][i] - y[i] for i in TEST if r["wf"][i] is not None])
    out[nm] = dict(wf_common_mae=float(np.mean(abs(e_wf))), wf_common_max=float(np.max(abs(e_wf))), wf_all_mae=float(np.mean(abs(allwf))), wf_all_n=len(allwf),
                   loo_mae=float(np.mean(abs(e_loo))), loo_n=len(e_loo), wf_pred={int(F["round"][i]): (None if r["wf"][i] is None else round(r["wf"][i], 1)) for i in TEST})
    print(f"{nm:62s} walk-fwd (common {len(common)}) MAE {out[nm]['wf_common_mae']:5.2f} max {out[nm]['wf_common_max']:4.1f} | walk-fwd all n={len(allwf):2d} MAE {out[nm]['wf_all_mae']:5.2f} | leave-one-out n={len(e_loo):2d} MAE {out[nm]['loo_mae']:5.2f}")
json.dump(out, open("/home/claude/bt3/iter1_level.json", "w"), indent=1)
