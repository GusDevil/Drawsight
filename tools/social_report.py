#!/usr/bin/env python3
"""Measure how each post did, so the brain and the owner can see what works.

Every evening (21:00-21:59 Toronto) it saves each recent post's results to the machine's private state
(state/insights.json): Facebook reactions, comments and shares; Facebook views (post_media_view);
Instagram reach, saves, shares, views and interactions, plus follows and profile visits on feed posts (IG media insights;
Meta gives no per-post follows for Reels or Facebook posts). It also learns which post types and hours earn the most
follows, visits, sends, saves and views per person reached (learn(), state/learned.json), and the planner leans toward them. On Sundays it also opens a `social-report` GitHub issue with the week's posts
ranked by how much they were shared and saved, which GitHub emails to the owner. Never posts anything publicly.
Usage: social_report.py [--force] [--weekly]
"""
import argparse, json, os, re, sys
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facebook_post import QUEUE_FILE, graph, kind_of  # noqa: E402
import machine_state, playbook  # noqa: E402

IG_METRICS = 'reach,saved,shares,views,total_interactions'
IG_FEED_ONLY = 'follows,profile_visits'   # Meta: FEED and STORY only, not REELS (IG Media Insights reference, v26.0)
FB_REACH = 'post_total_media_view_unique'   # Graph API v25 replacement for post_impressions_unique
FB_METRICS = ((FB_REACH, 'reach'), ('post_media_view', 'views'))   # views: times the post was played or displayed
TORONTO = ZoneInfo('America/Toronto')
KEEP_DAYS = 60   # one record per post (latest numbers) keeps the state well under its 256 KB cap


def tagged(row, fmt):
    """What the brain learns from: kind of post, format, and the hour it went out (Toronto)."""
    hour = datetime.fromisoformat(row['at'].replace('+0000', '+00:00')).astimezone(TORONTO).hour
    return {**row, 'kind': kind_of(row['title']), 'format': fmt, 'slot': 'morning' if hour < 12 else 'midday' if hour < 15 else 'afternoon' if hour < 17 else 'evening'}


def fb_results(page, token, since):
    base = 'id,message,created_time,shares,reactions.summary(total_count),comments.summary(total_count)'
    try:
        posts = graph('GET', f'{page}/posts', token, limit=50, since=int(since.timestamp()), fields=base + ',attachments{media_type}').get('data', [])
    except RuntimeError:   # format is a nice-to-have; results are not
        posts = graph('GET', f'{page}/posts', token, limit=50, since=int(since.timestamp()), fields=base).get('data', [])
    fmt = lambda p: {'photo': 'image', 'album': 'carousel', 'video': 'reel'}.get(((p.get('attachments') or {}).get('data') or [{}])[0].get('media_type'), 'image')
    rows = [tagged({'platform': 'facebook', 'id': p['id'], 'title': (p.get('message') or '').split('\n')[0][:120], 'at': p['created_time'],
                    'reactions': p.get('reactions', {}).get('summary', {}).get('total_count', 0),
                    'comments': p.get('comments', {}).get('summary', {}).get('total_count', 0),
                    'shares': (p.get('shares') or {}).get('count', 0)}, fmt(p)) for p in posts]
    for metric, key in FB_METRICS:   # reach: Meta's replacement for post reach since 2026 (unique people who viewed the post's media)
        for r in rows:
            try:
                data = graph('GET', f"{r['id']}/insights", token, metric=metric).get('data', [])
                r[key] = (data[0].get('values') or [{}])[0].get('value', 0) if data else 0
            except RuntimeError as e:
                print(f'Facebook {key} unavailable:', str(e)[:120]); break
    return rows


