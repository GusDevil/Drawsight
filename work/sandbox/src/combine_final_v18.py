"""Dec 9 11:50: after CEC #458 (Dec 9, 6,000 at 550); this week healthcare Fri Dec 11 after physicians Thu Dec 10. Was ~02:50: physicians fixed (own group in the Oct 19 reset; new physicians at IRCC rate, factor 0.25; worst 0.15 + relabel within healthcare tier 70, best 0.37 + relabel outside healthcare). Only the history schedule (fortnight runs retired). Was ~02:00: final combination after the schedule fix. Sandbox forecasts with the data-backed round schedule (forecast.py FR_MODE
'hist': no French round in a healthcare week, French every ~24 days from Nov 25) weighted 0.92, and the old fortnightly-French schedule
0.08 (1 healthcare round in 13 since 2024 had a French round in the week before). CEC-first chance this week 0.25 (no CEC round came on
Tuesday Dec 8; earlier estimate 0.18-0.30), later weeks the main model's values. A = fc36 (A_F7) / fc34, B = fc35 (B_F7) / fc33;
corners fc37 (worst: B_F7 + healthcare +300 at 476-500, full new-profile learning, own pile, +2) and fc38 (best: A_F7 + healthcare -300,
pile 0.17, +0). Main model v8b unchanged. Writes data/scenarios_final_dec9_v18.json."""
import json, glob, re, numpy as np
D = '/home/claude/work/sandbox/data/'
DATES = ['2026-12-11', '2026-12-24', '2027-01-07', '2027-01-21']; MAIN = {'2026-12-11': '2026-12-10'}
H = json.load(open('/home/claude/work/ee_model/live/hc_latest.json'))
PCF = {d: v['p_cec_first'] for d, v in H['by_week'].items()}; PCF['2026-12-11'] = 0.0   # CEC #458 already ran; both variants identical this week
SP = {int(k): v for k, v in H['size_probs'].items()}; SZ = ['2500', '3000', '3500', '4000']; W_HIST = 0.92
def load(fc):
    rx = re.compile(fc + r'_s(\d+)_p([\d.]+)_(\w+)\.json'); out = []
    for f in glob.glob(D + f'{fc}_*.json'):
        m = rx.search(f)
        if m and m.group(1) in ('7', '11'): out.append(dict(pile=m.group(2), cec=m.group(3) == 'cec', o=json.load(open(f))))
    return out
def rank_b(x, b):
    r0 = x['3500']['rank']; above = x['hc_above_491']; n = dict(x['n_eq']); n['491'] -= 1; frac = (r0 - 1 - above) / max(n['491'], 1)
    return r0 if b == 0 else above + sum(n[str(491 - k)] for k in range(0, b)) + frac * n[str(491 - b)] + 1
def stats(runs, piles, corr, b):
    res = {}
    for d in DATES:
        w = PCF[d]; cut = {}; pp = []
        for pile in piles:
            for z in SZ:
                v = [np.mean([r['o']['by_date'][d][z]['cutoff'] for r in runs if r['pile'] == pile and r['cec'] == c]) for c in (True, False)]
                cut.setdefault(z, []).append(w * v[0] + (1 - w) * v[1] + corr)
            v = [np.mean([sum(p for zz, p in SP.items() if rank_b(r['o']['by_date'][d], b) <= zz) for r in runs if r['pile'] == pile and r['cec'] == c]) for c in (True, False)]
            pp.append(w * v[0] + (1 - w) * v[1])
        res[d] = dict(cut={z: float(np.mean(v)) for z, v in cut.items()}, p491=float(np.mean(pp)))
    return res
def mix(a, b, wa):
    return {d: dict(cut={z: round(wa * a[d]['cut'][z] + (1 - wa) * b[d]['cut'][z], 1) for z in SZ}, p491=round(wa * a[d]['p491'] + (1 - wa) * b[d]['p491'], 3)) for d in DATES}
out = dict(main={d: dict(cut=H['by_week'][MAIN.get(d, d)]['forecast_2500_3500_4000'], p491=H['by_week'][MAIN.get(d, d)]['p491_if_healthcare']) for d in DATES})
# Dec 9 11:50: CEC #458 ran first -> main model this week = its CEC-first branch, size-weighted (0.495); cutoffs by size from that branch
_sp = {z: float(p) for z, p in H['size_probs'].items()}
out['main']['2026-12-11']['p491'] = round(sum(_sp[z] * H['by_size'][z]['cec_first']['p491'] for z in H['by_size'] if z in _sp), 3)
out['main']['2026-12-11']['cut'] = {z: H['by_size'][z]['cec_first']['forecast'] for z in ('2500', '3500', '4000')}
for nm, fh, ff in (('A_F', 'fc44', 'fc44'), ('B_F', 'fc43', 'fc43')):
    out[nm] = mix(stats(load(fh), ('0', '0.17'), 1, 1), stats(load(ff), ('0', '0.17'), 1, 1), W_HIST)
    out[nm + '_hist_only'] = stats(load(fh), ('0', '0.17'), 1, 1)
out['corner_worst'] = stats(load('fc45'), ('0',), 2, 2); out['corner_best'] = stats(load('fc46'), ('0.17',), 0, 0)
out['final'] = {}
for d in DATES:
    sb = np.mean([out['A_F'][d]['cut']['3500'], out['B_F'][d]['cut']['3500']]); sp = np.mean([out['A_F'][d]['p491'], out['B_F'][d]['p491']]); m = out['main'][d]
    out['final'][d] = dict(cut3500=round(float((sb + m['cut']['3500']) / 2), 1), cut3500_worst=round(max(out['corner_worst'][d]['cut']['3500'], m['cut']['3500']), 1),
                           cut3500_best=round(min(out['corner_best'][d]['cut']['3500'], m['cut']['3500']), 1), p491=round(float((sp + m['p491']) / 2), 3),
                           p491_worst=round(min(out['corner_worst'][d]['p491'], m['p491']), 3), p491_best=round(max(out['corner_best'][d]['p491'], m['p491']), 3),
                           by_size={z: round(float((np.mean([out['A_F'][d]['cut'][z], out['B_F'][d]['cut'][z]]) + (m['cut'][z] if z in m['cut'] else np.mean([out['A_F'][d]['cut'][z], out['B_F'][d]['cut'][z]]))) / 2), 1) for z in SZ})
json.dump(out, open(D + 'scenarios_final_dec9_v18.json', 'w'), indent=1)
for d in DATES:
    print('==', d, '| main', out['main'][d]['cut'].get('3500'), out['main'][d]['p491'], '| A', out['A_F'][d]['cut']['3500'], round(out['A_F'][d]['p491'], 3), '(hist only', round(out['A_F_hist_only'][d]['cut']['3500'], 1), ')',
          '| B', out['B_F'][d]['cut']['3500'], round(out['B_F'][d]['p491'], 3), '| worst', round(out['corner_worst'][d]['cut']['3500'], 1), round(out['corner_worst'][d]['p491'], 3), '| best', round(out['corner_best'][d]['cut']['3500'], 1), round(out['corner_best'][d]['p491'], 3))
    print('   FINAL', out['final'][d])
