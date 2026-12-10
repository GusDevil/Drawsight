import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
prm = dict(RN.PRM, eta_cec=1.2, om_cec=0.6, eta_fr=1.2, om_fr=0.9, eta_cat=1.2, om_cat=0.3, win=30, learn_inflow=0.25)
P, snaps, rounds = RN.run(prm, seed=7, verbose=False)
t = E.day('2026-11-26'); ix = P.ids(); s, cdn = P.score(t, ix, parts=True); el = P.eligible(t, 'Healthcare', ix, cdn)
m = el & (s > 491)
df = pd.DataFrame(dict(noc=np.array(P.codes)[P.noc[ix][m]], incan=P.incan[ix][m], s=s[m], entered=P.entered[ix][m], tier=P.tier[P.noc[ix][m]], offer=P.offer[ix][m]))
print('healthcare-eligible above 491 on Nov 26:', m.sum(), '| in Canada', int(df.incan.sum()))
print(df.noc.value_counts().head(12).to_string())
print('entered after Oct 25:', int((df.entered > E.day('2026-10-25')).sum()), '| with Nov 3 points >0:', int(((df.tier > 0) & df.incan).sum()), '| with offer:', int((df.offer > 0).sum()))
print('score bands:', np.histogram(df.s, [492, 501, 521, 561, 2000])[0].tolist())
for c in ('Healthcare', 'Physicians'):
    print(c, 'tilt at 420/460/480/500/520/560:', [round(float(P.tilt[c][x]), 2) for x in (420, 460, 480, 500, 520, 560)])
print('s_in at 460/480/500/520/560', [round(float(P.s_in[x]), 2) for x in (460, 480, 500, 520, 560)])
# same count just before Nov 3 (from a run stopped there)
P2, _, _ = RN.run(prm, seed=7, verbose=False, stop_before=E.day('2026-11-03'))
t2 = E.day('2026-11-02'); ix2 = P2.ids(); s2, c2 = P2.score(t2, ix2, parts=True); e2 = P2.eligible(t2, 'Healthcare', ix2, c2)
print('healthcare-eligible above 491 on Nov 2 (before Nov 3):', int((e2 & (s2 > 491)).sum()), ' >475:', int((e2 & (s2 > 475)).sum()))
