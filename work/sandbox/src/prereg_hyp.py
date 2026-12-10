"""Pre-registered test of the competing explanations of the Nov 22 miss, scored when IRCC publishes its next pool count
(made Dec 3 2026, before that count exists). H0 numbers come from PREREG_next_snapshot_v3 (sandbox as is)."""
import json, numpy as np
D = '/home/claude/work/sandbox/data/'; pr = json.load(open(D + 'PREREG_next_snapshot_v3_2026-12-03.json'))
NOV3, NOV22 = 1037, 1056
def extra(r0, hl, d):            # continuing surge r0/day at Nov 3, half-life hl days, Nov 22 -> day d
    k = hl / np.log(2); return r0 * k * (0.5 ** ((NOV22 - NOV3) / hl) - 0.5 ** ((d - NOV3) / hl))
B = ['431-440', '441-450', '451-460', '461-470', '471-480', '481-490', '491-500']; out = dict(made='2026-12-03', hypotheses={}, rule={})
for day, dn in (('2026-12-06', 1070), ('2026-12-07', 1071)):
    h0 = sum(pr['bands'][day][b] for b in B); low = sum(pr['bands'][day][b] for b in ('351-400', '401-410', '411-420', '421-430'))
    out['hypotheses'][day] = {'H0 / H1a one-off (431-500 total)': h0, 'H1b listed surge continues (240/day, half-life 30 d)': round(h0 + extra(240, 30, dn)),
                              'H2 generic surge continues (210/day, half-life 30 d)': round(h0 + extra(210, 30, dn)), 'H0 351-430 total': low}
sd = []
for sd_seed in (7, 11):
    for r in json.load(open(D + f'final_bt_s{sd_seed}.json'))['snaps']:
        p = np.array(r['pred']); a = np.array(r['actual'])
        if len(p) == 15 and '2025-06-15' <= r['date'] < '2026-11': sd.append(a[6:13].sum() - p[6:13].sum())
sd = float(np.std(sd)); out['model_one_step_sd_431_500'] = round(sd)
out['rule'] = (f'Compare IRCC 431-500 total with H0. The sandbox one-step error of this total before the reform had SD {round(sd)} '
               f'(37 snapshots, Jun 2025-Oct 2026, no bias). Excess under +{round(sd)} (1 SD): one-off surge (H0/H1a; keep the forecast). '
               f'Excess over +{round(2 * sd)} (2 SD): continuing surge (use H1b/H2). In between: undecided, weight both. '
               'Listed vs generic newcomers (H1 vs H2) is told apart by the next healthcare round cutoff, not by the pool count.')
print(json.dumps(out, indent=1)); json.dump(out, open(D + 'PREREG_hypotheses_2026-12-03.json', 'w'), indent=1)
