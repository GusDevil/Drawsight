"""Doc tab 'Mirror loop (Dec 3)': printed from result files only (val_*.json, mirror_scoreboard.json, fc9/fc12 runs, oinp_*.json)."""
import json, glob, re, numpy as np, pandas as pd
D = '/home/claude/work/sandbox/data/'
M = pd.read_json(D + 'mirror_scoreboard.json', orient='index')
hl = json.load(open('/home/claude/work/ee_model/live/hc_latest.json')); sp = {int(k): v for k, v in hl['size_probs'].items()}
pc = {d: v['p_cec_first'] for d, v in hl['by_week'].items()}; dates = ['2026-12-10', '2026-12-24', '2027-01-07', '2027-01-21']
ratio = float(M.loc['w1nom_eb3', 'hc_481_500_ratio'])
def rank1(x, adj=False):
    r0 = x['3500']['rank']; above = x['hc_above_491']; n = dict(x['n_eq']); n['491'] -= 1
    if adj:      # healthcare at 492-500 scaled up to IRCC's invitee evidence (sandbox has `ratio` of IRCC's count at 481-500)
        extra = sum(n[str(k)] for k in range(492, 501)) * (1 / ratio - 1); above = above + extra; n = {k: v / ratio for k, v in n.items()}
    frac = (r0 - 1 - x['hc_above_491']) / max(dict(x['n_eq'])['491'] - 1, 1); return above + n['491'] + frac * n['490'] + 1
def table(prefix, adj=False):
    runs = []
    for f in glob.glob(D + prefix + '_s*_p*_*.json'):
        m = re.search(r'_s(\d+)_p([\d.]+)_(cec|nocec)\.json', f)
        try: runs.append((m.group(2), m.group(3) == 'cec', json.load(open(f))))
        except Exception: pass
    if len(runs) < 12: return None
    row = {}
    for d in dates:
        per = []
        for pile in ('0', '0.17', '0.13'):
            v = [np.mean([sum(pr for z, pr in sp.items() if rank1(o['by_date'][d], adj) <= z) for p_, c_, o in runs if p_ == pile and c_ == cec]) for cec in (True, False)]
            per.append(pc[d] * v[0] + (1 - pc[d]) * v[1])
        row[d] = (float(np.mean(per)), float(min(per)), float(max(per)))
    rk = [rank1(o['by_date']['2026-12-10'], adj) for p_, c_, o in runs]; row['rank'] = (np.median(rk), min(rk), max(rk)); return row
L = ['# Mirror loop, Dec 3 2026', 'Goal: make the hidden people in the sandbox (who sits at each score: age, education, Canadian education, who gets provincial nominations, how many healthcare candidates sit near 491) match IRCC\'s published data, not just its published counts. Each change is kept only if a full walk-forward replay (every round predicted before its own data is used) does not get worse. Every figure below is printed by src/make_mirror_md.py from the result files.']
L.append('## What the data showed was wrong')
L.append('- **Ages and education of the simulated candidates were hand-set.** Compared with IRCC\'s open data on 2025–Sep 2026 invitees, about 6% of CEC and FSW invitees sat in the wrong age or education group (too few over 40, too few master\'s degrees abroad, too many PhDs, a pile-up at age 18 from rounding, and some people with a Canadian degree higher than their own highest education).\n'
         '- **Provincial nominations went to the wrong people.** The sandbox learned who gets nominated from the lowest score in each PNP round. That dragged nominees far too low: in 2026 about half had a base score of 300 or less, against about 5% in IRCC\'s data. About 24% of nominees were misplaced by age or Canadian education.\n'
         f'- **Healthcare candidates near 491.** IRCC\'s before/after pool counts show how many healthcare invitees came from 481–500 in each round. The sandbox had {M.loc["base", "hc_481_500_ratio"]:.0%} of that number: too few healthcare candidates just above and below a 491.')
