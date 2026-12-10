"""Walk-forward tests of sequential 'pool' models for French and healthcare rounds (the kind used in the final model),
across all of 2026, compared with the averaged simple model. Each model replays every round from an origin in late 2025,
carrying the leftover stock from round to round; parameters are refit before each target round on earlier rounds only."""
import numpy as np, pandas as pd, json
D = pd.read_csv("draws_all.csv", parse_dates=["date"])
S = pd.read_csv("snapshots_all.csv")
X = np.arange(0, 1201)

def draw(stock, n):
    cum = np.cumsum(stock[::-1])[::-1]; idx = np.where(cum >= n)[0]
    if len(idx) == 0: return 0, np.zeros_like(stock)
    T = int(idx.max()); new = stock.copy(); above = cum[T + 1] if T + 1 < len(cum) else 0.0
    new[T + 1:] = 0; new[T] = max(stock[T] - (n - above), 0); return T, new

def shape_from(col):
    d = np.zeros(X.shape)
    for _, r in S.iterrows():
        lo, hi = int(r.lo), int(r.hi)
        if r.band in ("601-1200", "501-600"): continue
        d[lo:hi + 1] = float(r[col]) / (hi - lo + 1)
    return d / d[470]

SHAPE = shape_from("2025-12-14")   # relative density by score below 500 (public before every 2026 test round)

def run(kind, origin_cut, events, rho, R, L, cec=None, c_share=0.57, delta=0.04):
    """events: list of (day, n). cec: list of (day, cutoff) CEC rounds that remove CEC-eligible candidates above cutoff."""
    stock = rho * SHAPE.copy(); stock[501:] = 0; stock[origin_cut + 1:] = 0
    start = 370 if kind == "French" else 440
    a = np.zeros(X.shape); xs = X[start:601]; w = np.exp(-(xs - start) / L); a[start:601] = R * w / w.sum()
    allev = [(d, "r", n) for d, n in events] + [(d, "c", v) for d, v in (cec or [])]
    day, out = 0, []
    for d, k, v in sorted(allev, key=lambda e: (e[0], e[1] == "r")):
        dt = (d - day) / 7; stock = stock * (1 - delta) ** dt + a * dt; day = d
        if k == "c": stock[v:] *= (1 - c_share)
        else:
            T, stock = draw(stock, v); out.append(T)
    return out

GRIDS = {"French": dict(rho=[90, 130, 180, 250, 350, 500, 700], R=np.arange(400, 3001, 100), L=[15, 25, 40, 60, 90]),
         "Healthcare": dict(rho=[60, 100, 150, 220, 300, 420, 600], R=np.arange(100, 1201, 50), L=[5, 10, 20, 35, 60])}
PRIOR = {"French": (1600, 50), "Healthcare": (350, 15)}

res = {}
for kind, origin_date in (("French", "2025-10-29"), ("Healthcare", "2025-08-19")):
    G = D[D.type == kind].reset_index(drop=True)
    o = G[G.date == origin_date].index[0]
    O = G.date[o]; origin_cut = int(G.crs[o])
    rounds = G.iloc[o + 1:].reset_index(drop=True)
    ev = [((r.date - O).days, int(r.itas)) for r in rounds.itertuples()]
    C = D[(D.type == "CEC") & (D.date > O)]
    cec = [((r.date - O).days, int(r.crs)) for r in C.itertuples()] if kind == "Healthcare" else None
    rows = []
    for k in range(len(rounds)):
        if rounds.date[k].year < 2026: continue
        best = None
        g = GRIDS[kind]; R0, L0 = PRIOR[kind]
        for rho in g["rho"]:
            for R in g["R"]:
                for L in g["L"]:
                    out = run(kind, origin_cut, ev[:k + 1], rho, R, L, [c for c in (cec or []) if c[0] < ev[k][0]])
                    err = sum((out[j] - rounds.crs[j]) ** 2 for j in range(k)) + ((R - R0) / (R0 * 0.6)) ** 2 + ((L - L0) / (L0 * 0.8)) ** 2
                    if best is None or err < best[0]: best = (err, rho, R, L, out[k])
        rows.append(dict(date=str(rounds.date[k].date()), itas=int(rounds.itas[k]), actual=int(rounds.crs[k]), pool=int(best[4]), n_train=k,
                         rho=best[1], R=float(best[2]), L=best[3]))
        print(kind, rows[-1])
    res[kind] = rows
json.dump(res, open("seq_models.json", "w"), indent=1)
