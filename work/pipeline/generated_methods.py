"""Generated forecasting methods shared by the weekly search (innovate.py), the method selector and the site export.
Each generated method uses base-method calls and earlier rounds only. Base calls can be reconstructed and may use actual round
sizes, so nested selection alone does not make the overall comparison prospective."""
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
    def shrunk(prior, r, a='simulation', b='ensemble'):
        # average of the two, each minus its earlier average miss shrunk toward zero by how clear that bias is (empirical Bayes:
        # weight = tau2 / (tau2 + s2), s2 = variance of the mean miss, tau2 = max(mean^2 - s2, 0)); no clear bias -> no correction
        if a not in r or b not in r: return None
        pr = [x for x in prior if a in x and b in x]
        if len(pr) < MIN_PRIOR: return None
        def fix(k):
            e = np.array([x[k] - x['actual'] for x in pr]); s2 = e.var(ddof=1) / len(e); tau2 = max(e.mean() ** 2 - s2, 0.0)
            return e.mean() * tau2 / (tau2 + s2) if tau2 + s2 > 0 else 0.0
        return (r[a] - fix(a) + r[b] - fix(b)) / 2
    M['shrunk_bias_fix(simulation, ensemble)'] = shrunk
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

def conformal80(errs):
    """80% margin from earlier misses (split conformal): the ceil((n+1) x 0.8)-th smallest holds at least 80% of the time if misses are
    exchangeable. Below 4 misses that rank does not exist; the largest miss is used and the guarantee does not apply."""
    e = sorted(float(x) for x in errs)
    return e[min(int(np.ceil((len(e) + 1) * 0.8)), len(e)) - 1]


def aci(errs, level=0.8, gamma=0.05):
    """Margin at the given level that adapts to recent hits and misses (adaptive conformal inference, Gibbs and Candes 2021). Walking
    through the misses in time order, the miss rate target is 1 - level and the level moves by gamma x (target - missed) after each
    one: widen after a miss, narrow while calls hold. errs must be in time order; with gamma=0 it is split conformal. When
    ceil((n+1) x level) > n (e.g. under 19 misses at 95%) that rank does not exist and the largest miss is returned."""
    e = [float(x) for x in errs]; tgt = 1 - level
    def at(past, a):
        s = sorted(past); k = int(np.ceil((len(s) + 1) * min(max(1 - a, 0.0), 1.0)))
        return s[-1] if k > len(s) else (s[k - 1] if k >= 1 else 0.0)
    a = tgt
    for t in range(4, len(e)):
        a += gamma * (tgt - (e[t] > at(e[:t], a)))
    return at(e, a)


def aci80(errs, gamma=0.05):
    """80% adaptive conformal margin (see aci). Walk-forward (Jul 2025 to Dec 2026), gamma 0.05 kept coverage at or above split
    conformal with narrower margins: CEC 4.3 -> 3.9, French 15.5 -> 12.6, Healthcare 4.5 -> 4.2, PNP 55.8 -> 55.4."""
    return aci(errs, 0.8, gamma)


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