def ig_results(page, token, since):
    acct = graph('GET', page, token, fields='instagram_business_account').get('instagram_business_account')
    if not acct: return []
    out = []
    for m in graph('GET', f"{acct['id']}/media", token, fields='id,caption,timestamp,media_type,media_product_type', limit=50).get('data', []):
        if datetime.fromisoformat(m['timestamp'].replace('+0000', '+00:00')) < since: continue
        fmt = 'reel' if m.get('media_product_type') == 'REELS' else 'carousel' if m.get('media_type') == 'CAROUSEL_ALBUM' else 'image'
        row = tagged({'platform': 'instagram', 'id': m['id'], 'title': (m.get('caption') or '').split('\n')[0][:120], 'at': m['timestamp']}, fmt)
        for metrics in (IG_METRICS,) + ((IG_FEED_ONLY,) if fmt != 'reel' else ()):
            try:
                for metric in graph('GET', f"{m['id']}/insights", token, metric=metrics).get('data', []):
                    row[metric['name']] = (metric.get('values') or [{}])[0].get('value', 0)
            except RuntimeError as e:  # a metric Meta changed never stops the rest
                row['error'] = str(e)[:120]
        out.append(row)
    return out


SRC = {'facebook': 'fb', 'instagram': 'ig', 'threads': 'th', 'bluesky': 'bs', 'telegram': 'tg', 'youtube': 'yt', 'tiktok': 'tt'}


def add_visits(rows, clicks):
    """Website visits counted by the site's /go/ links, credited to the post they came from (platform, kind and
    day). Two posts of the same kind on one platform and day share their visits equally."""
    totals = {}
    for day in clicks.values():
        for key, n in day.items():
            src, post, _page = key.split('/', 2)
            totals[(src, post)] = totals.get((src, post), 0) + n
    groups = {}
    for r in rows:
        post = f"{re.sub(r'[^a-z0-9]+', '-', r.get('kind', kind_of(r['title'])).lower()).strip('-')}-{r['at'][5:7]}{r['at'][8:10]}"
        groups.setdefault((SRC.get(r['platform'], ''), post), []).append(r)
    for key, rs in groups.items():
        for r in rs: r['visits'] = round(totals.get(key, 0) / len(rs), 1)
    return rows


def score(r):
    """Website visits weigh most (the goal), then shares and saves (they reach new people); per 100 people reached when reach is known."""
    s = 4 * r.get('visits', 0) + 3 * r.get('shares', 0) + 2 * r.get('saved', 0) + r.get('comments', 0) + 0.5 * r.get('reactions', 0)
    return s / r['reach'] * 100 if r.get('reach') else s


def breakdown(rows, keys, heading):
    """Average score per group, so formats, kinds and times can be compared (small groups are flagged)."""
    groups = _groups(rows, keys)
    out = [f'**{heading}**', '', '| ' + ' | '.join(k.title() for k in keys) + ' | Posts | Average score |', '|' + '---|' * (len(keys) + 2)]
    for g, sc in sorted(groups.items(), key=lambda x: -sum(x[1]) / len(x[1])):
        out.append('| ' + ' | '.join(g) + f" | {len(sc)}{' (too few to judge)' if len(sc) < 3 else ''} | {sum(sc) / len(sc):.1f} |")
    return out


