"""This week (Dec 8-11): every approach side by side, from the result files."""
import json, glob, re, numpy as np
D = '/home/claude/work/sandbox/data/'
hl = json.load(open('/home/claude/work/ee_model/live/hc_latest.json')); pc = hl['by_week']['2026-12-10']['p_cec_first']
def rank1(x):
    r0 = x['3500']['rank']; above = x['hc_above_491']; n = dict(x['n_eq']); n['491'] -= 1
    frac = (r0 - 1 - above) / max(n['491'], 1); return above + n['491'] + frac * n['490'] + 1
def p_sizes(pre, sizes):
    per = []
    for pile in ('0', '0.17', '0.13'):
        v = []
        for cec in ('cec', 'nocec'):
            rk = [rank1(json.load(open(f))['by_date']['2026-12-10']) for f in glob.glob(D + f'{pre}_s*_p{pile}_{cec}.json')]
            v.append(np.mean([sum(w for z, w in sizes.items() if r <= z) for r in rk]))
        per.append(pc * v[0] + (1 - pc) * v[1])
    return float(np.mean(per)), float(min(per)), float(max(per))
s26 = {3500: 1 / 3, 4000: 2 / 3}     # 2026 healthcare rounds: 4,000 (Feb 20), 4,000 (Jun 25), 3,500 (Sep 4)
main26 = sum(w * hl['by_size'][str(z)]['p491'] for z, w in s26.items())
out = dict(main_2026_sizes=main26, fc15_2026_sizes=p_sizes('fc15', s26), fc16_2026_sizes=p_sizes('fc16', s26))
W = [json.load(open(f)) for f in glob.glob(D + 'week_*_s*.json')]
for k, z in (('CEC', '3000'), ('French', '5000'), ('French', '6000'), ('Healthcare', '3500')):
    out[f'sandbox_raw_{k}_{z}'] = sorted(w['alone'][k][z] for w in W)
out['sandbox_raw_hc3500_after_cec'] = sorted(w['after_cec3000']['Healthcare']['3500'] for w in W)
print(json.dumps(out, indent=1)); json.dump(out, open(D + 'week_reconcile_dec8.json', 'w'), indent=1)
