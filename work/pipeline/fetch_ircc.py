"""Get IRCC's newest rounds and write the ones the model doesn't have yet, in ingest.py's pipe format.
Usage: python3 fetch_ircc.py <out.txt>    Exit code 0 = ok (file may be empty), 3 = no source answered (nothing written).
Two sources:
  1. canada.ca directly, with bounded retries for transient failures, identifying ourselves plainly.
  2. work/feed/watcher_rounds.txt: the owner's Express Entry watchers (Claude scheduled tasks, every 30 minutes on weekdays) read IRCC's
     feed the permitted way, and when they find a new round they add its line here (same pipe format) and push it, requesting
     a machine check. Checks are serialized and may be coalesced; ingest.py validates each new line (IRCC's band sums
     must add up), whichever source it came from.
canada.ca is used when it answers. The watchers' file can provide new rows, but it does not prove that IRCC's feed is current."""
import importlib.util, json, os, sys, time, urllib.error, urllib.request
import pandas as pd
URL = 'https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json'   # English: ingest.py reads the English round names
UA = 'DrawSight/1.0 (Express Entry forecasts; +https://expressentrydrawsight.com; contact@expressentrydrawsight.com)'
W = os.environ.get('EE_WORK', '/home/claude/work')
WATCH = f'{W}/feed/watcher_rounds.txt'
out = sys.argv[1]
known = set(pd.read_csv(f'{W}/ee_model/data/ircc_rounds.csv')['round'].astype(int).astype(str))
if os.path.exists(f'{W}/hist/ee_rounds_all.csv'):   # IRCC's full draw numbers: a later "b" round must not hide behind its "a" (#91a/b)
    known |= set(pd.read_csv(f'{W}/hist/ee_rounds_all.csv', dtype=str)['round'].str.strip())
base = lambda n: str(n).strip().rstrip('ab')

def from_ircc():
    req = urllib.request.Request(URL, headers={'User-Agent': UA, 'Accept': 'application/json'})
    for attempt in range(3):
        try:
            response = urllib.request.urlopen(req, timeout=20)
            break
        except urllib.error.HTTPError as error:
            if attempt == 2 or (error.code != 429 and error.code < 500):
                raise
        except (OSError, TimeoutError):
            if attempt == 2:
                raise
        print(f'IRCC feed temporarily unavailable; retrying ({attempt + 1}/2)', file=sys.stderr)
        time.sleep(2 ** attempt)
    with response as response:
        if response.geturl() != URL:
            raise ValueError('IRCC feed redirected to a different URL')
        raw = response.read(5_000_001)
    if len(raw) > 5_000_000:
        raise ValueError('IRCC feed exceeds the capture size limit')
    rounds = json.loads(raw.decode('utf-8-sig'))['rounds']
    assert isinstance(rounds, list) and len(rounds) > 100, 'feed looks truncated'
    lines = []
    for r in rounds:
        n = str(r.get('drawNumber', '')).strip()
        if not base(n).isdigit() or n in known: continue
        f = [n, r.get('drawDate', ''), r.get('drawName', ''), r.get('drawSize', ''), r.get('drawCRS', ''), r.get('drawDistributionAsOn', '')] + [r.get(f'dd{i}', '0') for i in range(1, 19)]
        lines.append('|'.join(str(x).replace('|', ' ').strip() for x in f))
    return lines, raw
def from_watchers():
    lines, seen = [], set()
    for line in open(WATCH, encoding='utf-8'):
        p = [x.strip() for x in line.strip().split('|')]
        if len(p) < 24 or not base(p[0]).isdigit(): continue
        n = p[0]
        if n in known or n in seen: continue
        seen.add(n); lines.append('|'.join(p[:24]))
    return lines

notes = []
try:
    (lines, raw), via = from_ircc(), 'canada.ca'
except Exception as e:
    notes.append(f'canada.ca: {str(e)[:120]}')
    if os.path.exists(WATCH):
        lines, via = from_watchers(), 'the watchers'
        if not lines:
            print('FETCH FAILED:', ' | '.join(notes + ['watcher file has no new rounds; freshness is unknown'])); sys.exit(3)
    else:
        print('FETCH FAILED:', ' | '.join(notes + ['the watchers have not sent a round yet'])); sys.exit(3)
open(out, 'w').write('\n'.join(lines) + ('\n' if lines else ''))
if via == 'the watchers':
    print(f'WATCHER FALLBACK: {len(lines)} new; direct feed unavailable ({notes[0]})')
else:
    print(f'FEED OK via {via}: {len(lines)} new')
    if os.environ.get('IRCC_EVIDENCE_DIR'):
        try:
            spec = importlib.util.spec_from_file_location('drawsight_capture_feed', f'{W}/pipeline/capture_feed.py')
            if spec is None or spec.loader is None:
                raise ValueError('Could not load capture helper')
            capture = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(capture)
            print('OFFICIAL CAPTURE OK:', capture.capture(W, os.environ['IRCC_EVIDENCE_DIR'], URL, raw))
        except (OSError, ValueError, KeyError) as e:
            print(f'OFFICIAL CAPTURE FAILED: {type(e).__name__}: {e}')
