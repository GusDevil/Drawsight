#!/usr/bin/env python3
"""Post the same DrawSight cards to Instagram, after the Facebook step of each machine run.

Instagram's API only takes a public image address, so each card is saved as a JPEG to the DrawSight image host
(the site Worker's /cards/ path, backed by the drawsight-cards R2 bucket) and Instagram fetches it from there. Uploads
are authorised with this workflow's GitHub OIDC token, which the Worker verifies, so no upload key exists. What to post comes from the same
rules as Facebook (tools/facebook_post.py `due`, including policy holds); the account's own recent captions are the
record of what was posted, so nothing goes out twice and a post that failed is retried on the next run.

Needs FB_PAGE_ID and FB_PAGE_TOKEN (the Page token, which must also carry instagram_basic and
instagram_content_publish), an Instagram professional account linked to the Page, and the workflow permission
id-token: write. Without them it posts nothing and prints what it would post.
Usage: instagram_post.py [--check] [--site site]
"""
import argparse, hashlib, io, json, os, re, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from machine_state import CARDS_BASE, OIDC_VARS, oidc_token, state  # noqa: E402,F401
from facebook_post import GOLD, GRAPH, INK, localized, MAX_REPLIES, COMMENT_DAYS, after_post, classify, graph, plan, no_links, record_demand, round_card, rupload, topics_of, voiced  # noqa: E402
from reels import story  # noqa: E402

HASHTAGS = '#ExpressEntry #CanadaImmigration #CRS #CanadaPR'   # Instagram allows at most 5 hashtags per post; never #cdnpoli (political)


def ig_caption(caption):
    """Instagram captions cannot carry links, so the Facebook 'first comment' line points to the bio link instead."""
    caption = caption.replace('the link is in the first comment.', 'search its title on canada.ca.')  # an IRCC release
    caption = re.sub(r'(are|is) in the first comment\.', r'\1 on the site: link in bio.', caption)
    caption = localized(caption, 'bio')   # French and Spanish posts
    return f"{no_links(caption, 'instagram')}\n\n{HASHTAGS}"


def to_jpeg(png):
    """Instagram publishes JPEG only."""
    out = io.BytesIO()
    Image.open(io.BytesIO(png)).convert('RGB').save(out, 'JPEG', quality=92)
    return out.getvalue()


def to_portrait(png):
    """A square card centred on a 4:5 (1080x1350) canvas: Instagram's tallest feed shape, with every line of text
    inside the centred 3:4 area the profile grid shows."""
    square = Image.open(io.BytesIO(png)).convert('RGB')
    im = Image.new('RGB', (1080, 1350), INK); im.paste(square, (0, 135))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 135, 1080, 149], fill=INK)   # the square's own top rule moves to the top of the taller card
    d.rectangle([0, 0, 1080, 14], fill=GOLD)
    out = io.BytesIO(); im.save(out, 'PNG'); return out.getvalue()


def card_key(tag, jpeg):
    return f"cards/{re.sub(r'[^a-z0-9]+', '-', tag.lower()).strip('-')}-{hashlib.sha256(jpeg).hexdigest()[:10]}.jpg"


def host(jpeg, key, method='PUT'):
    """Upload (or delete) a card on the image host and return its public address."""
    url = f'{CARDS_BASE}/{key}'
    req = urllib.request.Request(url, data=jpeg if method == 'PUT' else None, method=method, headers={
        'Authorization': f'Bearer {oidc_token()}', 'Content-Type': 'video/mp4' if key.endswith('.mp4') else 'image/jpeg', 'User-Agent': 'DrawSight-cards'})
    try:
        urllib.request.urlopen(req, timeout=60).close()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'Image host refused {method} {key}: HTTP {e.code} {e.read()[:200].decode(errors="replace")}') from None
    return url


def ig_account(page, token):
    acct = graph('GET', page, token, fields='instagram_business_account').get('instagram_business_account')
    if not acct: raise RuntimeError('No Instagram professional account is linked to the Facebook Page.')
    return acct['id']




def ig_safe(video, crf=23, maxrate='4M'):
    """The Reel re-encoded to Instagram's published spec (H.264 high 4.1, yuv420p, 30 fps, AAC 48 kHz, faststart, no extra boxes).
    Instagram refused every upload over about 10 MB with ProcessingFailedError (Dec 29 to Jan 1; 4 to 8 MB went through), so the
    quality is set by CRF, which keeps flat graphics sharp at a fraction of the size; the original goes when ffmpeg can't run."""
    import subprocess, tempfile
    try:
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / 'in.mp4', Path(d) / 'out.mp4'
            src.write_bytes(video)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-map', '0:v:0', '-map', '0:a:0', '-map_metadata', '-1',
                            '-c:v', 'libx264', '-profile:v', 'high', '-level', '4.1', '-pix_fmt', 'yuv420p', '-r', '30', '-g', '60',
                            '-crf', str(crf), '-maxrate', maxrate, '-bufsize', '8M', '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-b:a', '128k',
                            '-movflags', '+faststart', str(out)], check=True, capture_output=True, timeout=300)
            return out.read_bytes()
    except Exception as e:
        print('Instagram re-encode skipped, sending the original:', repr(e)[:160]); return video


