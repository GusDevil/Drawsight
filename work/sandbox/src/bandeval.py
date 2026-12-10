import sys, numpy as np, pandas as pd, json
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
prm = dict(RN.PRM, eta_cec=1.4, om_cec=0.6, eta_fr=1.4, om_fr=0.6, eta_cat=1.4, om_cat=0.6, win=30, learn_inflow=0.25, shrink=0.04)
extra = json.loads(sys.argv[2]); prm.update(extra); seed = int(sys.argv[1])
J = {r['round_date']: r for r in json.load(open('/home/claude/work/recon/hc_invitee_bands.json'))['rows']}
B = (('471-480', 471, 480), ('481-490', 481, 490), ('491-500', 491, 500), ('above_501_implied', 501, 5000))
bl = []
def hook(P, d, rec):
    if rec['kind'] != 'Healthcare': return
    row = next((r for k, r in J.items() if 0 <= E.day(k) - d <= 30 and int(r['itas']) == rec['size']), None)
    if row is None: return
    sv = P.score(d, P._inv)
    for b, lo, hi in B:
        if hi < rec['actual']: continue
        bl.append(dict(date=str((E.D0 + pd.Timedelta(days=int(d))).date()), band=b, ircc=float(row[b]), sb=int(((sv >= lo) & (sv <= hi)).sum())))
P, snaps, rounds = RN.run(prm, seed=seed, verbose=False, hooks=hook)
R = pd.DataFrame(rounds); R['date'] = E.D0 + pd.to_timedelta(R.day, 'D'); R['err'] = R.pred - R.actual
out = dict(cfg=extra, seed=seed)
for half, (a, b) in (('fit', ('2025-07-01', '2026-03-31')), ('test', ('2026-04-01', '2026-12-31'))):
    g = R[(R.date >= a) & (R.date <= b)]
    out[half] = {k: round(float(x.err.abs().mean()), 2) for k, x in g.groupby('kind') if k in ('CEC', 'French', 'Healthcare', 'STEM', 'Trades')}
H = R[R.kind == 'Healthcare']; out['hc_err'] = dict(zip(H.date.dt.strftime('%Y-%m-%d'), H.err.astype(int).tolist()))
BL = pd.DataFrame(bl); BL['ae'] = (BL.sb - BL.ircc).abs()
out['band_mae_fit'] = round(float(BL[(BL.date >= '2025-07-01') & (BL.date <= '2026-03-31')].ae.mean()), 1); out['band_mae_test'] = round(float(BL[BL.date >= '2026-04-01'].ae.mean()), 1)
out['b501_2026'] = BL[(BL.band == 'above_501_implied') & (BL.date >= '2026-01-01')][['ircc', 'sb']].values.tolist()
print(json.dumps(out))
