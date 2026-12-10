"""Dec 8 update texts (printed from result files): forecast comparison table and the mirror-loop iteration table."""
import json, glob, re, numpy as np, pandas as pd, sys
D = '/home/claude/work/sandbox/data/'
hl = json.load(open('/home/claude/work/ee_model/live/hc_latest.json')); sp = {int(k): v for k, v in hl['size_probs'].items()}
pc = {d: v['p_cec_first'] for d, v in hl['by_week'].items()}; dates = ['2026-12-10', '2026-12-24', '2027-01-07', '2027-01-21']
def rank1(x):
    r0 = x['3500']['rank']; above = x['hc_above_491']; n = dict(x['n_eq']); n['491'] -= 1
    frac = (r0 - 1 - above) / max(n['491'], 1); return above + n['491'] + frac * n['490'] + 1
def table(prefix):
    runs = []
    for f in glob.glob(D + prefix + '_s*_p*_*.json'):
        m = re.search(r'_s(\d+)_p([\d.]+)_(cec|nocec)\.json', f)
        try: runs.append((m.group(2), m.group(3) == 'cec', json.load(open(f))))
        except Exception: pass
    if len(runs) < 12: return None
    row = {}
    for d in dates:
        per = []
        for pile in ('0', '0.17', '0.13'):
            v = [np.mean([sum(pr for z, pr in sp.items() if rank1(o['by_date'][d]) <= z) for p_, c_, o in runs if p_ == pile and c_ == cec]) for cec in (True, False)]
            per.append(pc[d] * v[0] + (1 - pc[d]) * v[1])
        row[d] = (float(np.mean(per)), float(min(per)), float(max(per)))
    rk = [rank1(o['by_date']['2026-12-10']) for p_, c_, o in runs]; row['rank'] = (np.median(rk), min(rk), max(rk))
    cut = [o['by_date']['2026-12-10']['3500']['cutoff'] + 1 for p_, c_, o in runs]; row['cut3500'] = float(np.median(cut)); return row
fm = lambda r, d: f'{r[d][0]:.2f} ({r[d][1]:.2f}–{r[d][2]:.2f})'
rows = ['| Sandbox version | Dec 10 | Dec 24 | Jan 7 | Jan 21 | Place on Dec 10 | Cutoff at 3,500 |', '|---|---|---|---|---|---|---|']
for lab, pre in (('Before Dec 6 count (Dec 3)', 'fc12'), ('Anchored to IRCC Dec 6 + Dec 7 round', 'fc15'), ('Same + French-round correction (A)', 'fc16'), ('A + post-reform flow learning (B)', 'fc17')):
    r = table(pre)
    if r: rows.append(f'| {lab} | ' + ' | '.join(fm(r, d) for d in dates) + f' | {r["rank"][0]:,.0f} ({r["rank"][1]:,.0f}–{r["rank"][2]:,.0f}) | {r["cut3500"]:g} |')
print('\n'.join(rows))
M = pd.read_json(D + 'mirror_scoreboard.json', orient='index')
nm = {'d8_base': 'Published before Dec 3', 'd8_adopted': 'Adopted Dec 3 mirror', 'd8_frb3': '+ French-round correction 0.3', 'd8_frb6': '+ French-round correction 0.6'}
rows = ['| Version (replay through Dec 7) | CEC error | Healthcare error (bias) | French error | Pool count error | Dec 6 miss per band | Healthcare at 481–500 vs IRCC | Overall |', '|---|---|---|---|---|---|---|---|']
for t in nm:
    if t in M.index:
        r = M.loc[t]; rows.append(f'| {nm[t]} | {r.CEC:.2f} | {r.HC:.2f} ({r.HC_bias:+.2f}) | {r.French:.2f} | {r.snap:.2f}% | {r.dec6:.0f} | {r.hc_481_500_ratio:.0%} | {r.composite:.2f} |')
print(); print('\n'.join(rows))
fb = json.load(open(D + 'french_bias.json'))
print(f"\nFrench evidence: {fb['n_with_french']} of {fb['n_intervals']} intervals had French rounds; per 1,000 French invitations IRCC had " +
      ', '.join(f"{k} {v:+.0f} (±{fb['se'][k]:.0f})" for k, v in fb['per_1000'].items() if k in ('401-410', '411-420', '431-440', '441-450', '471-480')))
