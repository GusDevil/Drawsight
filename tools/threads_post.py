#!/usr/bin/env python3
"""Post the same DrawSight plan to Threads (rounds, the Monday outlook, planned posts, minus policy holds).

Threads tokens last 60 days and must be refreshed (allowed once a token is at least 24 hours old). The owner's token
(THREADS_TOKEN secret) seeds the machine's private state on the site Worker (exchanged for a 60-day token first when
THREADS_APP_SECRET is set); the machine refreshes it weekly and keeps the current token there. Replacing the secret re-seeds it. A refused token opens a machine-alert issue.
Text is at most 500 characters with the link; the card is hosted on the DrawSight image host.
Usage: threads_post.py [--check] [--site site]
"""
import argparse, hashlib, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facebook_post import after_post, plan, track  # noqa: E402
from instagram_post import card_key, host, state, to_jpeg, to_portrait  # noqa: E402

API = 'https://graph.threads.net'
MAX_TEXT = 500
REFRESH_EVERY = timedelta(days=7)
TAIL = 'An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.'


def call(verb, path, token, **params):
    params['access_token'] = token
    q = urllib.parse.urlencode(params)
    req = (urllib.request.Request(f'{API}/{path}', data=q.encode(), method='POST') if verb == 'POST'
           else urllib.request.Request(f'{API}/{path}?{q}'))
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:  # Meta's reason, never the token
        raise RuntimeError(f"Threads refused {verb} {path}: HTTP {e.code} {json.loads(e.read() or b'{}').get('error', {}).get('message', '')}") from None


def thread_text(caption, link):
    """Title and first sentence of the caption, the link and the independence line, within 500 characters."""
    lines = caption.split('\n')
    body = lines[1] if len(lines) > 1 else ''
    room = MAX_TEXT - len(lines[0]) - len(link) - len(TAIL) - 3
    if len(body) > room:
        body = body[:room - 1].rsplit(' ', 1)[0] + '…' if room > 20 else ''
    return '\n'.join(x for x in (lines[0], body, link, TAIL) if x)


def current_token(seed, now):
    """The live token: the owner's seed unless the machine has a newer refreshed one; refresh weekly."""
    seed_id = hashlib.sha256(seed.encode()).hexdigest()[:16]
    st = state('threads')
    if st.get('seed') != seed_id:
        token, secret = seed, os.environ.get('THREADS_APP_SECRET', '').strip()
        if secret:   # a token from the App Dashboard may be short-lived (1 hour): swap it for a 60-day one first
            try:
                token = call('GET', 'access_token', seed, grant_type='th_exchange_token', client_secret=secret)['access_token']
                print('Threads token exchanged for a long-lived one.')
            except RuntimeError as e:   # already long-lived (or not exchangeable): keep it and let the weekly refresh run
                print('Threads token kept as given:', str(e)[:120])
        st = {'seed': seed_id, 'token': token, 'since': now.isoformat()}
        state('threads', st)
    if now - datetime.fromisoformat(st['since']) >= max(REFRESH_EVERY, timedelta(hours=24)):
        fresh = call('GET', 'refresh_access_token', st['token'], grant_type='th_refresh_token')['access_token']
        st = {**st, 'token': fresh, 'since': now.isoformat()}
        state('threads', st)
        print('Threads token refreshed.')
    return st['token']


def publish(uid, token, image_url, text, wait=3, tries=20):
    container = call('POST', f'{uid}/threads', token, media_type='IMAGE', image_url=image_url, text=text)['id']
    for _ in range(tries):  # Meta recommends waiting about 30 seconds before publishing a container
        status = call('GET', f'v1.0/{container}', token, fields='status').get('status')
        if status == 'FINISHED': break
        if status in ('ERROR', 'EXPIRED'): raise RuntimeError(f'Threads could not process the picture ({status}).')
        time.sleep(wait)
    else:
        raise RuntimeError('Threads took too long to process the picture.')
    return call('POST', f'{uid}/threads_publish', token, creation_id=container)['id']


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--site', default='site'); ap.add_argument('--check', action='store_true'); ap.add_argument('--launch', action='store_true')
    a = ap.parse_args()
    seed, now = os.environ.get('THREADS_TOKEN', '').strip(), datetime.now(timezone.utc)
    if not seed:
        if a.check: raise SystemExit('THREADS_TOKEN is not set.')
        print('Threads not set up; nothing posted.'); return 0
    try:
        token = current_token(seed, now)
        me = call('GET', 'v1.0/me', token, fields='id,username')
    except RuntimeError as e:
        if 'token' in str(e).lower():
            from policy_watch import alert
            alert('threads-token', 'Threads token refused: posting stopped', f'{e}\n\nMake a new long-lived Threads token, '
                  'update the THREADS_TOKEN secret, run threads-check, then close this issue.')
        raise
    if a.check:
        call('GET', f"v1.0/{me['id']}/threads_publishing_limit", token, fields='quota_usage')
        print(f"Connected to Threads account @{me['username']}; publishing permission works. Nothing was posted.")
        return 0
    entries = call('GET', f"v1.0/{me['id']}/threads", token, fields='text,timestamp', limit=25).get('data', [])
    todo = plan(a.site, '\n'.join(e.get('text', '') for e in entries), entries, datetime.now(), text='text', when='timestamp', platform='threads', launch=a.launch)
    if not todo: print('Nothing new to post on Threads.')
    failed = 0
    for tag, caption, card, link in todo:
        try:
            cards = card()
            jpeg = to_jpeg(to_portrait(cards[0] if isinstance(cards, list) else cards))   # shortcut: first card only, Threads carousels later
            publish(f"v1.0/{me['id']}", token, host(jpeg, card_key(tag, jpeg)), thread_text(caption, track(link, 'th', tag, datetime.now())))
            print('Posted to Threads:', tag); after_post(tag, 'threads')
        except (RuntimeError, ValueError) as e:   # one bad post never stops the others
            print(e); failed += 1
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
