"""S1.1: brand tokens exist, dark CSS is loaded opt-in, and text pairs meet WCAG AA."""
import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / 'site'


def lum(hex_):
    c = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def tokens(text):
    return dict(re.findall(r'(--[\w-]+):\s*(#[0-9A-Fa-f]{6})\b', text))


def resolved(css, dark):
    root = re.search(r':root\s*\{([^}]+)\}', css).group(1)
    values = dict(re.findall(r'(--[\w-]+):\s*([^;]+);', root))
    if dark:
        dark_root = re.search(r'html\[data-theme="dark"\]\s*\{([^}]+)\}', dark).group(1)
        values.update(dict(re.findall(r'(--[\w-]+):\s*([^;]+);', dark_root)))

    def value(name, seen=()):
        if name in seen:
            raise AssertionError(f'cyclic token reference: {name}')
        result = values[name].strip()
        match = re.fullmatch(r'var\((--[\w-]+)\)', result)
        return value(match.group(1), (*seen, name)) if match else result

    return {name: value(name) for name in values}


class ThemeTokens(unittest.TestCase):
    css = (SITE / 'assets' / 'style.css').read_text()
    dark = (SITE / 'assets' / 'theme-dark.css').read_text()

    def test_brand_tokens_match_the_spec(self):
        t = tokens(self.css)
        for name, value in {'--ds-bg-obsidian': '#060D1A', '--ds-gold': '#E5A93C', '--ds-emerald': '#10B981',
                            '--ds-slate': '#64748B', '--ds-text': '#F8FAFC', '--ds-blue': '#1E60B8',
                            '--ds-cyan': '#38BDF8'}.items():
            self.assertEqual(t[name].upper(), value, name)
        self.assertIn('--ds-radius: 16px', self.css)
        self.assertIn('--ds-radius-pill: 999px', self.css)
        self.assertIn("--ds-font-display: 'Plus Jakarta Sans', var(--font);", self.css)

    def test_dark_stylesheet_is_loaded_but_light_theme_stays_default(self):
        light = resolved(self.css, '')
        for token, value in {
            '--ink': '#0F2347', '--ink-2': '#273A58', '--muted': '#505E70',
            '--paper': '#F7F5F0', '--surface': '#FFFEFB', '--forecast': '#8A5700',
        }.items():
            self.assertEqual(light[token], value, token)
        self.assertNotRegex(self.css, r'@import')
        for page in SITE.rglob('*.html'):
            text = page.read_text()
            self.assertRegex(text, r'<link rel="stylesheet" href="[^"]*assets/style\.css\?v=\d+"', str(page))
            self.assertRegex(text, r'<link rel="stylesheet" href="[^"]*assets/theme-dark\.css\?v=\d+"', str(page))
            self.assertNotRegex(text, r'<html\b[^>]*\bdata-theme="dark"', str(page))

    def test_dark_theme_is_scoped_to_the_opt_in_attribute(self):
        selectors = re.findall(r'^(html[^{]*|[^\s@/}][^{]*)\{', self.dark, re.M)
        self.assertTrue(selectors)
        for s in selectors:
            self.assertTrue(s.strip().startswith('html[data-theme="dark"]'), s)
        t = resolved(self.css, self.dark)
        self.assertEqual(t['--paper'], '#060D1A')
        self.assertEqual(t['--forecast'], '#E5A93C')
        self.assertEqual(t['--confirmed'], '#10B981')

    def test_dark_text_pairs_meet_wcag_aa(self):
        t = resolved(self.css, self.dark)
        bgs = [t['--ds-bg-obsidian'], t['--ds-bg-navy'], t['--ds-bg-surface']]
        for fg in ('--ds-text', '--ds-text-muted', '--ds-gold', '--ds-gold-bright', '--ds-emerald', '--ds-cyan'):
            for bg in bgs:
                r = contrast(t[fg], bg)
                self.assertGreaterEqual(r, 4.5, f'{fg} on {bg}: {r:.2f}')
        for fg, bg in (('--alert', '--alert-bg'), ('--confirmed', '--confirmed-bg'), ('--forecast', '--forecast-bg')):
            self.assertGreaterEqual(contrast(t[fg], t[bg]), 4.5, f'{fg} on {bg}')


if __name__ == '__main__':
    unittest.main()
