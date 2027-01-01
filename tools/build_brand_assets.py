"""Build site icons from the approved, high-resolution PNG originals."""
from pathlib import Path
from shutil import copyfile

from PIL import Image

SITE = Path(__file__).resolve().parents[1] / 'site'
BRAND = SITE / 'assets' / 'brand'


def build():
    copyfile(BRAND / 'source/1-navbar-wordmark-lockup.png', BRAND / 'wordmark.png')
    with Image.open(BRAND / 'emblem.png') as source:
        image = source.convert('RGB')
        for size, names in {
            32: ['favicon.png'],
            180: ['apple-touch-icon.png', 'apple-touch-icon-precomposed.png'],
            192: ['assets/app-icon-192.png'],
            512: ['assets/app-icon-512.png'],
        }.items():
            resized = image.resize((size, size), Image.Resampling.LANCZOS)
            for name in names:
                resized.save(SITE / name, optimize=True)
        image.save(SITE / 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])


if __name__ == '__main__':
    build()