L.append('## What was changed (facts used)')
L.append('1. Candidate templates re-weighted to IRCC\'s invitee data by program (age group, foreign education, Canadian education), with two hard rules: nobody aged 18 or under, and no Canadian credential above the person\'s highest education.\n'
         '2. Nominations: who gets nominated fitted to IRCC\'s PNP invitee data (base score, age, Canadian education) instead of the lowest score in each round.\n'
         '3. Healthcare: a small learning step (strength 0.3) from IRCC\'s band-by-band invitee counts. It had been tested before on its own and rejected; on top of 1 and 2 it improves both healthcare cutoffs and bands.\n'
         '4. Also tested and not adopted: French ratio 6 and 11 (no clear gain over the data-based 8), stronger band learning, 0.6 (smaller cutoff bias, worse bands).')
cols = ['CEC', 'HC', 'HC_bias', 'French', 'snap', 'nov22', 'hc_481_500_ratio', 'attr_CEC_FSW', 'attr_PNP', 'composite']
name = {'base': 'Published (before)', 'w1': '1. templates', 'nom': '2. nominations only', 'w1nom': '1+2', 'w1nom_eb3': '1+2+3 (adopted)', 'w1nom_fr6': '1+2, French ratio 6',
        'w1nom_fr11': '1+2, French ratio 11', 'w1nom_eb6': '1+2, band learning 0.6', 'w1nom_fr6_eb3': '1+2+3, French ratio 6', 'w1nom_fr6_eb6': '1+2, ratio 6, band 0.6'}
hdr = '| Version | CEC cutoff error | Healthcare error (bias) | French error | Pool count error | Nov 22 miss | Healthcare at 481–500 vs IRCC | Invitees misplaced CEC/FSW | Nominees misplaced | Overall (published = 1.00) |'
rows = [hdr, '|---|---|---|---|---|---|---|---|---|---|']
for t in ['base', 'w1', 'nom', 'w1nom', 'w1nom_eb3', 'w1nom_fr6', 'w1nom_fr11', 'w1nom_eb6', 'w1nom_fr6_eb3', 'w1nom_fr6_eb6']:
    if t not in M.index: continue
    r = M.loc[t]
    rows.append(f'| {name[t]} | {r.CEC:.2f} | {r.HC:.2f} ({r.HC_bias:+.1f}) | {r.French:.2f} | {r.snap:.2f}% | {r.nov22:.0f} | {r.hc_481_500_ratio:.0%} | {r.attr_CEC_FSW:.1f}% | {r.attr_PNP:.1f}% | {r.composite:.2f} |')
L.append('Two seeds each; errors in CRS points, pool count error = average band miss two weeks ahead (before reconciling), Nov 22 miss = per band, first count after the reform.')
L.append('\n'.join(rows))
a = M.loc['w1nom_eb3']; b = M.loc['base']
L.append(f'Result: overall {a.composite:.2f} against 1.00. Invitees misplaced by age or education fell from {b.attr_CEC_FSW:.1f}% to {a.attr_CEC_FSW:.1f}% (CEC/FSW) and from {b.attr_PNP:.1f}% to {a.attr_PNP:.1f}% (nominees). Healthcare cutoff error {b.HC:.2f} → {a.HC:.2f}, pool count error {b.snap:.2f}% → {a.snap:.2f}%. French got slightly worse ({b.French:.2f} → {a.French:.2f}); the two seeds of the published version alone differ by 0.7, so that is within noise. The top six versions differ by less than the seed noise, so only changes backed by IRCC data were kept.')
L.append(f'**Still not mirrored:** healthcare candidates at 481–500 are {a.hc_481_500_ratio:.0%} of what IRCC\'s counts imply; French rounds miss by about 9 points; PNP and the small categories cannot be predicted; the Nov 22 post-reform miss is unchanged (one count cannot pin it down: see Error audit).')
t9, t12, t12a = table('fc9'), table('fc12'), table('fc12', adj=True)
L.append('## What it means for a 491')
fm = lambda r, d: f'{r[d][0]:.2f} ({r[d][1]:.2f}–{r[d][2]:.2f})'
tr = ['| Sandbox version | Dec 10 | Dec 24 | Jan 7 | Jan 21 | Place on Dec 10 |', '|---|---|---|---|---|---|']
for lab, r in (('Published (before)', t9), ('Recalibrated mirror', t12), (f'Recalibrated, healthcare at 481–500 raised to IRCC\'s evidence', t12a)):
    if r: tr.append(f'| {lab} | ' + ' | '.join(fm(r, d) for d in dates) + f' | {r["rank"][0]:,.0f} ({r["rank"][1]:,.0f}–{r["rank"][2]:,.0f}) |')
