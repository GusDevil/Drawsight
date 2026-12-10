"""The healthcare forecast under each explanation of the Nov 22 miss, side by side (sandbox runs; +1 cutoff correction as in v6).
Prints a markdown table straight from the run files (no hand copying)."""
import json, glob, re, numpy as np, subprocess
D = '/home/claude/work/sandbox/data/'
V = [('H0 as is (newcomers like the usual mix, one-off)', 'fc9'), ('H1a newcomers in high-wage listed jobs, one-off', 'fc10a'),
     ('H1b listed newcomers keep coming (30-day half-life)', 'fc10b'), ('H2 usual-mix newcomers keep coming (30-day half-life)', 'fc10c')]
hl = json.load(open('/home/claude/work/ee_model/live/hc_latest.json')); sp = {int(k): v for k, v in hl['size_probs'].items()}
pc = {d: v['p_cec_first'] for d, v in hl['by_week'].items()}
dates = ['2026-12-10', '2026-12-24', '2027-01-07', '2027-01-21']
def rank1(x):      # same as summarize_fc.rank_b(x, 1): cutoff one point above the sandbox's own (walk-forward bias)
    r0 = x['3500']['rank']; above = x['hc_above_491']; n = dict(x['n_eq']); n['491'] -= 1
    frac = (r0 - 1 - above) / max(n['491'], 1); return above + n['491'] + frac * n['490'] + 1
out = {}
for name, pre in V:
    fs = glob.glob(D + pre + '_s*_p*_*.json'); runs = []
    for f in fs:
        m = re.search(r'_s(\d+)_p([\d.]+)_(cec|nocec)\.json', f)
        try: o = json.load(open(f))
        except Exception: continue
        runs.append((m.group(2), m.group(3) == 'cec', o))
    if len(runs) < 12: out[name] = None; continue
    row = {}
    for d in dates:
        per = []
        for pile in ('0', '0.17', '0.13'):
            v = []
            for cec in (True, False):
                g = [o['by_date'][d] for p_, c_, o in runs if p_ == pile and c_ == cec]
                v.append(np.mean([sum(pr for z, pr in sp.items() if rank1(x) <= z) for x in g]))
            per.append(pc[d] * v[0] + (1 - pc[d]) * v[1])
        row[d] = (round(float(np.mean(per)), 2), round(float(min(per)), 2), round(float(max(per)), 2))
    rk = [rank1(o['by_date']['2026-12-10']) for p_, c_, o in runs]
    row['rank_dec10'] = (int(np.median(rk)), int(min(rk)), int(max(rk)))
    out[name] = row
print('| Explanation of the Nov 22 miss | Dec 10 | Dec 24 | Jan 7 | Jan 21 | Place of a 491 on Dec 10 (median, range) |'); print('|---|---|---|---|---|---|')
for name, row in out.items():
    if row is None: print(f'| {name} | (runs not finished) |||||'); continue
    cells = [f'{row[d][0]:.2f} ({row[d][1]:.2f}-{row[d][2]:.2f})' for d in dates]
    print(f'| {name} | ' + ' | '.join(cells) + f' | {row["rank_dec10"][0]:,} ({row["rank_dec10"][1]:,}-{row["rank_dec10"][2]:,}) |')
json.dump(out, open(D + 'compare_hypotheses.json', 'w'), indent=1)
