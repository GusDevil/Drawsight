"""Fetch IRCC's public rounds feed and write the rounds the model doesn't have yet, in ingest.py's pipe format.
Usage: python3 fetch_ircc.py <out.txt>    Exit code 0 = ok (file may be empty), 3 = fetch or parse failed (nothing written).
canada.ca can be slow or stall plain scripted requests from cloud servers, so each run tries up to three times, with the
headers a browser sends, first with Python and then with curl."""
import gzip, json, shutil, subprocess, sys, time, urllib.request, zlib
import pandas as pd
URLS = ['https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json']   # English only: ingest.py reads the English round names
HEADERS = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 DrawSight-data-check',
           'Accept': 'application/json, text/plain, */*', 'Accept-Language': 'en-CA,en;q=0.9,fr-CA;q=0.8',
           'Accept-Encoding': 'gzip, deflate', 'Cache-Control': 'no-cache',
           'Referer': 'https://www.canada.ca/en/immigration-refugees-citizenship/corporate/mandate/policies-operational-instructions-agreements/ministerial-instructions/express-entry-rounds.html'}
out = sys.argv[1]

def decode(body, enc):
    if enc == 'gzip' or body[:2] == b'\x1f\x8b': body = gzip.decompress(body)
    elif enc == 'deflate': body = zlib.decompress(body)
    return body.decode('utf-8-sig')
def with_python(url, timeout):
    r = urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=timeout)
    return decode(r.read(), (r.headers.get('Content-Encoding') or '').lower())
def with_curl(url, timeout):
    if not shutil.which('curl'): raise RuntimeError('curl not installed')
    cmd = ['curl', '-sS', '--fail', '--compressed', '--max-time', str(timeout)]
    for k, v in HEADERS.items():
        if k != 'Accept-Encoding': cmd += ['-H', f'{k}: {v}']
    r = subprocess.run(cmd + [url], capture_output=True, timeout=timeout + 15)
    if r.returncode != 0: raise RuntimeError(f'curl exit {r.returncode}: {r.stderr.decode()[-200:].strip()}')
    return decode(r.stdout, '')
def fetch():
    errors = []
    for attempt in range(3):
        for url in URLS:
            for how in (with_python, with_curl):
                try:
                    rounds = json.loads(how(url, 45))['rounds']
                    assert isinstance(rounds, list) and len(rounds) > 100, 'feed looks truncated'
                    return rounds, f'{how.__name__} {url.rsplit("/", 1)[-1]} attempt {attempt + 1}'
                except Exception as e:
                    errors.append(f'{how.__name__} {url.rsplit("/", 1)[-1]}: {str(e)[:120]}')
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(' | '.join(errors[-4:]))
try:
    rounds, via = fetch()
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
print(f'FEED OK via {via}: {len(rounds)} rounds in feed, newest #{rounds[0].get("drawNumber")} {rounds[0].get("drawDate")}; {len(lines)} new')
