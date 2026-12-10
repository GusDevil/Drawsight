"""Does the sandbox mirror everything IRCC publishes, to the person? After each published snapshot is reconciled the band counts
should equal IRCC's; after each round the invitees should number exactly the round size with the lowest score = IRCC's cutoff."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E
from final_bt import FINAL
snap_log, round_log = [], []
_snap, _round = E.Pool.snapshot, E.Pool.round
def snap(self, t, actual, t_prev):
    out = _snap(self, t, actual, t_prev); b = self.bands(t)
    snap_log.append(dict(day=int(t), max_abs_diff=int(np.abs(b[:-1] - np.asarray(actual)[:-1]).max()) if len(b) == len(actual) else int(np.abs(b - np.asarray(actual)).max()), total=int(b.sum()))); return out
def rnd(self, t, kind, size, actual=None, *a, **k):
    out = _round(self, t, kind, size, actual, *a, **k); inv = self._inv; s = self.score(t, inv)
    round_log.append(dict(day=int(t), kind=kind, size=int(size), invited=len(inv), cut_ircc=actual, cut_sandbox=int(s.min()) if len(inv) else None)); return out
E.Pool.snapshot, E.Pool.round = snap, rnd
P, snaps, rounds = RN.run({**RN.PRM, **FINAL, **(json.loads(sys.argv[1]) if len(sys.argv) > 1 else {})}, seed=7, verbose=False)
S = pd.DataFrame(snap_log); R = pd.DataFrame(round_log); R['date'] = (E.D0 + pd.to_timedelta(R.day, 'D')).dt.strftime('%Y-%m-%d')
R['cut_match'] = R.cut_sandbox == R.cut_ircc; R['size_match'] = R.invited == R['size']
print('snapshots reconciled:', len(S), '| largest band difference after reconcile:', int(S.max_abs_diff.max()))
print('rounds:', len(R), '| size exact:', int(R.size_match.sum()), '| cutoff exact:', int(R.cut_match.sum()))
bad = R[~R.cut_match | ~R.size_match]; print(bad[['date', 'kind', 'size', 'invited', 'cut_ircc', 'cut_sandbox']].to_string() if len(bad) else 'all exact')
print(R.tail(4)[['date', 'kind', 'size', 'invited', 'cut_ircc', 'cut_sandbox']].to_string())
json.dump(dict(snapshots=snap_log, rounds=R.to_dict('records')), open('/home/claude/work/sandbox/data/verify_exact.json', 'w'), default=str)
