import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
prm = dict(RN.PRM, **FINAL)
for stop in ('2025-04-20', '2025-10-01', '2026-10-29'):
    P, snaps, rounds = RN.run(prm, seed=7, verbose=False, stop_before=E.day(stop))
    t = max([r['day'] for r in rounds] + [E.day('2025-04-13')]); ix = P.ids(); s, cdn = P.score(t, ix, parts=True)
    cec = P.incan[ix] & (cdn >= 1) & ~P.nominated[ix]
    print(stop, 'pool', len(ix), 'CEC-eligible share %.3f' % cec.mean(), '| by band:', {f'{lo}-{hi}': round(float(cec[(s >= lo) & (s <= hi)].mean()), 2) for _, lo, hi in E.BANDS[:-1]})
    if stop == '2025-04-20': print('   s_in0 at 350/400/430/460/490/520:', [round(float(P.s_in0[x]), 2) for x in (350, 400, 430, 460, 490, 520)])
