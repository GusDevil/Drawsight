"""French, healthcare, PNP: test cutoff models walk-forward from Jul 2025.
Pick on rounds before Jul 1, 2026 (dev); score on Jul 1-Oct 27, 2026 (holdout)."""
import numpy as np, pandas as pd, json
D = pd.read_csv("draws_all.csv", parse_dates=["date"])
CUT = pd.Timestamp(2026, 7, 1); START = pd.Timestamp(2025, 7, 1)

def naive(prev, g, n): return prev.crs.iloc[-1]

def flow(prev, g, n):
    if len(prev) < 4: return None
    p = prev.iloc[-11:]
    gg = p.date.diff().dt.days.values[1:]; nn = p.itas.values[1:].astype(float); dT = p.crs.diff().values[1:]
    A = np.c_[gg, -nn]; coef, *_ = np.linalg.lstsq(A, dT, rcond=None)
    if coef[0] < 0 or coef[1] < 0: return None
    return prev.crs.iloc[-1] + coef[0] * g - coef[1] * n

def level(prev, g, n, k=10):
    """T = c + a*ln(days since previous round) - b*(invitations/1000), fitted on the last k rounds."""
    if len(prev) < 5: return None
    p = prev.iloc[-(k + 1):]
    gg = p.date.diff().dt.days.values[1:]; nn = p.itas.values[1:] / 1000; T = p.crs.values[1:]
    A = np.c_[np.ones(len(T)), np.log(gg), -nn]
    coef, *_ = np.linalg.lstsq(A, T, rcond=None)
    if coef[1] < 0 or coef[2] < 0:
        A2 = np.c_[np.ones(len(T)), np.log(gg)]; c2, *_ = np.linalg.lstsq(A2, T, rcond=None)
        if c2[1] < 0: return None
        return c2[0] + c2[1] * np.log(g)
    return coef[0] + coef[1] * np.log(g) - coef[2] * n / 1000

def med4(prev, g, n): return float(np.median(prev.crs.values[-4:]))
def mean8(prev, g, n): return float(np.mean(prev.crs.values[-8:]))

MODELS = {"repeat last": naive, "simple (current)": flow, "level": level, "median of last 4": med4, "mean of last 8": mean8}
def ens(*names):
    def f(prev, g, n):
        vals = [MODELS[m](prev, g, n) for m in names]
        vals = [v for v in vals if v is not None]
        return float(np.mean(vals)) if vals else None
    return f
MODELS["level + repeat (avg)"] = ens("level", "repeat last")
MODELS["level + simple + repeat (avg)"] = ens("level", "simple (current)", "repeat last")

res = {}
for typ in ["French", "Healthcare", "PNP"]:
    G = D[D.type == typ].reset_index(drop=True)
    rows = []
    for i in range(len(G)):
        if G.date[i] < START: continue
        prev = G.iloc[:i]
        if len(prev) == 0: continue
        g = (G.date[i] - prev.date.iloc[-1]).days
        row = dict(date=str(G.date[i].date()), itas=int(G.itas[i]), actual=int(G.crs[i]), gap=g, hold=bool(G.date[i] >= CUT))
        for name, f in MODELS.items():
            k = f(prev, g, G.itas[i]); b = f(prev, g, prev.itas.iloc[-1])
            row[name] = None if k is None else round(float(k), 1)
            row[name + " |blind"] = None if b is None else round(float(b), 1)
        rows.append(row)
    res[typ] = rows
    df = pd.DataFrame(rows)
    print(f"\n{typ}: {len(df)} test rounds ({(~df.hold).sum()} dev, {df.hold.sum()} holdout)")
    for name in MODELS:
        for suffix in ("", " |blind"):
            col = name + suffix
            e = (df[col].fillna(df["repeat last" + suffix]) - df.actual)  # fall back to repeat when a model can't run
            ed, eh = e[~df.hold], e[df.hold]
            print(f"  {col:36s} MAE {e.abs().mean():5.1f}  dev {ed.abs().mean():5.1f}  hold {eh.abs().mean():5.1f}  within3 {np.mean(e.abs()<=3):4.0%}  within5 {np.mean(e.abs()<=5):4.0%}  within10 {np.mean(e.abs()<=10):4.0%}")
json.dump(res, open("cat_improve.json", "w"), indent=1)
