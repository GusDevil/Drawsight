"""Out-of-sample mirror test table, this week's cutoffs and the Dec 20 projection, from result files."""
import json, glob, numpy as np
D = '/home/claude/work/sandbox/data/'
S = {r['tag']: r for r in json.load(open(D + 'mirror_post_score.json'))}
nm = {'d8_adopted': 'Dec 3 mirror', 'd8_frb3': '+ French correction', 'd8_lp25': 'Dec 3 mirror + flow learning 0.25', 'd8_lp50': 'Dec 3 mirror + flow learning 0.5',
      'd8_lp100': 'Dec 3 mirror + flow learning 1.0', 'd8_frb3_lp50': '**+ French correction + flow learning 0.5**', 'd8_frb3_lp100': '+ French correction + flow learning 1.0'}
rows = ['| Version (learns only from data up to Nov 22) | Average band miss | Bands within 2% (of 14) | Total miss | 501–600 | 431–500 | 401–420 |', '|---|---|---|---|---|---|---|']
for t, lab in nm.items():
    if t in S:
        r = S[t]; rows.append(f"| {lab} | {r['dec6_mape']:.2f}% | {r['within2']} | {r['dec6_total']:+,.0f} | {r['m501']:+,.0f} | {r['m431_500']:+,.0f} | {r['m401_420']:+,.0f} |")
print('\n'.join(rows)); print()
W = {t: [json.load(open(f)) for f in sorted(glob.glob(D + f'wp_{t}_s*.json'))] for t in ('frb3', 'frb3lp50')}
LAB = W['frb3'][0]['bands']; order = list(range(len(LAB)))[::-1]
def mean(t, key): return np.mean([np.array(x[key]) for x in W[t]], 0)
rows = ['| Band | IRCC Dec 6 | Dec 20, no more rounds (A / B) | Dec 20 if CEC 3,000 + French 5,000 this week (A / B) |', '|---|---|---|---|']
act = dict(zip(['0-300', '301-350', '351-400', '401-410', '411-420', '421-430', '431-440', '441-450', '451-460', '461-470', '471-480', '481-490', '491-500', '501-600', '601+'],
               [7097, 16290, 45586, 9817, 9932, 10270, 11329, 11828, 12932, 14302, 15352, 12618, 11233, 46437, 779]))
a1, b1, a2, b2 = mean('frb3', 'dec20_no_rounds'), mean('frb3lp50', 'dec20_no_rounds'), mean('frb3', 'dec20_cec3000_french5000'), mean('frb3lp50', 'dec20_cec3000_french5000')
for i in order: rows.append(f"| {LAB[i].replace('-', '–')} | {act[LAB[i]]:,} | {a1[i]:,.0f} / {b1[i]:,.0f} | {a2[i]:,.0f} / {b2[i]:,.0f} |")
rows.append(f"| **Total** | 235,802 | {a1.sum():,.0f} / {b1.sum():,.0f} | {a2.sum():,.0f} / {b2.sum():,.0f} |"); print('\n'.join(rows)); print()
rows = ['| Round this week | Size | Mirror A (French correction) | Mirror B (+ flow learning) |', '|---|---|---|---|']
for k, z in (('CEC', '3000'), ('CEC', '4000'), ('French', '5000'), ('French', '6000'), ('Healthcare', '3500'), ('Healthcare', '4000')):
    va = sorted(x['alone'][k][z] for x in W['frb3']); vb = sorted(x['alone'][k][z] for x in W['frb3lp50'])
    rows.append(f"| {k} | {int(z):,} | {'–'.join(map(str, sorted(set(va))))} | {'–'.join(map(str, sorted(set(vb))))} |")
for k, z in (('Healthcare', '3500'),):
    va = sorted(x['after_cec3000'][k][z] for x in W['frb3']); vb = sorted(x['after_cec3000'][k][z] for x in W['frb3lp50'])
    rows.append(f"| Healthcare after CEC 3,000 | 3,500 | {'–'.join(map(str, sorted(set(va))))} | {'–'.join(map(str, sorted(set(vb))))} |")
print('\n'.join(rows)); print('(healthcare figures here: no physicians round first, own pile, raw)')
hc = {t: mean(t, 'hc_dec9') for t in W}; print('healthcare by band Dec 9 (A/B) 491+:', {LAB[i]: (round(hc['frb3'][i]), round(hc['frb3lp50'][i])) for i in (12, 13, 14)})
