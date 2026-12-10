"""One walk-forward replay = every check at once (Dec 3 mirror loop): round cutoff errors (predicted before each round's data),
one-step snapshot errors (before reconciling), Nov 22 post-reform miss, and invitee attributes vs IRCC open data.
Usage: python3 validate_mirror.py <tag> <seed> '<extra prm json>'"""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
tag, seed = sys.argv[1], int(sys.argv[2]); extra = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
D = '/home/claude/work/sandbox/data/'; rows = []
def hook(P, d, rec):
    inv = P._inv
    if not len(inv): return
    s, cdn = P.score(d, inv, parts=True); nom = P.nominated[inv]; cec = P.incan[inv] & (cdn >= 1) & ~nom
    prog = np.where(nom, 'PNP', np.where(cec, 'CEC', 'FSW')); age = ((d - P.birth[inv]) / 365.25).astype(int)
    ds = str((E.D0 + pd.Timedelta(days=int(d))).date())
    rows.extend(zip([ds] * len(inv), [rec['kind']] * len(inv), prog, age, P.edu[inv].astype(int), P.cedu[inv].astype(int), P.french[inv], (s - 600 * nom).astype(int)))
prm = dict(RN.PRM, **FINAL); prm.update(extra)
P, snaps, rounds = RN.run(prm, seed=seed, verbose=False, hooks=hook)
out, R = RN.scores(rounds, snaps)
RR = pd.DataFrame(rounds); RR['date'] = (E.D0 + pd.to_timedelta(RR.day, 'D')).dt.strftime('%Y-%m-%d'); RR['err'] = RR.pred - RR.actual
RR[['date', 'kind', 'size', 'pred', 'actual', 'err']].to_csv(D + f'rounds_{tag}_s{seed}.csv', index=False)
agg = []; mape = []; nov = None; post = None
for s in snaps:
    p = np.array(s['pred']); a = np.array(s['actual']); ds = str((E.D0 + pd.Timedelta(days=int(s['day']))).date())
    if len(p) != 15: continue
    if '2025-06-15' <= ds < '2026-11': agg.append(a[6:13].sum() - p[6:13].sum()); mape.append(np.mean(abs(a[:14] - p[:14]) / a[:14]))
    if ds >= '2026-11':
        z = dict(date=ds, miss=(a - p).astype(int).tolist(), rmse_351_600=float(np.sqrt(np.mean((a - p)[2:14] ** 2))))
        if nov is None: nov = z
        post = z if ds > nov['date'] else None
S = pd.DataFrame(rows, columns=['date', 'kind', 'prog', 'age', 'edu', 'cedu', 'fr', 'score']); S.to_pickle(D + f'inv_{tag}_s{seed}.pkl')
X = S[(S.date >= '2025-01-01') & (S.date <= '2026-09-30')]
def sh(v, bins): return np.round(np.bincount(np.digitize(v, bins), minlength=len(bins) + 1) / max(len(v), 1), 3).tolist()
att = {p: dict(age=sh(X[X.prog == p].age.values, [19, 30, 40, 65]), edu=sh(X[X.prog == p].edu.values, [3, 5, 6]), cedu=sh(X[X.prog == p].cedu.values, [15, 30]))
       for p in ('CEC', 'FSW', 'PNP')}
res = dict(tag=tag, seed=seed, extra=extra, scores=out, snap_mape_pre=float(np.mean(mape)), sd_431_500=float(np.std(agg)), mean_431_500=float(np.mean(agg)), nov22=nov, dec6=post, invitee_attrs=att)
json.dump(res, open(D + f'val_{tag}_s{seed}.json', 'w'), indent=1)
print(json.dumps(dict(tag=tag, seed=seed, CEC=out['CEC'], HC=out['Healthcare'], FR=out['French'], mape=round(res['snap_mape_pre'], 4), sd=round(res['sd_431_500']),
                      nov22=round(nov['rmse_351_600']) if nov else None, att=att)))
