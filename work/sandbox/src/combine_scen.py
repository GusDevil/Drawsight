"""Dec 8 night: every data-backed scenario side by side. Sandbox scenarios (piles: own and 0.17; seeds 7, 11; CEC first or not weighted
by the main model's p_cec_first per date, this week 0.4 from the no-CEC-Tuesday update): fc18 A_R, fc19 B_R, fc20 A_R healthcare
shift +300 (more at 476-500), fc21 shift -300, fc22 A_R job-offer rate 0.07 (better post-reform fit), fc23 B_R new-profile learning 1.0.
Cutoff at 3,500 gets the +1 backtest correction; chances use sandbox_forecast_summary_<fc>.json (summarize_fc.py, +1 correction).
Main model: live hc_latest.json (v8b). Writes data/scenarios_dec8.json."""
import json, glob, re, numpy as np
D = '/home/claude/work/sandbox/data/'
DATES = ['2026-12-10', '2026-12-24', '2027-01-07', '2027-01-21']
PCF = {'2026-12-10': 0.4, '2026-12-24': 0.65, '2027-01-07': 0.76, '2027-01-21': 0.83}
NAMES = {'fc18': 'A_R (base)', 'fc19': 'B_R (base)', 'fc20': 'A_R, +300 healthcare at 476-500', 'fc21': 'A_R, -300 healthcare at 476-500',
         'fc22': 'A_R, job-offer rate 0.07', 'fc23': 'B_R, new-profile learning 1.0'}
SZ = ['2500', '3000', '3500', '4000']
H = json.load(open('/home/claude/ee_model/live/hc_latest.json'))
out = dict(main={d: dict(cut=H['by_week'][d]['forecast_2500_3500_4000'], p491=H['by_week'][d]['p491_if_healthcare']) for d in DATES if d in H['by_week']}, sandbox={})
for fc, nm in NAMES.items():
    S = json.load(open(D + f'sandbox_forecast_summary_{fc}.json')); rx = re.compile(fc + r'_s(\d+)_p([\d.]+)_(\w+)\.json'); res = {}
    for d in DATES:
        cut = {z: [] for z in SZ}
        for f in glob.glob(D + f'{fc}_*.json'):
            m = rx.search(f)
            if not m or m.group(2) not in ('0', '0.17'): continue
            o = json.load(open(f))['by_date'][d]; w = PCF[d] if m.group(3) == 'cec' else 1 - PCF[d]
            for z in SZ: cut[z].append((o[z]['cutoff'] + 1, w))
        cw = {z: round(sum(c * w for c, w in v) / sum(w for _, w in v), 1) for z, v in cut.items()}
        lo = {z: min(c for c, _ in v) for z, v in cut.items()}; hi = {z: max(c for c, _ in v) + 1 for z, v in cut.items()}
        k = f'nbs=false|{d}'; p = S[k]['1'][1]; p2 = S[k]['2'][1]; p0 = S[k]['0'][1]
        res[d] = dict(cut=cw, cut_lo=lo, cut_hi=hi, p491=round((p['sandbox'] + p['0.17']) / 2, 3), p491_worst=p2['sandbox'], p491_best=p0['0.17'])
    out['sandbox'][nm] = res
allp = {d: [v[d]['p491'] for v in out['sandbox'].values()] + [out['main'][d]['p491']] for d in DATES}
allc = {d: [v[d]['cut']['3500'] for v in out['sandbox'].values()] + [out['main'][d]['cut']['3500']] for d in DATES}
out['summary'] = {d: dict(cut3500_central=round(float(np.mean([np.mean([v[d]['cut']['3500'] for v in out['sandbox'].values()]), out['main'][d]['cut']['3500']])), 1),
                          cut3500_min=min(min(v[d]['cut_lo']['3500'] for v in out['sandbox'].values()), out['main'][d]['cut']['3500']),
                          cut3500_max=max(max(v[d]['cut_hi']['3500'] for v in out['sandbox'].values()), out['main'][d]['cut']['3500']),
                          p491_central=round(float(np.mean([np.mean([v[d]['p491'] for v in out['sandbox'].values()]), out['main'][d]['p491']])), 3),
                          p491_worst=round(min(min(v[d]['p491_worst'] for v in out['sandbox'].values()), out['main'][d]['p491']), 3),
                          p491_best=round(max(max(v[d]['p491_best'] for v in out['sandbox'].values()), out['main'][d]['p491']), 3)) for d in DATES}
json.dump(out, open(D + 'scenarios_dec8.json', 'w'), indent=1)
for d in DATES:
    print('==', d, 'main', out['main'][d])
    for nm, v in out['sandbox'].items(): print('   ', f'{nm:36s}', 'cut', v[d]['cut'], 'p491', v[d]['p491'], '(worst', v[d]['p491_worst'], 'best', v[d]['p491_best'], ')')
    print('   SUMMARY', out['summary'][d])
