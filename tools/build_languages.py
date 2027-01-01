#!/usr/bin/env python3
"""Build DrawSight's translated pages from i18n/ (languages chosen in i18n/languages.json; how-to in i18n/README.md).

For each language whose status is 'review' or 'live' it writes:
  site/<code>/<page>.html        every page of the English site, in that language (same scripts, same data)
  site/assets/i18n/<code>.js     the language's strings for the site's JavaScript (window.DS_T)
A 'review' language's pages carry a "not checked yet" notice and noindex, and appear in no switch, sitemap or link from the
English pages. Only a 'live' language (checked by a native speaker) changes the English pages: hreflang links, a first-visit
redirect for phones set to that language (a saved choice always wins) and the language switch; and the sitemap.
Usage: build_languages.py                 write everything
       build_languages.py --check         exit 1 if a generated file is out of date or a string or page is missing (tests run this)
       build_languages.py --source SLUG   what a translator translates for a page: its meta line (with source_sha) and English content
       build_languages.py --keys          every string key as JSON (--missing CODE: only those that language lacks)
"""
import argparse, hashlib, html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE, I18N = ROOT / 'site', ROOT / 'i18n'
REG = json.loads((I18N / 'languages.json').read_text())
DOMAIN = re.search(r'<link rel="canonical" href="(https://[^/"]+)/', (SITE / 'index.html').read_text()).group(1)
JS_FILES = ['app.js', 'calc.js', 'crs.js', 'boosters.js', 'odds.js', 'pages.js', 'explore.js', 'category.js', 'share.js', 'sharecard.js']
MARK = ('<!-- LANG_START (tools/build_languages.py) -->', '<!-- LANG_END -->')
SITEMAP_MARK = ('<!-- LANG_START -->', '<!-- LANG_END -->')
APP_LIVE = re.compile(r"^  const LIVE = .*;(.*)$", re.M)
# Every page of the English site. The calculator needs no page file: calc.js draws it from strings.json.
PAGES = sorted(p.stem for p in SITE.glob('*.html'))
# Parts of English pages that the machine rewrites and the page's script draws again; translators never see them.
MACHINE_BLOCKS = [r'<!-- HOME_INTRO_START -->.*?<!-- HOME_INTRO_END -->\n?',
                  r'(?<=<div id="category-results">)<!-- CATEGORY_RESULTS_START -->.*?<!-- CATEGORY_RESULTS_END -->',
                  r'<!-- RESERVED_AD_START -->.*?<!-- RESERVED_AD_END -->\n?']
AD_GUIDES = {'express-entry-process', 'express-entry-programs', 'express-entry-documents',
             'how-to-calculate-crs', 'crs-cutoff-guide', 'proof-of-funds'}
# Keys the code sets in one place and translates where it shows them (the regex cannot see them).
CODE_EXTRA = ['Experimental challenger', 'Experimental challenger (research)', 'Loading…']

FRAME = {
    'calculator': ('CRS calculator and eligibility', 'Estimate your Comprehensive Ranking System (CRS) score and check which Express Entry programs and categories you may qualify for.'),
}
# The short glossary under every language's home page (terms IRCC uses, in that language).
GLOSSARY = [
    "Words you will see on IRCC's website",
    'Express Entry', "Canada's online system for three economic immigration programs. You create a profile, and the best-ranked candidates get an invitation to apply for permanent residence.",
    'CRS', 'Comprehensive Ranking System: the points score (out of 1,200) that ranks your Express Entry profile.',
    'IRCC', 'Immigration, Refugees and Citizenship Canada, the federal department that runs Express Entry and sends every invitation.',
    'NOC and TEER', "Canada's job classification codes. TEER 0 to 3 jobs count as skilled work for Express Entry.",
    'CLB and NCLC', 'Canadian Language Benchmarks (English) and Niveaux de compétence linguistique canadiens (French): the levels your language test results convert to.',
    'IRCC writes its website, forms and messages in English and French. Every Express Entry candidate needs an approved English or French test, so the official pages stay in those languages.',
]
FRAME_TEXT = ['This page was updated in English after it was translated. The English page has the latest information.', 'Read it in English']
# Machine-written fields shown on the pages. A number or saved-model id inside one becomes a {p1}, {p2}... placeholder,
# so one translation covers every value ("Saved model {p1}").
DATA_FIELDS = {'name', 'rule', 'family', 'label', 'basis', 'margin_basis', 'note', 'tests_note', 'reason', 'source', 'what', 'day'}
DATA_FILES = ['forecasts.json', 'week.json', 'scorecard.json', 'challenger_record.json', 'pool.json', 'wayback.json', 'categories_2026.json']
NUM = re.compile(r'\b(?=[0-9a-f]*\d)[0-9a-f]{12,}\b|\d+(?:[.,]\d+)*')


