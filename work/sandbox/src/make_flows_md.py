"""Tables of the flow accounting (mean of seeds), printed from data/flows_adopted_s*.json."""
import json, glob, numpy as np
D = '/home/claude/work/sandbox/data/'
F = [json.load(open(f)) for f in sorted(glob.glob(D + 'flows_adopted_s*.json'))]
LAB = F[0]['bands']; order = list(range(len(LAB)))[::-1]
def m(path):
    vals = []
    for f in F:
        x = f
        for k in path: x = x[k]
        vals.append(np.array(x, float))
    return np.mean(vals, 0)
lab = lambda b: b.replace('-', '–')
def period(i, title, has_rescore):
    p = lambda k: m(['periods', i, k])
    st, inv, gone, new, drift, resc, pred, ircc = p('start'), p('invited'), p('gone'), p('new'), p('drift'), p('rescore'), p('predicted'), p('ircc')
    other = pred - (st - inv - gone + new + drift + resc)
    hdr = f'| Band | Start (IRCC) | Invited | Left pool | Newcomers | Score changes | ' + ('Nov 3 rescore | ' if has_rescore else '') + 'Sandbox predicted | IRCC | Miss |'
    rows = [f'**{title}**', '', hdr, '|' + '---|' * (10 if has_rescore else 9)]
    for b in order:
        cells = [lab(LAB[b]), f'{st[b]:,.0f}', f'−{inv[b]:,.0f}', f'−{gone[b]:,.0f}', f'+{new[b]:,.0f}', f'{drift[b] + other[b]:+,.0f}'] + ([f'{resc[b]:+,.0f}'] if has_rescore else []) + \
                [f'{pred[b]:,.0f}', f'{ircc[b]:,.0f}', f'{ircc[b] - pred[b]:+,.0f}']
        rows.append('| ' + ' | '.join(cells) + ' |')
    T = lambda v: f'{v.sum():,.0f}'
    rows.append('| **Total** | ' + ' | '.join([T(st), f'−{inv.sum():,.0f}', f'−{gone.sum():,.0f}', f'+{new.sum():,.0f}', f'{(drift + other).sum():+,.0f}'] + ([f'{resc.sum():+,.0f}'] if has_rescore else []) + [T(pred), T(ircc), f'{(ircc - pred).sum():+,.0f}']) + ' |')
    mape = np.mean(np.abs(ircc - pred)[:-1] / ircc[:-1]) * 100; inside = None
    return '\n'.join(rows), mape, new, p('hc_new'), ircc - pred
t1, m1, new1, hcn1, miss1 = period(0, 'Oct 25 → Nov 22 (IRCC counts; Nov 3 rescore inside)', True)
t2, m2, new2, hcn2, miss2 = period(1, 'Nov 22 → Dec 6', False)
print(t1); print(f'\nmean band miss (excl. 601+): {m1:.2f}%\n'); print(t2); print(f'\nmean band miss (excl. 601+): {m2:.2f}%\n')
for key, title in (('gainers_all', 'Who gained points on Nov 3 (whole pool, by band the day before)'), ('gainers_hc', 'Who gained points on Nov 3 (healthcare-eligible)')):
    rows = [f'**{title}**', '', '| Band before | People | Gained points | Share | Median gain | Median score after | Landed 491–500 | Landed 501–600 | Landed 601+ |', '|---|---|---|---|---|---|---|---|---|']
    tot = np.zeros(3); n_g = 0; n_all = 0
    for b in order:
        r = [f[key]['rows'][b] for f in F]; g = lambda k: np.mean([x[k] for x in r])
        if g('n') < 1: continue
        n_g += g('gainers'); n_all += g('n')
        rows.append(f"| {lab(LAB[b])} | {g('n'):,.0f} | {g('gainers'):,.0f} | {g('gainers') / max(g('n'), 1):.0%} | +{g('med_gain'):.0f} | {g('med_after'):.0f} | {g('landed_491_500'):,.0f} | {g('landed_501_600'):,.0f} | {g('landed_601'):,.0f} |")
    rows.append(f'| **Total** | {n_all:,.0f} | {n_g:,.0f} | {n_g / n_all:.0%} | | | | | |'); print('\n'.join(rows)); print()
    gs = {}
    for f in F:
        for k, v in f[key]['gain_sizes'].items(): gs[k] = gs.get(k, 0) + v / len(F)
    print('gain sizes (people):', {k: round(v) for k, v in sorted(gs.items(), key=lambda kv: -kv[1])[:8]}); print()
rows = ['**Where newcomers landed (new profiles in each period) and the unexplained remainder (IRCC minus sandbox)**', '', '| Band | Newcomers Oct 25–Nov 22 | of them healthcare | Unexplained Nov 22 | Newcomers Nov 22–Dec 6 | of them healthcare | Unexplained Dec 6 |', '|---|---|---|---|---|---|---|']
for b in order: rows.append(f'| {lab(LAB[b])} | {new1[b]:,.0f} | {hcn1[b]:,.0f} | {miss1[b]:+,.0f} | {new2[b]:,.0f} | {hcn2[b]:,.0f} | {miss2[b]:+,.0f} |')
rows.append(f'| **Total** | {new1.sum():,.0f} | {hcn1.sum():,.0f} | {miss1.sum():+,.0f} | {new2.sum():,.0f} | {hcn2.sum():,.0f} | {miss2.sum():+,.0f} |'); print('\n'.join(rows)); print()
H = {k: np.mean([f['hc' if False else k] for f in F], 0) for k in ()}
hb = m(['hc_nov3_before']); ha = m(['hc_nov3_after']); h1 = m(['periods', 0, 'hc_matched']); h2 = m(['periods', 1, 'hc_matched']); hp1 = m(['periods', 0, 'hc_predicted']); hp2 = m(['periods', 1, 'hc_predicted']); hn = m(['hc_now'])
rows = ['**Healthcare-eligible people by band (sandbox)**', '', '| Band | Nov 2 | Nov 3 after rescore | Nov 22 predicted | Nov 22 matched to IRCC | Dec 6 predicted | Dec 6 matched | Dec 7 after PNP |', '|---|---|---|---|---|---|---|---|']
for b in order: rows.append(f'| {lab(LAB[b])} | {hb[b]:,.0f} | {ha[b]:,.0f} | {hp1[b]:,.0f} | {h1[b]:,.0f} | {hp2[b]:,.0f} | {h2[b]:,.0f} | {hn[b]:,.0f} |')
print('\n'.join(rows))
json.dump(dict(mape_p1=m1, mape_p2=m2), open(D + 'flows_summary.json', 'w'))
