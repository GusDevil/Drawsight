#!/usr/bin/env python3
"""Weekly check of the Facebook Page key (FB_PAGE_TOKEN) that posts to Facebook and Instagram. The Page key itself never expires,
but Meta stops its data access about 90 days after the owner last reconnected the app (next: around Mar 28, 2027), and a key can be
switched off at any time. This fails, so the failure alert reaches Ian, when the key no longer works or its data access ends within
30 days. It prints only dates and Meta's status, never the key."""
import json, os, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

GRAPH = 'https://graph.facebook.com/v26.0'
WARN = timedelta(days=30)


def problem(info, now):
    """What needs Ian, or '' (info: Meta's debug_token data for the key)."""
    if not info.get('is_valid'):
        return 'Meta says the Facebook Page key no longer works. Reconnect the DrawSight app in Meta and save the new FB_PAGE_TOKEN secret.'
    for field, what in (('data_access_expires_at', 'data access'), ('expires_at', 'key')):
        at = int(info.get(field) or 0)   # 0 means it never expires
        if at and datetime.fromtimestamp(at, timezone.utc) - now < WARN:
            day = datetime.fromtimestamp(at, timezone.utc).strftime('%b %-d, %Y')
            return f'The Facebook Page {what} ends on {day}. Reconnect the DrawSight app in Meta before then so posting keeps working.'
    return ''


def main():
    token = os.environ.get('FB_PAGE_TOKEN', '').strip()
    if not token:
        print('No FB_PAGE_TOKEN secret: nothing to check.'); return
    url = f'{GRAPH}/debug_token?' + urllib.parse.urlencode({'input_token': token, 'access_token': token})
    try:
        with urllib.request.urlopen(url, timeout=30) as r: info = json.load(r).get('data', {})
    except urllib.error.HTTPError as e:   # Meta's reason, never the key
        info = {'is_valid': False}; print('Meta refused the check: HTTP', e.code, json.loads(e.read() or b'{}').get('error', {}).get('message', ''))
    now = datetime.now(timezone.utc)
    for field in ('expires_at', 'data_access_expires_at'):
        at = int(info.get(field) or 0)
        print(f"{field}: {'never' if not at else datetime.fromtimestamp(at, timezone.utc).date()}")
    why = problem(info, now)
    if why:
        print(f'::error::{why}'); sys.exit(1)
    print('Facebook Page key ok.')


if __name__ == '__main__':
    main()
