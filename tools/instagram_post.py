#!/usr/bin/env python3
"""Post the same DrawSight cards to Instagram, after the Facebook step of each machine run.

Instagram's API only takes a public image address, so each card is saved as a JPEG to the DrawSight image host
(a Cloudflare R2 bucket on its own subdomain) and Instagram fetches it from there. What to post comes from the same
rules as Facebook (tools/facebook_post.py `due`, including policy holds); the account's own recent captions are the
record of what was posted, so nothing goes out twice and a post that failed is retried on the next run.

Needs FB_PAGE_ID and FB_PAGE_TOKEN (the Page token, which must also carry instagram_basic and
instagram_content_publish), an Instagram professional account linked to the Page, and the image host:
R2_ENDPOINT, R2_BUCKET, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY and CARDS_BASE_URL (e.g. https://cards.expressentrydrawsight.com).
Without them it posts nothing and prints what it would post.
Usage: instagram_post.py [--check] [--site site]
"""
import argparse, hashlib, io, json, os, re, subprocess, sys, tempfile, time
from datetime import datetime
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facebook_post import due, graph, round_card  # noqa: E402
from policy_watch import is_held  # noqa: E402

HASHTAGS = '#ExpressEntry #CanadaImmigration #CRSscore'   # Instagram allows at most 5 hashtags per post
HOST_VARS = ('R2_ENDPOINT', 'R2_BUCKET', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'CARDS_BASE_URL')


def ig_caption(caption):
    """Instagram captions cannot carry links, so the Facebook 'first comment' line points to the bio link instead."""
    caption = caption.replace('are in the first comment.', 'are on the site: link in bio.')
    return f'{caption}\n\n{HASHTAGS}'


def to_jpeg(png):
    """Instagram publishes JPEG only."""
    out = io.BytesIO()
    Image.open(io.BytesIO(png)).convert('RGB').save(out, 'JPEG', quality=92)
    return out.getvalue()


def card_key(tag, jpeg):
    return f"cards/{re.sub(r'[^a-z0-9]+', '-', tag.lower()).strip('-')}-{hashlib.sha256(jpeg).hexdigest()[:10]}.jpg"


def aws(*args):
    env = {**os.environ, 'AWS_ACCESS_KEY_ID': os.environ['R2_ACCESS_KEY_ID'], 'AWS_SECRET_ACCESS_KEY': os.environ['R2_SECRET_ACCESS_KEY'],
           'AWS_DEFAULT_REGION': 'auto', 'AWS_EC2_METADATA_DISABLED': 'true'}
    r = subprocess.run(['aws', 's3', *args, '--endpoint-url', os.environ['R2_ENDPOINT'], '--no-progress'],
                       env=env, capture_output=True, text=True, timeout=120)
    if r.returncode: raise RuntimeError(f'Image host refused aws s3 {args[0]}: {r.stderr.strip()[-300:]}')  # never prints keys


def host(jpeg, key):
    """Upload to the image host and return its public address."""
    with tempfile.NamedTemporaryFile(suffix='.jpg') as f:
        f.write(jpeg); f.flush()
        aws('cp', f.name, f"s3://{os.environ['R2_BUCKET']}/{key}", '--content-type', 'image/jpeg', '--cache-control', 'public, max-age=31536000')
    return f"{os.environ['CARDS_BASE_URL'].rstrip('/')}/{key}"


def ig_account(page, token):
    acct = graph('GET', page, token, fields='instagram_business_account').get('instagram_business_account')
    if not acct: raise RuntimeError('No Instagram professional account is linked to the Facebook Page.')
    return acct['id']


def publish(ig, token, image_url, caption, wait=2, tries=15):
    container = graph('POST', f'{ig}/media', token, image_url=image_url, caption=caption)['id']
    for _ in range(tries):  # Instagram fetches and processes the picture before it can be published
        status = graph('GET', container, token, fields='status_code').get('status_code')
        if status == 'FINISHED': break
        if status in ('ERROR', 'EXPIRED'): raise RuntimeError(f'Instagram could not process the picture ({status}).')
        time.sleep(wait)
    else:
        raise RuntimeError('Instagram took too long to process the picture.')
    return graph('POST', f'{ig}/media_publish', token, creation_id=container)['id']


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--site', default='site'); ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    page, token = os.environ.get('FB_PAGE_ID', '').strip(), os.environ.get('FB_PAGE_TOKEN', '').strip()
    ready = bool(page and token) and all(os.environ.get(v, '').strip() for v in HOST_VARS)
    if a.check:
        if not ready: raise SystemExit('Missing: ' + ', '.join(v for v in ('FB_PAGE_ID', 'FB_PAGE_TOKEN', *HOST_VARS) if not os.environ.get(v, '').strip()))
        ig = ig_account(page, token)
        print('Connected to Instagram account:', graph('GET', ig, token, fields='username').get('username'))
        jpeg = to_jpeg(round_card(json.load(open(f'{a.site}/data/rounds.json'))[-1]))
        key = card_key('check', jpeg); print('Image host works:', host(jpeg, key))
        aws('rm', f"s3://{os.environ['R2_BUCKET']}/{key}")
        graph('GET', f'{ig}/content_publishing_limit', token, fields='quota_usage')
        print('Publishing permission works. Nothing was posted.')
        return 0
    load = lambda f: json.load(open(f'{a.site}/data/{f}'))
    ig, posted = None, ''
    if ready:
        ig = ig_account(page, token)
        posted = '\n'.join(m.get('caption', '') for m in graph('GET', f'{ig}/media', token, fields='caption', limit=25).get('data', []))
    todo = due(load('rounds.json'), load('scorecard.json'), load('week.json').get('this_week'), posted, datetime.now())
    if any(t[0].startswith('Week of') for t in todo) and (why := is_held('facebook_week_ahead')):
        print('Week ahead post paused:', why); todo = [t for t in todo if not t[0].startswith('Week of')]
    if not todo: print('Nothing new to post on Instagram.')
    failed = 0
    for tag, caption, card, _link in todo:
        if not ready:
            print(f'Instagram not set up; would post {tag}:\n{ig_caption(caption)}\n'); continue
        try:
            jpeg = to_jpeg(card())
            publish(ig, token, host(jpeg, card_key(tag, jpeg)), ig_caption(caption))
            print('Posted to Instagram:', tag)
        except RuntimeError as e:
            print(e); failed += 1
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
