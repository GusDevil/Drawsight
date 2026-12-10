"""Dec 9 02:05: A_F = fc34 (A_F7), B_F = fc33 (B_F7): whole-pool category reset + category 10-point solve (+ wave x3 in B). Was 01:55: A_F = fc31 (A_F4), B_F = fc32 (B_F4 + job-offer wave x3 after Nov 18; closest match to Dec 6). Was: A_F = fc31 (A_F4), B_F = fc30 (B_F4): both with the inverse-solved Oct 19 split (occ_delta lam 300). Dec 9, ~00:15: final scenario combination after the audit and fine-tuning. Fine-tuned mirrors fc24 (A_F = A_R + offer_cec 0.06)
and fc25 (B_F = A_F + learn_post 0.5), 4 seeds, piles own and 0.17, CEC first weighted (0.4 this week, then main model's values);
corners fc26 (every unfavourable assumption: shift +300, learning 1.0, own pile; +2 correction) and fc27 (every favourable: shift -300,
pile 0.17, no correction). Main model v8b. Writes data/scenarios_final_dec9_v15.json."""
import json, glob, re, numpy as np
D = '/home/claude/work/sandbox/data/'
DATES = ['2026-12-10', '2026-12-24', '2027-01-07', '2027-01-21']; PCF = {'2026-12-10': 0.4, '2026-12-24': 0.65, '2027-01-07': 0.76, '2027-01-21': 0.83}
SZ = ['2500', '3000', '3500', '4000']
H = json.load(open('/home/claude/ee_model/live/hc_latest.json'))
def cuts(fc, piles, corr):
    rx = re.compile(fc + r'_s(\d+)_p([\d.]+)_(\w+)\.json'); res = {}
    for d in DATES:
        acc = {z: [] for z in SZ}
        for f in glob.glob(D + f'{fc}_*.json'):
            m = rx.search(f)
            if not m or m.group(2) not in piles: continue
            o = json.load(open(f))['by_date'][d]; w = PCF[d] if m.group(3) == 'cec' else 1 - PCF[d]
            for z in SZ: acc[z].append((o[z]['cutoff'] + corr, w))
        res[d] = {z: round(sum(c * w for c, w in v) / sum(w for _, w in v), 1) for z, v in acc.items()}
    return res
out = dict(main={d: dict(cut=H['by_week'][d]['forecast_2500_3500_4000'], p491=H['by_week'][d]['p491_if_healthcare']) for d in DATES})
for fc, nm in (('fc34', 'A_F'), ('fc33', 'B_F')):
    S = json.load(open(D + f'sandbox_forecast_summary_{fc}.json')); c = cuts(fc, ('0', '0.17'), 1)
    out[nm] = {d: dict(cut=c[d], p491=round((S[f'nbs=false|{d}']['1'][1]['sandbox'] + S[f'nbs=false|{d}']['1'][1]['0.17']) / 2, 3)) for d in DATES}
Sw = json.load(open(D + 'sandbox_forecast_summary_fc26.json')); Sb = json.load(open(D + 'sandbox_forecast_summary_fc27.json'))
cw = cuts('fc26', ('0',), 2); cb = cuts('fc27', ('0.17',), 0)
out['corner_worst'] = {d: dict(cut=cw[d], p491=Sw[f'nbs=false|{d}']['2'][1]['sandbox']) for d in DATES}
out['corner_best'] = {d: dict(cut=cb[d], p491=Sb[f'nbs=false|{d}']['0'][1]['0.17']) for d in DATES}
out['final'] = {}
for d in DATES:
    sb = np.mean([out['A_F'][d]['cut']['3500'], out['B_F'][d]['cut']['3500']]); sp = np.mean([out['A_F'][d]['p491'], out['B_F'][d]['p491']])
    m = out['main'][d]
    out['final'][d] = dict(cut3500=round(float((sb + m['cut']['3500']) / 2), 1), cut3500_worst=max(out['corner_worst'][d]['cut']['3500'], m['cut']['3500']),
                           cut3500_best=min(out['corner_best'][d]['cut']['3500'], m['cut']['3500']), p491=round(float((sp + m['p491']) / 2), 3),
                           p491_worst=round(min(out['corner_worst'][d]['p491'], m['p491']), 3), p491_best=round(max(out['corner_best'][d]['p491'], m['p491']), 3),
                           by_size={z: round(float((np.mean([out['A_F'][d]['cut'][z], out['B_F'][d]['cut'][z]]) + (m['cut'][z] if z in m['cut'] else np.mean([out['A_F'][d]['cut'][z], out['B_F'][d]['cut'][z]]))) / 2), 1) for z in SZ})
json.dump(out, open(D + 'scenarios_final_dec9_v15.json', 'w'), indent=1)
for d in DATES:
    print('==', d); print('   main', out['main'][d]); print('   A_F ', out['A_F'][d]); print('   B_F ', out['B_F'][d])
    print('   worst corner', out['corner_worst'][d]); print('   best corner ', out['corner_best'][d]); print('   FINAL', out['final'][d])
