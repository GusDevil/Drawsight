#!/usr/bin/env python3
"""Build DrawSight's translated pages from i18n/ (languages chosen in i18n/languages.json; how-to in i18n/README.md).

For each language whose status is 'review' or 'live' it writes:
  site/<code>/<page>.html        the language home, the calculator, a forecast summary and every translated guide
  site/assets/i18n/<code>.js     the language's strings for the site's JavaScript (window.DS_T)
A 'review' language's pages carry a "not checked yet" notice and noindex, and appear in no switch, sitemap or link from the
English pages. Only a 'live' language (checked by a native speaker) changes the English pages: hreflang links, a first-visit
redirect for phones set to that language (a saved choice always wins) and the language switch; and the sitemap.
Usage: build_languages.py            write everything
       build_languages.py --check    exit 1 if a generated file is out of date or a string or page is missing (tests run this)
       build_languages.py --source-sha SLUG   the English page's fingerprint, for a new translation's meta line
"""
import argparse, hashlib, html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE, I18N = ROOT / 'site', ROOT / 'i18n'
REG = json.loads((I18N / 'languages.json').read_text())
DOMAIN = re.search(r'<link rel="canonical" href="(https://[^/"]+)/', (SITE / 'index.html').read_text()).group(1)
JS_FILES = ['app.js', 'calc.js', 'crs.js', 'intl.js', 'pages.js']
MARK = ('<!-- LANG_START (tools/build_languages.py) -->', '<!-- LANG_END -->')
SITEMAP_MARK = ('<!-- LANG_START -->', '<!-- LANG_END -->')
APP_LIVE = re.compile(r"^  const LIVE = .*;(.*)$", re.M)

# Words of the generated page frames (titles, descriptions, the home's text); keys in every language's strings.json.
FRAME = {
    'index': ('Express Entry draws, forecasts and your CRS score', 'Express Entry rounds, forecasts by category and a CRS calculator, explained in plain words. Independent, not IRCC.'),
    'calculator': ('CRS calculator and eligibility', 'Estimate your Comprehensive Ranking System (CRS) score and check which Express Entry programs and categories you may qualify for.'),
    'forecasts': ('Express Entry forecasts for the next rounds', 'The chance of each kind of Express Entry round in the coming week and its likely CRS cutoff. Estimates, not IRCC announcements.'),
}
HUB_TEXT = [
    'Independent Express Entry insights',
    'Express Entry draws, forecasts and your CRS score',
    'Follow confirmed IRCC results, explore estimated cutoffs and see where your score stands.',
    "Words you will see on IRCC's website",
    'Express Entry', "Canada's online system for three economic immigration programs. You create a profile, and the best-ranked candidates get an invitation to apply for permanent residence.",
    'CRS', 'Comprehensive Ranking System: the points score (out of 1,200) that ranks your Express Entry profile.',
    'IRCC', 'Immigration, Refugees and Citizenship Canada, the federal department that runs Express Entry and sends every invitation.',
    'NOC and TEER', "Canada's job classification codes. TEER 0 to 3 jobs count as skilled work for Express Entry.",
    'CLB and NCLC', 'Canadian Language Benchmarks (English) and Niveaux de compétence linguistique canadiens (French): the levels your language test results convert to.',
    'IRCC writes its website, forms and messages in English and French. Every Express Entry candidate needs an approved English or French test, so the official pages stay in those languages.',
    'Guides in your language',
    'Loading the latest rounds and forecasts…',
    'Forecasts for the next rounds',
    'For each kind of round: the chance it runs and its likely cutoff at the round size IRCC uses most. The English page has every round size, the models and their record.',
    'This page was updated in English after it was translated. The English page has the latest information.',
    'Read it in English',
    'Loading…',
]


def T(strings, s):
    return strings.get(s, s)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def version(data):
    return str(int(hashlib.sha256(data.encode()).hexdigest()[:10], 16))


def english_main(slug):
    m = re.search(r'<main id="main"><div class="wrap">(.*)</div></main>', (SITE / f'{slug}.html').read_text(), re.S)
    return m.group(1) if m else ''


def english_meta(slug):
    page = (SITE / f'{slug}.html').read_text()
    get = lambda pat: re.search(pat, page).group(1)
    return {'data_page': get(r'<body data-page="([^"]+)"'), 'style': get(r'href="assets/style\.css\?v=(\d+)"'),
            'js': dict(re.findall(r'src="assets/([a-z]+\.js)\?v=(\d+)"', (SITE / 'calculator.html').read_text() + (SITE / 'index.html').read_text()))}