def T(strings, s):
    return strings.get(s, s)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def version(data):
    return str(int(hashlib.sha256(data.encode()).hexdigest()[:10], 16))


def english(slug):
    return (SITE / f'{slug}.html').read_text()


def english_main(slug):
    m = re.search(r'<main id="main"><div class="wrap">\n?(.*)</div></main>', english(slug), re.S)
    body = m.group(1) if m else ''
    for pat in MACHINE_BLOCKS:
        body = re.sub(pat, '', body, flags=re.S)
    return body


def english_jsonld(slug):
    return re.findall(r'<script type="application/ld\+json">\n?(.*?)\n?</script>', english(slug), re.S)


def english_meta(slug):
    page = english(slug)
    title = html.unescape(re.search(r'<title>(.*?)</title>', page, re.S).group(1)).replace(' | DrawSight', '').strip()
    desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', page).group(1))
    body = re.search(r'<body([^>]*)>', page).group(1)
    scripts = re.findall(r'<script src="assets/([a-z-]+\.js)\?v=(\w+)" defer></script>', page)
    return {'title': title, 'description': desc, 'body': body, 'scripts': scripts,
            'style': re.search(r'assets/style\.css\?v=(\w+)', page).group(1)}


def source(slug):
    """What a translator works from: the English JSON-LD blocks, then the English content of <main>."""
    return ''.join(f'<script type="application/ld+json">\n{j}\n</script>\n' for j in english_jsonld(slug)) + english_main(slug)


def code_keys():
    """Every string the site's JavaScript passes through T(): literal T('...') calls plus the lists and maps it translates."""
    keys = set(CODE_EXTRA)
    lit = r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\""
    unq = lambda a, b: (a or b).replace("\\'", "'").replace('\\"', '"').replace('\\\\', '\\')
    for f in JS_FILES:
        src = (SITE / 'assets' / f).read_text()
        keys |= {unq(a, b) for a, b in re.findall(r'\bT\((?:' + lit + r')', src)}
        if f == 'app.js':
            for pat in (r'const NAV = (\[.*?\]);', r'const TABS = (\[.*?\]);', r'const policies = I18N \? (\[.*?\])\.map'):
                block = re.search(pat, src, re.S).group(1)
                keys |= {unq(a, b) for a, b in re.findall(r"\[" + r"'[^']*', (?:" + lit + ")", block)}
            cards = re.search(r'const CARDS = \{(.*?)\n    \};', src, re.S).group(1)
            for row in re.findall(r"\[('[^\]]*)\]", cards):
                keys |= {unq(a, b) for a, b in re.findall(lit, row)[1:]}
            keys |= {'Explore estimates by invitation size', 'Explore the confirmed draw history'}
            for name in ('typeName', 'confLabel'):
                block = re.search(rf'const {name} = \w+ => [^\n]*?T\(\{{(.*?)\}}\[', src, re.S).group(1)
                keys |= {unq(a, b) for a, b in re.findall(r':\s*(?:' + lit + ')', block)}
            keys.add(re.search(r"tagline: '([^']+)'", src).group(1))
        if f == 'crs.js':
            keys |= {unq(a, b) for a, b in re.findall(r'label: (?:' + lit + ')', src)}   # EDU and TESTS labels
            keys |= set(re.findall(r"const ABIL = \[(.*?)\]", src)[0].replace("'", '').split(', '))
            keys |= {unq(a, b) for a, b in re.findall(r'notes\.push\((?:' + lit + r')\)', src)}
            keys |= set(re.findall(r"\d+: '([^']+ median wage[^']*)'", src))
            keys |= {unq(a, b) for a, b in re.findall(r"\}, (?:" + lit + r")\);", src)}   # how-to lines of the what-if planner
            keys |= {unq(a, b) for a, b in re.findall(r"\},\s*\n\s*(?:" + lit + r")\);", src)}
        if f == 'calc.js':
            keys |= set(re.findall(r"'([^']+)'", re.search(r'const TEER_TXT = \[(.*?)\];', src, re.S).group(1)))
            keys |= {'No second language test', 'No test'}
    return keys


