#!/usr/bin/env python3
"""The content playbook (content/playbook.json): which post type fits the moment, and each platform's daily floor.

- moment(): reads the moment from the site's data (round live, surprise, round aftermath, policy change, build-up, quiet).
- score(): ranks a candidate post with the playbook's weights (useful now, trust, audience pull, fresh, platform fit).
- floor(): the posting floor every platform keeps (owner, 2026-12-28: "minimum posts are 6 per day", "in each platform"):
  tools/facebook_post.py queue_due() adds verified queue posts, spread through the day, while a platform is behind it.
- record(): each post's type and moment in machine state (state/playbook.json), so results are learned per type.
- tilt(): the priority points the learner (tools/social_report.py learn(), learned.json 'types') adds to a queue post of
  a type, so the planner leans toward what earns follows, visits, sends, saves and views; about 1 pick in 5 explores.
Every caller falls back to today's behaviour if the playbook can't be read (tools/facebook_post.py plan()).
"""
import json, re
from datetime import date, datetime, timedelta
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / 'content/playbook.json'
WEIGHTS = ('useful_now', 'trust', 'audience_pull', 'fresh', 'platform_fit')
KEEP_DAYS = 30   # the results report reads 7 days of posts; 30 keeps state/playbook.json small
_pb, MOMENT = None, {}


def load():
    """The playbook, checked once per run; raises ValueError if it is incomplete."""
    global _pb
    if _pb is None:
        pb = json.loads(FILE.read_text())
        if abs(sum(pb['weights'][k] for k in WEIGHTS) - 1) > 1e-6: raise ValueError('playbook weights must add up to 1')
        v = pb['volume']
        if not (v['daily_floor'] > 0 and 0 <= v['fill_from'] < v['fill_until'] <= 23 and v['min_gap_minutes'] >= 0): raise ValueError('playbook volume is invalid')
        bad = [t for t, v in pb['types'].items() if not set(v['moments']) <= set(pb['moments']) | {'any'} or not {'audience', 'goal', 'formats', 'start'} <= set(v)]
        if bad: raise ValueError(f'playbook types incomplete: {bad}')
        _pb = pb
    return _pb


def type_of(title, queue=()):
    """The playbook type of a post from its tag or first caption line (a Reel is typed by the post it was made from)."""
    pb, title = load(), title.removeprefix('Video: ')
    labels = {l: t for t, v in pb['types'].items() for l in v.get('labels', [])}
    it = next((q for q in queue if title.startswith(q['tag'])), None)
    if it and it.get('label') in labels: return labels[it['label']]
    return next((t for t, v in pb['types'].items() if t != 'reel' and any(title.startswith(p) for p in v['match'])), 'guide')


def local(e, when='timestamp'):
    try:
        return datetime.fromisoformat((e.get(when) or '').replace('Z', '+00:00').replace('+0000', '+00:00')).astimezone()
    except ValueError:
        return None


def moment(site, now, news=()):
    """The moment the content is read against, from the site's own data (and IRCC news already fetched this run)."""
    pb = load(); w = pb['moment_windows']
    data = lambda f: json.loads(Path(f'{site}/data/{f}').read_text())
    rounds, today = data('rounds.json'), now.date()
    if rounds:
        latest = max(rounds, key=lambda r: r['n'])
        since = (today - date.fromisoformat(latest['date'])).days
        if since == 0: return 'round_live'
        calls = {c['round']: c for c in data('scorecard.json').get('live', [])}
        recent = [r for r in rounds if 0 <= (today - date.fromisoformat(r['date'])).days <= w['aftermath_days']]
        if any(calls.get(r['n'], {}).get('forecast') is not None and calls[r['n']].get('in_range') is False for r in recent): return 'surprise'
        if 0 < since <= w['aftermath_days']: return 'round_aftermath'
    asof = (data('pool.json').get('latest') or {}).get('asof')
    if news or (asof and (today - date.fromisoformat(asof)).days <= w['policy_days']): return 'policy_change'
    week, monday = data('week.json'), today - timedelta(days=today.weekday())
    this = week.get('this_week') or {}
    if now.isoweekday() <= 5 and this.get('monday') == monday.isoformat() and any((e.get('p_now') or 0) >= w['build_up_chance'] for e in this.get('expected', [])):
        return 'build_up'
    if now.isoweekday() >= w['next_week_from_isoweekday'] and any((e.get('p_before_week') or 0) >= w['build_up_chance'] for e in (week.get('next_week') or {}).get('expected', [])):
        return 'build_up'
    return 'quiet'


