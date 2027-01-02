#!/usr/bin/env python3
"""Post the same DrawSight cards to Bluesky after each machine run.

Same plan as Facebook and Instagram (tools/facebook_post.py `plan`: new rounds, the Monday outlook, today's planned
post, minus policy holds). The account's own recent posts are the record, so nothing posts twice. Bluesky posts are
short (300 characters), so each carries the title, the link and the independence line; the full caption goes in the
picture's alt text. Bluesky's rule is that bots interact only when people opt in, so this never replies or mentions.

Needs BLUESKY_HANDLE and BLUESKY_APP_PASSWORD (an app password from Bluesky settings, never the main password).
Without them it posts nothing and prints what it would post.
Usage: bluesky_post.py [--check] [--site site]
"""
import argparse, io, json, os, sys, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facebook_post import after_post, lang_of, plan, track  # noqa: E402

PDS = 'https://bsky.social/xrpc'
MAX_TEXT = 300
MAX_BLOB = 950_000            # Bluesky refuses images over about 1 MB
TAIL = 'An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.'


def xrpc(method, token=None, body=None, raw=None, ctype='application/json', query=''):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    headers = {'Content-Type': ctype, 'User-Agent': 'DrawSight'}
    if token: headers['Authorization'] = f'Bearer {token}'
    req = urllib.request.Request(f'{PDS}/{method}{query}', data=data, headers=headers, method='POST' if data is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:  # Bluesky's reason, never the password or token
        raise RuntimeError(f'Bluesky refused {method}: HTTP {e.code} {e.read()[:200].decode(errors="replace")}') from None


def post_text(tag, link):
    """Title, link and independence line within Bluesky's 300 characters; returns (text, link byte range)."""
    room = MAX_TEXT - len(link) - len(TAIL) - 2
    title = tag if len(tag) <= room else tag[:room - 1].rstrip() + '…'
    text = f'{title}\n{link}\n{TAIL}'
    start = len(f'{title}\n'.encode())
    return text, (start, start + len(link.encode()))


def jpeg_under_limit(png):
    im = Image.open(io.BytesIO(png)).convert('RGB')
    for q in (90, 80, 70, 60):
        out = io.BytesIO(); im.save(out, 'JPEG', quality=q)
        if len(out.getvalue()) <= MAX_BLOB: return out.getvalue()
    raise RuntimeError('Card too large for Bluesky even after compression.')


def record(tag, caption, link, blob, now):
    text, (a, b) = post_text(tag, link)
    return {'$type': 'app.bsky.feed.post', 'text': text, 'createdAt': now.isoformat().replace('+00:00', 'Z'), 'langs': [lang_of(caption)],
            'facets': [{'index': {'byteStart': a, 'byteEnd': b}, 'features': [{'$type': 'app.bsky.richtext.facet#link', 'uri': link}]}],
            'embed': {'$type': 'app.bsky.embed.images', 'images': [{'image': b, 'alt': caption[:2000]} for b in (blob if isinstance(blob, list) else [blob])]}}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--site', default='site'); ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    handle, password = os.environ.get('BLUESKY_HANDLE', '').strip(), os.environ.get('BLUESKY_APP_PASSWORD', '').strip()
    session = xrpc('com.atproto.server.createSession', body={'identifier': handle, 'password': password}) if handle and password else None
    if a.check:
        if not session: raise SystemExit('BLUESKY_HANDLE and BLUESKY_APP_PASSWORD are not set.')
        print('Connected to Bluesky account:', session.get('handle'), '(nothing was posted)')
        return 0
    feed = []
    if session:
        feed = [i['post']['record'] for i in xrpc('app.bsky.feed.getAuthorFeed', session['accessJwt'],
                query=f"?actor={session['did']}&limit=30&filter=posts_no_replies").get('feed', [])]
    # each post's text plus its picture's alt text (the full caption), so the plan sees every tag already posted
    seen = lambda r: r.get('text', '') + '\n' + ' '.join(i.get('alt', '') for i in (r.get('embed') or {}).get('images', []))
    entries = [{'text': seen(r), 'createdAt': r.get('createdAt', '')} for r in feed]
    posted = '\n'.join(e['text'] for e in entries)
    todo = plan(a.site, posted, entries, datetime.now(), text='text', when='createdAt', platform='bluesky')
    if not todo: print('Nothing new to post on Bluesky.' + ('' if session else ' (Bluesky is not set up yet.)'))
    failed = 0
    for tag, caption, card, link in todo:
        if not session:
            print(f'Bluesky not set up; would post {tag}:\n{post_text(tag, link)[0]}\n'); continue
        try:
            cards = card()
            blobs = [xrpc('com.atproto.repo.uploadBlob', session['accessJwt'], raw=jpeg_under_limit(c), ctype='image/jpeg')['blob']
                     for c in (cards if isinstance(cards, list) else [cards])[:4]]   # Bluesky allows up to 4 pictures
            xrpc('com.atproto.repo.createRecord', session['accessJwt'], body={
                'repo': session['did'], 'collection': 'app.bsky.feed.post', 'record': record(tag, caption, track(link, 'bs', tag, datetime.now()), blobs, datetime.now(timezone.utc))})
            print('Posted to Bluesky:', tag); after_post(tag, 'bluesky')
        except (RuntimeError, ValueError) as e:   # one bad post never stops the others
            print(e); failed += 1
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
