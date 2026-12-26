#!/usr/bin/env python3
"""Measure how each post did, so the brain and the owner can see what works.

Every evening (21:00-21:59 Toronto) it saves each recent post's results to the machine's private state
(state/insights.json): Facebook reactions, comments and shares; Instagram reach, saves, shares, views and
interactions (IG media insights). On Sundays it also opens a `social-report` GitHub issue with the week's posts
ranked by how much they were shared and saved, which GitHub emails to the owner. Never posts anything publicly.
Usage: social_report.py [--force] [--weekly]
"""
import argparse, os, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facebook_post import graph  # noqa: E402
import machine_state  # noqa: E402

IG_METRICS = 'reach,saved,shares,views,total_interactions'
KEEP_DAYS = 90


def fb_results(page, token, since):
    posts = graph('GET', f'{page}/posts', token, limit=50, since=int(since.timestamp()),
                  fields='id,message,created_time,shares,reactions.summary(total_count),comments.summary(total_count)').get('data', [])
    return [{'platform': 'facebook', 'id': p['id'], 'title': (p.get('message') or '').split('\n')[0][:120], 'at': p['created_time'],
             'reactions': p.get('reactions', {}).get('summary', {}).get('total_count', 0),
             'comments': p.get('comments', {}).get('summary', {}).get('total_count', 0),
             'shares': (p.get('shares') or {}).get('count', 0)} for p in posts]


def ig_results(page, token, since):
    acct = graph('GET', page, token, fields='instagram_business_account').get('instagram_business_account')
    if not acct: return []
    out = []
    for m in graph('GET', f"{acct['id']}/media", token, fields='id,caption,timestamp', limit=50).get('data', []):
        if datetime.fromisoformat(m['timestamp'].replace('+0000', '+00:00')) < since: continue
        row = {'platform': 'instagram', 'id': m['id'], 'title': (m.get('caption') or '').split('\n')[0][:120], 'at': m['timestamp']}
        try:
            for metric in graph('GET', f"{m['id']}/insights", token, metric=IG_METRICS).get('data', []):
                row[metric['name']] = (metric.get('values') or [{}])[0].get('value', 0)
        except RuntimeError as e:  # a metric Meta changed never stops the rest
            row['error'] = str(e)[:120]
        out.append(row)
    return out


def score(r):
    """Shares and saves weigh most (they reach new people); per person reached when reach is known."""
    s = 3 * r.get('shares', 0) + 2 * r.get('saved', 0) + r.get('comments', 0) + 0.5 * r.get('reactions', 0)
    return s / r['reach'] * 100 if r.get('reach') else s


def weekly_issue(rows, today):
    rows = sorted(rows, key=score, reverse=True)
    lines = [f"Posts from the 7 days to {today}, best first (shares and saves weigh most; Instagram scores are per 100 people reached).", '',
             '| Platform | Post | Reach | Shares | Saves | Comments | Reactions | Score |', '|---|---|---|---|---|---|---|---|']
    for r in rows:
        lines.append(f"| {r['platform']} | {r['title'].replace('|', '/')} | {r.get('reach', '')} | {r.get('shares', 0)} | {r.get('saved', '')} | "
                     f"{r.get('comments', '')} | {r.get('reactions', '')} | {score(r):.1f} |")
    lines += ['', 'The brain does not change any rule from one week of results; changes are adopted only after they win on later weeks.']
    return {'title': f'Weekly social report: week to {today}', 'body': '\n'.join(lines), 'labels': ['social-report']}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--force', action='store_true'); ap.add_argument('--weekly', action='store_true')
    a = ap.parse_args()
    now = datetime.now()
    if not a.force and now.hour != 21:
        return 0
    page, token = os.environ.get('FB_PAGE_ID', '').strip(), os.environ.get('FB_PAGE_TOKEN', '').strip()
    if not (page and token and machine_state.available()):
        print('Social report not set up.'); return 0
    since = datetime.now(timezone.utc) - timedelta(days=7)
    rows = fb_results(page, token, since) + ig_results(page, token, since)
    st = machine_state.state('insights')
    history = [h for h in st.get('days', []) if h['date'] >= (now.date() - timedelta(days=KEEP_DAYS)).isoformat() and h['date'] != now.date().isoformat()]
    machine_state.state('insights', {'days': history + [{'date': now.date().isoformat(), 'posts': rows}]})
    print(f'Saved results for {len(rows)} posts.')
    if a.weekly or now.isoweekday() == 7:
        import urllib.error
        from policy_watch import gh, repo
        issue = weekly_issue(rows, now.date().isoformat())
        if any(i['title'] == issue['title'] for i in gh('GET', f'/repos/{repo()}/issues?labels=social-report&state=all&per_page=10') or []):
            return 0
        try: gh('POST', f'/repos/{repo()}/labels', {'name': 'social-report', 'color': '096a5c', 'description': 'Weekly social results'})
        except urllib.error.HTTPError as e:
            if e.code != 422: raise
        gh('POST', f'/repos/{repo()}/issues', issue)
        print('Weekly report opened.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
