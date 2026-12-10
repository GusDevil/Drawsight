"""Run-side-by-side: main model (hc_model, ee_model/live/hc_latest.json) and pool sandbox (sandbox_forecast_summary_v7.json).
Combined = equal weight (both have similar walk-forward healthcare skill). Worst / best = lowest / highest credible value
across both models' scenarios (sandbox: pile 0.24..0.13, cutoff correction +2..0; main model: its point value)."""
import json, numpy as np
hl = json.load(open('/home/claude/work/ee_model/live/hc_latest.json')); sb = json.load(open('/home/claude/work/sandbox/data/sandbox_forecast_summary_v7.json'))
dates = ['2026-12-10', '2026-12-24', '2027-01-07', '2027-01-21']; out = {}
for d in dates:
    m = hl['by_week'][d]['p491_if_healthcare']; s = sb[f'nbs=false|{d}']
    s_c = s['1'][0]; piles = s['1'][1]; worst = min(min(s['2'][1].values()), m); best = max(max(s['0'][1].values()), m)
    out[d] = dict(main=m, sandbox=s_c, sandbox_piles=piles, combined=round((m + s_c) / 2, 3), worst=round(worst, 3), best=round(best, 3))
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
print('next healthcare round, whenever it comes:', wh, '| main model stored value', hl['next_healthcare_round']['p491_invited'], '| implied later-weeks value', round(p_later, 3))
json.dump(dict(by_date=out, whenever=wh, timing=pw, note=__doc__), open('/home/claude/work/sandbox/data/combined_view.json', 'w'), indent=1)
