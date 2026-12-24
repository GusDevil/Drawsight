"""Research calibration experiment using local invitee-data files.
It fits template weights to IRCC invitee data for 2025 and 2026 year-to-date by program, keeping
sampling within each score exact. The local input vintage is not pinned; these pooled,
later-period targets are not valid inputs for earlier historical backtests without dated
source vintages. The captured age table reports only ages 19-64; the absence of an under-19
group is not, by itself, evidence of a zero share. Suppression and rounding also mean reported
age shares are not exact.

A Canadian credential cannot exceed the highest education (cedu 30 needs bachelor's or higher,
cedu 15 needs a post-secondary credential). The age >=19 filter below remains a model assumption,
not a validated population fact.
Usage: python3 calib_lib.py <invitee pickle> <out weights> [<previous weights> <measured-vs-target damping>]"""
import sys, json, numpy as np, pandas as pd
D = '/home/claude/work/sandbox/data/'
z = np.load(D + 'library.npz'); C = ['in', 'ab', 'in_fr', 'ab_fr']
L = {c: {k.split('__')[1]: z[k] for k in z.files if k.startswith(c + '__')} for c in C}
AG = ['19-29', '30-39', '40-64']
def agi(a): return np.where(a <= 29, 0, np.where(a <= 39, 1, 2))
def egi(e): return np.where(e <= 2, 0, np.where(e <= 4, 1, np.where(e == 5, 2, 3)))       # FSW foreign education: <bach, bach, master, PhD
def cgi(c): return np.where(c == 0, 0, np.where(c == 15, 1, 2))                              # CEC Canadian education: none, 1-2 yr, 3+ yr
# ---- IRCC targets (shares; pooled 2025 + 2026 year-to-date by counts)
def ircc(f, col, prog, mapping):
    d = pd.read_pickle(D + f); d['T'] = pd.to_numeric(d['T'], errors='coerce')
    x = d[(d.EN_YEAR.isin([2025, 2026])) & (d.EN_INVITATION_CATEGORY == prog)].groupby(col)['T'].sum()
    v = np.zeros(max(mapping.values()) + 1)
    for k, i in mapping.items(): v[i] += x.get(k, 0)
    return v / v.sum()
AGEMAP = {'19 to 29 years old': 0, '30 to 39 years old': 1, '40 to 64 years old': 2}
T = dict(cec_age=ircc('ODP-EE_Candidates-AgeGroup.pkl', 'EN_AGE', 'Canadian Experience Class', AGEMAP),
         fsw_age=ircc('ODP-EE_Candidates-AgeGroup.pkl', 'EN_AGE', 'Federal Skilled Worker', AGEMAP),
         cec_cedu=ircc('ODP-EE_candidates-CdnEduLvl.pkl', 'EN_CANADIAN_EDUCATION_LEVEL', 'Canadian Experience Class',
                       {'Level of education not stated': 0, 'One year post-secondary credential': 1, 'Two year post-secondary credential': 1,
                        "Bachelor's level or three year post-secondary credential": 2, "Master's level or first professional degree": 2, 'Doctoral level': 2}),
         fsw_edu=ircc('ODP-EE_candidates-FrnEduLvl.pkl', 'EN_FOREIGN_EDUCATION_LEVEL', 'Federal Skilled Worker',
                      {'Secondary school not completed': 0, 'Secondary school educational credential': 0, 'One year post-secondary credential': 0,
                       'Two year post-secondary credential': 0, "Bachelor's level or three year post-secondary credential": 1,
                       'Two or more post-secondary educational credentials (must include 3 year post-secondary)': 1,
                       "Master's level or first professional degree": 2, 'Doctoral level': 3}))
