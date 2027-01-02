"""Approved artwork is used without redrawing or enlarging the badge."""
import unittest
from pathlib import Path

from PIL import Image, ImageChops

SITE = Path(__file__).resolve().parents[1] / 'site'
BRAND = SITE / 'assets' / 'brand'


class BrandAssetsTest(unittest.TestCase):
    def test_nav_wordmark_is_the_complete_approved_original(self):
        self.assertEqual((BRAND / 'wordmark.png').read_bytes(),
                         (BRAND / 'source/1-navbar-wordmark-lockup.png').read_bytes())

    def test_icons_are_downscaled_from_primary_emblem(self):
        with Image.open(BRAND / 'emblem.png') as original:
            original = original.convert('RGB')
            for name, size in [('favicon.png', 32), ('apple-touch-icon.png', 180),
                               ('apple-touch-icon-precomposed.png', 180),
                               ('assets/app-icon-192.png', 192), ('assets/app-icon-512.png', 512)]:
                with self.subTest(name=name), Image.open(SITE / name) as icon:
                    self.assertLessEqual(size, min(original.size))
                    self.assertEqual(icon.size, (size, size))
                    self.assertIsNone(ImageChops.difference(
                        icon.convert('RGB'),
                        original.resize((size, size), Image.Resampling.LANCZOS)
                    ).getbbox())
            with Image.open(SITE / 'favicon.ico') as icon:
                self.assertTrue({(16, 16), (32, 32)} <= icon.ico.sizes())


if __name__ == '__main__':
    unittest.main()