def video_container(ig, token, video, **fields):
    """An Instagram video container. Instagram fetches the Reel from our own host (video_url): its resumable upload
    (rupload) refused every Reel with ProcessingFailedError from Dec 29 on, whatever the size or encoding. rupload
    stays as the fallback for when the host can't take the file."""
    try:   # only the host's own failures fall back; a Graph error on the container stays as it is
        url = host(video, f"cards/reel-{hashlib.sha256(video).hexdigest()[:16]}.mp4")
    except (RuntimeError, OSError) as e:   # OSError: connection refused, timeout, DNS
        print('Video host unavailable, using the resumable upload:', str(e)[:160])
    else:
        return graph('POST', f'{ig}/media', token, video_url=url, **fields)['id']
    c = graph('POST', f'{ig}/media', token, upload_type='resumable', **fields)
    rupload(f"https://rupload.facebook.com/ig-api-upload/{GRAPH.rsplit('/', 1)[1]}/{c['id']}", token, video)
    return c['id']


def publish_reel(ig, token, video, caption, smaller=None):
    """A Reel, shown in Feed and Reels. If Instagram refuses it (upload or processing, both before media_publish, so
    nothing went out), `smaller()` gives a lighter encode for one more try on a new container."""
    for attempt in (0, 1):
        try:
            return finish(ig, token, video_container(ig, token, video, media_type='REELS', caption=caption, share_to_feed='true'), wait=5, tries=60)
        except RuntimeError as e:
            if attempt or not smaller or not str(e).startswith(('Video upload', 'Instagram could not process')): raise
            print(f'Instagram refused {len(video) / 1e6:.1f} MB; trying a lighter encode:', str(e)[:120]); video = smaller()


def publish_video_story(ig, token, video):
    """A Reel also as a video Story (owner, 2026-12-29: video first in every format, Stories included)."""
    return finish(ig, token, video_container(ig, token, video, media_type='STORIES'), wait=5, tries=60)


def publish(ig, token, image_url, caption, wait=2, tries=15, story=False):
    """One picture, or a carousel when `image_url` is a list (each picture a carousel item, then one carousel post);
    with story=True, one picture as a Story (24 hours, followers first)."""
    if story:
        container = graph('POST', f'{ig}/media', token, image_url=image_url, media_type='STORIES')['id']
    elif isinstance(image_url, list):
        children = [graph('POST', f'{ig}/media', token, image_url=u, is_carousel_item='true')['id'] for u in image_url]
        container = graph('POST', f'{ig}/media', token, media_type='CAROUSEL', children=','.join(children), caption=caption)['id']
    else:
        container = graph('POST', f'{ig}/media', token, image_url=image_url, caption=caption)['id']
    return finish(ig, token, container, wait, tries)


def finish(ig, token, container, wait, tries):
    for _ in range(tries):  # Instagram fetches and processes the picture before it can be published
        status = graph('GET', container, token, fields='status_code').get('status_code')
        if status == 'FINISHED': break
        if status in ('ERROR', 'EXPIRED'): raise RuntimeError(f'Instagram could not process the media ({status}).')
        time.sleep(wait)
    else:
        raise RuntimeError('Instagram took too long to process the media.')
    for attempt in range(6):   # a FINISHED container can still answer 'Media ID is not available' (code 9007) for a few seconds
        try:
            return graph('POST', f'{ig}/media_publish', token, creation_id=container)['id']
        except RuntimeError as e:
            if 'code 9007' not in str(e) or attempt == 5: raise
            time.sleep(max(wait, 5))


def ig_comment_actions(comments, username):
    """(comment id, action, reply) for top-level comments not yet handled: never our own, hidden or already answered."""
    out = []
    for c in comments:
        if c.get('username') == username or c.get('hidden'): continue
        if any(r.get('username') == username for r in (c.get('replies') or {}).get('data', [])): continue
        action, reply = classify(c.get('text', ''))
        if action != 'skip': out.append((c['id'], action, reply))
    return out