def template(s):
    """A data sentence as a key: every number or saved-model id becomes {p1}, {p2}, ..."""
    n = iter(range(1, 100))
    return NUM.sub(lambda m: '{p%d}' % next(n), s)


def data_strings():
    """Names, labels and sentences the pages show from the machine's data files (they change without a code change)."""
    keys = set()

    def walk(o, field=None):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k)
        elif isinstance(o, list):
            for v in o:
                walk(v, field)
        elif isinstance(o, str) and field in DATA_FIELDS and re.search(r'[A-Za-z]{2}', o) and not o.startswith(('http', '20')):
            keys.add(template(o))
    for f in DATA_FILES:
        walk(json.loads((SITE / 'data' / f).read_text()))
    keys |= set(json.loads((SITE / 'data/highwage_2026.json').read_text())['levels'].values())
    sc = json.loads((SITE / 'data/scorecard.json').read_text())
    keys |= {template(x) for x in sc.get('notes', []) if isinstance(x, str)}
    keys.add(template(json.loads((SITE / 'data/week.json').read_text())['note']))
    return keys


def all_keys():
    return code_keys() | {k for pair in FRAME.values() for k in pair} | set(GLOSSARY) | set(FRAME_TEXT) | set(REG.get('extra_keys', []))


def placeholders(s):
    return sorted(set(re.findall(r'\{(\w+)\}', s)))


def page_file(lang, slug):
    return I18N / lang['code'] / 'pages' / f'{slug}.html'


def lang_pages(lang):
    """The pages this language has: the calculator, and every page with a translation file."""
    return [slug for slug in PAGES if slug == 'calculator' or page_file(lang, slug).exists()]


def read_page(lang, slug):
    """(meta, JSON-LD blocks, content) of a translated page."""
    text = page_file(lang, slug).read_text()
    m = re.match(r'<!--meta (\{.*?\}) -->\n', text, re.S)
    if not m:
        raise SystemExit(f"i18n/{lang['code']}/pages/{slug}.html: first line must be <!--meta {{...}} -->")
    rest = text[m.end():]
    blocks = re.findall(r'<script type="application/ld\+json">\n?(.*?)\n?</script>\n?', rest, re.S)
    rest = re.sub(r'<script type="application/ld\+json">.*?</script>\n?', '', rest, flags=re.S)
    return json.loads(m.group(1)), blocks, rest


def relink(body, pages):
    """English hrefs in a translation: a page this language has stays beside it; any other site page is the English one."""
    def fix(m):
        attr, href = m.group(1), m.group(2)
        if re.match(r'(https?:|mailto:|tel:|#|\.\./|data:)', href):
            return m.group(0)
        if href in ('/', ''):
            return f'{attr}="./"'
        href = href.lstrip('/')
        slug = re.sub(r'\.html$', '', href.split('#')[0].split('?')[0])
        if attr == 'href' and slug in pages:
            return f'{attr}="{href}"'
        return f'{attr}="../{href}"' + (' hreflang="en"' if attr == 'href' and slug in PAGES else '')
    return re.sub(r'\b(href|src)="([^"]*)"', fix, body)


def url(code, slug):
    return f"{DOMAIN}/{code + '/' if code != 'en' else ''}{'' if slug == 'index' else slug}"


def alternates(slug, live):
    """hreflang links among English and the live languages that have this page."""
    if slug == '404':
        return ''
    langs = [('en', 'en')] + [(l['code'], l['locale']) for l in live if slug in lang_pages(l)]
    if len(langs) < 2:
        return ''
    return ''.join(f'<link rel="alternate" hreflang="{loc}" href="{url(c, slug)}">' for c, loc in langs) + \
        f'<link rel="alternate" hreflang="x-default" href="{url("en", slug)}">'


