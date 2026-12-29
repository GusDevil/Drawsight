"""Translated pages (i18n/, tools/build_languages.py): up to date, complete, and invisible to English visitors until checked."""
import copy, json, re, subprocess, sys, unittest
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

    def test_guides_keep_the_english_structure(self):
        for lang in B.REG['languages']:
            if lang['status'] == 'planned':
                continue
            for path in sorted((B.I18N / lang['code'] / 'pages').glob('*.html')):
                meta, body = B.guide_file(lang, path.stem)
                self.assertTrue(meta['title'] and meta['description'], path)
                self.assertEqual(skeleton(body), skeleton(B.english_main(path.stem)), f'{path}: tags, ids, dates or round numbers differ from the English page')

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
            for slug in B.REG['pages']:
                self.assertNotIn('LANG_START', out[B.SITE / f'{slug}.html'])

    def test_going_live_links_the_english_pages(self):
        reg = copy.deepcopy(B.REG)
        fr = next(l for l in reg['languages'] if l['code'] == 'fr')
        fr.update(status='live', reviewed_by='test', reviewed_on='2027-01-01')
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
        self.assertNotIn('LANG_START', out[B.SITE / 'about.html'] if (B.SITE / 'about.html') in out else '')

    def test_bundles_are_valid_javascript(self):
        for path in (B.SITE / 'assets/i18n').glob('*.js'):
            r = subprocess.run(['node', '-e', f"new (require('vm').Script)(require('fs').readFileSync({json.dumps(str(path))}, 'utf8'))"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f'{path}: {r.stderr}')


if __name__ == '__main__':
    unittest.main()
