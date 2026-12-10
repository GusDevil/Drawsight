"""Get IRCC's newest rounds and write the ones the model doesn't have yet, in ingest.py's pipe format.
Usage: python3 fetch_ircc.py <out.txt>    Exit code 0 = ok (file may be empty), 3 = no source answered (nothing written).
Two sources:
  1. canada.ca directly, once, identifying ourselves plainly. It often refuses requests from cloud servers such as GitHub's.
  2. work/feed/watcher_rounds.txt: the owner's Express Entry watchers (Claude scheduled tasks, every 30 minutes on weekdays) read IRCC's
     feed the permitted way, and when they find a new round they add its line here (same pipe format) and push it, which starts
     this machine. ingest.py checks every line the same way (IRCC's band counts must add up), whichever source it came from.
canada.ca is used when it answers; otherwise the watchers' file. Only if neither is usable does the check count as failed."""
import json, os, sys, urllib.request
import pandas as pd
URL = 'https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json'   # English: ingest.py reads the English round names
UA = 'DrawSight/1.0 (Express Entry forecasts; +https://expressentrydrawsight.com; contact@expressentrydrawsight.com)'
WATCH = '/home/claude/work/feed/watcher_rounds.txt'
out = sys.argv[1]
known = set(pd.read_csv('/home/claude/work/ee_model/data/ircc_rounds.csv')['round'].astype(int))
base = lambda n: str(n).strip().rstrip('ab')

def from_ircc():
    req = urllib.request.Request(URL, headers={'User-Agent': UA, 'Accept': 'application/json'})
    rounds = json.loads(urllib.request.urlopen(req, timeout=20).read().decode('utf-8-sig'))['rounds']
    assert isinstance(rounds, list) and len(rounds) > 100, 'feed looks truncated'
    lines = []
    for r in rounds:
        n = str(r.get('drawNumber', '')).strip()
        if not base(n).isdigit() or int(base(n)) in known: continue
        f = [n, r.get('drawDate', ''), r.get('drawName', ''), r.get('drawSize', ''), r.get('drawCRS', ''), r.get('drawDistributionAsOn', '')] + [r.get(f'dd{i}', '0') for i in range(1, 19)]
        lines.append('|'.join(str(x).replace('|', ' ').strip() for x in f))
    return lines
def from_watchers():
    lines, seen = [], set()
    for line in open(WATCH, encoding='utf-8'):
        p = [x.strip() for x in line.strip().split('|')]
        if len(p) < 24 or not base(p[0]).isdigit(): continue
        n = int(base(p[0]))
        if n in known or n in seen: continue
        seen.add(n); lines.append('|'.join(p[:24]))
    return lines

notes = []
try:
    lines, via = from_ircc(), 'canada.ca'
except Exception as e:
    notes.append(f'canada.ca: {str(e)[:120]}')
    if os.path.exists(WATCH):
        lines, via = from_watchers(), 'the watchers'
    else:
        print('FETCH FAILED:', ' | '.join(notes + ['the watchers have not sent a round yet'])); sys.exit(3)
open(out, 'w').write('\n'.join(lines) + ('\n' if lines else ''))
print(f'FEED OK via {via}: {len(lines)} new' + (f' (canada.ca not used: {notes[0]})' if notes else ''))
