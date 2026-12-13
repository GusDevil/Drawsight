"""Generated forecasting methods shared by the weekly search (innovate.py), the method selector and the site export.
Each generated method is a function of the base methods' calls for a round and of the type's earlier rounds only (nested walk-forward),
so its test results are honest and the site can compute the same method for the next round."""
import itertools
import numpy as np
BASE = ['simulation', 'ensemble', 'last_size_adj', 'mean_last3', 'repeat_last']
MIN_PRIOR = 3
def nested(rows, make_pred):
    """rows in time order; make_pred(prior_rows, row) -> forecast or None. Returns list of (row, pred)."""
    out = []
    for i, r in enumerate(rows):
        p = make_pred(rows[:i], r)
        if p is not None: out.append((r, p))
    return out
def mae(pairs): return float(np.mean([abs(p - r['actual']) for r, p in pairs])) if pairs else None
def gen_methods(tp, rows):
    M = {}
    for a, b in itertools.combinations(BASE, 2):
        def mk(prior, r, a=a, b=b):
            if a not in r or b not in r: return None
            pr = [x for x in prior if a in x and b in x]
            if len(pr) < MIN_PRIOR: return None
            best = min((w / 10 for w in range(11)), key=lambda w: np.mean([abs(w * x[a] + (1 - w) * x[b] - x['actual']) for x in pr]))
            return best * r[a] + (1 - best) * r[b]
        M[f'blend({a}, {b})'] = mk
    for a in BASE:
        def mk(prior, r, a=a):
            if a not in r: return None
            pr = [x for x in prior if a in x]
            if len(pr) < MIN_PRIOR: return None
            return r[a] - np.mean([x[a] - x['actual'] for x in pr])
        M[f'bias_fix({a})'] = mk
    def rec(prior, r):
        hist = [x['actual'] for x in prior]
        if len(hist) < 8: return None
        def wf_k(k):
            errs = [abs(np.mean(hist[j - k:j]) - hist[j]) for j in range(k, len(hist))]
            return np.mean(errs) if errs else 1e9
        k = min(range(2, 7), key=wf_k)
        return float(np.mean(hist[-k:]))
    M['recency(k chosen on earlier rounds)'] = rec
    def med(prior, r):
        v = [r[a] for a in BASE if a in r]
        return float(np.median(v)) if len(v) >= 3 else None
    M['median_all'] = med
    return M

def names():
    return list(gen_methods('', []).keys())


def predict(name, prior_rows, base_values):
    """Forecast for the next round: prior_rows are all earlier rounds (with 'actual' and base method values), base_values the base methods' calls."""
    mk = gen_methods('', prior_rows)[name]
    v = mk(prior_rows, base_values)
    return None if v is None else float(v)


def nested_pairs(rows, name):
    """[(row, prediction)] for every round the method can forecast from earlier rounds only."""
    return nested(rows, gen_methods('', rows)[name])
