import io
import unittest
from datetime import datetime, timezone

from PIL import Image

import tools.bluesky_post as bs
from tools.facebook_post import round_card

LINK = 'https://expressentrydrawsight.com/whats-changed.html#crs-november-2026'


class Text(unittest.TestCase):
    def test_fits_300_and_the_link_facet_points_at_the_link(self):
        for tag in ('Express Entry changed on November 3, 2026', 'x' * 400):
            text, (a, b) = bs.post_text(tag, LINK)
            self.assertLessEqual(len(text), 300)
            self.assertEqual(text.encode()[a:b].decode(), LINK)
            self.assertIn('not immigration advice', text.lower())

    def test_record_carries_alt_caption_and_link(self):
        rec = bs.record('Title', 'Title\nfull caption', LINK, {'ref': 'blob'}, datetime(2026, 12, 29, 14, tzinfo=timezone.utc))
        self.assertEqual(rec['embed']['images'][0]['alt'], 'Title\nfull caption')
        self.assertEqual(rec['facets'][0]['features'][0]['uri'], LINK)
        self.assertTrue(rec['createdAt'].endswith('Z'))


class Picture(unittest.TestCase):
    def test_card_fits_bluesky_image_limit(self):
        jpeg = bs.jpeg_under_limit(round_card({'n': 1, 'date': '2026-12-20', 'name': 'Canadian Experience Class', 'size': 3000, 'cutoff': 520, 'type': 'CEC'}))
        self.assertLessEqual(len(jpeg), bs.MAX_BLOB)
        self.assertEqual(Image.open(io.BytesIO(jpeg)).format, 'JPEG')


if __name__ == '__main__':
    unittest.main()
