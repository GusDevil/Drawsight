"""Translated pages (i18n/, tools/build_languages.py): up to date, complete, and invisible to English visitors until checked."""
import copy, json, os, re, subprocess, sys, tempfile, unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import build_languages as B  # noqa: E402


class Skeleton(HTMLParser):
    """The tags and the attributes a translation must keep (ids, dates, round numbers, classes)."""
    def __init__(self):
        super().__init__()
        self.items = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.items.append((tag, a.get('id'), a.get('datetime'), a.get('data-round'), a.get('class')))


def skeleton(html):
    p = Skeleton()
    p.feed(html)
    return p.items


class LanguagesTest(unittest.TestCase):
    def test_generated_files_are_current_and_complete(self):
        r = subprocess.run([sys.executable, str(ROOT / 'tools/build_languages.py'), '--check'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_live_needs_a_named_reviewer(self):
        for lang in B.REG['languages']:
            if lang['status'] == 'live':
                self.assertTrue(lang.get('reviewed_by') and re.match(r'\d{4}-\d\d-\d\d$', lang.get('reviewed_on') or ''), lang['code'])
            self.assertIn(lang['status'], ('planned', 'review', 'live'))

    def test_pages_keep_the_english_structure(self):
        for lang in B.REG['languages']:
            if lang['status'] == 'planned':
                continue
            for path in sorted((B.I18N / lang['code'] / 'pages').glob('*.html')):
                meta, blocks, body = B.read_page(lang, path.stem)
                self.assertTrue(meta['title'] and meta['description'], path)
                body = re.sub(r'<p class="small i18n-note">.*?</p>\n?', '', body, flags=re.S)   # the alerts page's note on English-only emails
                self.assertEqual(skeleton(body), skeleton(B.english_main(path.stem)), f'{path}: tags, ids, dates or round numbers differ from the English page')
                self.assertEqual(len(blocks), len(B.english_jsonld(path.stem)), f'{path}: structured data blocks differ')

    def test_french_links_go_to_french_government_pages(self):
        for path in (B.I18N / 'fr/pages').glob('*.html'):
            for m in re.finditer(r'<a href="(https://www\.canada\.ca/en/[^"]+)"[^>]*>.*?</a>(.{0,20})', path.read_text()):
                self.assertIn('en anglais', m.group(2), f'{path.name}: English canada.ca page without "(en anglais)": {m.group(1)}')

    def test_every_language_has_the_scam_line(self):
        key = next(k for k in B.all_keys() if k.startswith('IRCC will never start a conversation'))
        for lang in B.REG['languages']:
            if lang['status'] != 'planned':
                s = json.loads((B.I18N / lang['code'] / 'strings.json').read_text())
                self.assertNotEqual(s.get(key, key), key, lang['code'])
                self.assertIn('immigration-scams', B.lang_pages(lang), lang['code'])

    def test_review_languages_stay_out_of_sight(self):
        out, problems, warnings, _ = B.outputs()
        live = [l for l in B.REG['languages'] if l['status'] == 'live']
        for lang in B.REG['languages']:
            if lang['status'] != 'review':
                continue
            for slug in B.lang_pages(lang):
                page = out[B.SITE / lang['code'] / f'{slug}.html']
                self.assertIn('<meta name="robots" content="noindex">', page)
                self.assertNotIn('hreflang="x-default"', page)
            self.assertNotIn(f'/{lang["code"]}/', out[B.SITE / 'sitemap.xml'])
        if not live:   # nothing on the English site changes while every language is under review
            self.assertIn('  const LIVE = [];', out[B.SITE / 'assets/app.js'])
            for slug in B.PAGES:
                self.assertNotIn('LANG_START', out[B.SITE / f'{slug}.html'])

    def test_going_live_links_the_english_pages(self):
        reg = copy.deepcopy(B.REG)
        for l in reg['languages']:   # French live, Hindi still under review
            if l['code'] == 'fr':
                l.update(status='live', reviewed_by='test', reviewed_on='2027-01-01')
            elif l['code'] == 'hi':
                l.update(status='review')
        saved, B.REG = B.REG, reg
        try:
            out, _, _, _ = B.outputs()
        finally:
            B.REG = saved
        calc = out[B.SITE / 'calculator.html']
        self.assertIn('hreflang="fr-CA" href="https://expressentrydrawsight.com/fr/calculator"', calc)
        self.assertIn('"fr": "fr/calculator"', calc)
        self.assertEqual(calc.count('LANG_START'), 1)
        self.assertNotIn('/hi/', calc)   # Hindi is still under review
        self.assertIn('"fr", "Français"', out[B.SITE / 'assets/app.js'])
        self.assertIn('https://expressentrydrawsight.com/fr/calculator', out[B.SITE / 'sitemap.xml'])
        page = out[B.SITE / 'fr/calculator.html']
        self.assertNotIn('noindex', page)
        self.assertIn('hreflang="en" href="https://expressentrydrawsight.com/calculator"', page)
        self.assertIn('hreflang="fr-CA" href="https://expressentrydrawsight.com/fr/about"', out[B.SITE / 'about.html'])
        self.assertNotIn('LANG_START', out[B.SITE / '404.html'])   # a missing page has no other-language version

    def test_every_page_exists_in_every_language(self):
        for lang in B.REG['languages']:
            if lang['status'] != 'planned':
                self.assertEqual(B.lang_pages(lang), B.PAGES, lang['code'])

    def test_no_english_left_on_translated_pages(self):
        """Every page drawn with a test language that wraps each translation in ⟦ ⟧: any English outside them was never translated."""
        keys = B.all_keys() | B.data_strings()
        pseudo = B.bundle({'code': 'fr', 'locale': 'en-CA', 'dir': 'ltr', 'name': 'Test', 'status': 'review'}, {k: '⟦' + k + '⟧' for k in keys}, B.PAGES)
        allowed = set('DrawSight IRCC CRS Express Entry NOC TEER CLB NCLC CEC PNP STEM FSW FST Telegram Facebook Instagram RSS CAD UTC'.split())
        # dates come from Intl in the page's locale (en-CA for this test language); the switch names English and this language
        allowed |= set('English Test Jan Feb Mar Apr May Jun Jul Aug Sep Sept Oct Nov Dec January February March April June July August September October November December Mon Tue Wed Thu Fri Sat Sun Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split())
        profile = json.dumps({'ds_score': '{"total":478}', 'ds_cats': '["CEC","French"]', 'ds_profile': '{"pnp":false}', 'ds_quick_score': '478'})
        runs = [(p, 'app.js,pages.js', {}) for p in ('forecasts', 'lookback', 'pool', 'record', 'how', 'changelog', 'readiness')]
        runs += [(p, 'app.js,pages.js', {'LS': profile}) for p in ('forecasts',)]
        runs += [('home', 'app.js,odds.js,sightline.js,pages.js', env) for env in ({}, {'LS': profile})]
        runs += [('explore', 'app.js,explore.js', {}), ('static', 'app.js', {})]
        runs += [('category', 'app.js,category.js', {'CATEGORY': c}) for c in ('CEC', 'French', 'PNP', 'Healthcare', 'STEM', 'Trades')]
        with tempfile.TemporaryDirectory() as tmp:
            bundle = os.path.join(tmp, 'pseudo.js')
            open(bundle, 'w').write(pseudo)
            left = set()
            for page, files, env in runs:
                r = subprocess.run(['node', str(ROOT / 'tests/i18n_render.js'), str(B.SITE / 'assets'), page, bundle], capture_output=True, text=True,
                                   env={**os.environ, 'FILES': files, **env}, cwd=ROOT)
                self.assertEqual(r.returncode, 0, f'{page}: {r.stderr[-500:]}')
                for el, kind, val in json.loads(r.stdout):
                    if not isinstance(val, str) or el in ('tab', 'head') or el.startswith('new-script') or 'stub(' in val:
                        continue
                    if kind.startswith('@') and kind not in ('@aria-label', '@title', '@alt', '@placeholder'):
                        continue
                    h = re.sub(r'<(script|style)[\s\S]*?</\1>|<span lang="en">[\s\S]*?</span>|<(a|b) [^>]*lang="[a-z]{2}"[^>]*>[^<]*</\2>', ' ', val)   # language names are written in their own language
                    text = ' '.join([re.sub(r'<[^>]*>', ' ', h)] + re.findall(r'\s(?:aria-label|title|alt|placeholder)="([^"]*)"', h))
                    while re.search(r'⟦[^⟦⟧]*⟧', text):
                        text = re.sub(r'⟦[^⟦⟧]*⟧', ' ', text)
                    for w in re.findall(r"[A-Za-z][A-Za-z']+", re.sub(r'&[a-z#0-9]+;', ' ', text)):
                        if w not in allowed:
                            left.add(f'{page} {el} {kind}: {w}')
            self.maxDiff = None
            self.assertEqual(sorted(left), [], 'English text that never passes through T()')

    def test_translated_pages_render_in_every_language(self):
        for lang in B.REG['languages']:
            if lang['status'] == 'planned':
                continue
            bundle = str(B.SITE / 'assets/i18n' / f"{lang['code']}.js")
            for page, files in (('home', 'app.js,pages.js'), ('forecasts', 'app.js,pages.js'), ('pool', 'app.js,pages.js'), ('explore', 'app.js,explore.js')):
                r = subprocess.run(['node', str(ROOT / 'tests/i18n_render.js'), str(B.SITE / 'assets'), page, bundle], capture_output=True, text=True,
                                   env={**os.environ, 'FILES': files}, cwd=ROOT)
                self.assertEqual(r.returncode, 0, f"{lang['code']} {page}: {r.stderr[-500:]}")
                self.assertNotIn('could not load', r.stdout, f"{lang['code']} {page}")

    def test_bundles_are_valid_javascript(self):
        for path in (B.SITE / 'assets/i18n').glob('*.js'):
            r = subprocess.run(['node', '-e', f"new (require('vm').Script)(require('fs').readFileSync({json.dumps(str(path))}, 'utf8'))"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f'{path}: {r.stderr}')


if __name__ == '__main__':
    unittest.main()
