"""python3 check_page.py <code> <slug>: the translated page keeps the English structure, meta line and structured data."""
import json, re, sys
from html.parser import HTMLParser
code, slug = sys.argv[1:3]
src = open(f'/tmp/tr/src/{slug}.html').read()
try:
    tr = open(f'/tmp/tr/{code}/pages/{slug}.html').read()
except Exception as e:
    sys.exit(f'cannot read: {e}')
class Sk(HTMLParser):
    def __init__(s): super().__init__(); s.items = []; s.hrefs = []
    def handle_starttag(s, tag, attrs):
        a = dict(attrs)
        if 'i18n-note' in (a.get('class') or ''): return
        s.items.append((tag, a.get('id'), a.get('datetime'), a.get('data-round'), a.get('class'), a.get('name'), a.get('type'), a.get('for')))
        if a.get('href'): s.hrefs.append(a['href'])
def parse(t):
    p = Sk(); p.feed(re.sub(r'<script type="application/ld\+json">.*?</script>', '', t, flags=re.S)); return p
bad = []
m1, m2 = re.match(r'<!--meta (\{.*?\}) -->\n', src), re.match(r'<!--meta (\{.*?\}) -->\n', tr)
if not m2: bad.append('line 1 must be <!--meta {...} --> exactly as in the source, translated')
else:
    a, b = json.loads(m1.group(1)), json.loads(m2.group(1))
    if a['source_sha'] != b.get('source_sha'): bad.append('source_sha must stay ' + a['source_sha'])
    if not b.get('title') or not b.get('description') or b['title'] == a['title']: bad.append('title and description must be translated')
lds = lambda t: re.findall(r'<script type="application/ld\+json">\n?(.*?)\n?</script>', t, re.S)
L1, L2 = lds(src), lds(tr)
if len(L1) != len(L2): bad.append(f'structured data blocks: {len(L1)} in English, {len(L2)} here')
for x, y in zip(L1, L2):
    try:
        X, Y = json.loads(x), json.loads(y)
        shape = lambda o: {k: shape(v) for k, v in o.items() if k not in ('name', 'description', 'text', 'headline', 'alternateName', 'inLanguage', 'url', '@id', 'item', 'keywords', 'abstract')} if isinstance(o, dict) else [shape(v) for v in o] if isinstance(o, list) else type(o).__name__
        if shape(X) != shape(Y): bad.append('structured data: keep the same keys and @types, translate only names/descriptions/text and point url/@id/item at this language page')
    except ValueError as e: bad.append(f'structured data is not valid JSON: {e}')
p1, p2 = parse(src), parse(tr)
if p1.items != p2.items:
    for i, (x, y) in enumerate(zip(p1.items, p2.items + [None] * 999)):
        if x != y: bad.append(f'structure differs at tag #{i}: English {x}, here {y}'); break
    else: bad.append(f'structure differs: {len(p1.items)} tags in English, {len(p2.items)} here')
for h1, h2 in zip(p1.hrefs, p2.hrefs):
    if h1 != h2 and not (code == 'fr' and h1.startswith('https://www.canada.ca/en/') and h2.startswith('https://www.canada.ca/fr/')) and not ('{' in h1):
        bad.append(f'link changed: {h1} -> {h2}')
print('\n'.join(bad) if bad else 'OK')
sys.exit(1 if bad else 0)