def bundle(lang, strings, pages):
    head = {'lang': lang['code'], 'locale': lang['locale'], 'dir': lang['dir'], 'name': lang['name'], 'status': lang['status'], 'pages': pages}
    S = {k: v for k, v in sorted(strings.items()) if not k.startswith('_')}
    return (f"/* Generated by tools/build_languages.py from i18n/{lang['code']}/strings.json. Edit that file, not this one. */\n"
            f"window.DS_I18N = {json.dumps(head, ensure_ascii=False)};\n"
            "(function () {\n  'use strict';\n"
            f"  const S = {json.dumps(S, ensure_ascii=False, indent=0)};\n"
            "  const has = k => Object.prototype.hasOwnProperty.call(S, k);\n"
            "  // machine-written sentences: {p1}, {p2}... stand for the numbers in them\n"
            "  const esc = k => k.replace(/[.*+?^$()|[\\]\\\\{}]/g, '\\\\$&').replace(/\\\\\\{p\\d+\\\\\\}/g, '([0-9a-f]{12,}|\\\\d+(?:[.,]\\\\d+)*)');\n"
            "  let P = null;\n"
            "  const pattern = s => {\n"
            "    P = P || Object.keys(S).filter(k => /\\{p\\d+\\}/.test(k)).map(k => [new RegExp('^' + esc(k) + '$'), k]);\n"
            "    for (const [re, k] of P) { const m = re.exec(s); if (m) return S[k].replace(/\\{p(\\d+)\\}/g, (x, i) => m[+i]); }\n"
            "    return s;\n  };\n"
            "  window.DS_T = (s, v) => { const o = has(s) ? S[s] : typeof s === 'string' && /\\d/.test(s) ? pattern(s) : s;"
            " return v ? o.replace(/\\{(\\w+)\\}/g, (m, k) => k in v ? v[k] : m) : o; };\n})();\n")