# ---- invitee scores by class (from the sandbox replay; cutoffs are exact so the score mix is IRCC's)
REBUILD = sys.argv[1] == '--rebuild'      # python3 calib_lib.py --rebuild <out.npz> <factors.json>: weights from saved factors only
S = pd.read_pickle(sys.argv[1]) if not REBUILD else pd.DataFrame(columns=['date', 'prog', 'fr', 'score']); S = S[(S.date >= '2025-01-01') & (S.date <= '2026-09-30') & (S.prog.isin(['CEC', 'FSW']))]
S['cls'] = np.where(S.prog == 'CEC', np.where(S.fr, 'in_fr', 'in'), np.where(S.fr, 'ab_fr', 'ab'))
# ---- hard constraints and cell indices
base = {}; cell = {}
for c in C:
    a, e, ce = L[c]['age'], L[c]['edu'], L[c]['cedu']
    ok = (a >= 19) & ~((ce == 30) & (e < 3)) & ~((ce == 15) & (e < 1))
    base[c] = ok.astype(float); cell[c] = (agi(a), egi(e), cgi(ce))
fam = {'in': 'in', 'in_fr': 'in', 'ab': 'ab', 'ab_fr': 'ab'}
F = {'in': [np.ones(3), np.ones(3)], 'ab': [np.ones(3), np.ones(4)]}      # in: age x cedu ; ab: age x edu
if len(sys.argv) > 3:      # refine from a measured replay: start from previous factors
    F = {k: [np.array(v) for v in vv] for k, vv in json.load(open(sys.argv[3].replace('.npz', '.json')))['factors'].items()}
def weights(c):
    f = fam[c]; A, B = F[f]; ai, ei, ci = cell[c]
    return base[c] * A[ai] * (B[ci] if f == 'in' else B[ei])
if REBUILD:
    np.savez_compressed(sys.argv[2], **{c: weights(c).astype(np.float32) for c in C}); print('rebuilt', sys.argv[2]); sys.exit()
def expected(f, which):
    """expected invitee share of age (which=0) or cedu/edu (which=1) cells for program family f, at the invitees' scores"""
    tot = np.zeros(3 if (which == 0 or f == 'in') else 4)
    for c in [k for k in C if fam[k] == f]:
        sc = S[S.cls == c].score.values
        if not len(sc): continue
        crs = L[c]['crs']; w = weights(c); ai, ei, ci = cell[c]; k = ai if which == 0 else (ci if f == 'in' else ei)
        idx = np.clip(np.searchsorted(crs, np.arange(1202)), 0, len(crs))
        cnt = np.bincount(np.clip(sc, 0, 1200), minlength=1201)
        cw = np.zeros((len(tot), len(crs) + 1))
        for j in range(len(tot)): cw[j, 1:] = np.cumsum(w * (k == j))
        for s0 in np.flatnonzero(cnt):
            lo, hi = idx[max(s0 - 2, 0)], idx[min(s0 + 3, 1201)]
            v = cw[:, hi] - cw[:, lo]
            if v.sum() > 0: tot += cnt[s0] * v / v.sum()
    return tot / tot.sum()
tg = {('in', 0): T['cec_age'], ('in', 1): T['cec_cedu'], ('ab', 0): T['fsw_age'], ('ab', 1): T['fsw_edu']}
for it in range(12):
    for (f, which), t in tg.items():
        e = expected(f, which); F[f][which] = F[f][which] * (t / np.maximum(e, 1e-9)) ** 0.7
        F[f][which] /= F[f][which].mean()
    if it % 3 == 2: print('iter', it, {f'{f}{w}': np.round(expected(f, w), 3).tolist() for (f, w) in tg})
rep = {f'{f}{w}': dict(target=np.round(t, 3).tolist(), fitted=np.round(expected(f, w), 3).tolist()) for (f, w), t in tg.items()}
np.savez_compressed(sys.argv[2], **{c: weights(c).astype(np.float32) for c in C})
json.dump(dict(factors={k: [v.tolist() for v in vv] for k, vv in F.items()}, fit=rep, removed={c: float(1 - base[c].mean()) for c in C}),
          open(sys.argv[2].replace('.npz', '.json'), 'w'), indent=1)
print(json.dumps(rep)); print('templates removed by hard constraints:', {c: round(float(1 - base[c].mean()), 3) for c in C})
