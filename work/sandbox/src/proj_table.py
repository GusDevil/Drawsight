"""Dec 6 / Dec 7 pool projection table, printed from the run files (no hand copying)."""
import json, numpy as np
D = '/home/claude/work/sandbox/data/'
L = lambda f: json.load(open(D + f))
h0 = [L(f'proj_dec6_h0_s{s}.json') for s in (7, 11)]; h2 = [L(f'proj_dec6_h2_s{s}.json') for s in (7, 11)]
v3 = L('PREREG_next_snapshot_v3_2026-12-03.json'); er = L('onestep_band_error.json')
nov22 = {'601-2000': 2068, '501-600': 43754, '491-500': 11199, '481-490': 12464, '471-480': 15296, '461-470': 14435, '451-460': 13416, '441-450': 12147,
         '431-440': 11716, '421-430': 10611, '411-420': 10522, '401-410': 11265, '351-400': 45934, '301-350': 16627, '0-300': 7238}
names = [k for k in h0[0]['bands']['2026-12-06'] if k != 'total']
order = names[::-1]; sd = dict(zip(names, er['sd']))
def m(runs, d, k): return float(np.mean([r['bands'][d][k] for r in runs]))
rows = ['| CRS band | IRCC Nov 22 | Dec 6: recalibrated sandbox | Typical two-week miss (±) | If post-reform newcomers keep coming | Earlier projection (Dec 3, before recalibration) |', '|---|---|---|---|---|---|']
lab = lambda k: '601+' if k.startswith('601') else k.replace('-', '–')
for k in order:
    a, b, c = m(h0, '2026-12-06', k), m(h2, '2026-12-06', k), v3['bands']['2026-12-06'][k]
    rows.append(f'| {lab(k)} | {nov22[k]:,} | {a:,.0f} | {sd[k]:,.0f} | {b:,.0f} | {c:,} |')
ta, tb = m(h0, '2026-12-06', 'total'), m(h2, '2026-12-06', 'total')
rows.append(f'| **Total** | **238,692** | **{ta:,.0f}** | | **{tb:,.0f}** | **{v3["bands"]["2026-12-06"]["total"]:,}** |')
print('\n'.join(rows))
d7 = m(h0, '2026-12-07', 'total'); print(f'\nDec 7 total (recalibrated): {d7:,.0f}; Dec 7 minus Dec 6 by band:', {k: round(m(h0, '2026-12-07', k) - m(h0, '2026-12-06', k)) for k in order})
seedgap = {k: abs(h0[0]['bands']['2026-12-06'][k] - h0[1]['bands']['2026-12-06'][k]) for k in order}; print('seed gap', seedgap)
hc = {k: np.mean([r['healthcare']['2026-12-06'][k] for r in h0]) for k in ('601-2000', '501-600', '491-500', '481-490', '471-480', '461-470', '451-460', '441-450')}
hc2 = {k: np.mean([r['healthcare']['2026-12-06'][k] for r in h2]) for k in hc}; hv3 = {k: v3['healthcare']['2026-12-06'][k] for k in hc}
print('healthcare-eligible Dec 6 (recalibrated / continuing newcomers / earlier):', {k: (round(hc[k]), round(hc2[k]), hv3[k]) for k in hc})
s431 = lambda runs: sum(m(runs, '2026-12-06', k) for k in ('431-440', '441-450', '451-460', '461-470', '471-480', '481-490', '491-500'))
print('431-500 total: recalibrated', round(s431(h0)), '| continuing', round(s431(h2)), '| prereg H0', sum(v3['bands']['2026-12-06'][k] for k in ('431-440', '441-450', '451-460', '461-470', '471-480', '481-490', '491-500')))
# compact table with a likely range: lowest/highest of the two explanations, widened by the typical two-week miss
print()
rows = ['| CRS band | IRCC Nov 22 | Dec 6 projection | Likely range | Change |', '|---|---|---|---|---|']
out = {}
for k in order:
    a, b = m(h0, '2026-12-06', k), m(h2, '2026-12-06', k); lo, hi = min(a, b) - sd[k], max(a, b) + sd[k]
    if k.startswith('601'): lo = 439      # floor: lowest IRCC 601+ count about two weeks after a PNP round in Jul-Oct 2026
    rows.append(f'| {lab(k)} | {nov22[k]:,} | {a:,.0f} | {max(lo, 0):,.0f}–{hi:,.0f} | {a - nov22[k]:+,.0f} |'); out[k] = dict(central=round(a), low=round(max(lo, 0)), high=round(hi), dec7=round(m(h0, '2026-12-07', k)))
rows.append(f'| **Total** | **238,692** | **{ta:,.0f}** | {min(ta, tb) - np.sqrt(sum(v ** 2 for v in er["sd"])):,.0f}–{max(ta, tb) + np.sqrt(sum(v ** 2 for v in er["sd"])):,.0f} | {ta - 238692:+,.0f} |')
print('\n'.join(rows))
json.dump(dict(made='2026-12-04', note='v4 projection with the recalibrated (adopted) sandbox; made after the Dec 3 pre-registration (v3 stays the official test) and before IRCC publishes',
               bands=out, total=dict(dec6=round(ta), dec6_continuing=round(tb), dec7=round(d7))), open(D + 'PROJ_v4_dec6_7_2026-12-04.json', 'w'), indent=1)
