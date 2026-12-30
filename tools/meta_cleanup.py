#!/usr/bin/env python3
"""Remove Facebook and Instagram posts nobody saw (owner, 2026-12-29: "remove all non performing reels and stories and posts
with 0 views and engagements from fb and ig", "Just delete them I trust you only all non performing ones", "At least 6 hrs old").

A post is removed only if ALL hold:
- it is at least 6 hours old;
- Meta returned its views (Facebook post_media_view, Instagram views) as a number, and that number is 0;
- it has 0 reactions/likes, 0 comments, 0 shares and (Instagram) 0 saves from other people: our own first comment, French
  comment and likes don't count (owner, 2026-12-29);
- it is not pinned.
Any post whose numbers Meta didn't return (an error, an empty answer) is kept and counted as "missing data". Telegram is never
touched. Stories expire on their own after 24 hours and aren't listed by these endpoints.

Before deleting, each post's id, platform, date, caption, link and media are saved to `cleanup/` (kept as a workflow artifact)
and listed in a `deleted-posts` GitHub issue. Runs once: if that issue exists, it does nothing.
Usage: meta_cleanup.py [--dry-run]
"""
import argparse, json, os, sys, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facebook_post import graph  # noqa: E402

MIN_AGE = timedelta(hours=6)
OUT = Path('cleanup')


def pages(path, token, **params):
    """Every item of a Graph API list (follows paging.next)."""
    data = graph('GET', path, token, limit=100, **params)
    yield from data.get('data', [])
    while (nxt := (data.get('paging') or {}).get('next')):
        with urllib.request.urlopen(nxt, timeout=60) as r: data = json.load(r)
        yield from data.get('data', [])


def metric(path, token, name):
    """The metric's value as Meta returned it, or None when Meta returned nothing usable (kept as missing data)."""
    try:
        data = graph('GET', f'{path}/insights', token, metric=name).get('data', [])
    except RuntimeError as e:
        print(f'{path} {name}: unavailable ({str(e)[:100]})'); return None
    v = (data[0].get('values') or [{}])[0].get('value') if data else None
    return v if isinstance(v, (int, float)) else None


def old_enough(ts, now): return now - datetime.fromisoformat(ts.replace('+0000', '+00:00')) >= MIN_AGE


def facebook(page, token, now):
    out = []
    try: posts = list(pages(f'{page}/posts', token, fields='id,message,created_time,permalink_url,is_pinned,full_picture,shares,reactions.summary(total_count),comments.summary(total_count)'))
    except RuntimeError: posts = list(pages(f'{page}/posts', token, fields='id,message,created_time,permalink_url,full_picture,shares,reactions.summary(total_count),comments.summary(total_count)'))
    for p in posts:
        r = {'platform': 'facebook', 'id': p['id'], 'at': p['created_time'], 'caption': p.get('message') or '', 'link': p.get('permalink_url'),
             'media': p.get('full_picture'), 'pinned': bool(p.get('is_pinned')), 'engagement': (p.get('shares') or {}).get('count') or 0}   # Meta leaves `shares` out when there are none
        r['views'] = metric(p['id'], token, 'post_media_view') if old_enough(r['at'], now) and not r['pinned'] else 'skip'
        if r['views'] == 0:   # only other people's comments and reactions count (owner: our own first comment and likes don't)
            try:
                r['engagement'] += sum(((c.get('from') or {}).get('id') != page) for c in pages(f"{p['id']}/comments", token, fields='from{id}'))
                r['engagement'] += sum(x.get('id') != page for x in pages(f"{p['id']}/reactions", token, fields='id'))
            except RuntimeError as e:
                print(f"{p['id']}: comments or reactions unavailable ({str(e)[:100]})"); r['views'] = None
        out.append(r)
    return out


