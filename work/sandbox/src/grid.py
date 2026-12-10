import sys, json, itertools, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN
i = int(sys.argv[1]); seed = int(sys.argv[2]) if len(sys.argv) > 2 else 7
G = list(itertools.product([0.4, 0.8, 1.2], [0.3, 0.6, 0.9], [30, 60], [0.25, 0.5]))
eta, om, W, li = G[i]
prm = dict(RN.PRM, learn_curve=eta, win_strength=om, win=W, learn_inflow=li)
P, snaps, rounds = RN.run(prm, verbose=False, seed=seed)
out, R = RN.scores(rounds, snaps)
key = {k: out[k]['mae'] for k in ('CEC', 'French', 'Healthcare') if k in out}
json.dump(dict(i=i, eta=eta, om=om, W=W, li=li, seed=seed, key=key, all=out), open(f'/home/claude/work/sandbox/data/grid_{i}_{seed}.json', 'w'))
print(i, eta, om, W, li, key)
