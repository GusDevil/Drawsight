"""Which score bands each IRCC round took its invitees from, estimated from IRCC's pool snapshots.
Between two snapshots the pool changes by (arrivals - exits - invitations). The simulation's replay starts each interval from IRCC's
counts, so its own invitations plus its one-step miss at the next snapshot estimate the invitations IRCC actually made by band:
    implied_b = sum of simulated invitees in band b + (simulated - IRCC count in band b at the next snapshot)
That total is split between the rounds of the interval by constrained least squares: each round takes exactly its size, only from
bands that reach its cutoff, never a negative count, and stays close to the simulation's own profile where the data cannot tell
the rounds apart (weight LAMBDA). For a category round, every eligible candidate above the cutoff band was invited, so the
estimate above the cutoff is the category's count in those bands at that date: direct evidence of the category's composition.
Arrival and exit errors land in the estimate too; bands far below every cutoff absorb most of them.
Usage: python3 round_band_profiles.py <replay capture json> [...] -> model_lab/round_band_profiles.json"""
import json, os, sys
import numpy as np
from scipy.optimize import lsq_linear

LOW = [0, 301, 351, 401, 411, 421, 431, 441, 451, 461, 471, 481, 491, 501, 601]
HIGH = [300, 350, 400, 410, 420, 430, 440, 450, 460, 470, 480, 490, 500, 600, 2000]
LAMBDA = 0.25     # pull toward the simulation's own profile, relative to fitting the observed change
EXACT = 30.0      # weight of the "takes exactly its size" rows


def split(implied, rounds):
    """implied: invitations by band for the interval; rounds: [(size, cutoff, prior profile)]. Returns one profile per round."""
    nb = len(implied); support = [[b for b in range(nb) if HIGH[b] >= cut] for _, cut, _ in rounds]
    cols = [(i, b) for i, s in enumerate(support) for b in s]
    A, y = [], []
    for b in range(nb):                                   # sum over rounds matches the implied count in each band
        A.append([1.0 if cb == b else 0.0 for _, cb in cols]); y.append(implied[b])
    for i, (size, _, prior) in enumerate(rounds):         # each round takes exactly its size
        A.append([EXACT if ci == i else 0.0 for ci, _ in cols]); y.append(EXACT * size)
        for b in support[i]:                              # and stays near the simulation's profile where the data are silent
            A.append([np.sqrt(LAMBDA) if (ci, cb) == (i, b) else 0.0 for ci, cb in cols]); y.append(np.sqrt(LAMBDA) * prior[b])
    x = lsq_linear(np.array(A), np.array(y), bounds=(0, np.inf)).x
    out = [np.zeros(nb) for _ in rounds]
    for v, (i, b) in zip(x, cols): out[i][b] = v
    return out


def profiles(captures):
    """captures: replays of the same IRCC history (different seeds). Returns one row per round."""
    snaps = captures[0]['snaps']; days = [s['day'] for s in snaps]
    rows = []
    for k in range(len(snaps) - 1):
        d0, d1 = days[k], days[k + 1]
        inv = [[r for r in c['inv'] if d0 <= r['day'] < d1] for c in captures]
        if not inv[0]:
            continue
        sim_inv = np.mean([np.sum([r['bands'] for r in rs], 0) for rs in inv], 0)
        miss = np.mean([np.array(c['snaps'][k + 1]['pred']) - np.array(c['snaps'][k + 1]['actual']) for c in captures], 0)
        implied = np.maximum(sim_inv + miss, 0)
        rounds = [(r['size'], r['cutoff'], np.mean([rs[j]['bands'] for rs in inv], 0)) for j, r in enumerate(inv[0])]
        for r, est in zip(inv[0], split(implied, rounds)):
            rows.append(dict(round=r['round'], day=r['day'], kind=r['kind'], size=r['size'], cutoff=r['cutoff'],
                             rounds_in_interval=len(rounds), estimate=[int(round(v)) for v in est],
                             simulated=[int(round(v)) for v in np.mean([rs[inv[0].index(r)]['bands'] for rs in inv], 0)]))
    return rows


if __name__ == '__main__':
    caps = [json.load(open(p)) for p in sys.argv[1:]]
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'round_band_profiles.json')
    json.dump(dict(bands=[f'{lo}-{hi}' for lo, hi in zip(LOW, HIGH)], rows=profiles(caps)), open(out, 'w'), indent=1)
    print('rounds', len(json.load(open(out))['rows']))
