"""Replay every IRCC round with the standing setup and keep the simulation's one-step call for each round (its cutoff at IRCC's actual size,
from its state just before the round, before it learns the result; the Oct 19 2026 occupation table and occ_delta act from Oct 19, so
calls from Oct 20 to Dec 7 2026 knew later data and pipeline/category_tests.py leaves them out). Usage: python3 category_bt.py <seed> -> data/catbt_s<seed>.json
(and data/catshare_s<seed>.json: who each round invited, by category eligibility; read only by pipeline/pool_fit.py)
Caveat (stated on the site): the standing settings were tuned on IRCC data up to Dec 6, 2026, so for rounds before that this is a softer
test than a strict walk-forward."""
import sys, json
sys.path.insert(0, '/home/claude/work/sandbox/src')
import run as RN, engine as E, pandas as pd, catshare
from final_bt import FINAL
SHARES, record_shares = catshare.recorder()   # who each round invites, by category eligibility (pipeline/pool_fit.py)
seed = int(sys.argv[1]); name = sys.argv[2] if len(sys.argv) > 2 else None   # name: a registered challenger setup
# 'B': the standing setup B (models the post-Nov 3 wave); the site averages setups A and B
cfg = json.load(open(f"/home/claude/work/sandbox/data/config_{'BF9' if name == 'B' else 'AF9'}.json"))
prm = dict(RN.PRM); prm.update(FINAL); prm.update(cfg); prm['pile_share'] = 0
if name and name != 'B': prm.update(json.load(open('/home/claude/work/sandbox/data/config_challengers.json'))['challengers'][name])
start = prm.pop('start', None)   # a challenger may replay from an earlier start (time machine: 2015 or 2022)
P, snaps, rounds = RN.run(prm, seed=seed, verbose=False, hooks=record_shares, **({'start': start} if start else {}))
out = [dict(round=int(r['round']) if r.get('round') is not None else None, date=str((E.D0 + pd.Timedelta(days=int(r['day']))).date()), kind=r['kind'],
            size=int(r['size']), pred=r['pred'], actual=r['actual'], n_eligible=int(r['n_elig'])) for r in rounds]
json.dump(out, open(f'/home/claude/work/sandbox/data/catbt_{name + "_" if name else ""}s{seed}.json', 'w'))
json.dump(SHARES, open(f'/home/claude/work/sandbox/data/catshare_{name + "_" if name else ""}s{seed}.json', 'w'))
if name: sys.exit(0)
# the pool's one-step check: simulated band counts just before each IRCC snapshot (from earlier-published data only) vs IRCC's counts
json.dump([dict(date=str((E.D0 + pd.Timedelta(days=int(x['day']))).date()), pred=x['pred'], actual=x['actual']) for x in snaps],
          open(f'/home/claude/work/sandbox/data/poolfit_s{seed}.json', 'w'))
print('rounds', len(out))
