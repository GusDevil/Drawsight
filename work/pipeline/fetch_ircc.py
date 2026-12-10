"""Fetch IRCC's public rounds feed and write the rounds the model doesn't have yet, in ingest.py's pipe format.
Usage: python3 fetch_ircc.py <out.txt>    Exit code 0 = ok (file may be empty), 3 = fetch or parse failed (nothing written)."""
import json, sys, urllib.request, pandas as pd
URL = 'https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json'
out = sys.argv[1]
try:
    req = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0 (compatible; draw-forecast data check; contact in site footer)'})
    raw = urllib.request.urlopen(req, timeout=90).read().decode('utf-8-sig')
    rounds = json.loads(raw)['rounds']
    assert isinstance(rounds, list) and len(rounds) > 100, 'feed looks truncated'
except Exception as e:
    print('FETCH FAILED:', e); sys.exit(3)
known = set(pd.read_csv('/home/claude/work/ee_model/data/ircc_rounds.csv')['round'].astype(int))
lines = []
for r in rounds:
    n = str(r.get('drawNumber', '')).strip(); base = n.rstrip('ab')
    if not base.isdigit() or int(base) in known: continue
    f = [n, r.get('drawDate', ''), r.get('drawName', ''), r.get('drawSize', ''), r.get('drawCRS', ''), r.get('drawDistributionAsOn', '')] + [r.get(f'dd{i}', '0') for i in range(1, 19)]
    lines.append('|'.join(str(x).replace('|', ' ').strip() for x in f))
open(out, 'w').write('\n'.join(lines) + ('\n' if lines else ''))
print(f'FEED OK: {len(rounds)} rounds in feed, newest #{rounds[0].get("drawNumber")} {rounds[0].get("drawDate")}; {len(lines)} new')
