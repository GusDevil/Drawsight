"""Who gets provincial nominations? The sandbox picked nominees with weight exp(beta*(score-450)/100) x in-Canada boost, with beta
learned from PNP round cutoffs (the LOWEST nominee) -- which dragged the bulk far too low (2026: 55% of nominees <=300 vs IRCC 5%).
Fit beta and the boost to IRCC's open data on PNP invitees instead: base score (ITA score - 600), age group, Canadian education."""
import sys, json, itertools, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
D = '/home/claude/work/sandbox/data/'; extra = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
def ircc(f, col, prog, m):
    d = pd.read_pickle(D + f); d['T'] = pd.to_numeric(d['T'], errors='coerce')
    x = d[(d.EN_YEAR.isin([2025, 2026])) & (d.EN_INVITATION_CATEGORY == prog)].groupby(col)['T'].sum(); v = np.zeros(max(m.values()) + 1)
    for k, i in m.items(): v[i] += x.get(k, 0)
    return v / v.sum()
PN = 'Provincial Nominee Program'
t_score = ircc('ODP-EE_candidates-ITA_score.pkl', 'EN_ITA_SCORE', PN, {'Score 801 - 900': 0, 'Score 701 - 800': 0, 'Score 901 - 1000': 1, 'Score 1001 - 1100': 2, 'Score 1101 - 1200': 3})
t_age = ircc('ODP-EE_Candidates-AgeGroup.pkl', 'EN_AGE', PN, {'19 to 29 years old': 0, '30 to 39 years old': 1, '40 to 64 years old': 2})
t_ced = ircc('ODP-EE_candidates-CdnEduLvl.pkl', 'EN_CANADIAN_EDUCATION_LEVEL', PN, {'Level of education not stated': 0, 'One year post-secondary credential': 1,
             'Two year post-secondary credential': 1, "Bachelor's level or three year post-secondary credential": 2, "Master's level or first professional degree": 2, 'Doctoral level': 2})
print('IRCC PNP 2025+26: base <=300/301-400/401-500/501+', t_score.round(3), '| age', t_age.round(3), '| cdn edu none/1-2yr/3yr+', t_ced.round(3))
res = []
for when in ('2025-09-01', '2026-06-01'):
    P, _, _ = RN.run(dict(RN.PRM, **FINAL, **extra), seed=7, verbose=False, stop_before=E.day(when)); t = E.day(when)
    ix = P.ids(); ix = ix[~P.nominated[ix]]; s = P.score(t, ix); age = ((t - P.birth[ix]) / 365.25).astype(int); inc = P.incan[ix]
    sb = np.digitize(s, [301, 401, 501]); ab = np.digitize(age, [30, 40]); cb = np.where(P.cedu[ix] == 0, 0, np.where(P.cedu[ix] == 15, 1, 2))
    print(when, 'replay nom_beta now', round(P.nom_beta, 2), flush=True)
    for beta, boost in itertools.product([-1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0], [1.0, 2.0, 3.0, 5.0, 8.0]):
        w = np.exp(beta * (s - 450) / 100.0) * np.where(inc, boost, 1.0); w = w / w.sum()
        fs = np.bincount(sb, w, 4); fa = np.bincount(ab, w, 3); fc = np.bincount(cb, w, 3)
        err = float(((fs - t_score) ** 2).sum() + ((fa - t_age) ** 2).sum() + ((fc - t_ced) ** 2).sum())
        res.append(dict(when=when, beta=beta, boost=boost, err=err, score=fs.round(3).tolist(), age=fa.round(3).tolist(), cedu=fc.round(3).tolist(), in_share=round(float(w[inc].sum()), 3)))
R = pd.DataFrame(res); A = R.groupby(['beta', 'boost']).err.mean().sort_values()
print(A.head(8).round(4).to_string())
b = A.index[0]; print('best', b); print(R[(R.beta == b[0]) & (R.boost == b[1])].to_string())
json.dump(dict(best=dict(beta=b[0], boost=b[1]), targets=dict(score=t_score.tolist(), age=t_age.tolist(), cedu=t_ced.tolist()), grid=res), open(D + 'fit_nom.json', 'w'), indent=1)
