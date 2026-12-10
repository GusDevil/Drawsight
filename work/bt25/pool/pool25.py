"""2025 walk-forward with IRCC pool data: CEC pool model (refit before each round on the previous 8 CEC rounds, each from its
own latest published snapshot), and sequential pool models for French and healthcare (leftover stock carried round to round,
parameters refit before each round on earlier rounds only; pool shape from the snapshot published before Jan 7, 2025)."""
import numpy as np, pandas as pd, json
import poolcore as pc
from poolcore import CEC, cec_case, cec_pool, fit_cec
D = pd.read_csv("draws_all.csv", parse_dates=["date"]); S = pd.read_csv("snapshots_all.csv")
rows = []
for i in range(len(CEC)):
    t = CEC.date[i]
    if t.year != 2025: continue
    c = cec_case(i)
    if c is None: continue
    R, L, R0, ntr, res = fit_cec(i)
    known = cec_pool(c["snap"], c["last_cut"], c["days_since"], c["events"], R, L)[-1]
    cb = cec_case(i, size_override=int(CEC.itas[i - 1])); blind = cec_pool(cb["snap"], cb["last_cut"], cb["days_since"], cb["events"], R, L)[-1]
    rows.append(dict(date=str(t.date()), type="CEC", itas=int(CEC.itas[i]), actual=int(CEC.crs[i]), pool_known=int(known), pool_blind=int(blind),
                     snapshot=str(c["snap"].date()), R=float(R), L=float(L), n_train=ntr))
    print(rows[-1])
# ---- sequential pool models (French, healthcare)
X = np.arange(0, 1201)
src = open("/home/claude/bt/seq_models.py").read()
def shape_from(col):
    d = np.zeros(X.shape)
    for _, r in S.iterrows():
        if r.band in ("601-1200", "501-600"): continue
        d[int(r.lo):int(r.hi) + 1] = float(r[col]) / (int(r.hi) - int(r.lo) + 1)
    return d / d[470]
snaps = [pd.Timestamp(c) for c in S.columns if c[:2] == "20"]
pub = {s: D[D.date > s].date.iloc[0] for s in snaps if (D.date > s).any()}
s0 = max(s for s in snaps if s in pub and pub[s] < pd.Timestamp(2025, 1, 7))
seqsrc = src[src.index("def draw"):src.index("GRIDS")].replace('SHAPE = shape_from("2025-12-14")', "")
g = {"np": np, "X": X, "SHAPE": shape_from(s0.strftime("%Y-%m-%d"))}
exec(seqsrc.replace("def shape_from", "def _unused_shape_from"), g)
GRIDS = {"French": dict(rho=[90, 130, 180, 250, 350, 500, 700], R=np.arange(400, 3001, 100), L=[15, 25, 40, 60, 90]),
         "Healthcare": dict(rho=[60, 100, 150, 220, 300, 420, 600], R=np.arange(100, 1201, 50), L=[5, 10, 20, 35, 60])}
PRIOR = {"French": (1600, 50), "Healthcare": (350, 15)}
for kind, origin_date in (("French", "2024-12-03"), ("Healthcare", "2024-11-20")):
    G = D[D.type == kind].reset_index(drop=True); o = G[G.date == origin_date].index[0]; O = G.date[o]; oc = int(G.crs[o])
    rounds = G.iloc[o + 1:].reset_index(drop=True)
    ev = [((r.date - O).days, int(r.itas)) for r in rounds.itertuples()]
    C = D[(D.type == "CEC") & (D.date > O)]; cec = [((r.date - O).days, int(r.crs)) for r in C.itertuples()] if kind == "Healthcare" else None
    for k in range(len(rounds)):
        if rounds.date[k].year != 2025: continue
        best = None; R0, L0 = PRIOR[kind]
        for rho in GRIDS[kind]["rho"]:
            for R in GRIDS[kind]["R"]:
                for L in GRIDS[kind]["L"]:
                    out = g["run"](kind, oc, ev[:k + 1], rho, R, L, [c for c in (cec or []) if c[0] < ev[k][0]])
                    err = sum((out[j] - rounds.crs[j]) ** 2 for j in range(k)) + ((R - R0) / (R0 * 0.6)) ** 2 + ((L - L0) / (L0 * 0.8)) ** 2
                    if best is None or err < best[0]: best = (err, rho, R, L, out[k])
        rows.append(dict(date=str(rounds.date[k].date()), type=kind, itas=int(rounds.itas[k]), actual=int(rounds.crs[k]), seq=int(best[4]), n_train=k, rho=best[1], R=float(best[2]), L=best[3]))
        print(rows[-1])
json.dump(rows, open("pool25_rows.json", "w"), indent=1)
