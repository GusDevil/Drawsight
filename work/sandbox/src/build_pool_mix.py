"""Occupation mix of the Express Entry POOL (Dec 22 2026) by stream and 50-point CRS range (band_lo = lowest score of the range), from IRCC's customized table (pool as of Oct 19 2026, RTS000000043447), in the
simulation's NOC 2011 codes. Same columns as noc_mix_2025_26.csv (prog, code, title, T). python3 build_pool_mix.py <xlsx> <out.csv>"""
import sys, csv, re, collections, openpyxl, pandas as pd
corr = list(csv.reader(open('/home/claude/drawsight/work/sandbox/data/noc2016v1_3-noc2021v1_0-eng.csv', encoding='utf-8-sig')))[1:]
to16, cont, t16 = collections.defaultdict(set), {}, {}
for r in corr:
    if len(r) > 5 and r[0].isdigit() and r[3].isdigit():
        to16[r[3]].add(r[0]); t16[r[0]] = r[1].strip()
        m = re.match(r"\d{4} continues as (\d{5})", r[5]); cont[r[0]] = m.group(1) if m else cont.get(r[0])
ws = openpyxl.load_workbook(sys.argv[1], read_only=True, data_only=True)['Sheet1']
rows = list(ws.iter_rows(values_only=True)); hdr = rows[2]; bands = [i for i, h in enumerate(hdr) if h and str(h)[0].isdigit()]
STREAM = {'Canadian Experience Class': 'CEC', 'Federal Skilled Workers': 'FSW', 'Skilled Trades': 'FSW'}   # nominees are modelled apart
acc = collections.defaultdict(float); prog = None
for r in rows[3:]:
    if r[0] and str(r[0]).startswith('Source'): break
    if r[0] and 'Total' not in str(r[0]): prog = STREAM.get(str(r[0]).strip())
    if r[0] and 'Total' in str(r[0]) or prog is None or not r[1]: continue
    c21 = str(r[1])[:5]
    src = to16.get(c21, set()); main = [o for o in src if cont.get(o) == c21] or sorted(src)       # the 2011 code that continues as it, else split evenly
    for i in bands:
        n = 2.5 if r[i] == '--' else (r[i] if isinstance(r[i], (int, float)) else 0)                # '--' = 1-4 (IRCC suppression)
        for o in main:
            if n: acc[(prog, o, int(str(hdr[i]).split('-')[0]) // 50 * 50)] += n / len(main)
out = pd.DataFrame([dict(prog=p, code=o, title=t16.get(o, ''), band_lo=b, T=round(v, 2)) for (p, o, b), v in sorted(acc.items())])
assert out['T'].sum() > 200000 and set(out.prog) == {'CEC', 'FSW'}
out.to_csv(sys.argv[2], index=False); print(out.groupby('prog').T.sum().to_dict(), len(out))