def code_keys():
    """Every string the site's JavaScript passes through T(): literal T('...') calls plus the lists and maps it translates."""
    keys = set()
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
                block = re.search(rf'const {name} = \w+ => T\(\{{(.*?)\}}\[', src, re.S).group(1)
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


def data_strings():
    """Names and rules the pages show from the machine's data files (they change without a code change)."""
    cats = json.loads((SITE / 'data/categories_2026.json').read_text())
    keys = {c['name'] for c in cats['categories']} | {c['rule'] for c in cats['categories'] if c.get('rule')}
    keys |= set(json.loads((SITE / 'data/highwage_2026.json').read_text())['levels'].values())
    return keys | {t['name'] for t in json.loads((SITE / 'data/forecasts.json').read_text())['types'].values() if t.get('name')}


def all_keys():
    return code_keys() | {k for pair in FRAME.values() for k in pair} | set(HUB_TEXT) | set(REG.get('extra_keys', []))


def placeholders(s):
    return sorted(set(re.findall(r'\{(\w+)\}', s)))


def lang_pages(lang):
    have = {p.stem for p in (I18N / lang['code'] / 'pages').glob('*.html')}
    return [slug for slug, cfg in REG['pages'].items() if cfg['kind'] != 'guide' or slug in have]


def guide_file(lang, slug):
    text = (I18N / lang['code'] / 'pages' / f'{slug}.html').read_text()
    m = re.match(r'<!--meta (\{.*?\}) -->\n', text, re.S)
    if not m:
        raise SystemExit(f"i18n/{lang['code']}/pages/{slug}.html: first line must be <!--meta {{...}} -->")
    return json.loads(m.group(1)), text[m.end():]


def relink(body, pages):
    """English hrefs in a translation: a page this language has stays beside it; any other site page is the English one."""
    def fix(m):
        href = m.group(1)
        if re.match(r'(https?:|mailto:|#|\.\./)', href):
            return m.group(0)
        if href in ('/', ''):
            return 'href="./"'
        slug = re.sub(r'\.html$', '', href.lstrip('/').split('#')[0].split('?')[0])
        return m.group(0) if slug in pages else f'href="../{href.lstrip("/")}" hreflang="en"'
    return re.sub(r'href="([^"]*)"', fix, body)


def url(code, slug):
    return f"{DOMAIN}/{code + '/' if code != 'en' else ''}{'' if slug == 'index' else slug}"


def alternates(slug, live):
    """hreflang links among English and the live languages that have this page."""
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
            "  window.DS_T = (s, v) => { const o = Object.prototype.hasOwnProperty.call(S, s) ? S[s] : s;"
            " return v ? o.replace(/\\{(\\w+)\\}/g, (m, k) => k in v ? v[k] : m) : o; };\n})();\n")


