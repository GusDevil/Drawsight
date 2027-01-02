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
            self.assertIn('not immigration advice', out.lower())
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

class ReelRetry(unittest.TestCase):
    """publish_reel(): one lighter retry on a new container when the upload or processing is refused, never after publish."""
    def run_reel(self, upload_fails=(), statuses=('FINISHED',), publish_error=None):
        calls, uploads, status = [], [], iter(statuses)
        def graph(m, path, tok, **k):
            calls.append((m, path))
            if path.endswith('/media'): return {'id': f'c{len(calls)}'}
            if m == 'GET': return {'status_code': next(status)}
            if publish_error: raise RuntimeError(publish_error)
            return {'id': 'pub'}
        def rupload(url, tok, data):
            uploads.append(data)
            if len(uploads) in upload_fails: raise RuntimeError('Video upload refused: HTTP 400')
        smaller = mock.Mock(return_value=b'small')
        host = mock.Mock(side_effect=RuntimeError('Image host refused PUT'))   # host down: the resumable upload carries it
        with mock.patch.object(ig, 'graph', graph), mock.patch.object(ig, 'rupload', rupload), mock.patch.object(ig, 'host', host), mock.patch.object(ig.time, 'sleep'):
            try: out = ig.publish_reel('ig', 't', b'big', 'cap', smaller=smaller)
            except RuntimeError as e: out = e
        return out, calls, uploads, smaller

    def test_upload_refused_then_lighter_encode_posts(self):
        out, calls, uploads, smaller = self.run_reel(upload_fails=(1,))
        self.assertEqual(out, 'pub'); self.assertEqual(uploads, [b'big', b'small']); smaller.assert_called_once()
        self.assertEqual([c for c in calls if c[1] == 'ig/media'], [('POST', 'ig/media')] * 2)

    def run_hosted(self, statuses=('FINISHED',), host_error=None, container_error=None, story=False):
        calls, uploads, status = [], [], iter(statuses)
        def graph(m, path, tok, **k):
            calls.append((m, path, k))
            if path.endswith('/media'):
                if container_error: raise RuntimeError(container_error)
                return {'id': f'c{len(calls)}'}
            if m == 'GET': return {'status_code': next(status)}
            return {'id': 'pub'}
        smaller = mock.Mock(return_value=b'small')
        host = mock.Mock(side_effect=host_error, return_value='https://cards.example/reel.mp4')
        rupload = mock.Mock(side_effect=lambda url, tok, data: uploads.append(data))
        with mock.patch.object(ig, 'graph', graph), mock.patch.object(ig, 'rupload', rupload), mock.patch.object(ig, 'host', host), mock.patch.object(ig.time, 'sleep'):
            try: out = ig.publish_video_story('ig', 't', b'big') if story else ig.publish_reel('ig', 't', b'big', 'cap', smaller=smaller)
            except RuntimeError as e: out = e
        media = [c[2] for c in calls if c[1] == 'ig/media']
        return out, media, uploads, host, smaller

    def test_processing_error_then_lighter_hosted_retry(self):
        out, media, uploads, host, smaller = self.run_hosted(statuses=('ERROR', 'FINISHED'))
        self.assertEqual(out, 'pub'); self.assertEqual(uploads, []); smaller.assert_called_once()
        self.assertEqual([h.args[0] for h in host.call_args_list], [b'big', b'small'])
        self.assertTrue(all('video_url' in m and 'upload_type' not in m for m in media))

    def test_video_story_goes_by_video_url(self):
        out, media, uploads, host, _ = self.run_hosted(story=True)
        self.assertEqual(out, 'pub'); self.assertEqual(uploads, [])
        self.assertEqual(media[0]['media_type'], 'STORIES'); self.assertEqual(media[0]['video_url'], 'https://cards.example/reel.mp4')

    def test_host_connection_failure_uses_resumable_upload(self):
        out, media, uploads, _, _ = self.run_hosted(host_error=TimeoutError('timed out'))
        self.assertEqual(out, 'pub'); self.assertEqual(uploads, [b'big']); self.assertEqual(media[0]['upload_type'], 'resumable')

    def test_graph_container_error_is_not_hidden(self):
        out, media, uploads, _, _ = self.run_hosted(container_error='Graph refused the container: code 100')
        self.assertIsInstance(out, RuntimeError); self.assertIn('code 100', str(out)); self.assertEqual(uploads, [])

    def test_processing_error_retries_on_new_container(self):
        out, calls, uploads, smaller = self.run_reel(statuses=('ERROR', 'FINISHED'))
        self.assertEqual(out, 'pub'); self.assertEqual(uploads, [b'big', b'small']); smaller.assert_called_once()

    def test_second_refusal_raises_after_one_retry(self):
        out, calls, uploads, smaller = self.run_reel(upload_fails=(1, 2))
        self.assertIsInstance(out, RuntimeError); self.assertEqual(len(uploads), 2); smaller.assert_called_once()

    def test_publish_error_is_not_retried(self):
        out, calls, uploads, smaller = self.run_reel(publish_error='Publish refused')
        self.assertIsInstance(out, RuntimeError); self.assertEqual(len(uploads), 1); smaller.assert_not_called()

    def test_reel_goes_by_video_url_from_our_host(self):
        sent = []
        def graph(m, path, tok, **k):
            sent.append((m, path, k))
            if path.endswith('/media'): return {'id': 'c1'}
            if m == 'GET': return {'status_code': 'FINISHED'}
            return {'id': 'pub'}
        with mock.patch.object(ig, 'graph', graph), mock.patch.object(ig, 'rupload') as rup, \
                mock.patch.object(ig, 'host', return_value='https://x.test/cards/reel-1.mp4') as host, mock.patch.object(ig.time, 'sleep'):
            self.assertEqual(ig.publish_reel('ig', 't', b'vid', 'cap'), 'pub')
        rup.assert_not_called(); self.assertTrue(host.call_args[0][1].endswith('.mp4'))
        self.assertEqual(sent[0][2]['video_url'], 'https://x.test/cards/reel-1.mp4'); self.assertNotIn('upload_type', sent[0][2])


