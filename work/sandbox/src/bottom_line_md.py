"""Bottom-line bullets for the doc's main tab, printed from combined_view_v7.json and the fc12 runs."""
import json, glob, numpy as np
D = '/home/claude/work/sandbox/data/'; c = json.load(open(D + 'combined_view_v7.json'))
cut = np.median([json.load(open(f))['by_date']['2026-12-10']['3500']['cutoff'] for f in glob.glob(D + 'fc12_s*_p*_*.json')]) + 1
b = c['by_date']; w = c['whenever']; d10 = b['2026-12-10']
print(f"If a healthcare round runs Dec 10: chance of an invitation {d10['combined']:.2f} combined (main {d10['main']:.2f}, sandbox {d10['sandbox']:.2f}; worst case {d10['worst']:.2f}, best {d10['best']:.2f}).")
print(f"Cutoff for a round of 3,500: 487 (main model) and {cut:g} (sandbox).")
print(f"If the round comes later: about {b['2026-12-24']['combined']:.2f} on Dec 24, {b['2027-01-07']['combined']:.2f} on Jan 7 and {b['2027-01-21']['combined']:.2f} on Jan 21.")
print(f"Next healthcare round, whenever it comes: about {w['combined']:.2f} (worst {w['worst']:.2f}, best {w['best']:.2f}).")
