import contextlib
import io
import json
import os
import sys
import re
import unittest
import urllib.error
from datetime import datetime
from pathlib import Path
from unittest import mock

import tools.youtube_post as yt

ROOT = Path(__file__).resolve().parent.parent
KEYS = {'YOUTUBE_CLIENT_ID': 'cid', 'YOUTUBE_CLIENT_SECRET': 'secret', 'YOUTUBE_REFRESH_TOKEN': 'refresh'}
LINK = 'https://expressentrydrawsight.com/how-to-calculate-crs.html'
NOW = datetime(2026, 12, 29, 12, 5)


class Resp(io.BytesIO):
    def __init__(self, body=b'', headers=None):
        super().__init__(body); self.headers = headers or {}


def run(*args, env=KEYS, **patches):
    """main() with the given module attributes patched; returns (exit code, printed text)."""
    out = io.StringIO()
    with mock.patch.dict(os.environ, {**{k: '' for k in KEYS}, **env}), mock.patch.object(sys, 'argv', ['youtube_post.py', *args]), \
            contextlib.ExitStack() as stack, contextlib.redirect_stdout(out):
        for name, value in patches.items(): stack.enter_context(mock.patch.object(yt, name, value))
        return yt.main(), out.getvalue()


class Off(unittest.TestCase):
    def test_does_nothing_without_secrets(self):
        net = mock.Mock(side_effect=AssertionError('no network without secrets'))
        with mock.patch.object(yt.urllib.request, 'urlopen', net):
            code, out = run(env={'YOUTUBE_CLIENT_ID': 'cid'}, plan=mock.Mock(side_effect=AssertionError('no plan')))
        self.assertEqual(code, 0); self.assertIn('YouTube not set up; nothing posted.', out); net.assert_not_called()


class Metadata(unittest.TestCase):
    def test_title_is_trimmed_at_a_word(self):
        tag = 'Video: ' + ' '.join(['Express Entry'] * 12)
        t = yt.title(tag)
        self.assertLessEqual(len(t), 100); self.assertTrue(tag.startswith(t)); self.assertEqual(tag[len(t)], ' ')
        self.assertEqual(yt.title('Video: How CRS points work'), 'Video: How CRS points work')

    def test_description_gets_the_tracked_link_and_shorts(self):
        caption = 'Video: How CRS works\nThe full guide is in the first comment.\nSource: IRCC.'
        meta = yt.metadata('Video: How CRS works', caption, LINK, NOW)
        desc = meta['snippet']['description']
        self.assertIn('The full guide is here: https://expressentrydrawsight.com/go/yt/guide-1229/how-to-calculate-crs.html', desc)
        self.assertNotIn('first comment', desc); self.assertTrue(desc.endswith('\n#Shorts'))
        official = 'https://www.canada.ca/en/immigration-refugees-citizenship.html'
        self.assertIn(f'here: {official}', yt.metadata('Video: X', caption, official, NOW)['snippet']['description'])
        self.assertLessEqual(len(yt.description('word ' * 2000, LINK)), 5000)
        self.assertEqual(meta['snippet']['categoryId'], '27')
        self.assertEqual(meta['status'], {'privacyStatus': 'private', 'selfDeclaredMadeForKids': False, 'containsSyntheticMedia': False})
        with mock.patch.dict(os.environ, {'YOUTUBE_PRIVACY': 'public'}):
            self.assertEqual(yt.metadata('Video: X', caption, LINK, NOW)['status']['privacyStatus'], 'public')

    def test_every_queued_reel_caption_gets_its_link(self):
        for it in json.loads((ROOT / 'content/queue.json').read_text()):
            if it.get('slides'):
                self.assertRegex(yt.description(f"Video: {it['caption']}", LINK), rf'(here|ici|aquí) ?: {re.escape(LINK)}', it['tag'])   # French and Spanish posts too


