"""Out-of-sample post-reform test: each version learns only from data up to Nov 22 and predicts IRCC's Dec 6 count."""
import json, glob, numpy as np, sys
D = '/home/claude/work/sandbox/data/'
act = None; rows = []
for t in sys.argv[1:]:
    fs = sorted(glob.glob(D + f'val_{t}_s*.json'))
    if len(fs) < 2: continue
    R = [json.load(open(f)) for f in fs]; miss = np.mean([np.array(r['dec6']['miss']) for r in R], 0)
    a = np.array([7097, 16290, 45586, 9817, 9932, 10270, 11329, 11828, 12932, 14302, 15352, 12618, 11233, 46437, 779], float)
    pred = a - miss; mape = np.mean(np.abs(miss[:-1]) / a[:-1]) * 100; inside = int((np.abs(miss[:-1]) / a[:-1] <= 0.02).sum())
    n22 = np.mean([np.array(r['nov22']['miss']) for r in R], 0)
    rows.append(dict(tag=t, dec6_rmse=float(np.sqrt(np.mean(miss[2:14] ** 2))), dec6_mape=mape, dec6_total=float(miss.sum()), within2=inside, m501=float(miss[13]), m401_420=float(miss[3] + miss[4]),
                     m431_500=float(miss[6:13].sum()), nov22_rmse=float(np.sqrt(np.mean(n22[2:14] ** 2))), HC=float(np.mean([r['scores']['Healthcare']['mae'] for r in R])), French=float(np.mean([r['scores']['French']['mae'] for r in R]))))
for r in rows: print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})
json.dump(rows, open(D + 'mirror_post_score.json', 'w'), indent=1)
