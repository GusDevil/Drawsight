"""Pool-snapshot backtest (Dec 1, 2026).
For every round since 2023 it asks: given IRCC's published pool distribution and the round's ACTUAL size and date, where
does the cutoff land?  Cutoff c solves  share x G(c) = size,  where G(c) = candidates in the pool scoring >= c and share =
the fraction of them eligible for that round type (CEC-eligible, healthcare-eligible, ...).
Three information sets (all use the actual size and date of the round being predicted):
  A  walk-forward: latest snapshot published BEFORE the round's date, minus rounds run since that snapshot, plus estimated
     inflow for the days in between; share forecast from earlier rounds of the same type only.
  B  as A but with the snapshot IRCC published WITH the round (known only afterwards): isolates the share-forecast error.
  C  hindsight: round's own snapshot + share smoothed from the neighbouring rounds of that type, BEFORE AND AFTER it
     (not the round itself): "using all draws".
Score grid: uniform within IRCC's 10- and 50-point bands, except 501-600, where the density starts at the 491-500 level and
falls exponentially (scale solved so the band total matches): IRCC publishes no finer split."""
import json, sys, numpy as np, pandas as pd
from scipy.optimize import brentq
B = "/home/claude"
T = pd.read_csv(f"{B}/ee_model/data/ircc_rounds.csv", parse_dates=["date", "asof"])
T = T[T.date >= "2022-07-01"].sort_values(["date", "round"]).reset_index(drop=True)
T = T[T.dd18 > 0]
BANDS = [(601, 800, "dd1"), (491, 500, "dd4"), (481, 490, "dd5"), (471, 480, "dd6"), (461, 470, "dd7"), (451, 460, "dd8"),
         (441, 450, "dd10"), (431, 440, "dd11"), (421, 430, "dd12"), (411, 420, "dd13"), (401, 410, "dd14"),
         (351, 400, "dd15"), (301, 350, "dd16"), (0, 300, "dd17")]
X = np.arange(0, 801)

def grid(row):
    g = np.zeros(X.shape, float)
    for lo, hi, k in BANDS: g[lo:hi + 1] = row[k] / (hi - lo + 1)
    d0, tot = row["dd4"] / 10.0, row["dd2"]
    if tot > 0:
        if tot >= 100 * d0 * 0.999: g[501:601] = tot / 100
        else:
            f = lambda L: d0 * L * (1 - np.exp(-100 / L)) - tot
            L = brentq(f, 0.5, 5000); xs = np.arange(501, 601); w = np.exp(-(xs - 500.5) / L); g[501:601] = tot * w / w.sum()
    return g

def G(g, c):
    """candidates scoring >= c (c real; linear inside a 1-point cell)."""
    c = float(np.clip(c, 0, 800)); i = int(np.floor(c)); frac = c - i
    above = g[i + 1:].sum() if i + 1 <= 800 else 0.0
    return above + g[i] * (1 - frac)

def solve(g, n):
    """real c with G(c) = n."""
    tot = g.sum()
    if n >= tot: return 0.0
    return brentq(lambda c: G(g, c) - n, 0, 800)

def remove(g, n, c):
    """a round invites n people scoring >= c: take them proportionally to the density above c."""
    g = g.copy(); i = int(round(c)); m = g[i:].sum()
    if m > 0: g[i:] *= max(0.0, 1 - n / m)
    return g

SNAP = T.drop_duplicates("asof").set_index("asof")
SNAP_DATES = sorted(SNAP.index)
FIRST_PUB = T.groupby("asof").date.min()   # a snapshot becomes public with the first round that carries it

def rounds_between(a, b, before_round=None):
    """rounds run on or after snapshot date a and strictly before date b (all already public before b)."""
    w = T[(T.date >= a) & (T.date < b)]
    return w

def inflow_per_day(available_before, window=90):
    """net inflow per score point per day from consecutive snapshot pairs public before the date (accounts for rounds run)."""
    ds = [d for d in SNAP_DATES if FIRST_PUB[d] < available_before]
    ds = [d for d in ds if d >= available_before - pd.Timedelta(days=window + 30)]
    acc, days = np.zeros(X.shape), 0
    for a, b in zip(ds[:-1], ds[1:]):
        if (b - a).days > 35 or (b - a).days <= 0: continue
        ga, gb = grid(SNAP.loc[a]), grid(SNAP.loc[b])
        rm = np.zeros(X.shape); gg = ga.copy()
        for _, r in rounds_between(a, b).iterrows():
            g2 = remove(gg, r.itas, r.crs); rm += gg - g2; gg = g2
        acc += gb - ga + rm; days += (b - a).days
    return acc / days if days else np.zeros(X.shape)

def pool_at(date, mode, own_asof=None):
    """pool grid the forecaster would use for a round on `date`."""
    if mode == "own": a = own_asof
    else:
        pub = [d for d in SNAP_DATES if FIRST_PUB[d] < date]
        a = pub[-1]
    g = grid(SNAP.loc[a])
    for _, r in rounds_between(a, date).iterrows(): g = remove(g, r.itas, r.crs)
    if mode == "avail":
        days = max((date - a).days - 1, 0)   # snapshot is taken the evening before at the latest
        g = np.clip(g + inflow_per_day(date) * days, 0, None)
    return g, a

def implied_share(r):
    g, _ = pool_at(r.date, "own", r["asof"])
    return r.itas / max(G(g, r.crs), 1.0)

if __name__ == "__main__":
    E = T[T.date >= "2023-01-01"].copy()
    E = E[~E.type.isin(["PNP"])]       # PNP cutoffs sit inside IRCC's single 601-1200 band: not resolvable from snapshots
    E["s_true"] = [implied_share(r) for _, r in E.iterrows()]
    rows = []
    for _, r in E.iterrows():
        prev = E[(E.type == r.type) & (E.date < r.date)]
        nxt = E[(E.type == r.type) & (E.date > r.date)]
        out = dict(round=int(r["round"]), date=r.date.date(), type=r.type, itas=int(r.itas), actual=int(r.crs), s_true=r.s_true)
        if len(prev):
            s_wf = float(np.median(prev.s_true.values[-3:]))
            ga, a = pool_at(r.date, "avail"); go, _ = pool_at(r.date, "own", r["asof"])
            out["A_walkforward"] = solve(ga, r.itas / s_wf); out["B_own_snapshot"] = solve(go, r.itas / s_wf)
            out["snap_age_days"] = (r.date - a).days
        neigh = pd.concat([prev.tail(2), nxt.head(2)])
        if len(neigh):
            go, _ = pool_at(r.date, "own", r["asof"])
            out["C_hindsight"] = solve(go, r.itas / float(np.median(neigh.s_true.values)))
        rows.append(out)
    R = pd.DataFrame(rows); R.to_csv(f"{B}/bt3/poolshare_rows.csv", index=False)
    print(R.tail(15).to_string())