def score(ptype, now_moment, platform='instagram', learned=None, recent=()):
    """0-1: the playbook's weighted parts. `recent` = types on the platform's feed in the last 7 days; learned = learned.json."""
    pb = load(); t, wt = pb['types'][ptype], pb['weights']
    pull = ((learned or {}).get('pull') or {}).get(platform) or {}
    rates = {k: v['rate'] for k, v in pull.items() if v.get('posts', 0) >= 3}
    ranked = ((learned or {}).get('types') or {}).get(platform) or {}
    if ranked.get('adopted'):   # the learner's ranking, once its leader held on the latest week, replaces sends + saves
        rates = {k: v['score'] for k, v in ranked['scores'].items() if v.get('posts', 0) >= 3}
    parts = {'useful_now': 1.0 if now_moment in t['moments'] else 0.5 if 'any' in t['moments'] else 0.2,
             'trust': t['start']['trust'],
             'audience_pull': rates[ptype] / max(rates.values()) if ptype in rates and max(rates.values()) > 0 else 0.5,
             'fresh': 1 - min(list(recent).count(ptype), 2) / 2,
             'platform_fit': t['start']['fit'].get(platform, 0.5)}
    return sum(wt[k] * parts[k] for k in WEIGHTS)


FLOOR = {'daily_floor': 6, 'fill_from': 10, 'fill_until': 21, 'min_gap_minutes': 90}   # used if the playbook can't be read


def worried(caption):
    """True for a caption with urgency words: the score never rewards worry, so such a post is never picked."""
    try:
        return bool(re.search(load()['worry_words'], caption or '', re.I))
    except Exception:   # no playbook: the queue's own wording checks still apply
        return False


def floor():
    """The daily posting floor and how it is spread (the same for every platform); the defaults if the playbook fails."""
    try:
        return load()['volume']
    except Exception as e:   # the floor still holds without the playbook
        print('Playbook unavailable, default posting floor:', e); return FLOOR


LEARNING = {'weights': {'follows': 4, 'visits': 4, 'shares': 3, 'saved': 2, 'views': 1}, 'prior_posts': 5, 'explore_share': 0.2, 'tilt_max': 1.0}


def learning():
    """How results are learned (content/playbook.json 'learning'); the defaults if the playbook can't be read."""
    try:
        return load()['learning']
    except Exception:
        return LEARNING


def explores(now, share):
    """About `share` of the hourly runs (fixed by the hour, so a run repeated in the same hour decides the same way)."""
    return (now.toordinal() * 24 + now.hour) % round(1 / share) == 0


def tilt(tag, queue, platform, learned, now):
    """Priority points for a queue post from what results taught (0 until the report has ranked the platform's types):
    - most runs: once held_out() confirmed the leader, (type score / platform average - 1), within +-tilt_max, for
      types with 3+ posts;
    - about 1 run in 5 (explore_share): the fewer results a type has, the more points, so new types still get tried;
    - never points for a type in a moment it waits in (quizzes, myths after rounds); there it gets -tilt_max, and with the
      moment unknown it gets no points. Only the order changes: how many posts go out is decided elsewhere."""
    try:
        ranked = ((learned or {}).get('types') or {}).get(platform)
        if not ranked: return 0
        cfg, ptype = learning(), type_of(tag, queue)
        waits, moment = load()['types'].get(ptype, {}).get('paused_in', []), MOMENT.get(platform)
        if moment in waits: return -cfg['tilt_max']
        s = ranked['scores'].get(ptype, {'posts': 0})
        if explores(now, cfg['explore_share']): points = cfg['tilt_max'] / (1 + s['posts'] / cfg['prior_posts'])
        elif ranked.get('adopted') and s['posts'] >= 3: points = max(-cfg['tilt_max'], min(cfg['tilt_max'], s['score'] / max(ranked['mean'], 1e-9) - 1))
        else: points = 0
        return 0 if points > 0 and waits and moment is None else points
    except Exception as e:   # learning never stops posting
        print('Learned order skipped:', e); return 0


def record(tag, platform, queue=()):
    """The post's type and the moment it went out in, kept 30 days (state/playbook.json), for learning per type."""
    if platform not in ('facebook', 'instagram'): return
    import machine_state
    if not machine_state.available(): return
    log = machine_state.state('playbook') or {}
    cut = (date.today() - timedelta(days=KEEP_DAYS)).isoformat()
    log[platform] = {t: v for t, v in (log.get(platform) or {}).items() if v.get('date', '') >= cut}
    log[platform][tag[:120]] = {'type': type_of(tag, queue), 'moment': MOMENT.get(platform), 'date': date.today().isoformat()}
    machine_state.state('playbook', log)


def tag_rows(rows, log, queue=()):
    """Each result row gets its post's playbook type and moment: from state/playbook.json when the post is there
    (the longest logged tag in its title), otherwise the type from its title and no moment."""
    for r in rows:
        reel, mine = r['title'].startswith('Video: '), log.get(r.get('platform')) or {}
        hits = [t for t in mine if t.startswith('Video: ') == reel and t.removeprefix('Video: ') in r['title']]
        v = mine[max(hits, key=len)] if hits else {}
        r['ptype'], r['moment'] = v.get('type') or type_of(r['title'], queue), v.get('moment')
    return rows


def pull(history, platform):
    """Audience pull per post type on one platform: (sends + saves) per person reached, and how many posts it rests on."""
    rates = {}
    for r in history:
        if r.get('platform') == platform and r.get('reach'):
            rates.setdefault(r.get('ptype') or type_of(r['title']), []).append((r.get('shares', 0) + r.get('saved', 0)) / r['reach'])
    return {t: {'rate': round(sum(v) / len(v), 4), 'posts': len(v)} for t, v in rates.items()}
