#!/usr/bin/env python3
"""Upload DrawSight's Reels to the YouTube channel as Shorts, from the same plan as every other platform.

Only the Reels go (the carousel guides as 9:16 videos under 3 minutes, which YouTube treats as Shorts); every other
post in the plan is skipped. YouTube has no first comment, so the caption's "... in the first comment." line points at
the link in the description instead. The machine's durable post log (platform 'youtube') is the record of what went
up, so a Short is never uploaded twice; without the machine's private state nothing is uploaded.
Needs YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET and YOUTUBE_REFRESH_TOKEN: an OAuth client and the channel owner's
refresh token with the youtube.upload and youtube.readonly scopes (an OAuth app left in "Testing" gets refresh tokens
that expire after 7 days). Without them it uploads nothing. YOUTUBE_PRIVACY: public, unlisted or private (default).
Usage: youtube_post.py [--check] [--site site]
"""
import argparse, json, os, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facebook_post import after_post, plan, post_log, track, voiced  # noqa: E402
from machine_state import available  # noqa: E402

TOKEN_URL = 'https://oauth2.googleapis.com/token'
UPLOAD = 'https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status'
CHANNELS = 'https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true'
SECRETS = ('YOUTUBE_CLIENT_ID', 'YOUTUBE_CLIENT_SECRET', 'YOUTUBE_REFRESH_TOKEN')
MAX_TITLE, MAX_DESC, EDUCATION = 100, 5000, '27'
SHORTS = '\n#Shorts'


def send(req, what):
    """(JSON body, headers) of a Google response; a refusal reports Google's own message, never a token."""
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read() or b'{}'), r.headers
    except urllib.error.HTTPError as e:
        try: body = json.loads(e.read() or b'{}')
        except ValueError: body = {}
        err = body.get('error', '')   # API errors are an object with a message; OAuth errors a code and a description
        msg = err.get('message', '') if isinstance(err, dict) else f"{err} {body.get('error_description', '')}"
        raise RuntimeError(f'YouTube refused {what}: HTTP {e.code} {msg}'.strip()) from None
    except OSError as e:   # network down or timed out: this Short fails, the others still go
        raise RuntimeError(f'YouTube unreachable for {what}: {e}') from None


def access_token(client_id, secret, refresh):
    form = urllib.parse.urlencode({'client_id': client_id, 'client_secret': secret, 'refresh_token': refresh, 'grant_type': 'refresh_token'})
    return send(urllib.request.Request(TOKEN_URL, data=form.encode(), method='POST'), 'the token refresh')[0]['access_token']


def title(tag):
    return tag if len(tag) <= MAX_TITLE else tag[:MAX_TITLE + 1].rsplit(' ', 1)[0][:MAX_TITLE].rstrip(' ,;:')


def description(caption, link):
    text = caption.replace(' in the first comment.', f' here: {link}')
    text = text.replace(' dans le premier commentaire.', f' ici : {link}').replace(' en el primer comentario.', f' aquí: {link}')
    if len(text) + len(SHORTS) > MAX_DESC: text = text[:MAX_DESC - len(SHORTS) + 1].rsplit(None, 1)[0]
    return text + SHORTS


def metadata(tag, caption, link, now, ai_voice=False):
    return {'snippet': {'title': title(tag), 'description': description(caption, track(link, 'yt', tag, now)), 'categoryId': EDUCATION},
            'status': {'privacyStatus': os.environ.get('YOUTUBE_PRIVACY', '').strip() or 'private',   # nothing public until the owner says so
                       'selfDeclaredMadeForKids': False, 'containsSyntheticMedia': ai_voice}}   # an AI voice: disclosed


def upload(token, video, meta):
    """Resumable upload: open a session with the metadata, then send the whole MP4 to the session address."""
    auth = {'Authorization': f'Bearer {token}'}
    start = urllib.request.Request(UPLOAD, data=json.dumps(meta).encode(), method='POST', headers={
        **auth, 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(len(video))})
    where = send(start, 'the upload session')[1].get('Location')
    if not where: raise RuntimeError('YouTube opened no upload session (no Location header).')
    # shortcut: an interrupted upload is not resumed, the whole Short is retried next run; fine at a few MB a Short
    out = send(urllib.request.Request(where, data=video, method='PUT', headers={**auth, 'Content-Type': 'video/mp4'}), 'the video')[0]
    if not out.get('id'): raise RuntimeError(f'YouTube returned no video id: {str(out)[:200]}')
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--site', default='site'); ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    keys = [os.environ.get(v, '').strip() for v in SECRETS]
    if not all(keys):
        if a.check: raise SystemExit(', '.join(SECRETS) + ' are not all set.')
        print('YouTube not set up; nothing posted.'); return 0
    if a.check:
        items = send(urllib.request.Request(CHANNELS, headers={'Authorization': f'Bearer {access_token(*keys)}'}), 'the channel lookup')[0].get('items')
        if not items: raise SystemExit('The refresh token works, but its Google account has no YouTube channel.')
        print('Connected to YouTube channel:', items[0]['snippet']['title']); print('Nothing was uploaded.')
        return 0
    if not available():   # the post log is YouTube's only record of what went up: without it a Short could go up twice
        print('Machine state unavailable here; nothing uploaded to YouTube.'); return 0
    now, log = datetime.now(), post_log('youtube') or {}
    entries = [{'title': t, 'at': d + 'T12:00:00'} for t, d in log.items()]
    todo = plan(a.site, '\n'.join(log), entries, now, text='title', when='at', platform='youtube')
    reels = [t for t in todo if t[0].startswith('Video: ')]   # only Reels go to YouTube; the other cards are never rendered here
    if not reels: print('Nothing new to upload to YouTube.'); return 0
    token, failed = access_token(*keys), 0
    for tag, caption, card, link in reels:
        try:
            made = card()
            if not (isinstance(made, dict) and 'video' in made): continue
            video = upload(token, made['video'], metadata(tag, voiced(caption, made), link, now, made.get('ai_voice', False)))
            print('Uploaded to YouTube:', tag, video['id']); after_post(tag, 'youtube')
        except (RuntimeError, ValueError) as e:   # one failed upload never stops the others
            print(e); failed += 1
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
