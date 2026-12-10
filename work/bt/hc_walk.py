"""Walk-forward test of the final model's healthcare method (hc_run): fit weekly arrivals R_h so the previous
healthcare round is reproduced exactly, then forecast the next one. Grid over the unknowns the final model samples."""
import numpy as np, pandas as pd, json, itertools
D = pd.read_csv("draws_all.csv", parse_dates=["date"]); S = pd.read_csv("snapshots_all.csv")
X = np.arange(0, 1201); SNAPS = [pd.Timestamp(c) for c in S.columns if c[:2] == "20"]
def pub(s):
    l = D[D.date > s]; return l.date.iloc[0]
def shape(t):
    s = max(x for x in SNAPS if pub(x) < t); c = s.strftime("%Y-%m-%d"); d = np.zeros(X.shape)
    for _, r in S.iterrows():
        if r.band in ("601-1200", "501-600"): continue
        d[int(r.lo):int(r.hi) + 1] = float(r[c]) / (int(r.hi) - int(r.lo) + 1)
    return d / d[475], s
def draw(stock, n):
    cum = np.cumsum(stock[::-1])[::-1]; idx = np.where(cum >= n)[0]
    if len(idx) == 0: return 0, np.zeros_like(stock)
    T = int(idx.max()); new = stock.copy(); above = cum[T + 1] if T + 1 < len(cum) else 0.0
    new[T + 1:] = 0; new[T] = max(stock[T] - (n - above), 0); return T, new
def hc(shp, start_cut, h0, c, R, L, delta, n, day_n, cuts):
    H = h0 * shp; H[501:] = 0
    sc, sn = H * c, H * (1 - c); sc[start_cut + 1:] = 0; sn[start_cut + 1:] = 0; sc[start_cut] *= .5; sn[start_cut] *= .5
    xs = X[start_cut + 1:]; w = np.exp(-(xs - start_cut - 1) / L); a = np.zeros(X.shape); a[start_cut + 1:] = R * w / w.sum()
    ac = delta * H * c; ac[start_cut + 1:] = 0; ac += a * c; an = delta * H * (1 - c); an[start_cut + 1:] = 0; an += a * (1 - c)
    day = 0
    for d, kind, v in sorted([(d, "c", v) for d, v in cuts] + [(day_n, "h", n)], key=lambda e: (e[0], e[1] == "h")):
        dt = (d - day) / 7; sc = sc * (1 - delta) ** dt + ac * dt; sn = sn * (1 - delta) ** dt + an * dt; day = d
        if kind == "c": sc[v:] = 0
        else: return draw(sc + sn, v)[0]

H = D[D.type == "Healthcare"].reset_index(drop=True); C = D[D.type == "CEC"]
def interval(i):  # from round i-1 to round i
    a, b = H.date[i - 1], H.date[i]
    cuts = [((r.date - a).days, int(r.crs)) for r in C[(C.date > a) & (C.date < b)].itertuples()]
    return int(H.crs[i - 1]), (b - a).days, int(H.itas[i]), int(H.crs[i]), cuts
rows = []
for i in range(len(H)):
    if H.date[i].year < 2026: continue
    shp, snap = shape(H.date[i])
    s0, g0, n0, t0, cuts0 = interval(i - 1)   # training interval (previous round reproduced)
    s1, g1, n1, t1, cuts1 = interval(i)       # target
    preds = []
    for h0, c, L, delta in itertools.product([110, 140, 170, 200, 230, 260, 280], [0.5, 0.57, 0.64], [8, 12, 16], [0.03, 0.045, 0.06]):
        best = min(((abs(hc(shp, s0, h0, c, R, L, delta, n0, g0, cuts0) - t0) + 0.001 * abs(R - 350)), R) for R in np.arange(150, 1501, 25))
        preds.append(hc(shp, s1, h0, c, best[1], L, delta, n1, g1, cuts1))
    rows.append(dict(date=str(H.date[i].date()), itas=n1, actual=t1, pred_median=float(np.median(preds)), p5=float(np.percentile(preds, 5)), p95=float(np.percentile(preds, 95)), snapshot=str(snap.date())))
    print(rows[-1])
json.dump(rows, open("hc_walk.json", "w"), indent=1)
