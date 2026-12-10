"""Dec 9 ~00:55: response matrix for the inverse solve (owner's question: infer the 10-point split inside IRCC's 50-point occupation ranges
from the post-gain counts). Tags every block on Oct 19 (occupation group: healthcare yes/no x Nov 3 tier 0/20/40/70; 10-point band; CEC),
replays to IRCC's Nov 22 count and records where each tagged block is then (band, or gone). Writes data/inv_resp_s<seed>.npz.
Usage: inverse_resp.py <seed> '<base prm json>'"""
import sys, json, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
seed, base = int(sys.argv[1]), json.loads(sys.argv[2]); PFX = sys.argv[3] if len(sys.argv) > 3 else 'inv_resp'; prm = {**RN.PRM, **FINAL, **base, 'occ_tag': True}
P, _, _ = RN.run(prm, seed=seed, verbose=False, stop_before=E.NOV3)
t0 = P._t_last; ALL = RN.load_events('2025-04-13', '2100-01-01'); t_prev = [e[0] for e in ALL if e[0] <= t0 and e[2] is not None][-1]
EV = [e for e in ALL if e[0] > t0]; T = P.occ_tag; nov3 = False; t_ev = t0
for d, kind, snap, payload in EV:
    if not nov3 and d >= E.NOV3:
        P.advance(t_ev, E.NOV3)
        if P.p.get('pile_share'): P.set_pile_share(E.NOV3 - 1, P.p['pile_share'])
        P.nov3(E.NOV3); t_ev = E.NOV3; nov3 = True
    P.advance(t_ev, d); t_ev = d
    if snap is not None:
        P._apply_pending(d); pred = P.bands(d)
        alive = P.alive[T['ix']]; s = P.score(d, T['ix'])
        now = np.where(alive, E.band_of(s), E.NB)   # E.NB = gone (invited, expired, withdrawn)
        np.savez(f'/home/claude/work/sandbox/data/{PFX}_s{seed}.npz', g=T['g'], b0=T['band'], cec=T['cec'], nm=T['nm'], now=now,
                 pred=pred, actual=np.array(snap), day=d)
        print('saved', d, 'pred-actual 481-490', int(pred[11] - snap[11]), 'tagged', len(T['ix']), 'gone', int((now == E.NB).sum())); break
    if kind == 'round':
        typ, n, c, rid = payload; P.round(d, typ, n, c)
