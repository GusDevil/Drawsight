"""Combine forecast runs into the odds at 491 (main model's size and CEC odds; +b cutoff correction)."""
import json, glob, re, sys, numpy as np
hl = json.load(open('/home/claude/work/ee_model/live/hc_latest.json'))
sp = {int(k): v for k, v in hl['size_probs'].items()}; pc = {d: v['p_cec_first'] for d, v in hl['by_week'].items()}; hm = {d: v['p491_if_healthcare'] for d, v in hl['by_week'].items()}
pat = sys.argv[1]; rx = re.compile(sys.argv[2])
runs = []
for f in glob.glob(pat):
    m = rx.search(f); o = json.load(open(f)); g = m.groupdict()
    runs.append(dict(seed=g['seed'], pile={'0': 'sandbox'}.get(g['pile'], g['pile']), cec=g['cec'] == 'cec', nbs=g.get('nbs', 'false'), o=o))
def rank_b(x, b):
    r0 = x['3500']['rank']; above = x['hc_above_491']; n = dict(x['n_eq']); n['491'] -= 1   # the reference profile is not its own competitor
    ahead = r0 - 1 - above; frac = ahead / max(n['491'], 1)
    if b == 0: return r0
    return above + sum(n[str(491 - k)] for k in range(0, b)) + frac * n[str(491 - b)] + 1
def P(x, b): r = rank_b(x, b); return sum(v for z, v in sp.items() if r <= z)
res = {}
for nbs in sorted(set(r['nbs'] for r in runs)):
    for d in ('2026-12-10', '2026-12-24', '2027-01-07', '2027-01-21'):
        w = pc[d]; row = {}
        for b in (0, 1, 2):
            per = {}
            for pile in ('sandbox', '0.17', '0.13'):
                v = []
                for cec in (True, False):
                    g = [r['o']['by_date'][d] for r in runs if r['nbs'] == nbs and r['pile'] == pile and r['cec'] == cec]
                    if g: v.append(np.mean([P(x, b) for x in g]))
                if len(v) == 2: per[pile] = w * v[0] + (1 - w) * v[1]
            row[b] = (round(float(np.mean(list(per.values()))), 3), {k: round(float(x), 3) for k, x in per.items()})
        res[f'nbs={nbs}|{d}'] = row
        print(f'occupation-by-score={nbs} {d}: b0 {row[0][0]} | b+1 {row[1]} | b+2 {row[2][0]} | main model {hm[d]}')
    for pile in ('sandbox', '0.17', '0.13'):
        for cec in (True, False):
            g = [r['o']['by_date']['2026-12-10'] for r in runs if r['nbs'] == nbs and r['pile'] == pile and r['cec'] == cec]
            if g: print('   Dec10', pile, 'cec' if cec else 'nocec', 'rank(+1)', [int(rank_b(x, 1)) for x in g], 'cut(+0) 2500/3000/3500/4000/5000', [[x[z]['cutoff'] for z in ('2500', '3000', '3500', '4000', '5000')] for x in g])
if len(sys.argv) > 3: json.dump(res, open(sys.argv[3], 'w'), indent=1)