def page(lang, slug, strings, pages, live, bundle_v):
    code, t = lang['code'], (lambda s: html.escape(T(strings, s), quote=False))
    en, notice, jsonld = english_meta(slug), '', []
    if slug == 'calculator':   # calc.js draws the whole page
        title, desc = T(strings, FRAME['calculator'][0]), T(strings, FRAME['calculator'][1])
        body = f'<h1>{t(FRAME["calculator"][0])}</h1>\n<p class="muted">{t("Loading…")}</p>\n'
    else:
        meta, jsonld, body = read_page(lang, slug)
        title, desc = meta['title'], meta['description']
        if meta.get('source_sha') != sha(source(slug)):
            notice = f'<p class="alert">{t(FRAME_TEXT[0])} <a href="../{slug}.html" hreflang="en">{t(FRAME_TEXT[1])}</a></p>\n'
        body = relink(body, pages)
    if slug == 'index' or slug in AD_GUIDES:
        name, kind = ('home', 'mid') if slug == 'index' else ('article', 'article')
        label = html.escape(T(strings, 'Advertisement'), quote=True)
        slot = (f'<!-- RESERVED_AD_START --><aside class="ad ad-{kind}" aria-label="{label}" data-slot="{name}">'
                f'<div class="ad-label">{label}</div><div class="ad-box"></div></aside><!-- RESERVED_AD_END -->\n')
        if slug == 'index':
            body = body.replace('<section id="home-guide"', slot + '<section id="home-guide"', 1)
        else:
            headings = list(re.finditer(r'<h2\b', body))
            if len(headings) < 3:
                raise ValueError(f'{code}/{slug}: cannot place reserved advertisement')
            pos = headings[2].start()
            body = body[:pos] + slot + body[pos:]
    review = lang['status'] != 'live'
    hidden = 'name="robots" content="noindex' in english(slug)   # pages the English site keeps out of search engines
    lost = slug == '404'   # served for any missing address under /<code>/: <base> keeps its links right at any depth
    canonical = '' if lost else f'<link rel="canonical" href="{url(code, slug)}">\n<meta property="og:url" content="{url(code, slug)}">\n'
    glossary = ''
    if slug == 'index':
        terms = GLOSSARY[1:11]
        glossary = (f'<section class="wrap lang-glossary" aria-labelledby="glossary-h"><h2 id="glossary-h">{t(GLOSSARY[0])}</h2>\n<dl class="glossary">'
                    + ''.join(f'<dt>{t(terms[i])}</dt><dd>{t(terms[i + 1])}</dd>' for i in range(0, len(terms), 2)) + '</dl>\n'
                    f'<p class="small muted">{t(GLOSSARY[11])}</p></section>\n')
    ld = ''.join(f'<script type="application/ld+json">\n{j}\n</script>\n' for j in jsonld)
    scripts = '\n'.join(f'<script src="../assets/{s}?v={v}" defer></script>' for s, v in en['scripts'] or english_meta('about')['scripts'])
    return f'''<!DOCTYPE html>
<html lang="{lang['locale']}" dir="{lang['dir']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{f'<base href="/{code}/">' + chr(10) if lost else ''}<meta name="google-adsense-account" content="ca-pub-5928139543583447">
<script>(window.adsbygoogle = window.adsbygoogle || []).pauseAdRequests = 1;</script>
<title>{html.escape(title, quote=False)} | DrawSight</title>
<meta name="description" content="{html.escape(desc)}">
{'<meta name="robots" content="noindex">' + chr(10) if review or lost or hidden else ''}{canonical}{'' if review else alternates(slug, live)}<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="{lang['fb_locale']}">
<meta property="og:image" content="{DOMAIN}/assets/social-preview.png?v=202612150440">
<meta property="og:site_name" content="DrawSight">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0F2347">
<link rel="icon" href="../favicon.png?v=20270101" type="image/png">
<link rel="stylesheet" href="../assets/style.css?v={en['style']}">
<link rel="stylesheet" href="../assets/theme-dark.css?v={en['style']}">
{ld}</head>
<body{en['body'] or ' data-page="static"'} data-lang="{code}">
<main id="main"><div class="wrap">
{notice}{body}</div></main>
{glossary}<script src="../assets/i18n/{code}.js?v={bundle_v}"></script>
{scripts}
</body>
</html>
'''


def english_head(slug, live):
    """The block added to an English page's head once a language with this page is live."""
    alt = alternates(slug, live)
    if not alt:
        return ''
    targets = {l['code']: f"{l['code']}/{'' if slug == 'index' else slug}" for l in live if slug in lang_pages(l)}
    # first visit only: a saved choice (the switch stores ds_lang) always wins; Chinese in Traditional script is not sent to Simplified
    script = ("<script>try{var c=JSON.parse(localStorage.getItem('ds_lang')||'null');if(c===null){var n=((navigator.languages||[])[0]||navigator.language||'').toLowerCase();"
              "c=/^zh-(tw|hk|mo|hant)/.test(n)?'':n.slice(0,2)}var L=" + json.dumps(targets) +
              ";if(c&&L[c])location.replace('/'+L[c]+location.search+location.hash)}catch(e){}</script>")
    return f'{MARK[0]}\n{alt}\n{script}\n{MARK[1]}\n'


