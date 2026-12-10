"""Mirror loop scoreboard: every validated variant, both seeds, against the same checks (all from val_*.json)."""
import json, glob, sys, numpy as np, pandas as pd
D = '/home/claude/work/sandbox/data/'
def ircc(f, col, prog, m):
    d = pd.read_pickle(D + f); d['T'] = pd.to_numeric(d['T'], errors='coerce')
    x = d[(d.EN_YEAR.isin([2025, 2026])) & (d.EN_INVITATION_CATEGORY == prog)].groupby(col)['T'].sum(); v = np.zeros(max(m.values()) + 1)
    for k, i in m.items(): v[i] += x.get(k, 0)
    return v / v.sum()
AG = {'0 to 18 years old': 0, '19 to 29 years old': 1, '30 to 39 years old': 2, '40 to 64 years old': 3, '65 years old or more': 4}
CE = {'Level of education not stated': 0, 'One year post-secondary credential': 1, 'Two year post-secondary credential': 1, "Bachelor's level or three year post-secondary credential": 2, "Master's level or first professional degree": 2, 'Doctoral level': 2}
FE = {'Secondary school not completed': 0, 'Secondary school educational credential': 0, 'One year post-secondary credential': 0, 'Two year post-secondary credential': 0,
      "Bachelor's level or three year post-secondary credential": 1, 'Two or more post-secondary educational credentials (must include 3 year post-secondary)': 1, "Master's level or first professional degree": 2, 'Doctoral level': 3}
P = {'CEC': 'Canadian Experience Class', 'FSW': 'Federal Skilled Worker', 'PNP': 'Provincial Nominee Program'}
T = {(p, 'age'): ircc('ODP-EE_Candidates-AgeGroup.pkl', 'EN_AGE', P[p], AG) for p in P}
T.update({(p, 'cedu'): ircc('ODP-EE_candidates-CdnEduLvl.pkl', 'EN_CANADIAN_EDUCATION_LEVEL', P[p], CE) for p in P})
T[('FSW', 'edu')] = ircc('ODP-EE_candidates-FrnEduLvl.pkl', 'EN_FOREIGN_EDUCATION_LEVEL', P['FSW'], FE)
rows = []
for f in sorted(glob.glob(D + 'val_*_s*.json')):
    r = json.load(open(f)); a = r['invitee_attrs']; dist = {}
    for (p, k), t in T.items():
        v = np.array(a[p][k][:len(t)]); dist[f'{p} {k}'] = float(np.abs(v / max(v.sum(), 1e-9) - t).sum() / 2)    # share of invitees misplaced
    sc = r['scores']
    hb = None
    try:
        S = pd.read_pickle(D + f"inv_{r['tag']}_s{r['seed']}.pkl"); S = S[(S.kind == 'Healthcare')]
        H = [h for h in json.load(open('/home/claude/work/recon/hc_invitee_bands.json'))['rows'] if h['itas'] >= 1000 and h['round_date'] >= '2025-08']
        G = [g for d, g in S.groupby('date') if len(g) >= 1000]
        e = []; top = [0, 0]
        for g, h in zip(G, H):
            sc_ = g.score.values
            for b, lo, hi in (('481-490', 481, 490), ('491-500', 491, 500)): e.append(abs(((sc_ >= lo) & (sc_ <= hi)).sum() - h[b]))
            top[0] += ((sc_ >= 481) & (sc_ <= 500)).sum(); top[1] += h['481-490'] + h['491-500']
        hb = (float(np.mean(e)), top[0] / top[1])
    except Exception as ex: pass
    rows.append(dict(tag=r['tag'], seed=r['seed'], CEC=sc['CEC']['mae'], HC=sc['Healthcare']['mae'], HC_bias=sc['Healthcare']['bias'], French=sc['French']['mae'],
                     snap=round(100 * r['snap_mape_pre'], 2), nov22=round(r['nov22']['rmse_351_600']), dec6=round(r['dec6']['rmse_351_600']) if r.get('dec6') else None, attr_CEC_FSW=round(100 * np.mean([v for k, v in dist.items() if not k.startswith('PNP')]), 1),
                     attr_PNP=round(100 * np.mean([v for k, v in dist.items() if k.startswith('PNP')]), 1), hc_band_err=round(hb[0]) if hb else None, hc_481_500_ratio=round(hb[1], 2) if hb else None))
R = pd.DataFrame(rows); M = R.groupby('tag').mean(numeric_only=True).drop(columns='seed').round(2)
order = [t for t in sys.argv[1:] if t in M.index] or list(M.index); M = M.loc[order]
print(M.to_string()); M.to_json(D + 'mirror_scoreboard.json', orient='index', indent=1)
# composite: each check divided by the published model's value (base), equal weights; lower is better
b = M.loc['base'] if 'base' in M.index else M.iloc[0]
J = (M.CEC / b.CEC + M.HC / b.HC + M.French / b.French + M.snap / b.snap + M.nov22 / b.nov22 + M.hc_band_err / b.hc_band_err
     + (1 - M.hc_481_500_ratio).abs() / abs(1 - b.hc_481_500_ratio) + M.attr_CEC_FSW / b.attr_CEC_FSW + M.attr_PNP / b.attr_PNP) / 9
M['composite'] = J.round(3); print(M[['composite']].sort_values('composite').T.to_string()); M.to_json(D + 'mirror_scoreboard.json', orient='index', indent=1)
