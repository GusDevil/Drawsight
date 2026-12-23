"""Score bands of the people each healthcare round actually invited, measured from IRCC's whole-pool snapshots.
Band removal = -(change across the round window - normal drift for that band over the same days, from earlier windows only).
Only windows whose other low-cutoff draws are none (CEC/PNP only take 500+/PNP people).
Built Dec 2 2026 from IRCC rounds to Nov 30 2026; tests/provenance_test.py rebuilds it from those rounds and compares.
Run from work/ (a rerun today uses every round in the file, so it adds later windows)."""
import pandas as pd, numpy as np, json
r = pd.read_csv('ee_model/data/ircc_rounds.csv', parse_dates=['date', 'asof'])
r = r[r.date >= '2024-09-01'].copy()
B = {'dd4': '491-500', 'dd5': '481-490', 'dd6': '471-480', 'dd7': '461-470', 'dd8': '451-460'}
snaps = r.drop_duplicates('asof')[['asof'] + list(B)].sort_values('asof').reset_index(drop=True)
low = r[(~r.type.isin(['PNP', 'CEC'])) & (r.crs <= 520)]
W = []
for i in range(len(snaps) - 1):
    a, b = snaps.loc[i], snaps.loc[i + 1]
    ins = low[(low.date > a['asof']) & (low.date <= b['asof'])]
    row = dict(a=a['asof'], b=b['asof'], days=(b['asof'] - a['asof']).days, draws=list(zip(ins.type, ins.crs, ins.itas)), clean=len(ins) == 0)
    for k in B: row[k] = b[k] - a[k]
    W.append(row)
W = pd.DataFrame(W)
cl = W[W.clean & (W.days > 0)]
drift = {k: cl[k].sum() / cl.days.sum() for k in B}
sd = {k: float(np.std(cl[k] - drift[k] * cl.days, ddof=1)) for k in B}
print('clean windows', len(cl), {B[k]: f"{drift[k]:+.1f}/d sd{sd[k]:.0f}" for k in B})
res = []
for _, w in W.iterrows():
    hc = [d for d in w.draws if d[0] == 'Healthcare']
    others = [d for d in w.draws if d[0] not in ('Healthcare', 'Physicians')]
    if len(hc) != 1 or others: continue
    t, cut, n = hc[0]
    # Dec 23 audit: the normal drift comes only from clean windows that ended before this round's window (it used every window to
    # Nov 30 2026 for every round, so a 2025 lesson knew 2026 drift); rounds with fewer than 3 such windows teach nothing
    prior = cl[cl.b <= w.a]
    if len(prior) < 3: continue
    dr = {k: prior[k].sum() / prior.days.sum() for k in B}
    rem = {B[k]: -(w[k] - dr[k] * w.days) for k in B}
    above = sum(v for k, v in rem.items() if int(k[:3]) > cut)     # bands entirely above the cutoff
    part = [k for k in rem if int(k[:3]) <= cut <= int(k[4:])]
    rowp = dict(round_date=str(w.b.date()), cut=int(cut), itas=int(n), phys=[d for d in w.draws if d[0] == 'Physicians'],
                **{k: round(v) for k, v in rem.items()}, above_501_implied=round(n - above - (rem[part[0]] if part else 0)))
    res.append(rowp)
df = pd.DataFrame(res)
pd.set_option('display.width', 250)
print(df.to_string(index=False))
json.dump(dict(drift=drift, sd=sd, rows=res), open('recon/hc_invitee_bands.json', 'w'), indent=1, default=str)
