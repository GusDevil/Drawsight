"""Score the Dec 3 pre-registered pool predictions (and the Dec 4 v4 projection) against IRCC's count as of Dec 6, 2026."""
import json, numpy as np, pandas as pd
D = '/home/claude/work/sandbox/data/'
T = pd.read_csv('/home/claude/work/ee_model/data/ircc_rounds.csv'); r = T[T['round'] == 457].iloc[0]
act = {'601-2000': r.dd1, '501-600': r.dd2, '491-500': r.dd4, '481-490': r.dd5, '471-480': r.dd6, '461-470': r.dd7, '451-460': r.dd8, '441-450': r.dd10,
       '431-440': r.dd11, '421-430': r.dd12, '411-420': r.dd13, '401-410': r.dd14, '351-400': r.dd15, '301-350': r.dd16, '0-300': r.dd17}
prev = T[T['round'] == 456].iloc[0]
nov22 = {'601-2000': prev.dd1, '501-600': prev.dd2, '491-500': prev.dd4, '481-490': prev.dd5, '471-480': prev.dd6, '461-470': prev.dd7, '451-460': prev.dd8, '441-450': prev.dd10,
         '431-440': prev.dd11, '421-430': prev.dd12, '411-420': prev.dd13, '401-410': prev.dd14, '351-400': prev.dd15, '301-350': prev.dd16, '0-300': prev.dd17}
v3 = json.load(open(D + 'PREREG_next_snapshot_v3_2026-12-03.json'))['bands']['2026-12-06']; v1 = json.load(open(D + 'PREREG_next_snapshot_2026-12-03.json'))
v1 = v1['bands']['2026-12-06'] if 'bands' in v1 else None
v4 = {k: v['central'] for k, v in json.load(open(D + 'PROJ_v4_dec6_7_2026-12-04.json'))['bands'].items()}
er = json.load(open(D + 'onestep_band_error.json')); names = list(act)
sd = dict(zip(['0-300', '301-350', '351-400', '401-410', '411-420', '421-430', '431-440', '441-450', '451-460', '461-470', '471-480', '481-490', '491-500', '501-600', '601-2000'], er['sd']))
lab = lambda k: '601+' if k.startswith('601') else k.replace('-', '–')
rows = ['| CRS band | IRCC Nov 22 | IRCC Dec 6 | Change | Pre-registered (Dec 3) | Miss | Recalibrated (Dec 4) | Miss | Within typical miss? |', '|---|---|---|---|---|---|---|---|---|']
res = {}
for k in names:
    a = act[k]; p3 = v3[k]; p4 = v4[k]; ok = abs(a - p4) <= sd[k]
    rows.append(f'| {lab(k)} | {nov22[k]:,.0f} | {a:,.0f} | {a - nov22[k]:+,.0f} | {p3:,} | {a - p3:+,.0f} | {p4:,} | {a - p4:+,.0f} ({100 * (a - p4) / a:+.1f}%) | {"yes" if ok else "no"} (±{sd[k]:,.0f}) |')
    res[k] = dict(actual=int(a), prereg_v3=p3, miss_v3=int(a - p3), v4=p4, miss_v4=int(a - p4))
ta = r.dd18; t3 = v3['total']; t4 = sum(v4.values())
rows.append(f'| **Total** | **{prev.dd18:,.0f}** | **{ta:,.0f}** | {ta - prev.dd18:+,.0f} | {t3:,} | {ta - t3:+,.0f} | {t4:,} | {ta - t4:+,.0f} | |')
print('\n'.join(rows))
m3 = np.array([abs(res[k]['miss_v3']) for k in names[:-0 or None]]); m4 = np.array([abs(res[k]['miss_v4']) for k in names])
mape3 = np.mean([abs(res[k]['miss_v3']) / act[k] for k in names if not k.startswith('601')]); mape4 = np.mean([abs(res[k]['miss_v4']) / act[k] for k in names if not k.startswith('601')])
inside = sum(abs(res[k]['miss_v4']) <= sd[k] for k in names)
print(f'\nmean band miss excl 601+: prereg {100 * mape3:.2f}% | recalibrated {100 * mape4:.2f}% | typical before reform 1.2% | bands within typical miss (recal): {inside} of 15')
ph = json.load(open(D + 'PREREG_hypotheses_2026-12-03.json')); h = ph['hypotheses']['2026-12-06']
s431 = sum(act[k] for k in ('431-440', '441-450', '451-460', '461-470', '471-480', '481-490', '491-500'))
h0 = h['H0 / H1a one-off (431-500 total)']; ex = s431 - h0; sdv = ph['model_one_step_sd_431_500']
verdict = 'one-off (H0/H1a): keep the forecast' if ex < sdv else ('continuing surge (H1b/H2)' if ex > 2 * sdv else 'undecided: weight both')
print(f'hypothesis test: IRCC 431-500 = {s431:,.0f}; H0 {h0:,}; excess {ex:+,.0f} vs thresholds +{sdv} / +{2 * sdv} -> {verdict}; H1b {h["H1b listed surge continues (240/day, half-life 30 d)"]:,} H2 {h["H2 generic surge continues (210/day, half-life 30 d)"]:,}')
low = sum(act[k] for k in ('351-400', '401-410', '411-420', '421-430')); print(f'351-430: IRCC {low:,.0f} vs H0 {h["H0 351-430 total"]:,} ({low - h["H0 351-430 total"]:+,.0f})')
json.dump(dict(bands=res, total=dict(actual=int(ta), v3=t3, v4=t4), mape_v3=mape3, mape_v4=mape4, inside_v4=int(inside), test=dict(ircc_431_500=int(s431), h0=h0, excess=int(ex), verdict=verdict)),
          open(D + 'SCORE_prereg_dec6.json', 'w'), indent=1)
