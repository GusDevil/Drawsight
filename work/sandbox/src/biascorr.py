import pandas as pd, numpy as np
def corrected(R, k=6, start='2025-07-01', shrink=0.7):
    """walk-forward bias correction: each round's prediction minus the mean error of the previous k scored rounds of its type"""
    R = R.copy(); R['date'] = pd.Timestamp('2024-01-01') + pd.to_timedelta(R.day, 'D'); R['err'] = R.pred - R.actual; R['pred_c'] = R.pred.astype(float)
    for kind, g in R.groupby('kind'):
        prev = []
        for i in g.index:
            if prev: R.loc[i, 'pred_c'] = R.loc[i, 'pred'] - shrink * np.mean(prev[-k:])
            prev.append(R.loc[i, 'err'])
    R['err_c'] = R.pred_c - R.actual
    S = R[R.date >= start]
    return S.groupby('kind').agg(n=('err', 'size'), mae=('err', lambda e: e.abs().mean()), mae_corr=('err_c', lambda e: e.abs().mean()),
                                 bias_corr=('err_c', 'mean')).round(1), R
if __name__ == '__main__':
    R = pd.read_csv('/home/claude/work/sandbox/data/run_rounds.csv')
    for k in (3, 6):
        for sh in (0.5, 0.7, 1.0):
            t, _ = corrected(R, k, shrink=sh); print('k', k, 'shrink', sh, t.loc[['CEC', 'French', 'Healthcare']].to_dict('index'))
