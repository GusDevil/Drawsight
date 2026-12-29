"""Policy watch: turn official-source changes into GitHub issues the owner is emailed about, and hold content
that relies on a changed source until someone re-verifies it and closes the issue.

  --news         check IRCC's news feed for new relevant releases (run by every machine run)
  --report DIR   read the source monitor's latest_report.json and snapshots in DIR and open an issue for each
                 real text change on a watched page (run by the daily research cycle)

Issues are the only state: each carries a hidden key, so nothing is reported twice. Label `policy-watch` marks
every alert; `policy-hold` additionally pauses content listed for that source in content/source_register.json.
Nothing here changes forecasts, model weights or site text."""
import argparse, difflib, hashlib, json, os, re, sys, urllib.error, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from work.model_lab.source_monitor import SOURCES, fetch  # approved official hosts only

API = 'https://api.github.com'
REGISTER = ROOT / 'content/source_register.json'
WATCH, HOLD = 'policy-watch', 'policy-hold'
NEWS_DAYS = 3          # only releases this recent, so a first run never floods the inbox with history
MAX_LINES = 15         # changed lines quoted per side in an issue
SKIP = {'ircc_rounds_page', 'ircc_completed_ati'}   # draw listings and the ATI list change all the time; draws have their own feed
HOLD_ON_UNKNOWN = {'ircc_crs_criteria', 'ircc_category_selection', 'ircc_express_entry_changes'}
COSMETIC = re.compile(r'^(date modified\b.*|\d{4}-\d{2}-\d{2}|report a problem.*|share this page|did you find what you were looking for\?.*|'
                      r'page details|yes|no|back to top|top of page)$', re.I)
KINDS = [('crs_rules', r'comprehensive ranking|\bcrs\b|\bpoints?\b|\bscores?\b'),
         ('category', r'categor|occupation|\bnoc\b|\bteer\b'),
         ('numbers', r'\$\s?\d|\d[\d,]* (dollars|cad)\b'),
         ('program_rules', r'eligib|requir|\bmust\b|minimum|work experience|language|\bclb\b|nclc|education|job offer|lmia')]
RELEVANT = re.compile(r'express entry|permanent resid|comprehensive ranking|\bcrs\b|category-based|immigration levels|levels plan|'
                      r'provincial nominee|skilled worker|canadian experience class|skilled trades|representative|consultant|'
                      r'invitations? to apply|economic immigration|high-wage|lmia', re.I)
ATOM = '{http://www.w3.org/2005/Atom}'


