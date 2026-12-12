"""Retrospective replay summary; round outcomes follow their predictions, but pooled 2025-2026 invitee priors are mixed-vintage."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
FINAL = dict(eta_cec=1.4, om_cec=0.6, eta_fr=1.4, om_fr=0.6, eta_cat=1.4, om_cat=0.6, win=30, learn_inflow=0.25, shrink=0.04, learn_post=False, eta_band=0, kw=10, fr_ratio=8, gamma_listed=0.3)
if __name__ == '__main__':
    seed = int(sys.argv[1]); prm = dict(RN.PRM, **FINAL)
    P, snaps, rounds = RN.run(prm, seed=seed, verbose=False)
    out, R = RN.scores(rounds, snaps)
    R = pd.DataFrame(rounds); R['date'] = (E.D0 + pd.to_timedelta(R.day, 'D')).dt.strftime('%Y-%m-%d'); R['err'] = R.pred - R.actual
    R[['date', 'kind', 'size', 'pred', 'actual', 'err']].to_csv(f'/home/claude/work/sandbox/data/final_rounds_s{seed}.csv', index=False)
    S = [dict(date=str((E.D0 + pd.Timedelta(days=int(s['day']))).date()), pred=s['pred'], actual=s['actual']) for s in snaps]
    json.dump(dict(scores=out, snaps=S), open(f'/home/claude/work/sandbox/data/final_bt_s{seed}.json', 'w'))
    print(json.dumps(out))
