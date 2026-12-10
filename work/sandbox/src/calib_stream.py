"""Stream-mix calibration run: score a parameter set against IRCC invitees by program x score band (Jan-Jun 2026 open data),
the healthcare invitees' in-Canada share (IRCC healthcare NOC file, 2025+26: 0.53) and the pool's CEC share (Apr 2025: 0.66,
secondary source), plus the usual cutoff and snapshot scores."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E, tables as TB
from final_bt import FINAL
extra = json.loads(sys.argv[2]); prm = dict(RN.PRM, **FINAL); prm.update(extra); seed = int(sys.argv[1])
rows, hcs, first, hcrows = [], [], {}, []
BANDS = ((351, 400), (401, 450), (451, 500), (501, 600))
def hook(P, d, rec):
    if not first:
        ix = P.ids(); s, cdn = P.score(d, ix, parts=True); first['cec_share'] = float((P.incan[ix] & (cdn >= 1) & ~P.nominated[ix]).mean())
        first['cec_share_by_band'] = {f'{lo}-{hi}': round(float((P.incan[ix] & (cdn >= 1))[(s >= lo) & (s <= hi)].mean()), 2) for lo, hi in ((0, 400), (401, 450), (451, 500), (501, 600))}
    inv = P._inv; s, cdn = P.score(d, inv, parts=True); nom = P.nominated[inv]; cec = P.incan[inv] & (cdn >= 1) & ~nom
    ds = str((E.D0 + pd.Timedelta(days=int(d))).date())
    for prog, m in (('CEC', cec), ('FSW', ~cec & ~nom)):
        for lo, hi in BANDS: rows.append(dict(date=ds, prog=prog, band=f'{lo}-{hi}', n=int((m & (s >= lo) & (s <= hi)).sum())))
    if rec['kind'] == 'Healthcare': hcs.append((ds, int(cec.sum()), int((~cec & ~nom).sum())))
    hcn = np.array([P.codes[c] in TB.HC_2025 for c in P.noc[inv]])
    hcrows.append(dict(date=ds, kind=rec['kind'], cec=int((hcn & cec).sum()), fsw=int((hcn & ~cec & ~nom).sum())))
P, snaps, rounds = RN.run(prm, seed=seed, verbose=False, hooks=hook)
R = pd.DataFrame(rows); WEND = sys.argv[3] if len(sys.argv) > 3 else '2026-06-30'
R26 = R[(R.date >= '2026-01-01') & (R.date <= WEND)]
sb = R26.groupby(['band', 'prog']).n.sum()
IR = {('351-400', 'CEC'): 200, ('351-400', 'FSW'): 2010, ('401-450', 'CEC'): 2330, ('401-450', 'FSW'): 17115,
      ('451-500', 'CEC'): 8340, ('451-500', 'FSW'): 8875, ('501-600', 'CEC'): 43860, ('501-600', 'FSW'): 1710}
cells = {f'{b}|{p}': [int(sb.get((b, p), 0)), v] for (b, p), v in IR.items()}
shares = {b: [round(sb.get((b, 'CEC'), 0) / max(sb.get((b, 'CEC'), 0) + sb.get((b, 'FSW'), 0), 1), 3), round(IR[(b, 'CEC')] / (IR[(b, 'CEC')] + IR[(b, 'FSW')]), 3)] for b in ('351-400', '401-450', '451-500', '501-600')}
tab_err = sum(abs(a - b) for a, b in cells.values()) / sum(IR.values())
H = pd.DataFrame(hcs, columns=['date', 'cec', 'fsw']); H = H[H.date >= '2025-07-01']
hc_in = float(H.cec.sum() / (H.cec.sum() + H.fsw.sum()))
out, RR = RN.scores(rounds, snaps)
RR['date'] = (E.D0 + pd.to_timedelta(RR.day, 'D')).dt.strftime('%Y-%m-%d'); RR['ae'] = (RR.pred - RR.actual).abs()
win = {h: {k: round(float(g.ae.mean()), 2) for k, g in RR[(RR.date >= a) & (RR.date <= b)].groupby('kind') if k in ('CEC', 'French', 'Healthcare')}
       for h, (a, b) in (('fit', ('2025-07-01', '2026-03-31')), ('test', ('2026-04-01', '2026-12-31')))}
nov22 = np.array(snaps[-1]['pred']) - np.array(snaps[-1]['actual'])
t = E.day('2026-11-26'); ix = P.ids(); s, cdn = P.score(t, ix, parts=True); el = P.eligible(t, 'Healthcare', ix, cdn)
HN = pd.DataFrame(hcrows); HN = HN[(HN.date >= '2026-01-01') & (HN.date <= '2026-06-30')]
hc_noc_26h1 = dict(sandbox_cec=int(HN.cec.sum()), sandbox_fsw=int(HN.fsw.sum()), ircc_cec=5310, ircc_fsw=5585,
                   by_kind={k: [int(g.cec.sum()), int(g.fsw.sum())] for k, g in HN.groupby('kind')})
print(json.dumps(dict(cfg=extra, window_end=WEND, cec_share_by_band_sandbox_vs_ircc=shares, hc_noc_26h1=hc_noc_26h1, seed=seed, table_rel_err=round(tab_err, 3), cells=cells, hc_invitee_incan_share=round(hc_in, 3), pool_cec_share_apr2025=round(first['cec_share'], 3),
                      pool_cec_by_band_apr2025=first['cec_share_by_band'], cutoff_mae=win, snap_mape=out['snap_band_mape'], nov22_err=nov22[:-1].astype(int).tolist(),
                      hc_gt491_nov26=int((el & (s > 491)).sum()), hc_gt491_incan=int((el & (s > 491) & P.incan[ix]).sum()))))
