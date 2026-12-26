"""Design checks every card relies on: text colours meet WCAG contrast, cards never clip text, Reels and Stories keep
text inside the safe area. (Numbers on cards are drawn straight from IRCC data and the forecasts, so there is no
separate OCR read-back: shortcut: no OCR, add one if a card ever draws text that is typed by hand.)"""
import io
import unittest

from PIL import Image

from tools import facebook_post as fb, reels


def luminance(hex_colour):
    c = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class DesignQA(unittest.TestCase):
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
