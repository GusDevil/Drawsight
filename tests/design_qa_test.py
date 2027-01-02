"""Design checks every card relies on: text colours meet WCAG contrast, cards never clip text, Reels and Stories keep
text inside the safe area. (Numbers on cards are drawn straight from IRCC data and the forecasts, so there is no
separate OCR read-back: shortcut: no OCR, add one if a card ever draws text that is typed by hand.)"""
import io
import re
import unittest
from pathlib import Path
from PIL import Image

from tools import facebook_post as fb, reels


def luminance(hex_colour):
    c = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def declarations(block):
    return dict(re.findall(r'(--[\w-]+):\s*([^;]+);', block))


def resolve(name, values):
    value = values[name].strip()
    match = re.fullmatch(r'var\((--[\w-]+)\)', value)
    if match:
        return resolve(match.group(1), values)
    if re.fullmatch(r'#[0-9A-Fa-f]{3}', value):
        return '#' + ''.join(char * 2 for char in value[1:])
    return value


class DesignQA(unittest.TestCase):
    def test_site_light_and_dark_text_pairs_meet_wcag_aa(self):
        site_assets = Path(__file__).resolve().parent.parent / 'site/assets'
        root = (site_assets / 'style.css').read_text()
        dark = (site_assets / 'theme-dark.css').read_text()
        root_block = re.search(r':root\s*\{([^}]+)\}', root).group(1)
        dark_block = re.search(r'html\[data-theme="dark"\]\s*\{([^}]+)\}', dark).group(1)
        light = declarations(root_block)
        dark_values = {**light, **declarations(dark_block)}

        def check_pairs(palette, pairs):
            for foreground, background in pairs:
                fg, bg = resolve(foreground, palette), resolve(background, palette)
                self.assertRegex(fg, r'^#[0-9A-Fa-f]{6}$', foreground)
                self.assertRegex(bg, r'^#[0-9A-Fa-f]{6}$', background)
                ratio = contrast(fg, bg)
                self.assertGreaterEqual(ratio, 4.5, f'{foreground} on {background}: {ratio:.2f}:1')

        common_pairs = [
            ('--ink', '--paper'), ('--ink-2', '--paper'), ('--muted', '--paper'),
            ('--forecast', '--forecast-bg'), ('--confirmed', '--confirmed-bg'),
            ('--alert', '--alert-bg'), ('--button-fg', '--button-bg'),
            ('--you-text', '--you'), ('--attention', '--paper'),
            ('--confirmed-subtext', '--confirmed'), ('--status-fg', '--status-bg'),
            ('--status-attention', '--status-bg'),
        ]
        check_pairs(light, common_pairs)
        check_pairs(dark_values, common_pairs + [
            ('--ink', '--surface'), ('--muted', '--surface'),
            ('--attention', '--surface'), ('--confirmed-text', '--confirmed'),
        ])
        self.assertNotRegex(root, r'@import')
        self.assertIn('html[data-theme="dark"]', dark)
        for token in ('--attention', '--status-attention'):
            self.assertNotIn(resolve(token, dark_values).upper(), {'#B42318', '#F87171', '#FFD7D3'})
        self.assertIn('@media (prefers-reduced-motion: reduce)', root)
        self.assertIn(':focus-visible', root)
        self.assertNotRegex(root, r'@import\s+url\(["\']https?://')

    def test_every_text_colour_pair_meets_wcag_aa(self):
        pairs = [(fb.PAPER, fb.INK), (fb.SOFT, fb.INK), (fb.GOLD, fb.INK), (fb.INK, fb.PAPER), (fb.GREEN, fb.PAPER), (fb.RED, fb.PAPER)]
        for fg, bg in pairs:
            self.assertGreaterEqual(contrast(fg, bg), 4.5, f'{fg} on {bg}: {contrast(fg, bg):.2f}')
        self.assertGreaterEqual(contrast(fb.GOLD, fb.TRACK), 3, 'chance bar fill must stand out from its track')

    def test_cards_refuse_to_clip_text(self):
        with self.assertRaises(ValueError):
            fb.explainer_card({'label': 'L', 'title': 'T', 'points': ['word ' * 80], 'checked': 'today'})

    def test_reel_and_story_frames_keep_the_card_inside_the_safe_area(self):
        top, bottom = reels.CARD_TOP, reels.CARD_TOP + reels.CARD_SIZE
        self.assertGreaterEqual(top, 0.14 * reels.H)                      # clear of the top 14% (Reels UI)
        self.assertLessEqual(bottom, 0.65 * reels.H)                     # clear of the bottom 35% (captions, buttons)
        self.assertGreaterEqual(top, (reels.H - 1350) / 2)               # inside the 4:5 crop shown in the feed
        im = Image.open(io.BytesIO(reels.story(fb.explainer_card({'label': 'L', 'title': 'T', 'points': ['p'], 'checked': 'x'}))))
        self.assertEqual(im.size, (1080, 1920))


if __name__ == '__main__':
    unittest.main()
