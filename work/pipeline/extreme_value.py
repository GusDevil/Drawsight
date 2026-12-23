"""Lowest-score model for rounds that invite everyone eligible. PNP: each round's size matches IRCC's count of candidates at 601+ the
day before (Dec 2025 - Dec 2026: 1,123 vs 1,110, 955 vs 941, 1,999 vs 2,068), so the cutoff is the lowest nominee's score. The minimum
of N draws from a distribution with an exponential lower tail is Gumbel for minima, located linearly in ln N: fitted by maximum
likelihood on the type's last `window` rounds (oldest first). Walk-forward on PNP rounds since Apr 13 2025 (42): average miss 26.9 vs
31.0 for the mean of the last 3 (better in 21 of 42, t 1.06), its 80% range held 86% at about +/-53."""
import math

import numpy as np
from scipy.optimize import minimize


def quantiles(crs, sizes, size, ps=(0.1, 0.5, 0.9), window=24):
    """Cutoff quantiles for a round of `size`, or None with fewer than 12 earlier rounds."""
    x = np.asarray(crs, float)[-window:]; ln = np.log(np.asarray(sizes, float)[-window:])
    if len(x) < 12: return None
    b0, a0 = np.polyfit(ln, x, 1)

    def nll(th):
        a, b, ls = th; z = (x - a - b * ln) / math.exp(ls)
        return -float(np.sum(z - np.exp(z) - ls))
    a, b, ls = minimize(nll, [a0, b0, math.log(max(float(np.std(x)), 1.0))], method='Nelder-Mead',
                        options=dict(maxiter=4000, xatol=1e-4, fatol=1e-6)).x
    loc, s = a + b * math.log(size), math.exp(ls)
    return [loc + s * math.log(-math.log(1 - p)) for p in ps]   # P(cutoff <= q) = p
