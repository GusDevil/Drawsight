"""Size and gap equation (E1), pre-registered Dec 23 2026 for PNP: the round's cutoff ~ 1 + ln(round size) + ln(days since the type's
previous round) + the previous cutoff, least squares on the type's rounds from 2023 that are before the call (expanding window); ln(gap)
is trusted only inside the fitted range, as in the healthcare equation model. A forward-scored challenger: it is shown and scored, and
can only become a candidate while method switching is paused (method_selector)."""
import math
import numpy as np
import pandas as pd

FIT_FROM = pd.Timestamp('2023-01-01')
MIN_ROWS = 8   # 3 coefficients + 5


def call(prev, size, date):
    """E1's cutoff for a round of `size` on `date`, from `prev` (the type's earlier rounds: date, crs, itas, in date order); None if too few"""
    h = prev[prev.date < pd.Timestamp(date)]
    if len(h) < 2: return None
    f = pd.DataFrame(dict(date=h.date.values, y=h.crs.astype(float).values, ls=np.log(h.itas.astype(float).values),
                          lg=np.log(np.maximum(1, h.date.diff().dt.days.values)), prev=h.crs.shift(1).astype(float).values)).iloc[1:]
    tr = f[f.date >= FIT_FROM]
    if len(tr) < MIN_ROWS: return None
    beta = np.linalg.lstsq(np.column_stack([np.ones(len(tr)), tr.ls, tr.lg, tr.prev]), tr.y.values, rcond=None)[0]
    lg = float(np.clip(math.log(max(1, (pd.Timestamp(date) - h.date.iloc[-1]).days)), tr.lg.min(), tr.lg.max()))
    return float(beta @ np.array([1.0, math.log(size), lg, float(h.crs.iloc[-1])]))
