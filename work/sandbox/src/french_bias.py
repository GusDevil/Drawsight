"""Do French rounds explain the sandbox's band misses? Regress each two-week band miss (published sandbox walk-forward, both seeds,
Jun 2025-Oct 2026) on the number of French invitations in that interval."""
import json, numpy as np, pandas as pd
D = '/home/claude/work/sandbox/data/'
T = pd.read_csv('/home/claude/work/ee_model/data/ircc_rounds.csv'); T['date'] = pd.to_datetime(T.date)
names = ['0-300', '301-350', '351-400', '401-410', '411-420', '421-430', '431-440', '441-450', '451-460', '461-470', '471-480', '481-490', '491-500', '501-600', '601+']
rows = []
for s in (7, 11):
    sn = [r for r in json.load(open(D + f'final_bt_s{s}.json'))['snaps'] if len(r['pred']) == 15 and r['date'] >= '2025-06-15']
    for a, b in zip(sn[:-1], sn[1:]):
        R = T[(T.date > pd.Timestamp(a['date'])) & (T.date <= pd.Timestamp(b['date']))]
        rows.append(dict(fr=R[R.type == 'French'].itas.sum(), miss=np.array(b['actual']) - np.array(b['pred'])))
X = pd.DataFrame(rows); A = np.c_[X.fr.values / 1000, np.ones(len(X))]; M = np.stack(X.miss.values)
coef, res, *_ = np.linalg.lstsq(A, M, rcond=None)
resid = M - A @ coef; se = np.sqrt((resid ** 2).sum(0) / (len(X) - 2) / ((A[:, 0] - A[:, 0].mean()) ** 2).sum())
out = dict(n_intervals=len(X), n_with_french=int((X.fr > 0).sum()), per_1000=dict(zip(names, np.round(coef[0], 1).tolist())), se=dict(zip(names, np.round(se, 1).tolist())))
print(json.dumps(out)); json.dump(out, open(D + 'french_bias.json', 'w'), indent=1)
