"""One healthcare cutoff number (Dec 8): combined predictive distribution of the next healthcare round's cutoff, if it runs this week.
Main model: its simulated cutoffs over its size probabilities. Sandbox mirrors A and B: cutoffs by size from every run (+1 correction),
weighted by the same size probabilities (500 and 1,500 mapped to the nearest simulated size: 1,000 and 2,000). Equal model weights.
Also the same with IRCC's 2026 healthcare sizes (3,500 x 1/3, 4,000 x 2/3)."""
import json, glob, numpy as np
D = '/home/claude/work/sandbox/data/'
M = json.load(open('/tmp/main_cut_hist.json')); main = {int(k): v for k, v in M['hist'].items()}; sp = {int(k): v for k, v in M['size_p'].items()}
hl = json.load(open('/home/claude/work/ee_model/live/hc_latest.json')); pc = hl['by_week']['2026-12-10']['p_cec_first']
near = {500: 1000, 1000: 1000, 1500: 2000, 2000: 2000, 2500: 2500, 3000: 3000, 3500: 3500, 4000: 4000, 5000: 5000}
def sandbox_hist(sizes):
    h = {}
    for pre in ('fc16', 'fc17'):
        for f in glob.glob(D + f'{pre}_s*_p*_*.json'):
            x = json.load(open(f))['by_date']['2026-12-10']; w_run = (pc if f.endswith('_cec.json') else 1 - pc) / 6 / 2     # 6 runs per cec flag per version, 2 versions
            for z, w in sizes.items():
                c = x[str(near[z])]['cutoff'] + 1; h[c] = h.get(c, 0) + w * w_run
    return h
def stats(h):
    k = np.array(sorted(h)); p = np.array([h[x] for x in k]); p = p / p.sum(); c = np.cumsum(p)
    q = lambda a: int(k[np.searchsorted(c, a)])
    return dict(median=q(0.5), mode=int(k[p.argmax()]), p10=q(0.10), p25=q(0.25), p75=q(0.75), p90=q(0.90), within2_of_median=round(float(p[(k >= q(0.5) - 2) & (k <= q(0.5) + 2)].sum()), 2))
sb = sandbox_hist(sp); comb = {}
for h, w in ((main, 0.5), (sb, 0.5)):
    t = sum(h.values())
    for k, v in h.items(): comb[k] = comb.get(k, 0) + w * v / t
s26 = {3500: 1 / 3, 4000: 2 / 3}
main26 = {}
# main model by size (from hc_latest: forecast, p25, p75 at 3,500 and 4,000) for the 2026-size view
out = dict(main=stats(main), sandbox=stats(sb), combined=stats(comb), sandbox_2026_sizes=stats(sandbox_hist(s26)),
           main_by_size={z: hl['by_size'][z]['forecast'] for z in ('2500', '3000', '3500', '4000', '5000')})
print(json.dumps(out, indent=1)); json.dump(out, open(D + 'one_cutoff_dec8.json', 'w'), indent=1)
