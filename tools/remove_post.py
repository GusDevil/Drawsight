#!/usr/bin/env python3
"""Remove a post the machine published, everywhere it went, by its first line (its tag): Facebook Page posts,
Instagram feed media and the Telegram channel. Used to take down a duplicate or a superseded post. Run by hand
through .github/workflows/remove-post.yml; it only ever deletes posts whose first line is exactly the given tag.
Usage: remove_post.py --tag "Next week's forecast, December 26, 2026" [--dry-run]
"""
import argparse, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facebook_post import graph  # noqa: E402

first = lambda text: (text or '').split('\n')[0].strip()


def facebook(page, token, tag, dry):
    gone = 0
    for p in graph('GET', f'{page}/posts', token, fields='id,message', limit=50).get('data', []):
        if first(p.get('message')) == tag:
            if not dry: graph('DELETE', p['id'], token)
            print(('Would remove' if dry else 'Removed'), 'Facebook post', p['id']); gone += 1
    return gone


def instagram(page, token, tag, dry):
    acct = graph('GET', page, token, fields='instagram_business_account').get('instagram_business_account')
    gone = 0
    for m in (graph('GET', f"{acct['id']}/media", token, fields='id,caption', limit=50).get('data', []) if acct else []):
        if first(m.get('caption')) == tag:
            if not dry: graph('DELETE', m['id'], token)   # IG Media Deleting API (Dec 2025)
            print(('Would remove' if dry else 'Removed'), 'Instagram post', m['id']); gone += 1
    return gone


def telegram(token, channel, tag, dry):
    """Recent channel posts reach the bot as updates (about 24 hours); older ones must be deleted in the app."""
    from telegram_post import bot
    gone = 0
    for u in bot('getUpdates', token, {'allowed_updates': ['channel_post']}):
        post = u.get('channel_post') or {}
        if first(post.get('caption') or post.get('text')) == tag and ('@' + (post.get('chat') or {}).get('username', '')).lower() == channel.lower():
            if not dry: bot('deleteMessage', token, {'chat_id': channel, 'message_id': post['message_id']})
            print(('Would remove' if dry else 'Removed'), 'Telegram message', post['message_id']); gone += 1
    return gone


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--tag', required=True); ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    tag = a.tag.strip()
    if len(tag) < 12: raise SystemExit('Give the full first line of the post.')   # never a broad match
    page, token = os.environ.get('FB_PAGE_ID', '').strip(), os.environ.get('FB_PAGE_TOKEN', '').strip()
    n = 0
    if page and token:
        n += facebook(page, token, tag, a.dry_run)
        n += instagram(page, token, tag, a.dry_run)
    tg, ch = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip(), os.environ.get('TELEGRAM_CHANNEL', '').strip()
    if tg and ch:
        try: n += telegram(tg, ch, tag, a.dry_run)
        except RuntimeError as e: print('Telegram:', e)
    print(f'{n} post(s) matched "{tag}".')
    return 0


if __name__ == '__main__':
    sys.exit(main())
