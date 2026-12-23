"""Oct 19 2026 occupation targets for engine.occ_recon, built from IRCC's customized pool table (request RTS000000043447,
pool on Oct 19 2026 by program x primary occupation (NOC 2021) x 50-point CRS range; released by IRCC
to a requester and shared with the project Dec 8 2026). The table is IRCC data but not public, so it is not in this repository.
Usage: python3 make_occ_targets.py <pool_occ_oct19.xlsx> [out.json]   (default out: sandbox/data/occ_targets_oct19_cat2.json)
Groups = category x Nov 3 occupation tier (0/20/40/70). Category lists are the official ones in data/category_lists_official.json
(2026 lists; physicians 31100-31102 in their own group PHYS). Tiers: hw/hw_list.py (IRCC's list). Suppressed cells ('--', 1-4) count 2.5.
Dec 23 2026: replaces data_ircc/rts43447/make_targets_cat2.py (Dec 9), which took its lists from a secondary summary and counted
33109 (other assisting occupations in support of health services) as healthcare; IRCC's 2026 list does not have it (790 people)."""
import json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.dirname(os.path.dirname(HERE))
OFF = json.load(open(f'{WORK}/sandbox/data/category_lists_official.json'))['lists']
CATS = [(nm, set(str(OFF[key]['noc2021']).split())) for nm, key in
        (('PHYS', 'PHYS'), ('HC', 'HC_2026'), ('STEM', 'STEM_2026'), ('TRADES', 'TRADES_2026'), ('EDU', 'EDU'), ('TRANSPORT', 'TRANSPORT_2026'))]
GROUPS = [f'{c}_{tv}' for c in ('PHYS', 'HC', 'STEM', 'TRADES', 'EDU', 'TRANSPORT', 'OTHER') for tv in (0, 20, 40, 70)]
EDGES = [0, 151, 201, 251, 301, 351, 401, 451, 501, 551, 2001]
def category(noc):
    """2026 category of a NOC 2021 code (physicians first: they are also on IRCC's healthcare list)."""
    return next((nm for nm, codes in CATS if noc in codes), 'OTHER')
def read_table(path):
    import openpyxl
    rows = list(openpyxl.load_workbook(path, data_only=True)['Sheet1'].iter_rows(values_only=True)); cols = list(rows[2][2:])
    recs, prog = [], None
    for r in rows[3:]:
        if r[0] is not None: prog = str(r[0]).strip()
        if r[1] is None and all(v is None for v in r[2:]): continue
        for c, v in zip(cols, r[2:]):
            if c is not None:
                recs.append(dict(prog=prog, occ=str(r[1]).strip() if r[1] is not None else None, rng=str(c),
                                 n=np.nan if v == '--' else (0.0 if v is None else float(v))))
    return pd.DataFrame(recs)
def targets(D, tier):
    D = D[~D.prog.str.endswith('Total') & (D.prog != 'Grand Total') & D.occ.notna() & (D.rng != 'Grand Total')].copy()
    D['p'] = D.prog.map({'Canadian Experience Class': 'CEC', 'Federal Skilled Workers': 'FSW', 'Skilled Trades': 'FSW',
                         'Provincial/Territorial Nominees': 'PNP'})
    D = D[D.p != 'PNP']; D['noc'] = D.occ.str[:5]; D['c'] = D.noc.map(category); D['tv'] = D.noc.map(tier); D['x'] = D.n.fillna(2.5)
    D['k'] = np.searchsorted(EDGES, D.rng.str.split('-').str[0].astype(int), side='right') - 1
    R = []
    for k in range(len(EDGES) - 1):
        x = D[D.k == k]; a = x.groupby('p').x.sum()
        rg = dict(lo=EDGES[k], hi=EDGES[k + 1] - 1, n_file=float(x.x.sum()), cec_share=float(a.get('CEC', 0) / max(a.sum(), 1)))
        for p in ('CEC', 'FSW'):
            y = x[x.p == p]; tot = y.x.sum()
            rg[p] = {g: float(y[(y.c == g.split('_')[0]) & (y.tv == int(g.split('_')[1]))].x.sum() / tot) if tot > 0 else 0.0 for g in GROUPS}
            rg[p]['n'] = float(tot)
        R.append(rg)
    return dict(date='2026-10-19', source='IRCC RTS000000043447, category groups (official 2026 lists)', groups=GROUPS, edges=EDGES, ranges=R)
if __name__ == '__main__':
    ns = {}; exec(open(f'{WORK}/hw/hw_list.py').read(), ns); HW = ns['HW']
    out = targets(read_table(sys.argv[1]), lambda c: HW.get(c, (0, ''))[0])
    json.dump(out, open(sys.argv[2] if len(sys.argv) > 2 else f'{WORK}/sandbox/data/occ_targets_oct19_cat2.json', 'w'), indent=1)