def instagram(page, token, now):
    acct = graph('GET', page, token, fields='instagram_business_account').get('instagram_business_account')
    if not acct: return []
    me = graph('GET', acct['id'], token, fields='username').get('username')
    out = []
    for m in pages(f"{acct['id']}/media", token, fields='id,caption,timestamp,permalink,media_url,thumbnail_url,like_count,comments_count'):
        r = {'platform': 'instagram', 'id': m['id'], 'at': m['timestamp'], 'caption': m.get('caption') or '', 'link': m.get('permalink'),
             'media': m.get('media_url') or m.get('thumbnail_url'), 'pinned': False,
             'engagement': m.get('like_count') or 0}   # Instagram doesn't say who liked; comments are counted below without our own
        if not old_enough(r['at'], now): r['views'] = 'skip'; out.append(r); continue
        r['views'] = metric(m['id'], token, 'views')
        for name in ('shares', 'saved'):
            v = metric(m['id'], token, name)
            if v is None: r['views'] = None   # any missing number: kept
            else: r['engagement'] += v
        if r['views'] == 0:
            try: r['engagement'] += sum(c.get('username') != me for c in pages(f"{m['id']}/comments", token, fields='username'))
            except RuntimeError as e: print(f"{m['id']}: comments unavailable ({str(e)[:100]})"); r['views'] = None
        out.append(r)
    return out


def pick(rows):
    """(to delete, kept for missing data)."""
    cut = [r for r in rows if r['views'] == 0 and r['engagement'] == 0 and not r['pinned']]
    return cut, [r for r in rows if r['views'] is None]


def save(r):
    OUT.mkdir(exist_ok=True)
    base = OUT / f"{r['platform']}-{r['id']}"
    base.with_suffix('.json').write_text(json.dumps(r, ensure_ascii=False, indent=1))
    if r.get('media'):
        try:
            with urllib.request.urlopen(r['media'], timeout=60) as resp: base.with_suffix('.media').write_bytes(resp.read())
        except Exception as e: print(f"{r['id']}: media not saved ({e})")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    page, token = os.environ.get('FB_PAGE_ID', '').strip(), os.environ.get('FB_PAGE_TOKEN', '').strip()
    if not (page and token): print('Facebook not set up.'); return 0
    from policy_watch import gh, repo
    if not a.dry_run and gh('GET', f'/repos/{repo()}/issues?labels=deleted-posts&state=all&per_page=1'): print('Clean-up already done.'); return 0
    now = datetime.now(timezone.utc)
    rows = facebook(page, token, now) + instagram(page, token, now)
    cut, missing = pick(rows)
    print(f'{len(rows)} posts checked; {len(cut)} to delete; {len(missing)} kept for missing data.')
    done = []
    for r in cut:
        save(r)
        if a.dry_run: continue
        try: graph('DELETE', r['id'], token); done.append(r); print('Deleted', r['platform'], r['id'])
        except RuntimeError as e: print(f"{r['platform']} {r['id']}: not deleted ({str(e)[:150]})")
    if a.dry_run: return 0
    count = {p: sum(r['platform'] == p for r in done) for p in ('facebook', 'instagram')}
    lines = [f"Deleted {len(done)} posts with 0 views and 0 engagement, at least 6 hours old (owner's yes, 2026-12-29): "
             f"Facebook {count['facebook']}, Instagram {count['instagram']}. Kept for missing data: {len(missing)}. "
             f"Each post's caption, link and media are in this run's `cleanup-record` artifact.", '',
             '| Platform | Posted | Caption | Id |', '|---|---|---|---|']
    lines += [f"| {r['platform']} | {r['at'][:16]} | {r['caption'].splitlines()[0][:80].replace('|', '/') if r['caption'] else ''} | {r['id']} |" for r in done]
    from social_report import open_issue
    open_issue({'title': f"Deleted posts: {len(done)} ({now:%Y-%m-%d})", 'body': '\n'.join(lines), 'labels': ['deleted-posts']}, 'deleted-posts', '6e7781')
    return 0


if __name__ == '__main__':
    sys.exit(main())
