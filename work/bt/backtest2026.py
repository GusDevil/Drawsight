"""Walk-forward backtest of the 2026 Express Entry forecasts.

For every 2026 round, the forecast uses only what was public before that round's date:
earlier rounds (2025 and 2026) and pool snapshots associated with a strictly
earlier local round. Archived release times and revisions are not verified.
Three forecasters per round:
  naive  - repeat the last cutoff of the same round type
  flow   - cutoff change = a*days_since_last - b*invitations, (a, b) fitted on earlier rounds of that type
  pool   - (CEC only) the doc's pool model: latest snapshot -> per-point stock, arrivals R/week above the
           last cutoff (exponential scale L), 4%/week turnover, top-N draw. (R, L) refit before each round
           on earlier CEC rounds, each replayed one step from its own latest snapshot.
"blind" = round size not known (assume the previous size of that type); "known" = actual size plugged in.
Also: round-type calls for each week, made on the Monday morning.
"""
import numpy as np, pandas as pd, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from work.model_lab.snapshot_publication import publication_dates

D = pd.read_csv("draws_all.csv", parse_dates=["date"])
S = pd.read_csv("snapshots_all.csv")
SNAPS = [pd.Timestamp(c) for c in S.columns if c[:2] == "20"]
X = np.arange(0, 1201)
DELTA = 0.04

_published = publication_dates(earliest_asof=min(SNAPS).date())
missing = [s for s in SNAPS if s.date() not in _published]
if missing:
    raise ValueError(f"Missing publication dates for snapshots: {missing}")
PUB = {s: pd.Timestamp(_published[s.date()]) for s in SNAPS}

def latest_snapshot(before):
    ok = [s for s in SNAPS if PUB[s] < before]
    return max(ok) if ok else None

BASE = {}
for s in SNAPS:
    c = s.strftime("%Y-%m-%d"); d = np.zeros(X.shape); n501 = 0.0
    for _, r in S.iterrows():
        lo, hi, n = int(r.lo), int(r.hi), float(r[c])
        if r.band == "601-1200": continue
        if r.band == "501-600": n501 = n; continue
        d[lo:hi + 1] = n / (hi - lo + 1)
    BASE[s] = (d, n501)

SHARE = np.full(X.shape, 0.50); SHARE[451:481] = 0.62; SHARE[481:501] = 0.72; SHARE[501:] = 0.85

def draw(stock, n):
    cum = np.cumsum(stock[::-1])[::-1]
    idx = np.where(cum >= n)[0]
    if len(idx) == 0: return 0, np.zeros_like(stock)
    T = int(idx.max()); new = stock.copy()
    above = cum[T + 1] if T + 1 < len(cum) else 0.0
    new[T + 1:] = 0; new[T] = max(stock[T] - (n - above), 0)
    return T, new

def cec_pool(snap, last_cut, days_since, events, R, L):
    d, n501 = BASE[snap]; d = d.copy()
    above_total = R * days_since / 7 / 0.85
    d[501:last_cut + 1] = max(n501 - above_total, 0) / (last_cut - 500)
    xs = X[last_cut + 1:]; w = np.exp(-(xs - last_cut - 1) / L)
    a_above = np.zeros(X.shape); a_above[last_cut + 1:] = R * w / w.sum()
    stock = d * SHARE; stock[last_cut + 1:] = a_above[last_cut + 1:] * days_since / 7
    arr = DELTA * stock; arr[last_cut + 1:] = 0; arr = arr + a_above
    day, out = 0, []
    for dd, n in events:
        dt = (dd - day) / 7; stock = stock * (1 - DELTA) ** dt + arr * dt; day = dd
        T, stock = draw(stock, n); out.append(T)
    return out

CEC = D[D.type == "CEC"].reset_index(drop=True)

def cec_case(i, size_override=None):
    """Set-up to forecast CEC round i from the snapshot published before it."""
    t = CEC.date[i]; s = latest_snapshot(t)
    if s is None: return None
    prev = CEC[CEC.date <= s]
    if len(prev) == 0: return None
    last = prev.iloc[-1]
    between = CEC[(CEC.date > s) & (CEC.date < t)]
    ev = [((r.date - s).days, int(r.itas)) for r in between.itertuples()]
    ev.append(((t - s).days, int(size_override if size_override else CEC.itas[i])))
    return dict(snap=s, last_cut=int(last.crs), days_since=(s - last.date).days, events=ev)

