"""python3 check_strings.py <code> <1|2>: every key translated, placeholders and HTML tags kept."""
import json, re, sys
code, n = sys.argv[1:3]
keys = json.load(open(f'/tmp/tr/{code}/keys-{n}.json'))
try:
    tr = json.load(open(f'/tmp/tr/{code}/strings-{n}.json'))
except Exception as e:
    sys.exit(f'cannot read /tmp/tr/{code}/strings-{n}.json: {e}')
bad = []
ph = lambda s: sorted(re.findall(r'\{(\w+)\}', s))
tags = lambda s: sorted(re.findall(r'</?([a-z]+)', s))
attrs = lambda s: sorted(re.findall(r'\b(href|class|id|lang|data-[a-z-]+)="([^"]*)"', s))
for k in keys:
    v = tr.get(k)
    if not isinstance(v, str) or not v.strip():
        bad.append(f'MISSING: {k}'); continue
    if ph(k) != ph(v): bad.append(f'PLACEHOLDERS {ph(k)} vs {ph(v)}: {k}')
    if tags(k) != tags(v): bad.append(f'TAGS {tags(k)} vs {tags(v)}: {k}')
    a, b = attrs(k), attrs(v)
    if [x for x in a if x[0] != 'href'] != [x for x in b if x[0] != 'href']: bad.append(f'ATTRIBUTES differ: {k}')
extra = set(tr) - set(keys)
if extra: bad.append(f'{len(extra)} keys not in the list (remove them): ' + '; '.join(sorted(extra)[:5]))
print('\n'.join(bad[:80]) if bad else f'OK: {len(keys)} keys')
sys.exit(1 if bad else 0)