class MainAfterAReel(unittest.TestCase):
    def test_comment_answers_get_the_media_list_after_a_reel_posts(self):
        """Jan 1: a posted Reel's id overwrote `media`, so answering comments crashed and turned the run red."""
        seen = {}
        listing = [{'id': 'm1', 'caption': 'old', 'timestamp': '2027-01-01T12:00:00+0000', 'media_product_type': 'REELS'}]
        def graph(m, path, tok, **k):
            if path == 'ig/media': return {'data': listing}
            return {'username': 'drawsight'}
        env = {'FB_PAGE_ID': 'p', 'FB_PAGE_TOKEN': 't', **{v: 'x' for v in ig.OIDC_VARS}}
        with mock.patch.dict(ig.os.environ, env), mock.patch.object(ig.sys, 'argv', ['instagram_post.py']), \
             mock.patch.object(ig, 'ig_account', return_value='ig'), mock.patch.object(ig, 'graph', graph), \
             mock.patch.object(ig, 'plan', return_value=[('Video: X', 'cap', lambda: {'video': b'v'}, '')]), \
             mock.patch.object(ig, 'ig_safe', return_value=b'v'), mock.patch.object(ig, 'publish_reel', return_value='reel1'), \
             mock.patch.object(ig, 'publish_video_story', return_value='s1'), mock.patch.object(ig, 'after_post'), \
             mock.patch('reels.save_pack'), \
             mock.patch.object(ig, 'answer_ig_comments', side_effect=lambda i, t, u, media, now: seen.setdefault('media', media)):
            self.assertEqual(ig.main(), 0)
        self.assertEqual(seen['media'], listing)

if __name__ == '__main__':
    unittest.main()
