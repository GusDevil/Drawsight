"""Learn each healthcare model's weight from its own record after the Nov 3, 2026 rule change.
weight_main = inverse-MSE share of the equation model vs the pool simulation on scored post-Nov 3 healthcare rounds, shrunk toward
50/50 with 4 pseudo-rounds (2 rounds cannot move it past ~70/30). Writes a proposal, not production weights.
Usage: python3 learn_weights.py"""
import json, os, sys, math, pandas as pd, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scoring_comparability import comparable_forecasts
W = os.environ.get('EE_WORK', '/home/claude/work'); L = f'{W}/ee_model/live'; P = os.path.dirname(os.path.abspath(__file__))
approved = json.load(open(f'{P}/approved_model_weights.json'))
hc = approved['Healthcare']
if any(isinstance(hc.get(k), bool) or not isinstance(hc.get(k), (int, float))
       or not math.isfinite(hc[k]) or not 0 <= hc[k] <= 1 for k in ('main', 'sandbox')):
    raise ValueError('Approved healthcare weights must be finite numbers between 0 and 1')
if not math.isclose(hc['main'] + hc['sandbox'], 1.0, abs_tol=1e-9):
    raise ValueError('Approved healthcare weights must sum to 1')
N0 = 4.0
w = dict(main=0.5, sandbox=0.5, n_scored=0, note='50/50 until post-Nov 3 healthcare rounds are scored')
if os.path.exists(f'{L}/accuracy_all.csv'):
    a = pd.read_csv(f'{L}/accuracy_all.csv')
    a = a[(a.type == 'Healthcare') & (pd.to_datetime(a.date) >= '2026-11-03') & a.error.notna()]
    a = comparable_forecasts(a)
    if a.duplicated(['round', 'source']).any():
        raise ValueError('Duplicate source forecast for the same round')
    m = a[a.source == 'hc_model'].set_index('round').error; s = a[a.source == 'pool simulation'].set_index('round').error
    both = m.index.intersection(s.index)
    if len(both):
        mm, ss = float(np.mean(m[both] ** 2)) + 1, float(np.mean(s[both] ** 2)) + 1    # +1: no division by zero after a perfect call
        raw = (1 / mm) / (1 / mm + 1 / ss); n = len(both)
        wm = (n * raw + N0 * 0.5) / (n + N0)
        w = dict(main=round(wm, 3), sandbox=round(1 - wm, 3), n_scored=n, rms_main=round(mm ** .5, 2), rms_sandbox=round(ss ** .5, 2),
                 note=f'learned from {n} post-Nov 3 healthcare round(s), shrunk toward 50/50')
proposal = dict(approved=hc, proposed=w, verification_required=(w['main'] != hc['main'] or w['sandbox'] != hc['sandbox']),
                automatic_promotion="not_implemented")
json.dump(proposal, open(f'{P}/model_weight_proposal.json', 'w'), indent=1, allow_nan=False)
print('WEIGHT PROPOSAL (not applied)', proposal)