def page(lang, slug, strings, pages, live, bundle_v):
    t = lambda s: html.escape(T(strings, s), quote=False)
    kind, en = REG['pages'][slug]['kind'], english_meta(slug if REG['pages'][slug]['kind'] == 'guide' else 'calculator')
    notice = ''
    if kind == 'guide':
        meta, body = guide_file(lang, slug)
        title, desc = meta['title'], meta['description']
        if meta.get('source_sha') != sha(english_main(slug)):
            notice = f'<p class="alert">{t("This page was updated in English after it was translated. The English page has the latest information.")} <a href="../{slug}.html" hreflang="en">{t("Read it in English")}</a></p>\n'
        body, data_page, scripts = relink(body, pages), english_meta(slug)['data_page'], ['app.js']
    elif kind == 'hub':
        title, desc = T(strings, FRAME['index'][0]), T(strings, FRAME['index'][1])
        terms = HUB_TEXT[4:14]
        guides = [s for s in pages if REG['pages'][s]['kind'] == 'guide']
        body = (f'<p class="eyebrow">{t("Independent Express Entry insights")}</p>\n<h1>{t(FRAME["index"][0])}</h1>\n'
                f'<p class="lede">{t("Follow confirmed IRCC results, explore estimated cutoffs and see where your score stands.")}</p>\n'
                f'<div id="hub-live" aria-live="polite"><p class="muted">{t("Loading the latest rounds and forecasts…")}</p></div>\n'
                + (f'<h2>{t("Guides in your language")}</h2>\n<ul>' + ''.join(f'<li><a href="{g}.html">{html.escape(guide_file(lang, g)[0]["title"], quote=False)}</a></li>' for g in guides) + '</ul>\n' if guides else '')
                + f'<h2>{t(HUB_TEXT[3])}</h2>\n<dl class="glossary">'
                + ''.join(f'<dt>{t(terms[i])}</dt><dd>{t(terms[i + 1])}</dd>' for i in range(0, len(terms), 2)) + '</dl>\n'
                f'<p class="small muted">{t(HUB_TEXT[14])}</p>\n')
        data_page, scripts = 'hub', ['app.js', 'intl.js']
    elif kind == 'forecasts':
        title, desc = T(strings, FRAME['forecasts'][0]), T(strings, FRAME['forecasts'][1])
        body = (f'<h1>{t("Forecasts for the next rounds")}</h1>\n<p class="lede">{t(HUB_TEXT[17])}</p>\n'
                f'<div id="forecast-live" aria-live="polite"><p class="muted">{t("Loading…")}</p></div>\n')
        data_page, scripts = 'forecasts-intl', ['app.js', 'intl.js']
    else:   # calculator: calc.js draws the whole page
        title, desc = T(strings, FRAME['calculator'][0]), T(strings, FRAME['calculator'][1])
        body, data_page, scripts = f'<h1>{t(FRAME["calculator"][0])}</h1>\n<p class="muted">{t("Loading…")}</p>\n', 'calculator', ['crs.js', 'app.js', 'pages.js', 'calc.js']
    js = english_meta('calculator')['js']
    js['intl.js'] = version((SITE / 'assets/intl.js').read_text())
    review = lang['status'] != 'live'
    return f'''<!DOCTYPE html>
<html lang="{lang['locale']}" dir="{lang['dir']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="google-adsense-account" content="ca-pub-5928139543583447">
<script>(window.adsbygoogle = window.adsbygoogle || []).pauseAdRequests = 1;</script>
<title>{html.escape(title, quote=False)} | DrawSight</title>
<meta name="description" content="{html.escape(desc)}">
{'<meta name="robots" content="noindex">' if review else ''}<link rel="canonical" href="{url(lang['code'], slug)}">
{'' if review else alternates(slug, live)}<meta property="og:url" content="{url(lang['code'], slug)}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="{lang['fb_locale']}">
<meta property="og:image" content="{DOMAIN}/assets/social-preview.png?v=202612150440">
<meta property="og:site_name" content="DrawSight">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0F2347">
<link rel="icon" href="../favicon.svg?v=202612150440" type="image/svg+xml">
<link rel="stylesheet" href="../assets/style.css?v={en['style']}">
</head>
<body data-page="{data_page}" data-lang="{lang['code']}">
<main id="main"><div class="wrap">
{notice}{body}</div></main>
<script src="../assets/i18n/{lang['code']}.js?v={bundle_v}"></script>
{chr(10).join(f'<script src="../assets/{s}?v={js[s]}" defer></script>' for s in scripts)}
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
            # a new name in the machine's data files falls back to English until it is translated: a warning, not a failure
            (warnings if k in data_keys and k not in keys else problems).append(f'{code}: no translation for string: {k}')
        problems += [f'{code}: placeholders differ: {k}' for k, v in strings.items() if not k.startswith('_') and placeholders(k) != placeholders(v)]
        warnings += [f'{code}: string no longer used: {k}' for k in sorted(set(strings) - keys - data_keys) if not k.startswith('_')]
        pages = lang_pages(lang)
        b = bundle(lang, strings, pages)
        out[SITE / 'assets/i18n' / f'{code}.js'] = b
        for slug in pages:
            if REG['pages'][slug]['kind'] == 'guide' and guide_file(lang, slug)[0].get('source_sha') != sha(english_main(slug)):
                warnings.append(f'{code}: {slug} was translated from an older English page (it shows a notice; update the translation)')
            out[SITE / code / f'{slug}.html'] = page(lang, slug, strings, pages, live, version(b))
    # English pages: hreflang + first-visit redirect only for live languages
    for slug in REG['pages']:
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
        entries = ''.join(f'\n  <url><loc>{url(l["code"], s)}</loc></url>' for l in live for s in lang_pages(l))
        sm = sm.replace('</urlset>', f'  {SITEMAP_MARK[0]}{entries}\n  {SITEMAP_MARK[1]}\n</urlset>')
    out[SITE / 'sitemap.xml'] = sm
    return out, problems, warnings, [SITE / l['code'] for l in langs]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--source-sha')
    ap.add_argument('--keys', action='store_true', help='print every string key as JSON')
    a = ap.parse_args()
    if a.keys:
        print(json.dumps(sorted(all_keys() | data_strings()), ensure_ascii=False, indent=1))
        return
    if a.source_sha:
        print(sha(english_main(a.source_sha)))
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