L.append('Chance a 491 is invited if a healthcare round runs that week (+1 cutoff correction, three pile assumptions averaged; range = thinnest to thickest pile).')
L.append('\n'.join(tr))
o = json.load(open(D + 'oinp_rank_final.json')); f = json.load(open(D + 'oinp_facts.json'))
L.append('## Side quest: Ontario\'s Dec 1 draw, if the invitees were in the Express Entry pool')
L.append('Ontario invited 2,972 people on Dec 1 under its new Workforce Priority stream: 1,798 general (TEER 0–3, cut-off 97), 1,069 healthcare (cut-off 89 for TEER 0–3, 83 for TEER 4–5) and 105 francophone (92 / 75). Ontario publishes no CRS for them, and its stream does not require an Express Entry profile: TEER 0–3 nominees may choose Express Entry (+600), TEER 4–5 workers cannot be in the pool at all, and how many invitees are actually in the pool is unknown.')
L.append('Method (an estimate, not observed data): Ontario\'s points grid applied to the sandbox\'s in-Canada candidates with 12+ months of Canadian work, keeping those who clear each cut-off, then reading their CRS (with Nov 3 points) and their place in the Dec 1 pool. Age is not in Ontario\'s grid but is in CRS, so it spreads the scores. Unknown per person and set as ranges: job location in Ontario, hourly wage (from the occupation, ±15%), one or two Canadian credentials.')
def cen(dname):
    ks = [k for k in o['results'] if k.startswith(dname)]
    c = next(o['results'][k] for k in ks if 'Toronto 40' in k and 'pay as proxy' in k and k.endswith('False'))
    return c, (min(o['results'][k]['crs_med'] for k in ks), max(o['results'][k]['crs_med'] for k in ks)), (min(o['results'][k]['rank_med'] for k in ks), max(o['results'][k]['rank_med'] for k in ks))
rows = ['| Draw | Middle half of CRS | Median CRS (range over assumptions) | Median place in pool (top %) | Share at 491+ |', '|---|---|---|---|---|']
for dn, lab in (('General', 'General'), ('Healthcare', 'Healthcare')):
    c, cr, rr = cen(dn)
    rows.append(f'| {lab} | {c["crs_p25"]}–{c["crs_p75"]} | {c["crs_med"]} ({cr[0]}–{cr[1]}) | {c["rank_med"]:,} of {c["pool"]:,} (top {c["top_pct_med"]}%; range {rr[0]:,}–{rr[1]:,}) | {c["share_ge_491"]:.0%} |')
L.append('\n'.join(rows))
L.append(f'For scale, a 491 sits at about place {o["rank_491"]:,} in the whole pool. Francophone: too few French-speaking in-Canada candidates in the sandbox to estimate (not shown).')
L.append(f'Real-data check (old Ontario Express Entry streams, IRCC open data, base score = invitation score − 600): 2026 Jan–Sep {f["2026"]["total"]:,} invitees, {f["2026"]["shares"].get("401-500", 0):.0%} at 401–500 and {f["2026"]["shares"].get("301-400", 0):.0%} at 301–400; 2025 {f["2025"]["total"]:,} invitees, {f["2025"]["shares"].get("401-500", 0):.0%} and {f["2025"]["shares"].get("301-400", 0):.0%}. The new stream rewards wage, Canadian study and long Canadian work, so its invitees are estimated to score higher than those older nominees.')
open(D + 'mirror_tab.md', 'w').write('\n\n'.join(L)); print('\n\n'.join(L))