class _Text(HTMLParser):
    """Visible text of <main> (or <body>), one line per block, minus page-details, navigation, scripts and forms."""
    BLOCK = {'p', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'td', 'th', 'dt', 'dd', 'div', 'section', 'tr', 'br', 'caption', 'summary'}
    SKIP_TAGS = {'script', 'style', 'noscript', 'nav', 'form', 'template', 'svg'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.main = self.body = None
        self.lines, self.cur, self.stack, self.skip_depth, self.in_main = [], [], [], 0, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ('br', 'img', 'meta', 'link', 'input', 'hr'):
            self._flush(); return
        if tag == 'main': self.in_main, self.main = True, self.main or []
        skip = tag in self.SKIP_TAGS or 'pagedetails' in (a.get('class') or '') or a.get('id') in ('wb-dtmd', 'wb-info')
        self.stack.append((tag, skip))
        if skip: self.skip_depth += 1
        if tag in self.BLOCK: self._flush()

    def handle_endtag(self, tag):
        if tag not in {t for t, _ in self.stack}:  # stray or void closing tag (<br/>, </p> with no opener)
            if tag in self.BLOCK: self._flush()
            return
        while self.stack:
            t, skip = self.stack.pop()
            if skip: self.skip_depth -= 1
            if t == tag: break
        if tag in self.BLOCK: self._flush()
        if tag == 'main': self._flush(); self.in_main = False

    def handle_data(self, data):
        if not self.skip_depth: self.cur.append(data)

    def _flush(self):
        line = re.sub(r'\s+', ' ', ''.join(self.cur)).strip(); self.cur = []
        if line: (self.main if self.in_main else self.lines).append(line)


def page_lines(html):
    p = _Text(); p.feed(html.decode('utf-8', 'replace') if isinstance(html, bytes) else html); p.close(); p._flush()
    return [l for l in (p.main if p.main else p.lines) if not COSMETIC.match(l)]


def text_diff(old, new):
    """(added, removed) lines between two pages' visible text; both empty means only cosmetic edits."""
    a, b = page_lines(old), page_lines(new)
    added, removed = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op in ('replace', 'delete'): removed += a[i1:i2]
        if op in ('replace', 'insert'): added += b[j1:j2]
    common = set(added) & set(removed)  # a block that only moved is not a change
    return [l for l in added if l not in common], [l for l in removed if l not in common]


def kind_of(lines):
    text = ' '.join(lines).lower()
    return next((k for k, pat in KINDS if re.search(pat, text)), 'other')


def news_items(atom, now, days=NEWS_DAYS):
    """Relevant IRCC releases published in the last `days` days: dicts with title, link, published, summary."""
    out = []
    for e in ET.fromstring(atom).findall(f'{ATOM}entry'):
        get = lambda t: (e.findtext(f'{ATOM}{t}') or '').strip()
        link = next((l.get('href') for l in e.findall(f'{ATOM}link') if l.get('href')), '')
        when = get('published') or get('updated')
        try:
            ts = datetime.fromisoformat(when.replace('Z', '+00:00'))
        except ValueError:
            continue
        if ts.tzinfo is None: ts = ts.replace(tzinfo=timezone.utc)
        item = {'title': get('title'), 'link': link, 'published': ts.isoformat(), 'summary': re.sub(r'<[^>]+>|\s+', ' ', get('summary')).strip()}
        if ts >= now - timedelta(days=days) and link.startswith('https://') and RELEVANT.search(item['title'] + ' ' + item['summary']):
            out.append(item)
    return out


def marker(key, sources=()):
    return f'<!-- {WATCH} key={key} sources={",".join(sources)} -->'


def affected_line(source_id):
    try:
        reg = json.loads(REGISTER.read_text())
    except (OSError, ValueError):
        return ''
    hits = sorted(k for k, v in reg.items() if not k.startswith('_') and source_id in v)
    return f"Re-check: {', '.join(f'`{h}`' for h in hits)}.\n\n" if hits else ''


def change_issue(source, new_sha, added, removed):
    kind = kind_of(added + removed) if (added or removed) else 'unknown'
    hold = kind not in ('other', 'unknown') or (kind == 'unknown' and source['id'] in HOLD_ON_UNKNOWN)
    quote = lambda ls: '\n'.join(f'> {l[:300]}' for l in ls[:MAX_LINES]) + (f'\n> ... {len(ls) - MAX_LINES} more' if len(ls) > MAX_LINES else '') if ls else '_none_'
    body = (f"**{source['topic']}** changed on the official page.\n\nSource: {source['url']}\nType: `{kind}`\n\n"
            + (f"### Added\n{quote(added)}\n\n### Removed\n{quote(removed)}\n\n" if kind != 'unknown' else
               "The previous version of the page was not saved, so the change could not be shown. Open the page and compare.\n\n")
            + affected_line(source['id'])
            + ("**Content that relies on this page is paused** until this issue is closed. Re-verify it against the page, update it if needed, then close the issue.\n"
               if hold else "Nothing is paused. Close this issue once reviewed.\n")
            + "\nDetected automatically by DrawSight's policy watch. It never changes forecasts or site text.\n"
            + marker(f"{source['id']}:{(new_sha or 'x')[:12]}", [source['id']]))
    return {'title': f"Policy watch: {source['topic']} page changed ({kind})", 'body': body, 'labels': [WATCH, HOLD] if hold else [WATCH]}


HOLD_NEWS = re.compile(r'express entry|comprehensive ranking|\bcrs\b|categor', re.I)


def news_issue(item):
    """Express Entry news also holds queued posts that list `ircc_news` (time-sensitive claims) until reviewed."""
    key = 'news:' + hashlib.sha256(item['link'].encode()).hexdigest()[:16]
    hold = bool(HOLD_NEWS.search(item['title'] + ' ' + item['summary']))
    body = (f"New IRCC release: **{item['title']}**\n\nPublished: {item['published']}\nLink: {item['link']}\n\n{item['summary'][:800]}\n\n"
            "Check whether it changes any DrawSight guide or post; if it does, update them and add the change to the "
            "\"What's changed\" page with the official link. Close this issue once reviewed.\n\n"
            + ("Queued posts with time-sensitive claims are paused until this issue is closed.\n\n" if hold else "")
            + marker(key, ['ircc_news'] if hold else []))
    return {'title': f"IRCC news: {item['title'][:180]}", 'body': body, 'labels': [WATCH, HOLD] if hold else [WATCH]}


# ---------- GitHub ----------

def gh(method, path, body=None, token=None):
    token = token or os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json',
                                          'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'DrawSight-policy-watch'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read() or b'null')


def repo():
    return os.environ.get('GITHUB_REPOSITORY', 'Drawsight/Drawsight')


def watch_issues(state='all'):
    return gh('GET', f'/repos/{repo()}/issues?labels={WATCH}&state={state}&per_page=100') or []


def keys_in(issues):
    return {m.group(1) for i in issues for m in [re.search(rf'{WATCH} key=(\S+)', i.get('body') or '')] if m}


def held_sources(issues):
    """Source ids paused by open policy-hold issues."""
    out = set()
    for i in issues:
        if i.get('state') == 'open' and HOLD in {l['name'] for l in i.get('labels', [])}:
            m = re.search(rf'{WATCH} key=\S+ sources=(\S*)', i.get('body') or '')
            out |= set(filter(None, (m.group(1) if m else '').split(',')))
    return out


def is_held(content_id):
    """Why this registered content is paused, or ''."""
    return held(json.loads(REGISTER.read_text()).get(content_id, []))


def held(sources):
    """Why content relying on these sources is paused, or ''. Fails safe: if holds cannot be read in CI, it waits."""
    needs = set(sources)
    if not needs: return ''
    if not (os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')): return ''  # local dry run
    try:
        hit = needs & held_sources(gh('GET', f'/repos/{repo()}/issues?labels={HOLD}&state=open&per_page=100') or [])
    except (urllib.error.URLError, OSError, ValueError) as e:
        return f'holds could not be checked ({e})'
    if hit: return f"waiting for re-verification of: {', '.join(sorted(hit))}"
    import freshness   # and the pages read again now, just before posting (owner, 2026-12-29)
    return freshness.check(needs)


def ensure_labels():
    for name, colour, desc in ((WATCH, '0f2347', 'Official source changed or IRCC news'), (HOLD, 'dca744', 'Content relying on this source is paused')):
        try: gh('POST', f'/repos/{repo()}/labels', {'name': name, 'color': colour, 'description': desc})
        except urllib.error.HTTPError as e:
            if e.code != 422: raise   # 422: label already exists


def open_new(issues_to_open, dry=False):
    known = set() if dry else keys_in(watch_issues())
    opened = 0
    for issue in issues_to_open:
        key = re.search(rf'{WATCH} key=(\S+)', issue['body']).group(1)
        if key in known: continue
        known.add(key)
        if dry: print(f"Would open: {issue['title']}\n{issue['body']}\n"); continue
        if not opened: ensure_labels()
        gh('POST', f'/repos/{repo()}/issues', issue); opened += 1
        print('Opened:', issue['title'])
    return opened


def alert(key, title, body):
    """Open one `machine-alert` issue (GitHub emails the owner) unless an open one with this key exists. Never raises."""
    if not (os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')):
        print('Alert (not sent, no token):', title); return False
    try:
        if key in keys_in(gh('GET', f'/repos/{repo()}/issues?labels=machine-alert&state=open&per_page=100') or []): return False
        try: gh('POST', f'/repos/{repo()}/labels', {'name': 'machine-alert', 'color': 'b60205', 'description': 'The machine needs the owner'})
        except urllib.error.HTTPError as e:
            if e.code != 422: raise
        gh('POST', f'/repos/{repo()}/issues', {'title': title, 'body': f'{body}\n\n{marker(key)}', 'labels': ['machine-alert']})
        print('Alert opened:', title); return True
    except (urllib.error.URLError, OSError, ValueError) as e:
        print('Alert could not be opened:', e); return False


def from_report(state_dir):
    report = json.loads((state_dir / 'latest_report.json').read_text())
    snap = lambda sha: (state_dir / 'snapshots' / sha).read_bytes() if sha and (state_dir / 'snapshots' / sha).is_file() else None
    out = []
    for row in report.get('sources', []):
        if row.get('status') != 'changed' or row.get('format') != 'html' or row['id'] in SKIP: continue
        old, new = snap(row.get('previous_sha256')), snap(row.get('sha256'))
        if old is None or new is None:
            out.append(change_issue(row, row.get('sha256'), [], [])); continue
        added, removed = text_diff(old, new)
        if added or removed: out.append(change_issue(row, row['sha256'], added, removed))
        else: print(f"{row['id']}: only cosmetic edits")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--news', action='store_true'); ap.add_argument('--report', type=Path)
    ap.add_argument('--dry-run', action='store_true', help='print the issues instead of opening them')
    a = ap.parse_args()
    dry = a.dry_run or not (os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN'))
    todo = []
    if a.news:
        src = next(s for s in SOURCES if s['id'] == 'ircc_news')
        todo += [news_issue(i) for i in news_items(fetch(src['url']), datetime.now(timezone.utc))]
    if a.report:
        todo += from_report(a.report)
    n = open_new(todo, dry)
    print(f'{len(todo)} relevant item(s), {n} new issue(s) opened.' if not dry else f'{len(todo)} relevant item(s) (dry run).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
