"""Coherence of the published forecasts with the simulated pool they came from (a diagnostic: it changes no forecast).

For each published cutoff, count the simulated candidates eligible for that round who score at or above it, in the
standing replays just before the round, weighted the way the published numbers weight them (healthcare: setups A and B,
every seed, both piles, CEC-first and no-CEC by the combiner's chance of a CEC round first, +1 bias; corners +2 / +0;
other categories: A and B, every seed, both piles, CEC-first files, +1, as export_site does). A coherent forecast has
about as many candidates at or above its cutoff as the round invites; gap = round size - that count is how many eligible
candidates the pool would need to gain (+) or lose (-) for the cutoff to hold. The tie band is one point's worth of
candidates (those exactly at the cutoff), the noise level. Counts come from the replays' whole-point counts
(forecast.py counts_near); entries without them use the cutoff-by-size curve on a straight line in ln(size) (approx)."""
import json, math, os


def curve(entry):
    if 'by_size' in entry: return {int(k): float(v) for k, v in entry['by_size'].items()}
    return {int(k): float(v['cutoff']) for k, v in entry.items() if str(k).isdigit()}


def count_at(entry, x):
    """(eligible candidates at or above score x, tie band, approx) in one replay entry"""
    cn = entry.get('counts')
    if cn:
        lo, n = cn['lo'], cn['n']
        f = math.floor(x)
        if lo <= f and f + 1 < lo + len(n):
            r = min(max(int(round(x)), lo), lo + len(n) - 2)
            return n[f - lo] + (x - f) * (n[f + 1 - lo] - n[f - lo]), n[r - lo] - n[r + 1 - lo], False
    pts = sorted(curve(entry).items())
    if len(pts) < 2: return None
    def inv(c):
        for (z1, c1), (z2, c2) in zip(pts, pts[1:]):
            if c2 <= c <= c1:
                return z1 if c1 == c2 else math.exp(math.log(z1) + (c1 - c) / (c1 - c2) * (math.log(z2) - math.log(z1)))
        (z1, c1), (z2, c2) = pts[:2] if c > pts[0][1] else pts[-2:]
        return z1 if c1 == c2 else math.exp(math.log(z1) + (c1 - c) / (c1 - c2) * (math.log(z2) - math.log(z1)))
    cap = entry.get('n_eligible') or float('inf')
    return min(inv(x), cap), max(0.0, min(inv(x - 0.5), cap) - min(inv(x + 0.5), cap)), True


def mean_count(runs, x):
    """weighted mean over (weight, entry, bias) runs of the count at x - bias"""
    got = [(w, count_at(e, x - b)) for w, e, b in runs]
    got = [(w, c) for w, c in got if c]
    if not got: return None
    tw = sum(w for w, _ in got)
    return (sum(w * c[0] for w, c in got) / tw, sum(w * c[1] for w, c in got) / tw, any(c[2] for _, c in got))


def load(sb, prefix, seed, pile, scen):
    path = f'{sb}/{prefix}_s{seed}_p{pile}_{scen}.json'
    if not os.path.exists(path): return None
    with open(path) as f: return json.load(f)


def row(tp, date, size, what, cutoff, runs, headline):
    m = mean_count(runs, cutoff)
    if m is None: return None
    return dict(type=tp, date=date, size=int(size), what=what, cutoff=round(float(cutoff), 1), count=round(m[0]), gap=round(int(size) - m[0]),
                tie_band=round(m[1]), approx=m[2], headline=headline)


def check(fc, sc, standing, sb):
    seeds = standing.get('seeds', [7, 11]); out = []; missing = []
    files = {(k, s, p, c): load(sb, standing[k], s, p, c) for k in ('A', 'B', 'worst', 'best') if standing.get(k)
             for s in seeds for p in ('0', '0.17') for c in ('cec', 'nocec')}
    # healthcare: every published week, the blend at every size, and the best / worst cases at 3,500
    for d in sc.get('dates', []):
        fin = sc.get('final', {}).get(d)
        if not fin: continue
        w = sc.get('pcf', {}).get(d, 0.5)
        def runs(keys, piles, bias):
            return [(ws, f['by_date'][d], bias) for k in keys for s in seeds for p in piles for c, ws in (('cec', w), ('nocec', 1 - w))
                    if ws > 0 and (f := files.get((k, s, p, c))) and d in f.get('by_date', {})]
        central = runs(('A', 'B'), ('0', '0.17'), 1)
        for z, c in sorted(fin.get('by_size', {}).items(), key=lambda kv: int(kv[0])):
            out.append(row('Healthcare', d, z, 'published', c, central, z == '3500'))
        for corner, piles, bias in (('worst', ('0',), 2), ('best', ('0.17',), 0)):
            if f'cut3500_{corner}' in fin:
                out.append(row('Healthcare', d, 3500, corner, fin[f'cut3500_{corner}'], runs((corner,), piles, bias), True))
    # every other category: its published next-round rows against the replay entry export_site takes its simulation call from
    for tp, x in fc.items():
        nxt = x.get('next') or {}
        if tp == 'Healthcare' or not nxt.get('rows'): continue
        keys = sorted({k for (m, s, p, c), f in files.items() if f and m in ('A', 'B') and c == 'cec'
                       for part in ('other', 'pools') for k in (f.get(part) or {}) if k.endswith('_' + tp)})
        if not keys: missing.append(tp); continue
        key = next((k for k in keys if k[:10] == nxt.get('date')), keys[0])
        part = 'pools' if tp in ('PNP', 'Physicians') else 'other'   # pools: recorded for this check only (not in the published calls)
        runs = [(1.0, f[part][key], 1) for (m, s, p, c), f in files.items() if f and m in ('A', 'B') and c == 'cec' and key in (f.get(part) or {})]
        if not runs: missing.append(tp); continue
        typical = nxt.get('typical_size') or nxt.get('models_size')
        head = min(nxt['rows'], key=lambda r: abs(r['size'] - typical) if typical else 0)['size']
        for r in nxt['rows']:
            if r.get('cutoff') is not None:
                out.append(row(tp, key[:10], r['size'], 'published', r['cutoff'], runs, r['size'] == head))
    return dict(standing={k: standing.get(k) for k in ('A', 'B', 'worst', 'best')}, rows=[r for r in out if r], missing=missing)
