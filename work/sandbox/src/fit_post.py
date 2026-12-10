"""Dec 8: refit the post-reform gain parameters after the Oct 19 occupation reconcile. One replay to just before Nov 3, then each
combination continues from a copy: Nov 3 rescore, events to IRCC's Dec 6 count. Scores: one-step band misses at Nov 22 and Dec 6
(predicted before each reconcile), plus healthcare counts after the Dec 6 reconcile.
Usage: fit_post.py <seed> '<base prm json>' <tag> '<json list of combos>'"""
import sys, json, copy, time, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
seed, base, tag, combos = int(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3], json.loads(sys.argv[4])
prm = {**RN.PRM, **FINAL, **base}
P0, _, R0 = RN.run(prm, seed=seed, verbose=False, stop_before=E.NOV3)
R0 = [dict(day=int(r['day']), kind=r['kind'], pred=int(r['pred']), actual=int(r['actual'])) for r in R0 if r['kind'] != 'PNP' and r.get('actual') is not None and r.get('pred') is not None and r['day'] >= E.day('2026-10-20')]
t0 = P0._t_last; ALL = RN.load_events('2025-04-13', '2100-01-01'); tsnap0 = [e[0] for e in ALL if e[0] <= t0 and e[2] is not None][-1]
EV = [e for e in ALL if e[0] > t0]; lib = P0.lib; P0.lib = None
A6 = np.array([7097, 16290, 45586, 9817, 9932, 10270, 11329, 11828, 12932, 14302, 15352, 12618, 11233, 46437, 779], float)
out = []
for cb in combos:
    t1 = time.time(); P = copy.deepcopy(P0); P.lib = lib; P.p.update(cb); t_prev_ev = t0; t_prev = tsnap0; nov3 = False; rec = dict(combo=cb)
    for d, kind, snap, payload in EV:
        if not nov3 and d >= E.NOV3:
            P.advance(t_prev_ev, E.NOV3)
            if P.p.get('pile_share'): P.set_pile_share(E.NOV3 - 1, P.p['pile_share'])
            P.nov3(E.NOV3); t_prev_ev = E.NOV3; nov3 = True
            ix = P.ids(); s, cdn = P.score(E.NOV3, ix, parts=True); g = P.lm_pts(ix, cdn) + P.offer[ix]; nm = ~P.nominated[ix]
            rec['gainers'] = int((nm & (g > 0)).sum()); rec['gainers_lm'] = int((nm & (P.lm_pts(ix, cdn) > 0)).sum())
        P.advance(t_prev_ev, d); t_prev_ev = d
        if snap is not None:
            sp, corr = P.snapshot(d, snap, t_prev); t_prev = d; ds = str((E.D0 + pd.Timedelta(days=int(d))).date())
            rec.setdefault('misses', []).append((np.array(snap) - np.array(sp)).astype(int).tolist())
            if kind == 'round' and payload[3] == 457:
                ix = P.ids(); s, cdn = P.score(d, ix, parts=True); nm = ~P.nominated[ix]; hc = P.eligible(d, 'Healthcare', ix, cdn) & nm
                rec['hc_total'] = int(hc.sum()); rec['hc_above_491'] = int((hc & (s > 491)).sum()); rec['hc_bands'] = np.bincount(E.band_of(s[hc]), minlength=E.NB)[:E.NB].tolist()
                rec['hc_at_491'] = int((hc & (s == 491)).sum()); rec['hc_ahead_491'] = int((hc & (s == 491) & (P.created[ix] < E.day('2026-01-02'))).sum())
                break
        if kind == 'round':
            typ, n, c, rid = payload
            if typ != 'PNP': rec.setdefault('rounds', list(R0)).append(dict(day=int(d), kind=typ, pred=int(P.predict(d, typ, n)), actual=int(c)))
            P.round(d, typ, n, c)
    m22 = np.array(rec['misses'][0]); m6 = np.array(rec['misses'][1]); rec['miss_nov22'], rec['miss_dec6'] = rec['misses'][0], rec['misses'][1]; del rec['misses']
    rec['nov22_rmse'] = float(np.sqrt(np.mean(m22[2:14] ** 2))); rec['dec6_rmse'] = float(np.sqrt(np.mean(m6[2:14] ** 2)))
    rec['nov22_mape'] = float(np.mean(np.abs(m22[:14]) / A6[:14]) * 100); rec['dec6_mape'] = float(np.mean(np.abs(m6[:14]) / A6[:14]) * 100); rec['secs'] = round(time.time() - t1)
    out.append(rec); print(json.dumps({k: (round(v, 1) if isinstance(v, float) else v) for k, v in rec.items() if not k.startswith('miss') and k != 'hc_bands'}), flush=True)
json.dump(out, open(f'/home/claude/work/sandbox/data/fitpost_{tag}_s{seed}.json', 'w'), indent=1)
