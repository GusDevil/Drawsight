"""Pre-register the sandbox's prediction of IRCC's next pool snapshot (no rounds since Nov 26, 2026), plus its current pool
by score band and its healthcare sub-pool. Written BEFORE IRCC publishes the next snapshot; scored afterwards."""
import sys, json, numpy as np, pandas as pd, datetime
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
prm = dict(RN.PRM, **FINAL); prm.update(json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}); seed = int(sys.argv[1])
P, snaps, rounds = RN.run(prm, seed=seed, verbose=False)
t = E.day('2026-11-26'); out = dict(made=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes'), seed=seed, prm={k: prm[k] for k in sorted(prm) if not isinstance(prm[k], dict)},
                                    last_ircc_snapshot='2026-11-22', bands={}, healthcare={})
names = [f'{lo}-{hi}' for _, lo, hi in E.BANDS]
for d in ('2026-12-03', '2026-12-06', '2026-12-07', '2026-12-08'):
    P.advance(t, E.day(d)); t = E.day(d)
    b = P.bands(t).astype(int); out['bands'][d] = dict(zip(names, b.tolist())); out['bands'][d]['total'] = int(b.sum())
    ix = P.ids(); s, cdn = P.score(t, ix, parts=True); el = P.eligible(t, 'Healthcare', ix, cdn)
    out['healthcare'][d] = {nm: int((el & (s >= lo) & (s <= hi)).sum()) for nm, (_, lo, hi) in zip(names, E.BANDS)}
    out['healthcare'][d]['in_canada_share_451_500'] = round(float(P.incan[ix][el & (s >= 451) & (s <= 500)].mean()), 3)
print(json.dumps(out))
