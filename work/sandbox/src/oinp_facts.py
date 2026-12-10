"""Factual cross-check: IRCC open data, Ontario PNP invitees in Express Entry (old Ontario EE streams), base CRS = ITA score - 600,
placed in IRCC's own Nov 22 2026 pool distribution."""
import json, numpy as np, pandas as pd
D = '/home/claude/work/sandbox/data/'
d = pd.read_pickle(D + 'ODP-EE_candidates-ITA_score.pkl'); d['T'] = pd.to_numeric(d['T'], errors='coerce')
out = {}
for y in (2025, 2026):
    x = d[(d.EN_YEAR == y) & (d.EN_PROVINCE_TERRITORY == 'Ontario') & (d.EN_INVITATION_CATEGORY == 'Provincial Nominee Program')]
    v = {}
    for k, n in x.groupby('EN_ITA_SCORE')['T'].sum().items():
        lo = int(k.split()[1]) - 600; v[f'{lo}-{lo + 99}'] = v.get(f'{lo}-{lo + 99}', 0) + (0 if np.isnan(n) else int(n))
    tot = sum(v.values()); out[y] = dict(total=tot, shares={k: round(c / tot, 3) for k, c in sorted(v.items())})
print(json.dumps(out, indent=1)); json.dump(out, open(D + 'oinp_facts.json', 'w'), indent=1)
