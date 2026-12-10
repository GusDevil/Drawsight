"""Side by side (Dec 8, 8 am): main model + the two sandbox versions that passed the out-of-sample Dec 6 test (fc16 = A, French-round
correction, band miss 1.20%; fc17 = B, A + post-reform flow learning 0.5, band miss 0.98%). Sandbox = mean of the two versions; combined = equal weight main / sandbox; worst / best = lowest / highest credible
value across both models and both sandbox versions (sandbox: pile 0.24..0.13, cutoff correction +2..0)."""
import json, numpy as np
D = '/home/claude/work/sandbox/data/'
hl = json.load(open('/home/claude/work/ee_model/live/hc_latest.json')); A = json.load(open(D + 'sandbox_forecast_summary_fc16.json')); B = json.load(open(D + 'sandbox_forecast_summary_fc17.json'))
dates = ['2026-12-10', '2026-12-24', '2027-01-07', '2027-01-21']; out = {}
for d in dates:
    m = hl['by_week'][d]['p491_if_healthcare']; a = A[f'nbs=false|{d}']; b = B[f'nbs=false|{d}']
    sa, sb_ = a['1'][0], b['1'][0]; s = (sa + sb_) / 2
    worst = min(min(a['2'][1].values()), min(b['2'][1].values()), m); best = max(max(a['0'][1].values()), max(b['0'][1].values()), m)
    out[d] = dict(main=m, sandbox=round(s, 3), sandbox_A=sa, sandbox_B=sb_, combined=round((m + s) / 2, 3), worst=round(worst, 3), best=round(best, 3))
    print(d, out[d])
pw = hl['next_healthcare_round']['p_round_in_week']; weeks = list(pw.keys())
main_by = {w: hl['by_week'][w]['p491_if_healthcare'] for w in hl['by_week']}
p_later = (hl['next_healthcare_round']['p491_invited'] - sum(pw[w] * main_by[w] for w in weeks if w in main_by)) / pw['later']
def whenever(src):
    tot = 0
    for w in weeks:
        if w == 'later': tot += pw[w] * p_later
        elif w in out: tot += pw[w] * out[w][src]
        else: tot += pw[w] * main_by[w]
    return round(tot, 3)
wh = {k: whenever(k) for k in ('main', 'sandbox', 'combined', 'worst', 'best')}
wk = {k: round(pw['2026-12-10'] * out['2026-12-10'][k], 3) for k in ('main', 'sandbox', 'combined', 'worst', 'best')}
print('whenever:', wh); print('this week (round chance x invited chance):', wk, 'p round', pw['2026-12-10'])
json.dump(dict(by_date=out, whenever=wh, this_week=wk, timing=pw, note=__doc__), open(D + 'combined_view_v10.json', 'w'), indent=1)
