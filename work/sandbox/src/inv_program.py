"""Sandbox invitees by program and score band vs IRCC open data (ITA score by program), Jan-Aug 2026 and Apr 13-Dec 2025."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
prm = dict(RN.PRM, **FINAL); prm.update(json.loads(sys.argv[2]) if len(sys.argv) > 2 else {})
rows = []
def hook(P, d, rec):
    inv = P._inv; s, cdn = P.score(d, inv, parts=True); nom = P.nominated[inv]; cec = P.incan[inv] & (cdn >= 1) & ~nom
    for prog, m in (('CEC', cec), ('FSW', ~cec & ~nom)):
        for lo, hi in ((0, 350), (351, 400), (401, 450), (451, 500), (501, 600), (601, 2000)):
            k = int((m & (s >= lo) & (s <= hi)).sum())
            if k: rows.append(dict(date=str((E.D0 + pd.Timedelta(days=int(d))).date()), kind=rec['kind'], prog=prog, band=f'{lo}-{hi}', n=k))
P, snaps, rounds = RN.run(prm, seed=int(sys.argv[1]), verbose=False, hooks=hook)
R = pd.DataFrame(rows); R['year'] = R.date.str[:4]
R26 = R[(R.date >= '2026-01-01') & (R.date <= '2026-06-30')]
sb = R26.pivot_table(index='band', columns='prog', values='n', aggfunc='sum').fillna(0)
d = pd.read_pickle('/home/claude/work/sandbox/data/ODP-EE_candidates-ITA_score.pkl'); d['T'] = pd.to_numeric(d['T'], errors='coerce').fillna(0)
d = d[d.EN_YEAR.astype(str) == '2026']
def band(x):
    lo = int(x.split()[1]); return '0-350' if lo <= 301 else {351: '351-400', 401: '401-450', 451: '451-500', 501: '501-600'}.get(lo, '601-2000')
d['band'] = d.EN_ITA_SCORE.map(band); d['prog'] = d.EN_INVITATION_CATEGORY.map({'Canadian Experience Class': 'CEC', 'Federal Skilled Worker': 'FSW'})
ir = d.dropna(subset=['prog']).pivot_table(index='band', columns='prog', values='T', aggfunc='sum').fillna(0)
out = pd.concat({'IRCC 2026 (open data)': ir, 'sandbox Jan-Jun 2026': sb}, axis=1).fillna(0).astype(int)
print(out.to_string()); print('IRCC totals', ir.sum().to_dict(), '| sandbox', sb.sum().to_dict())
print('by round type, sandbox Jan-Jun 2026, FSW share:', R26.groupby('kind').apply(lambda g: round(g[g.prog == 'FSW'].n.sum() / g.n.sum(), 3)).to_dict())
