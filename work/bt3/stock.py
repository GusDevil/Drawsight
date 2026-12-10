"""Depletion-aware pool ("stock") model, tested walk-forward (Dec 1, 2026).
Why: a category round invites everyone eligible above its cutoff, so right after it the category's share above that cutoff
is ~0. What the NEXT round can draw on is (a) eligible people in the pool between the new cutoff and the previous cutoff,
and (b) eligible people who arrived above the previous cutoff since then (new profiles, score gains).
Model for round k of a type, previous round of that type at cutoff c_p, gap dt days, pool grid G at round k:
      size_k = sigma * max(G_k(c_k) - G_k(c_p), 0)  +  iota * dt * min(1, G_k(c_k) / G_k(c_p))
(arrivals above the previous cutoff are spread over scores like the pool above it)
sigma = eligible share of the pool just below the previous cutoff; iota = eligible arrivals above it per day.
(sigma, iota) are fitted by least squares on EARLIER rounds of the type only (last 6 pairs, each with the snapshot IRCC
published with it), then the cutoff for round k is solved from its actual size and date.
Pool for round k: A = latest snapshot published before the round's date (minus rounds since, plus estimated inflow);
B = the snapshot published with the round (hindsight on the pool only); C = sigma/iota fitted on ALL other rounds of the type
(before and after), with the round's own snapshot: "using all draws"."""
import sys, numpy as np, pandas as pd
from scipy.optimize import brentq, nnls
sys.path.insert(0, "/home/claude/bt3")
import poolshare as PS
T = PS.T
def own_grid(r): return PS.pool_at(r.date, "own", r["asof"])[0]
def rows_for(typ, since="2022-07-01"):
    E = T[(T.type == typ) & (T.date >= since)].reset_index(drop=True)
    out = []
    for i in range(1, len(E)):
        r, p = E.iloc[i], E.iloc[i - 1]
        g = own_grid(r); dt = (r.date - p.date).days
        Gc, Gp = PS.G(g, r.crs), PS.G(g, p.crs)
        out.append(dict(round=int(r["round"]), date=r.date, n=float(r.itas), c=float(r.crs), c_p=float(p.crs), dt=dt,
                        D=max(Gc - Gp, 0.0), F=dt * min(1.0, Gc / max(Gp, 1.0)), row=r))
    return pd.DataFrame(out)
def fit(train):
    A = np.column_stack([train.D.values, train.F.values.astype(float)]); y = train.n.values
    coef, _ = nnls(A, y); return coef
def solve(g, c_p, dt, n, sig, io):
    f = lambda c: sig * max(PS.G(g, c) - PS.G(g, c_p), 0.0) + io * dt * min(1.0, PS.G(g, c) / max(PS.G(g, c_p), 1.0)) - n
    lo, hi = 250.0, 800.0
    if f(lo) < 0: return lo
    if f(hi) > 0: return hi
    return brentq(f, lo, hi)
def run(typ, window=6, since_eval="2023-01-01"):
    S = rows_for(typ); res = []
    for i in range(len(S)):
        r = S.iloc[i]
        if r.date < pd.Timestamp(since_eval): continue
        out = dict(round=r["round"], date=r.date.date(), type=typ, itas=int(r.n), actual=int(r.c), dt=int(r["dt"]), prev=int(r.c_p))
        train = S.iloc[max(0, i - window):i]
        if len(train) >= 2:
            sig, io = fit(train)
            gA, _ = PS.pool_at(r.date, "avail"); gB = own_grid(r.row)
            out.update(sigma=sig, iota=io, A_walkforward=solve(gA, r.c_p, r["dt"], r.n, sig, io), B_own_snapshot=solve(gB, r.c_p, r["dt"], r.n, sig, io))
        others = S.drop(index=i)
        near = others.iloc[(others.date - r.date).abs().argsort()[:window]]
        if len(near) >= 2:
            sig, io = fit(near); out["C_hindsight"] = solve(own_grid(r.row), r.c_p, r["dt"], r.n, sig, io)
        res.append(out)
    return pd.DataFrame(res)
if __name__ == "__main__":
    allr = []
    for typ in ("Healthcare", "CEC", "French", "Trades", "STEM", "Transport", "Education", "Agriculture", "Physicians", "SeniorManagers", "General"):
        if (T.type == typ).sum() >= 3: allr.append(run(typ))
    R = pd.concat(allr); R.to_csv("/home/claude/bt3/stock_rows.csv", index=False)
    def st(e):
        e = e.dropna(); return f"n={len(e):3d} MAE {np.mean(abs(e)):5.1f} ±5 {np.mean(abs(e) <= 5):4.0%} bias {np.mean(e):+5.1f}"
    for typ, x in R.groupby("type"):
        print(f"{typ:15s} A {st(x.A_walkforward - x.actual)} | B {st(x.B_own_snapshot - x.actual)} | C {st(x.C_hindsight - x.actual)}")
    print(R[R.type == "Healthcare"].to_string())
