"""The category eligibility of a replay's invitations, counted the way IRCC counts it (PNP invitations left out; a candidate can count in
several categories). sandbox/src/category_bt.py records it after every round; pipeline/pool_fit.py scores it against IRCC's figures.
It only reads the pool, so the replay is unchanged."""
import numpy as np, pandas as pd
import engine as E, tables as TB


def recorder():
    """-> (shares, hook): pass hook to run.run(hooks=...); shares fills as {year: {first, last, rounds: {round type: {n, union, eligible}}}}."""
    shares = {}

    def hook(P, d, rec):
        dt = E.D0 + pd.Timedelta(days=int(d)); inv = P._inv[~P.nominated[P._inv]]
        _, cdn = P.score(d, inv, parts=True)
        el = {c: P.eligible(d, c, inv, cdn) for c in [c for c in TB.cat_sets(dt) if c in P.cats] + ['French']}
        y = shares.setdefault(str(dt.year), dict(first=str(dt.date()), rounds={})); y['last'] = str(dt.date())
        a = y['rounds'].setdefault(rec['kind'], dict(n=0, union=0, eligible={}))
        a['n'] += int(len(inv)); a['union'] += int(np.logical_or.reduce([np.zeros(len(inv), bool)] + list(el.values())).sum())
        for c, m in el.items():
            a['eligible'][c] = a['eligible'].get(c, 0) + int(m.sum())
    return shares, hook