def cec_R0(t):
    """Starting guess for R from the latest two published snapshots (inflow into 501-600)."""
    ok = sorted([s for s in SNAPS if PUB[s] < t])
    if len(ok) < 2: return 1000.0
    s1, s2 = ok[-2], ok[-1]
    taken = CEC[(CEC.date > s1) & (CEC.date <= s2) & (CEC.crs > 500)].itas.sum()
    inflow = BASE[s2][1] - BASE[s1][1] + taken
    return float(np.clip(0.7 * inflow / ((s2 - s1).days / 7), 400, 2400))

GR = np.arange(300, 2501, 50); GL = np.arange(3, 31, 1)

def fit_cec(i):
    t = CEC.date[i]
    train = [j for j in range(i) if cec_case(j) is not None][-8:]
    cases = [(cec_case(j), CEC.crs[j]) for j in train]
    R0 = cec_R0(t)
    best = None
    for R in GR:
        for L in GL:
            err = 0.0
            for c, obs in cases:
                err += (cec_pool(c["snap"], c["last_cut"], c["days_since"], c["events"], R, L)[-1] - obs) ** 2
            err += ((R - R0) / 400) ** 2 + ((L - 10) / 10) ** 2
            if best is None or err < best[0]: best = (err, R, L)
    res = [cec_pool(c["snap"], c["last_cut"], c["days_since"], c["events"], best[1], best[2])[-1] - obs for c, obs in cases]
    return best[1], best[2], R0, len(train), res

def flow_fit(prev):
    """prev: earlier rounds of one type, in order. Fit dT = a*gap - b*N on the last 10 pairs."""
    if len(prev) < 4: return None
    p = prev.iloc[-11:]
    g = p.date.diff().dt.days.values[1:]; n = p.itas.values[1:].astype(float); dT = p.crs.diff().values[1:]
    A = np.c_[g, -n]
    coef, *_ = np.linalg.lstsq(A, dT, rcond=None)
    if coef[0] < 0 or coef[1] < 0:  # nonsensical signs -> fall back to a size-only or gap-only fit
        return None
    resid = dT - A @ coef
    return coef, float(np.sqrt(np.mean(resid ** 2)))

rows = []
for i, r in D[D.date.dt.year == 2026].iterrows():
    prev = D[(D.type == r.type) & (D.date < r.date)]
    row = dict(date=r.date.strftime("%Y-%m-%d"), type=r.type, itas=int(r.itas), actual=int(r.crs))
    if len(prev) == 0:
        row.update(naive=None, note="first round of a new category: nothing to go on"); rows.append(row); continue
    last = prev.iloc[-1]; gap = (r.date - last.date).days
    row.update(naive=int(last.crs), prev_size=int(last.itas), gap=gap)
    ff = flow_fit(prev)
    if ff:
        (a, b), sd = ff
        row.update(flow_known=round(last.crs + a * gap - b * r.itas), flow_blind=round(last.crs + a * gap - b * last.itas), flow_sd=sd)
    if r.type == "CEC":
        k = int(CEC.index[CEC.date == r.date][0])
        c = cec_case(k)
        R, L, R0, ntr, res = fit_cec(k)
        pk = cec_pool(c["snap"], c["last_cut"], c["days_since"], c["events"], R, L)[-1]
        cb = cec_case(k, size_override=int(last.itas))
        pb = cec_pool(cb["snap"], cb["last_cut"], cb["days_since"], cb["events"], R, L)[-1]
        sd = float(np.sqrt(np.mean(np.square(res)))) if len(res) >= 3 else 3.0
        row.update(pool_known=int(pk), pool_blind=int(pb), pool_sd=max(sd, 1.5), R=float(R), L=float(L), R0=round(R0), n_train=ntr,
                   snapshot=c["snap"].strftime("%Y-%m-%d"))
    rows.append(row)
    print(row)

json.dump(rows, open("bt_rows.json", "w"), indent=1, default=str)