def answer_ig_comments(ig, token, username, media, now):
    """Answer questions with the matching page and hide service sellers on recent posts (same rules as Facebook)."""
    done, asked = 0, []
    for m in media:
        if done >= MAX_REPLIES: break
        try:
            if datetime.fromisoformat(m['timestamp'].replace('+0000', '+00:00')) < now - timedelta(days=COMMENT_DAYS): continue
        except (KeyError, ValueError):
            continue
        comments = graph('GET', f"{m['id']}/comments", token, fields='id,text,username,hidden,replies{username}', limit=50).get('data', [])
        texts = {c['id']: c.get('text', '') for c in comments}
        for cid, action, reply in ig_comment_actions(comments, username):
            if done >= MAX_REPLIES: break
            if action == 'hide': graph('POST', cid, token, hide='true'); print('Hid an Instagram comment selling services')
            else: graph('POST', f'{cid}/replies', token, message=reply); print('Answered an Instagram question'); asked += topics_of(texts.get(cid))
            done += 1
    record_demand(asked, now)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--site', default='site'); ap.add_argument('--check', action='store_true'); ap.add_argument('--launch', action='store_true')
    a = ap.parse_args()
    page, token = os.environ.get('FB_PAGE_ID', '').strip(), os.environ.get('FB_PAGE_TOKEN', '').strip()
    ready = bool(page and token) and all(os.environ.get(v) for v in OIDC_VARS)
    if a.check:
        jpeg = to_jpeg(round_card(json.load(open(f'{a.site}/data/rounds.json'))[-1]))
        url = host(jpeg, card_key('check', jpeg))
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'DrawSight-cards'}), timeout=30) as r:
            assert r.read() == jpeg, 'the image host returned different bytes'
        host(jpeg, card_key('check', jpeg), method='DELETE')
        print('Image host works: uploaded, read back publicly and deleted', url)
        if not (page and token): raise SystemExit('FB_PAGE_ID and FB_PAGE_TOKEN are not set.')
        ig = ig_account(page, token)
        print('Connected to Instagram account:', graph('GET', ig, token, fields='username').get('username'))
        graph('GET', f'{ig}/content_publishing_limit', token, fields='quota_usage')
        print('Publishing permission works. Nothing was posted.')
        return 0
    ig, posted, media = None, '', []
    if ready:
        ig = ig_account(page, token)
        # 50: the last few days at 6+ posts a day, so nothing already posted is offered again
        media = graph('GET', f'{ig}/media', token, fields='id,caption,timestamp,media_product_type', limit=50).get('data', [])
        posted = '\n'.join(m.get('caption', '') for m in media)
    todo = plan(a.site, posted, media, datetime.now(), text='caption', when='timestamp', platform='instagram', launch=a.launch)
    if not todo: print('Nothing new to post on Instagram.')
    failed = 0
    for tag, caption, card, _link in todo:
        if not ready:
            print(f'Instagram not set up; would post {tag}:\n{ig_caption(caption)}\n'); continue
        try:
            import motion_reel; motion_reel.LAST_FR = None
            cards = card()
            if isinstance(cards, dict):
                safe = ig_safe(cards['video'])   # encoded once, for the Reel and the Story
                reel = publish_reel(ig, token, safe,   # not `media`: that list feeds the comment answers below
                                      ig_caption(voiced(caption, cards)), smaller=lambda v=cards['video']: ig_safe(v, crf=28, maxrate='2500k'))
                if motion_reel.LAST_FR:   # owner, 2026-12-29: French for Instagram without crowding the video; the Reel and caption stay English
                    try: graph('POST', f'{reel}/comments', token, message=motion_reel.LAST_FR[:2200])
                    except (RuntimeError, ValueError) as e: print('French comment not posted:', e)
                from reels import save_pack; save_pack(tag, caption, cards['video'])
                try: publish_video_story(ig, token, safe); print('Video Story posted:', tag)
                except (RuntimeError, ValueError) as e: print('Video Story not posted:', e)   # the Reel is out either way
            else:
                jpegs = [to_jpeg(to_portrait(c)) for c in (cards if isinstance(cards, list) else [cards])]
                urls = [host(j, card_key(f'{tag}-{i}', j)) for i, j in enumerate(jpegs)]
                publish(ig, token, urls if isinstance(cards, list) else urls[0], ig_caption(caption))
            print('Posted to Instagram:', tag); after_post(tag, 'instagram')
            if not isinstance(cards, dict):
                try:  # every feed post also as a Story (first card), so followers see it first
                    j = story(cards[0] if isinstance(cards, list) else cards); publish(ig, token, host(j, card_key(f'{tag}-story', j)), '', story=True)
                    print('Story posted:', tag)
                except (RuntimeError, ValueError) as e:
                    print('Story not posted:', e)
        except (RuntimeError, ValueError) as e:   # one bad post never stops the others
            print(e); failed += 1
    if ready:
        try:
            answer_ig_comments(ig, token, graph('GET', ig, token, fields='username').get('username'), media[:25], datetime.now(timezone.utc))
        except RuntimeError as e:  # comments never stop the posts
            print('Instagram comment handling stopped:', e)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
