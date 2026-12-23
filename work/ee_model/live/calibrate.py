"""Live calibration of stated ranges. Usage: python3 calibrate.py
Reads comparable, unconditional forecasts from accuracy_all.csv. For each type and source:
  z = error / (half-width of the stated range / normal quantile of its level / factor it used)   (z ~ N(0,1) if the ranges are honest)
  factor = sqrt((sum z^2 + N0) / (n + N0))    shrunk toward 1 with N0 = 8 pseudo-rounds, clipped to [0.8, 2.0], so 1-2 misses can't swing it.
factor > 1: ranges were too narrow (models widen them); < 1: too wide. Coverage = share of actual cutoffs inside the range.
Writes live/calibration.json: {type: {source: {...}}}. hc_model.py applies only its own factor to its noise."""
import os, sys, json, numpy as np, pandas as pd
from statistics import NormalDist
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.realpath(__file__)), '..', '..', 'pipeline')))
from scoring_comparability import comparable_forecasts
B = os.environ.get("EE_BASE", "/home/claude"); L = f"{B}/ee_model/live"
N0 = 8.0   # pseudo-rounds: one lucky hit or one big miss cannot swing the ranges much
p = f"{L}/accuracy_all.csv"
d = pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()
out = {}
if len(d):
    d = d[d.low.notna() & d.high.notna() & d.error.notna()].copy()
    d = comparable_forecasts(d)
    if d.duplicated(["round", "type", "source"]).any():
        raise ValueError("Duplicate source forecast for the same round")
    d["level"] = d.level.fillna(0.9)
    d["sd"] = (d.high - d.low) / 2 / d.level.map(lambda l: NormalDist().inv_cdf((1 + l) / 2))
    d["sd"] = d.sd / (d.cal.fillna(1.0) if "cal" in d else 1.0)   # ranges logged after widening: measure against the raw spread, as the factor is applied to it
    d["z"] = d.error / d.sd.clip(lower=0.5)
    d["inside"] = (d.actual >= d.low) & (d.actual <= d.high)
    def summ(g):
        n = len(g); f = float(np.clip(np.sqrt((np.sum(g.z ** 2) + N0) / (n + N0)), 0.8, 2.0))
        return dict(n=n, coverage=round(float(g.inside.mean()), 3), nominal=round(float(g.level.mean()), 2), rms_z=round(float(np.sqrt(np.mean(g.z ** 2))), 2), factor=round(f, 3))
    for t, g in d.groupby("type"):
        out[t] = {s: summ(gs) for s, gs in g.groupby("source")}
json.dump(out, open(f"{L}/calibration.json", "w"), indent=1)
print(json.dumps(out, indent=1) if out else "CALIBRATION: no scored forecasts with ranges yet (factors stay 1.0)")
