"""This week's rounds from the pool as IRCC counted it (sandbox reconciled to the Dec 6 count and the Dec 7 round): cutoff by size
for each round type, independently and with CEC first. Usage: week_sandbox.py <tag> <seed> '<prm json>'"""
import sys, json, copy, numpy as np
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
tag, seed, extra = sys.argv[1], int(sys.argv[2]), json.loads(sys.argv[3])
P, _, _ = RN.run({**RN.PRM, **FINAL, **extra}, seed=seed, verbose=False)
t0 = E.day('2026-12-07'); t = E.day('2026-12-09'); P.advance(t0, t)
SZ = {'CEC': [1500, 2000, 2500, 3000, 3500, 4000, 5000], 'French': [3000, 4000, 5000, 6000, 7000], 'Healthcare': [2500, 3000, 3500, 4000, 5000]}
out = dict(tag=tag, seed=seed, alone={k: {z: P.predict(t, k, z) for z in v} for k, v in SZ.items()})
ix = P.ids(); s, cdn = P.score(t, ix, parts=True)
for k in [c for c in P.cats if c != 'Healthcare'] + ['PNP']:
    out.setdefault('n_eligible', {})[k] = int(P.eligible(t, k, ix, cdn).sum())
out['n_eligible']['CEC_501plus'] = int((P.eligible(t, 'CEC', ix, cdn) & (s >= 501)).sum()); out['n_eligible']['all_501plus'] = int((s >= 501).sum())
Q = copy.deepcopy(P); Q.round(t, 'CEC', 3000)        # CEC 3,000 first, then the others the same week
out['after_cec3000'] = {k: {z: Q.predict(t + 1, k, z) for z in v} for k, v in SZ.items() if k != 'CEC'}
json.dump(out, open(f'/home/claude/work/sandbox/data/week_{tag}_s{seed}.json', 'w'), indent=1); print(json.dumps(out)[:800])