class Upload(unittest.TestCase):
    def test_resumable_upload_sends_metadata_then_bytes_to_the_location(self):
        sent = []
        replies = iter([Resp(headers={'Location': 'https://upload.example/session?upload_id=abc'}), Resp(b'{"id": "vid1"}')])
        with mock.patch.object(yt.urllib.request, 'urlopen', lambda req, timeout: sent.append(req) or next(replies)):
            self.assertEqual(yt.upload('tok', b'MP4', {'snippet': {'title': 'T'}})['id'], 'vid1')
        start, put = sent
        self.assertEqual((start.get_method(), start.full_url), ('POST', yt.UPLOAD))
        self.assertIn('uploadType=resumable&part=snippet,status', start.full_url)
        self.assertEqual(json.loads(start.data), {'snippet': {'title': 'T'}})
        self.assertEqual(start.get_header('Authorization'), 'Bearer tok')
        self.assertEqual(start.get_header('Content-type'), 'application/json; charset=UTF-8')
        self.assertEqual((start.get_header('X-upload-content-type'), start.get_header('X-upload-content-length')), ('video/mp4', '3'))
        self.assertEqual((put.get_method(), put.full_url, put.data), ('PUT', 'https://upload.example/session?upload_id=abc', b'MP4'))
        self.assertEqual((put.get_header('Authorization'), put.get_header('Content-type')), ('Bearer tok', 'video/mp4'))

    def test_errors_report_googles_message_never_the_token(self):
        for body, want in ((b'{"error": {"code": 401, "message": "Invalid Credentials"}}', 'Invalid Credentials'),
                           (b'{"error": "invalid_grant", "error_description": "Token has been expired or revoked."}', 'expired or revoked')):
            err = urllib.error.HTTPError(yt.TOKEN_URL, 400, 'Bad Request', {}, io.BytesIO(body))
            with mock.patch.object(yt.urllib.request, 'urlopen', mock.Mock(side_effect=err)), self.assertRaises(RuntimeError) as e:
                yt.access_token('cid-123', 'secret-456', 'refresh-789')
            self.assertIn(want, str(e.exception))
            for key in ('cid-123', 'secret-456', 'refresh-789'): self.assertNotIn(key, str(e.exception))

    def test_check_names_the_channel_and_uploads_nothing(self):
        sent = []
        replies = iter([Resp(b'{"access_token": "tok"}'), Resp(b'{"items": [{"snippet": {"title": "DrawSight"}}]}')])
        with mock.patch.object(yt.urllib.request, 'urlopen', lambda req, timeout: sent.append(req) or next(replies)):
            code, out = run('--check')
        self.assertEqual(code, 0); self.assertIn('Connected to YouTube channel: DrawSight', out)
        self.assertIn('grant_type=refresh_token', sent[0].data.decode()); self.assertIn('client_secret=secret', sent[0].data.decode())
        self.assertEqual((sent[1].full_url, sent[1].get_header('Authorization')), (yt.CHANNELS, 'Bearer tok'))
        self.assertEqual(len(sent), 2)


class Posting(unittest.TestCase):
    def setUp(self):
        self.image = mock.Mock(return_value=b'PNG')
        self.todo = [('Round #400', 'Round caption', self.image, LINK),
                     ('Video: Guide A', 'A is in the first comment.', lambda: {'video': b'A'}, LINK),
                     ('Video: Guide B', 'B is in the first comment.', lambda: {'video': b'B'}, LINK)]
        self.plan = mock.Mock(return_value=self.todo)
        self.after = mock.Mock()

    def go(self, upload):
        return run(available=lambda: True, access_token=lambda *k: 'tok', post_log=lambda p: {'Video: Old': '2026-12-20'},
                   plan=self.plan, upload=upload, after_post=self.after)

    def test_only_video_items_are_uploaded_from_the_youtube_plan(self):
        upload = mock.Mock(return_value={'id': 'v'})
        code, _ = self.go(upload)
        self.assertEqual(code, 0)
        self.assertEqual([c.args[1] for c in upload.call_args_list], [b'A', b'B']); self.image.assert_not_called()
        args, kw = self.plan.call_args
        self.assertEqual(args[1:3], ('Video: Old', [{'title': 'Video: Old', 'at': '2026-12-20T12:00:00'}]))
        self.assertEqual(kw, {'text': 'title', 'when': 'at', 'platform': 'youtube'})

    def test_after_post_records_each_upload_for_youtube(self):
        self.go(mock.Mock(return_value={'id': 'v'}))
        self.assertEqual([c.args for c in self.after.call_args_list], [('Video: Guide A', 'youtube'), ('Video: Guide B', 'youtube')])

    def test_a_failed_upload_does_not_stop_the_next(self):
        upload = mock.Mock(side_effect=[RuntimeError('YouTube refused the video: HTTP 403 quotaExceeded'), {'id': 'v2'}])
        code, out = self.go(upload)
        self.assertEqual(code, 1); self.assertIn('quotaExceeded', out); self.assertEqual(upload.call_count, 2)
        self.after.assert_called_once_with('Video: Guide B', 'youtube')

    def test_no_upload_without_the_post_log(self):
        upload = mock.Mock()
        code, out = run(available=lambda: False, plan=self.plan, upload=upload)
        self.assertEqual(code, 0); upload.assert_not_called(); self.plan.assert_not_called()


if __name__ == '__main__':
    unittest.main()
