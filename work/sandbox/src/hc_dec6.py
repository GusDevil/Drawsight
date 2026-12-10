"""Dec 8: healthcare-eligible candidates by band in the sandbox pool reconciled to IRCC's Dec 6 2026 count (published with round 457
on Dec 7; the reconcile is applied before that PNP round). Nominees excluded. Also finer bands near 491 and the rank of score 491.
Usage: hc_dec6.py <seed> '<prm json>' <tag>"""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
seed, extra, tag = int(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3]
prm = {**RN.PRM, **FINAL, **extra}; NB = E.NB; LAB = [f'{lo}-{hi}' if hi < 2000 else '601+' for _, lo, hi in E.BANDS]
EV = RN.load_events('2026-10-20', '2100-01-01'); d_start = EV[0][0]
P, _, _ = RN.run(prm, seed=seed, verbose=False, stop_before=d_start)
ALL = RN.load_events('2025-04-13', '2100-01-01'); prev = [e for e in ALL if e[0] < d_start]
t = P._t_last; t_snap = [e[0] for e in prev if e[2] is not None][-1]; nov3 = False; R = dict(tag=tag, seed=seed, bands=LAB)
FINE = [(441, 450), (451, 460), (461, 470), (471, 475), (476, 480), (481, 485), (486, 490), (491, 491), (492, 495), (496, 500), (501, 510), (511, 520), (521, 540), (541, 560), (561, 600)]
for d, kind, snap, payload in EV:
    if not nov3 and d >= E.NOV3:
        P.advance(t, E.NOV3)
        if prm.get('pile_share'): P.set_pile_share(E.NOV3 - 1, prm['pile_share'])
        P.nov3(E.NOV3); t = E.NOV3; nov3 = True
    P.advance(t, d); t = d
    if snap is not None:
        P.snapshot(d, snap, t_snap); t_snap = d
        if payload[3] == 457:
            ix = P.ids(); s, cdn = P.score(d, ix, parts=True); nm = ~P.nominated[ix]; hc = P.eligible(d, 'Healthcare', ix, cdn) & nm
            R['pool'] = np.bincount(E.band_of(s[nm]), minlength=NB)[:NB].tolist(); R['ircc'] = [int(x) for x in snap]
            R['hc'] = np.bincount(E.band_of(s[hc]), minlength=NB)[:NB].tolist(); R['hc_total'] = int(hc.sum())
            R['fine'] = {f'{a}-{b}' if a != b else f'{a}': int((hc & (s >= a) & (s <= b)).sum()) for a, b in FINE}
            R['hc_above_491'] = int((hc & (s > 491)).sum()); R['hc_at_491'] = int((hc & (s == 491)).sum())
            R['hc_at_491_before_ref'] = int((hc & (s == 491) & (P.created[ix] < E.day('2026-01-02'))).sum())
            R['hc_incan_above_491'] = int((hc & (s > 491) & P.incan[ix]).sum())
            R['hc_492_500'] = int((hc & (s >= 492) & (s <= 500)).sum())
            break
    typ, n, c, rid = payload; P.round(d, typ, n, c)
json.dump(R, open(f'/home/claude/work/sandbox/data/hcdec6_{tag}_s{seed}.json', 'w'), indent=1)
print('ok', tag, seed, R.get('hc_total'), R.get('hc_above_491'))
