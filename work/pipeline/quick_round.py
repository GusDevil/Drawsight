"""The quick round job: publish a new IRCC round within minutes, outside the machine's lock (the machine's long simulation runs can
hold it for over an hour). Usage: python3 quick_round.py [--rounds-file FILE]
Reads IRCC's feed directly (the watchers' file alone is not enough: those rows wait for the machine's review), adds the new round with
the same band-sum check as the machine (G1), scores the saved forecast against it, and exports only rounds.json, scorecard.json and
meta.json. Nothing in work/ is saved: the machine's next run ingests the round itself and re-forecasts. Prints QUICK ROUND <n> and
writes new=true to $GITHUB_OUTPUT when there is something to publish; any doubt (no direct feed, a band sum that does not add up, a
failed step) publishes nothing and leaves the round to the machine."""
import csv, json, os, re, subprocess, sys
W = os.environ.get('EE_WORK', '/home/claude/work'); L = f'{W}/ee_model/live'; P = os.path.dirname(os.path.abspath(__file__))
SITE = os.environ.get('SITE_DIR', f'{W}/site')
PY = [sys.executable, '-I']


def step(name, cmd, cwd, timeout=600):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        out, ok = (r.stdout or '') + (r.stderr or ''), r.returncode == 0
    except (subprocess.TimeoutExpired, OSError) as error:
        out, ok = str(error), False
    print(f'[{name}] {"ok" if ok else "FAILED"}'); sys.stdout.flush()
    return ok, out


def leave(why):
    print('NO QUICK ROUND:', why); sys.exit(0)


def main():
    rf = sys.argv[sys.argv.index('--rounds-file') + 1] if '--rounds-file' in sys.argv else '/tmp/ee_quick_rounds.txt'
    if '--rounds-file' not in sys.argv:
        ok, out = step('fetch', PY + [f'{P}/fetch_ircc.py', rf], P, timeout=420)
        if not ok or not out.startswith('FEED OK via canada.ca') or 'OFFICIAL CAPTURE FAILED' in out:
            leave('the direct IRCC feed did not answer; the machine handles watcher rows')
    if not open(rf, encoding='utf-8').read().strip():
        leave('no new round in the feed')
    keep = {f: open(f, encoding='utf-8').read() for f in (f'{W}/ee_model/data/ircc_rounds.csv', f'{W}/hist/ee_rounds_all.csv')}
    ok, out = step('ingest', [sys.executable, 'ingest.py', rf], L)
    if not ok or 'WARNING' in out or 'NO NEW ROUNDS' in out:
        for f, text in keep.items(): open(f, 'w', encoding='utf-8').write(text)
        leave('the new round needs the machine\'s review (ingest check)')
    rounds = re.findall(r'NEW ROUND #(\d+[ab]?)', out)
    with open(f'{SITE}/data/rounds.json', encoding='utf-8') as handle:
        published = {str(r['n']) for r in json.load(handle)}
    if rounds and set(rounds) <= published:   # already published by an earlier quick run; the machine has not ingested it yet
        for f, text in keep.items(): open(f, 'w', encoding='utf-8').write(text)
        leave(f'already on the site: #{", #".join(rounds)}')
    with open(f'{W}/ee_model/data/ircc_rounds.csv', newline='', encoding='utf-8') as handle:
        unmapped = [row['round'] for row in csv.DictReader(handle) if row['round'] in rounds and row['type'].startswith('Other:')]
    if unmapped:   # a round type the machine has never seen waits for its review, as in run_pipeline.py
        for f, text in keep.items(): open(f, 'w', encoding='utf-8').write(text)
        leave(f'round type not recognized yet: #{", #".join(unmapped)}')
    for name, cmd, cwd in (('score', PY + ['score.py'], L), ('export', PY + [f'{P}/export_site.py', SITE, '--rounds-only'], P)):
        ok, _ = step(name, cmd, cwd)
        if not ok: leave(f'{name} failed')
    print('QUICK ROUND', ' '.join(rounds))
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as handle: handle.write('new=true\n')


if __name__ == '__main__':
    main()
