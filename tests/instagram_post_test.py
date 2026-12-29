import io
import unittest
from unittest import mock

from PIL import Image

import tools.instagram_post as ig
from tools.facebook_post import round_card, round_post, week_post

ROUND = {'n': 999, 'date': '2026-12-20', 'name': 'Canadian Experience Class', 'size': 3000, 'cutoff': 520, 'type': 'CEC'}


class Captions(unittest.TestCase):
    def test_links_point_to_bio_and_hashtags_stay_within_limit(self):
        for caption in (round_post(ROUND), week_post('2027-01-04', [dict(name='CEC', chance=0.6, size=3000, cutoff=520, low=510, high=530)])):
            out = ig.ig_caption(caption)
            self.assertNotIn('first comment', out)
            self.assertIn('link in bio', out)
            self.assertIn('not immigration advice', out)
            self.assertLessEqual(out.count('#'), 5)


class Pictures(unittest.TestCase):
    def test_card_becomes_jpeg_of_same_size_with_stable_key(self):
        png = round_card(ROUND)
        jpeg = ig.to_jpeg(png)
        im = Image.open(io.BytesIO(jpeg))
        self.assertEqual(im.format, 'JPEG'); self.assertEqual(im.size, Image.open(io.BytesIO(png)).size)
        self.assertRegex(ig.card_key('Round #999', jpeg), r'^cards/round-999-[0-9a-f]{10}\.jpg$')
        self.assertEqual(ig.card_key('Round #999', jpeg), ig.card_key('Round #999', jpeg))
        self.assertEqual(Image.open(io.BytesIO(ig.to_portrait(png))).size, (1080, 1350))


class Comments(unittest.TestCase):
    def test_answers_questions_hides_sellers_and_skips_handled(self):
        comments = [
            {'id': '1', 'text': 'When is the next CEC draw?', 'username': 'a'},
            {'id': '2', 'text': 'DM me on WhatsApp for guaranteed PR', 'username': 'b'},
            {'id': '3', 'text': 'Nice post', 'username': 'c'},
            {'id': '4', 'text': 'When is the next draw?', 'username': 'd', 'replies': {'data': [{'username': 'drawsight'}]}},
            {'id': '5', 'text': 'Is this right?', 'username': 'drawsight'},
            {'id': '6', 'text': 'Call me +1 416 555 0100', 'username': 'e', 'hidden': True}]
        acts = ig.ig_comment_actions(comments, 'drawsight')
        self.assertEqual([(c, a) for c, a, _ in acts], [('1', 'reply'), ('2', 'hide')])
        self.assertIn('Automated reply', acts[0][2])


class Publishing(unittest.TestCase):
    def test_waits_for_processing_then_publishes(self):
        calls = []
        replies = iter([{'id': 'c1'}, {'status_code': 'IN_PROGRESS'}, {'status_code': 'FINISHED'}, {'id': 'm1'}])
        def fake(verb, path, token, **kw):
            calls.append((verb, path)); return next(replies)
        with mock.patch.object(ig, 'graph', fake):
            self.assertEqual(ig.publish('ig1', 't', 'https://cards.example/x.jpg', 'cap', wait=0), 'm1')
        self.assertEqual(calls, [('POST', 'ig1/media'), ('GET', 'c1'), ('GET', 'c1'), ('POST', 'ig1/media_publish')])

    def test_carousel_items_then_one_carousel_post(self):
        calls = []
        replies = iter([{'id': 'i1'}, {'id': 'i2'}, {'id': 'c1'}, {'status_code': 'FINISHED'}, {'id': 'm1'}])
        def fake(verb, path, token, **kw):
            calls.append((verb, path, kw.get('media_type'), kw.get('is_carousel_item'))); return next(replies)
        with mock.patch.object(ig, 'graph', fake):
            self.assertEqual(ig.publish('ig1', 't', ['https://x/1.jpg', 'https://x/2.jpg'], 'cap', wait=0), 'm1')
        self.assertEqual(calls[:3], [('POST', 'ig1/media', None, 'true'), ('POST', 'ig1/media', None, 'true'), ('POST', 'ig1/media', 'CAROUSEL', None)])

    def test_publish_retries_while_the_media_is_not_available_yet(self):
        busy = RuntimeError('Facebook refused POST ig1/media_publish: HTTP 400 Media ID is not available (code 9007, subcode 2207027)')
        replies = iter([{'id': 'c1'}, {'status_code': 'FINISHED'}, busy, {'id': 'm1'}])
        def fake(*a, **k):
            r = next(replies)
            if isinstance(r, Exception): raise r
            return r
        with mock.patch.object(ig, 'graph', fake), mock.patch.object(ig.time, 'sleep', lambda s: None):
            self.assertEqual(ig.publish('ig1', 't', 'https://cards.example/s.jpg', '', story=True, wait=0), 'm1')

    def test_other_publish_errors_are_not_retried(self):
        replies = iter([{'id': 'c1'}, {'status_code': 'FINISHED'}])
        def fake(verb, path, token, **kw):
            if path.endswith('media_publish'): raise RuntimeError('Facebook refused POST ig1/media_publish: HTTP 400 (code 100, subcode 2207001)')
            return next(replies)
        with mock.patch.object(ig, 'graph', fake), self.assertRaises(RuntimeError):
            ig.publish('ig1', 't', 'https://cards.example/s.jpg', '', wait=0)

    def test_processing_error_stops(self):
        replies = iter([{'id': 'c1'}, {'status_code': 'ERROR'}])
        with mock.patch.object(ig, 'graph', lambda *a, **k: next(replies)):
            with self.assertRaises(RuntimeError):
                ig.publish('ig1', 't', 'https://cards.example/x.jpg', 'cap', wait=0)


if __name__ == '__main__':
    unittest.main()