def held_out(history, keys, min_posts=3, fn=score):
    """Ian's rule: a group counts as better only if it led on earlier weeks AND still leads on the latest week,
    which it was not picked from. Returns (group, earlier average, latest average) or None. `fn` scores a row."""
    days = sorted(r['at'][:10] for r in history)
    if not days or (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days < 21: return None   # three weeks of results first
    cut = (date.fromisoformat(days[-1]) - timedelta(days=6)).isoformat()
    avg = lambda rs: {g: sum(v) / len(v) for g, v in _groups(rs, keys, fn).items() if len(v) >= min_posts}
    early, late = avg([r for r in history if r['at'][:10] < cut]), avg([r for r in history if r['at'][:10] >= cut])
    if len(early) < 2 or len(late) < 2: return None   # leading needs a rival with enough posts on both sides
    best = max(early, key=early.get)
    return (best, early[best], late[best]) if best in late and late[best] == max(late.values()) else None


def per_reach(history, platform):
    """Each post's learning score on one platform: follows, website visits, sends, saves and views per person reached, each
    as a multiple of the average for the same format there (Reels against Reels), weighted by the playbook's learning
    weights. A metric Meta doesn't give for a post (follows on Reels and on Facebook, saves on Facebook) is left out of that
    post's score rather than counted as zero, so no format is marked down for what Meta doesn't report."""
    w = playbook.learning()['weights']
    has = lambda r, k: isinstance(r.get(k), (int, float))
    rows = [r for r in history if r.get('platform') == platform and r.get('reach')]
    rates = {}
    for r in rows:
        for k in w:
            if has(r, k): rates.setdefault((r.get('format'), k), []).append(r[k] / r['reach'])
    mean = {g: sum(v) / len(v) for g, v in rates.items()}
    out = []
    for r in rows:
        parts = [(w[k], r[k] / r['reach'] / mean[(r.get('format'), k)]) for k in w if has(r, k) and mean[(r.get('format'), k)] > 0]
        if parts: out.append({**r, 'ptype': r.get('ptype') or playbook.type_of(r.get('title', '')),
                              'learn': sum(a * b for a, b in parts) / sum(a for a, _ in parts)})
    return out


def rank_types(rows):
    """Post types on one platform ranked by learning score, each pulled toward the platform's average by prior_posts
    imaginary average posts (3 good posts can't outrank 30 steady ones); `adopted` is the leader only when held_out()
    agrees, and only then does the planner lean on the ranking."""
    k = playbook.learning()['prior_posts']
    mean = sum(r['learn'] for r in rows) / len(rows) if rows else 1.0
    groups = {}
    for r in rows: groups.setdefault(r['ptype'], []).append(r['learn'])
    win = held_out(rows, ('ptype',), fn=lambda r: r['learn'])
    return {'scores': {t: {'score': round((sum(v) + k * mean) / (len(v) + k), 3), 'posts': len(v)} for t, v in groups.items()},
            'mean': round(mean, 3), 'adopted': win[0][0] if win else None}


def learn(history, today):
    """What the planner adopts (state/learned.json), recomputed every evening from all kept results:
    - types: post types per platform ranked by per_reach() (follows, visits, sends, saves, views per person reached),
      shrunk toward the average for small samples; the planner leans toward them only once held_out() confirms the leader;
    - slot: the time of day the queue's own posts (the types it chooses when to post) do best by the same score, only when
      held_out() says the leader held on the latest week; format for guides by the report's score, the same way;
    - a fatigue guard: if the median reach per post of the last 14 days is under 70% of the 14 days before (10+ posts
      each), the day's cap drops to 4 posts, under 50% to 3; it lifts by itself when reach recovers (Facebook and Instagram);
    - audience pull per playbook post type (`pull`: sends + saves per reach, with the number of posts), which the playbook's
      score uses once a type has 3 posts."""
    out = {'slot': {}, 'format': {}, 'daily_max': {}, 'as_of': today}
    for platform in ('facebook', 'instagram'):
        guides = [r for r in history if r.get('platform') == platform and r.get('kind') == 'guide']
        win = held_out(guides, ('format',))
        if win: out['format'][platform] = win[0][0]
        try:
            rows = per_reach(history, platform)
            out.setdefault('types', {})[platform] = rank_types(rows)
            chosen = {t for t, v in playbook.load()['types'].items() if v.get('labels')}   # queue posts: the planner picks their hour
            win = held_out([r for r in rows if r['ptype'] in chosen], ('slot',), fn=lambda r: r['learn'])
            if win: out['slot'][platform] = win[0][0]
        except Exception as e: print('Post types and hours not learned:', e)   # the other rules still adopt
        win = held_out([r for r in history if r.get('platform') == platform and r.get('kind') == 'quiz'], ('slot',))
        if win: out.setdefault('quiz_slot', {})[platform] = win[0][0]   # where quizzes do best
        reach = sorted((r['at'][:10], r['reach']) for r in history if r.get('platform') == platform and r.get('reach'))
        cut1, cut0 = (date.fromisoformat(today) - timedelta(days=14)).isoformat(), (date.fromisoformat(today) - timedelta(days=28)).isoformat()
        last, prev = [v for d, v in reach if cut1 <= d < today], [v for d, v in reach if cut0 <= d < cut1]
        if len(last) >= 10 and len(prev) >= 10:
            ratio = sorted(last)[len(last) // 2] / max(sorted(prev)[len(prev) // 2], 1)
            if ratio < 0.7: out['daily_max'][platform] = 3 if ratio < 0.5 else 4
        try: out.setdefault('pull', {})[platform] = playbook.pull(history, platform)
        except Exception as e: print('Audience pull not learned:', e)   # the other rules still adopt
    return out


def _groups(rows, keys, fn=score):
    groups = {}
    for r in rows: groups.setdefault(tuple(r.get(k, '?') for k in keys), []).append(fn(r))
    return groups


def peak_hours(page, token, n=5):
    """The n Toronto hours (10-21) when our Instagram followers are most online, from Meta's online_followers (accounts with
    100+ followers, last 30 days), or None. shortcut: Meta has long keyed these hours in Pacific time; check once data arrives."""
    try:
        acct = graph('GET', page, token, fields='instagram_business_account').get('instagram_business_account')
        if not acct: return None
        data = graph('GET', f"{acct['id']}/insights", token, metric='online_followers', period='lifetime').get('data', [])
        days = [v.get('value') or {} for d in data for v in d.get('values', [])]
    except RuntimeError as e:
        print('Online followers unavailable:', e); return None
    total = {}
    for day in days:
        for h, c in day.items(): total[int(h)] = total.get(int(h), 0) + (c or 0)
    if not any(total.values()): return None
    shift = round((datetime.now(TORONTO).utcoffset() - datetime.now(ZoneInfo('America/Los_Angeles')).utcoffset()).total_seconds() / 3600)
    toronto = {(h + shift) % 24: c for h, c in total.items()}
    return sorted(h for h, _ in sorted(((h, c) for h, c in toronto.items() if 10 <= h <= 21), key=lambda x: -x[1])[:n]) or None


def audience(page, token):
    """Followers per platform today (growth toward platform monetization thresholds, and a plain health check)."""
    out = {}
    try: out['facebook'] = graph('GET', page, token, fields='followers_count').get('followers_count')
    except RuntimeError as e: print('Facebook followers unavailable:', e)
    try:
        acct = graph('GET', page, token, fields='instagram_business_account').get('instagram_business_account')
        if acct: out['instagram'] = graph('GET', acct['id'], token, fields='followers_count').get('followers_count')
    except RuntimeError as e: print('Instagram followers unavailable:', e)
    return {k: v for k, v in out.items() if v is not None}


def readiness(followers, rows):
    """Monetization readiness (nothing is switched on; owner decides, and the 'consideration' question is revisited first):
    audience size and growth, and how many Reels went out and were viewed this week. Thresholds are not hard-coded
    because platforms change and don't all publish them; the owner checks eligibility in each platform's dashboard."""
    days = sorted(followers)
    now, week = (followers[days[-1]] if days else {}), (followers.get(next((d for d in days if d >= (date.fromisoformat(days[-1]) - timedelta(days=7)).isoformat()), ''), {}) if days else {})
    lines = ['**Monetization readiness (not switched on)**', '']
    for p in ('facebook', 'instagram'):
        if p in now: lines.append(f"- {p.title()}: {now[p]:,} followers ({now[p] - week.get(p, now[p]):+,} this week)")
    reels = [r for r in rows if r.get('format') == 'reel']
    lines.append(f"- Reels this week: {len(reels)}, {sum(r.get('views', 0) for r in reels):,} Instagram views. Reels carry most platform payouts; ours are original with no licensed music, which payout programs require.")
    return lines


def site_use(visits, today):
    """Last 7 days of anonymous site totals: page views and calculator uses by where the visit came from."""
    since = (date.fromisoformat(today) - timedelta(days=7)).isoformat()
    by = {}
    for d, counts in visits.items():
        if d < since: continue
        for key, n in counts.items():
            event, _page, src = key.split('/', 2)
            by.setdefault(src, {'view': 0, 'calc': 0})[event] = by.setdefault(src, {'view': 0, 'calc': 0}).get(event, 0) + n
    names = {'fb': 'Facebook', 'ig': 'Instagram', 'th': 'Threads', 'bs': 'Bluesky', 'tg': 'Telegram', 'yt': 'YouTube', 'tt': 'TikTok',
             'direct': 'Direct or search', 'other': 'Other'}
    lines = ['**Website use (anonymous totals, last 7 days)**', '', '| From | Page views | Calculator uses | Uses per 100 views |', '|---|---|---|---|']
    for src, c in sorted(by.items(), key=lambda x: -x[1]['view']):
        lines.append(f"| {names.get(src, src)} | {c['view']:,} | {c['calc']:,} | {100 * c['calc'] / c['view']:.1f} |" if c['view'] else
                     f"| {names.get(src, src)} | 0 | {c['calc']:,} | |")
    return lines if by else ['**Website use**: no counts yet.']


def learned_lines(learned, previous=None):
    """The Sunday report's plain-words account of what the learner found and what it changed since the week before."""
    previous, names = previous or {}, {}
    try: names = {t: v['name'] for t, v in playbook.load()['types'].items()}
    except Exception: pass
    name = lambda t: names.get(t, t)
    lines = ['**What the machine learned (follows, visits, sends, saves and views per person reached)**', '']
    for p in ('facebook', 'instagram'):
        r = ((learned or {}).get('types') or {}).get(p)
        if not r or not r['scores']:
            lines.append(f"- {p.title()}: no scored posts yet."); continue
        top = sorted(r['scores'].items(), key=lambda x: -x[1]['score'])
        shown = ', '.join(f"{name(t)} {v['score'] / max(r['mean'], 1e-9):.2f}x ({v['posts']} posts)" for t, v in top[:3])
        lines.append(f"- {p.title()}: best types so far {shown}, against the platform's average (1.00x)." + (
            f" {name(r['adopted'])} led before and still leads on the latest week, so the planner now leans toward the top types." if r['adopted']
            else ' No leader has held on the latest week yet, so the order of posts is unchanged (about 1 pick in 5 still tries less-tested types).'))
    for key, what in (('types', 'Leading type'), ('slot', 'Best time of day for queue posts'), ('format', 'Best guide format'), ('quiz_slot', 'Best quiz time')):
        for p in ('facebook', 'instagram'):
            get = (lambda d: ((d.get('types') or {}).get(p) or {}).get('adopted')) if key == 'types' else (lambda d: (d.get(key) or {}).get(p))
            new, old = get(learned or {}), get(previous)
            if new != old:
                lines.append(f"- Changed: {what} on {p.title()}: {name(old) if old else 'none'} -> {name(new) if new else 'none (back to the usual plan)'}.")
    if all(not l.startswith('- Changed') for l in lines): lines.append('- Nothing the planner uses changed since last week.')
    lines.append('- How many posts go out is not learned: every platform keeps its daily floor; only which type goes next and when.')
    return lines


def claude_line(today):
    """One line on Claude's steps inside the machine (tools/claude_steps.py) over the week; never stops the report."""
    try:
        import claude_steps
        on = os.environ.get('CLAUDE_ON') == 'true'
        return claude_steps.status_line(on, (machine_state.state('writer') or {}).get('steps', []) if on else [], today)
    except Exception as e:
        return f'Claude steps: status unavailable ({type(e).__name__})'


def weekly_issue(rows, today, history=(), followers=None, visits=None, learned=None, previous=None, claude=None):
    rows = sorted(rows, key=score, reverse=True)
    lines = [f"Posts from the 7 days to {today}, best first (website visits weigh most, then shares and saves; Instagram scores are per 100 people reached).", '',
             '| Platform | Post | Visits | Reach | Views | Follows | Shares | Saves | Comments | Reactions | Score |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        lines.append(f"| {r['platform']} | {r['title'].replace('|', '/')} | {r.get('visits', '')} | {r.get('reach', '')} | {r.get('views', '')} | {r.get('follows', '')} | {r.get('shares', 0)} | {r.get('saved', '')} | "
                     f"{r.get('comments', '')} | {r.get('reactions', '')} | {score(r):.1f} |")
    lines += ['', f"Website visits from social links this week: {sum(r.get('visits', 0) for r in rows):.0f} (Instagram's bio link counts as ig/bio)."]
    lines += ['', *breakdown(rows, ('platform', 'kind', 'format'), 'By kind and format'), '', *breakdown(rows, ('platform', 'ptype'), 'By playbook type'),
              '', *breakdown(rows, ('platform', 'slot'), 'By time of day'),
              '', '**Held-out check (adopted only if it led before and still leads on the latest week)**', '']
    for keys, what in ((('platform', 'kind', 'format'), 'format'), (('platform', 'slot'), 'time of day')):
        win = held_out(list(history), keys)
        lines.append(f"- Best {what}: {' / '.join(win[0])} (earlier average {win[1]:.1f}, latest week {win[2]:.1f}); ready to adopt." if win
                     else f"- Best {what}: not enough evidence yet (needs 3 weeks and a leader that holds on the latest week).")
    if tested := [r for r in rows if r.get('series')]:   # opening-card A/B tests (Phase 2): compare openings within a series
        lines += ['', *breakdown(tested, ('platform', 'series', 'variant'), 'Opening cards (A/B), by series and opening')]
    lines += ['', *site_use(visits or {}, today), '', *readiness(followers or {}, rows)]
    lines += ['', 'The brain does not change any rule from one week of results; changes are adopted only after they win on later weeks.']
    lines += ['', *learned_lines(learned, previous)]
    if claude: lines += ['', claude]
    return {'title': f'Weekly social report: week to {today}', 'body': '\n'.join(lines), 'labels': ['social-report']}


def cleanup_list(posts, now):
    """The posts to suggest removing (owner, 2026-12-29: clean up non-performing posts). It only lists; nothing is deleted
    until the owner says yes to this list. Cut-off: 3+ days old, Meta reported a reach or views, no visit, share, save or
    comment, and a score in the bottom quarter of its platform. Posts with no reach or views are listed apart, never cut."""
    old = [r for r in posts if (now - datetime.fromisoformat(r['at'].replace('+0000', '+00:00'))).days >= 3]
    cut, unknown = [], [r for r in old if not (r.get('reach') or r.get('views'))]
    for p in ('facebook', 'instagram'):
        mine = sorted((r for r in old if r['platform'] == p and r not in unknown), key=score)
        if not mine: continue
        line = score(mine[(len(mine) - 1) // 4])
        cut += [r for r in mine if score(r) <= line and not any(r.get(k) for k in ('visits', 'shares', 'saved', 'comments'))]
    row = lambda r: (f"| {r['platform']} | {r['at'][:10]} | {r['title'].replace('|', '/')[:80]} | {r.get('reach', '')} | {r.get('views', '')} | "
                     f"{r.get('reactions', '')} | {score(r):.1f} | {r['id']} |")
    head = ['| Platform | Posted | Post | Reach | Views | Reactions | Score | Id |', '|---|---|---|---|---|---|---|---|']
    lines = [f"Posts suggested for removal, from results saved by {now:%Y-%m-%d %H:%M} UTC. **Nothing has been deleted.**", '',
             'Cut-off: posted 3 or more days ago, Meta reported its reach or views, it got no website visit, share, save or comment, '
             "and its score is in the bottom quarter of its platform (score = 4 x visits + 3 x shares + 2 x saves + comments + 0.5 x reactions, per 100 people reached).", '',
             f'**Suggested for removal ({len(cut)})**', '', *head, *map(row, sorted(cut, key=lambda r: (r['platform'], r['at'])))]
    if unknown:
        lines += ['', f'**No reach or views reported by Meta ({len(unknown)}): kept, since the numbers may be missing rather than zero**', '', *head, *map(row, unknown)]
    return {'title': f"Clean-up candidates: {len(cut)} posts, {now:%Y-%m-%d}", 'body': '\n'.join(lines), 'labels': ['cleanup-list']}


def open_issue(issue, label, colour):
    import urllib.error
    from policy_watch import gh, repo
    try: gh('POST', f'/repos/{repo()}/labels', {'name': label, 'color': colour, 'description': 'Opened by tools/social_report.py'})
    except urllib.error.HTTPError as e:
        if e.code != 422: raise
    gh('POST', f'/repos/{repo()}/issues', issue)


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
    try:
        add_visits(rows, machine_state.state('clicks') or {})
    except RuntimeError as e:
        print('Website visits unavailable:', e)
    try:
        import variants
        variants.label(rows, machine_state.state('variants') or {})   # which opening each tested post used
    except RuntimeError as e:
        print('Opening variants unavailable:', e)
    try:   # each post's playbook type and the moment it went out in
        playbook.tag_rows(rows, machine_state.state('playbook') or {}, json.loads(QUEUE_FILE.read_text()))
    except Exception as e:
        print('Post types unavailable:', e)
    st = machine_state.state('insights') or {}
    posts = st.get('posts', {})
    for h in st.get('days', []):   # the earlier layout (daily snapshots), folded into one record per post
        for r in h.get('posts', []): posts.setdefault(f"{r['platform']}:{r['id']}", r)
    posts.update({f"{r['platform']}:{r['id']}": r for r in rows})   # newest numbers win
    keep = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).isoformat()[:10]
    posts = {k: r for k, r in posts.items() if r['at'][:10] >= keep}
    followers = {d: v for d, v in (st.get('followers') or {}).items() if d >= keep}
    followers[now.date().isoformat()] = audience(page, token)
    machine_state.state('insights', {'posts': posts, 'followers': followers})
    previous = machine_state.state('learned') or {}
    learned = learn(list(posts.values()), now.date().isoformat())
    learned['peak_hours'] = peak_hours(page, token) or previous.get('peak_hours')   # Meta's own active hours, once we have 100 followers
    weekly, before = a.weekly or now.isoweekday() == 7, previous.get('week_before') or {}
    learned['week_before'] = dict(learned) if weekly else before   # last report's adoptions: "what changed"
    machine_state.state('learned', learned)
    print('Adopted:', {k: v for k, v in learned.items() if v and k not in ('as_of', 'week_before')} or 'nothing yet (needs 3 weeks of results)')
    print(f'Saved results for {len(rows)} posts.')
    from policy_watch import gh, repo
    if not gh('GET', f'/repos/{repo()}/issues?labels=cleanup-list&state=all&per_page=1'):   # once: the owner's yes/no list for the re-strategy
        open_issue(cleanup_list(list(posts.values()), datetime.now(timezone.utc)), 'cleanup-list', 'b60205'); print('Clean-up list opened.')
    if weekly:
        try: visits = machine_state.state('visits') or {}
        except RuntimeError as e: print('Site totals unavailable:', e); visits = {}
        issue = weekly_issue(rows, now.date().isoformat(), posts.values(), followers, visits, learned, before, claude_line(now.date().isoformat()))
        if any(i['title'] == issue['title'] for i in gh('GET', f'/repos/{repo()}/issues?labels=social-report&state=all&per_page=10') or []):
            return 0
        open_issue(issue, 'social-report', '096a5c')
        print('Weekly report opened.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
