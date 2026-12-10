import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
prm = dict(RN.PRM, eta_cec=1.4, om_cec=0.6, eta_fr=1.4, om_fr=0.6, eta_cat=1.4, om_cat=0.6, win=30, learn_inflow=0.25, shrink=0.04)
for stop, lab in ((E.day('2026-11-03'), 'Nov 2 (before Nov 3)'), (None, 'Nov 26')):
    P, snaps, rounds = RN.run(prm, seed=int(sys.argv[1]) if len(sys.argv) > 1 else 7, verbose=False, stop_before=stop)
    t = E.day('2026-11-02') if stop else E.day('2026-11-26'); ix = P.ids(); s, cdn = P.score(t, ix, parts=True); el = P.eligible(t, 'Healthcare', ix, cdn)
    m = el & (s > 491)
    nocs = pd.Series(np.array(P.codes)[P.noc[ix][m]]).value_counts().head(8).to_dict()
    print(lab, '| healthcare >491:', int(m.sum()), '>475:', int((el & (s > 475)).sum()), '| per point 450-474:', round((el & (s >= 450) & (s <= 474)).sum() / 25),
          '| in Canada >491 with Nov 3 points:', int((m & P.incan[ix] & (P.tier[P.noc[ix]] > 0)).sum()), '| top:', nocs)
if True:
    R = pd.DataFrame(rounds); R['err'] = R.pred - R.actual; R['date'] = pd.Timestamp('2024-01-01') + pd.to_timedelta(R.day, 'D')
    for half, (a, b) in (('fit', ('2025-07-01', '2026-03-31')), ('test', ('2026-04-01', '2026-12-31'))):
        g = R[(R.date >= a) & (R.date <= b)]; print(half, {k: round(float(x.err.abs().mean()), 2) for k, x in g.groupby('kind') if k in ('CEC', 'French', 'Healthcare')})