def outputs():
    """{path: text} of every generated file, and the problems found."""
    out, problems, warnings = {}, [], []
    langs = [l for l in REG['languages'] if l['status'] in ('review', 'live')]
    live = [l for l in langs if l['status'] == 'live']
    keys, data_keys = all_keys(), data_strings()
    for lang in langs:
        code = lang['code']
        strings = json.loads((I18N / code / 'strings.json').read_text())
        for k in sorted(k for k in keys | data_keys if k not in strings):
            # a new sentence in the machine's data files falls back to English until it is translated: a warning, not a failure
            (warnings if k in data_keys and k not in keys else problems).append(f'{code}: no translation for string: {k}')
        problems += [f'{code}: placeholders differ: {k}' for k, v in strings.items() if not k.startswith('_') and placeholders(k) != placeholders(v)]
        warnings += [f'{code}: string no longer used: {k}' for k in sorted(set(strings) - keys - data_keys) if not k.startswith('_')]
        pages = lang_pages(lang)
        problems += [f'{code}: page not translated: {s}' for s in PAGES if s not in pages]
        for slug in pages:
            if slug != 'calculator':
                meta, blocks, _ = read_page(lang, slug)
                if meta.get('source_sha') != sha(source(slug)):
                    warnings.append(f'{code}: {slug} was translated from an older English page (it shows a notice; update the translation)')
                for j in blocks:
                    try:
                        json.loads(j)
                    except ValueError as e:
                        problems.append(f'{code}: {slug}: structured data is not valid JSON ({e})')
        b = bundle(lang, strings, pages)
        out[SITE / 'assets/i18n' / f'{code}.js'] = b
        for slug in pages:
            out[SITE / code / f'{slug}.html'] = page(lang, slug, strings, pages, live, version(b))
    # English pages: hreflang + first-visit redirect only for live languages
    for slug in PAGES:
        path = SITE / f'{slug}.html'
        text = path.read_text()
        text = re.sub(re.escape(MARK[0]) + r'.*?' + re.escape(MARK[1]) + r'\n', '', text, flags=re.S)
        out[path] = text.replace('</head>', english_head(slug, live) + '</head>', 1)
    app = (SITE / 'assets/app.js').read_text()
    live_list = [[l['code'], l['name'], lang_pages(l)] for l in live]
    out[SITE / 'assets/app.js'] = APP_LIVE.sub(lambda m: f"  const LIVE = {json.dumps(live_list, ensure_ascii=False)};{m.group(1)}", app, count=1)
    sm = (SITE / 'sitemap.xml').read_text()
    sm = re.sub(r'\s*' + re.escape(SITEMAP_MARK[0]) + r'.*?' + re.escape(SITEMAP_MARK[1]), '', sm, flags=re.S)
    if live:
        listed = set(re.findall(r'<loc>' + re.escape(DOMAIN) + r'/([^<]*)</loc>', sm))
        entries = ''.join(f'\n  <url><loc>{url(l["code"], s)}</loc></url>' for l in live for s in lang_pages(l)
                          if ('' if s == 'index' else s) in listed)
        sm = sm.replace('</urlset>', f'  {SITEMAP_MARK[0]}{entries}\n  {SITEMAP_MARK[1]}\n</urlset>')
    out[SITE / 'sitemap.xml'] = sm
    return out, problems, warnings, [SITE / l['code'] for l in langs]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--source', metavar='SLUG')
    ap.add_argument('--keys', action='store_true', help='print every string key as JSON')
    ap.add_argument('--missing', metavar='CODE', help='with --keys: only the keys this language has no translation for')
    a = ap.parse_args()
    if a.keys:
        keys = all_keys() | data_strings()
        if a.missing:
            keys -= set(json.loads((I18N / a.missing / 'strings.json').read_text()))
        print(json.dumps(sorted(keys), ensure_ascii=False, indent=1))
        return
    if a.source:
        m = english_meta(a.source)
        print(f'<!--meta {json.dumps({"title": m["title"], "description": m["description"], "source_sha": sha(source(a.source))}, ensure_ascii=False)} -->')
        print(source(a.source), end='')
        return
    out, problems, warnings, dirs = outputs()
    owned = {p for d in dirs if d.exists() for p in d.glob('*.html')} | set((SITE / 'assets/i18n').glob('*.js'))
    stale = sorted(p for p in owned if p not in out)
    if a.check:
        changed = [str(p.relative_to(ROOT)) for p, text in out.items() if not p.exists() or p.read_text() != text]
        for line in warnings:
            print('WARNING', line)
        for line in problems:
            print('PROBLEM', line)
        for p in changed + [str(p.relative_to(ROOT)) for p in stale]:
            print('OUT OF DATE', p, '(run tools/build_languages.py)')
        sys.exit(1 if changed or stale or problems else 0)
    for p in stale:
        p.unlink()
    for p, text in out.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists() or p.read_text() != text:
            p.write_text(text)
    for line in warnings:
        print('WARNING', line)
    for line in problems:
        print('PROBLEM', line)


if __name__ == '__main__':
    main()
