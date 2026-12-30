"""The content buffer (owner, 2026-12-29): the next 3 days of posts made and ready, and a backup bank of at least 2 weeks.

Every 3 hours (.github/workflows/buffer.yml) this plays the posting plan forward for 14 days on each platform, from the machine's
durable post log, without posting anything:
- it renders every Reel due in the next 3 days into the motion cache that the posting runs restore, so a due Reel is ready
  rather than made in a hurry (data posts, such as forecasts, chances and round results, are left to be made with the live
  numbers when they post, and every post still gets the IRCC re-check just before it goes out);
- it counts the bank: the days until a platform would fall below its daily floor of planned posts;
- under 14 days of episode scripts (or posts) it asks Claude for a batch (dispatches the writer with a refill), and if the writer can't run (no
  CLAUDE_CODE_OAUTH_TOKEN) or the bank is under 3 days, it opens a machine alert, which GitHub emails to the owner.
Usage: python3 tools/buffer.py [--days 14] [--ready-days 3] [--no-render]"""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import facebook_post as fb  # noqa: E402
import policy_watch  # noqa: E402

PLATFORMS = ('facebook', 'instagram', 'telegram')
BANK_DAYS, READY_DAYS, REFILL_UNDER, ALARM_UNDER = 14, 2, 14, 3   # owner, Dec 30: when 2 days of videos are left ready, make 2 more; under 14 days of scripts, ask Claude
LIVE = fb.FORECAST_TAGS + ('Round #', 'Video: Round #', 'Latest Express Entry cutoffs', 'Video: Latest', 'Express Entry pool',
                           'Video: Express Entry chances', 'IRCC update', 'Week in review', 'Forecast record', 'Express Entry in ')


def simulate(platform, start, days, log=None):
    """The posts the plan would make on one platform, hour by hour from `start`, as if each went out: [(datetime, tag, maker)].
    Holds, news and demand are left out (they change at post time); the durable log stands for what already went out."""
    log = dict(log or {})
    text, when = ('tag', 'at') if platform == 'telegram' else ('message', 'created_time')
    entries = [{text: t, when: f'{d}T12:00:00-05:00'} for t, d in log.items()]
    posted, out = '\n'.join(log), []
    with mock.patch.object(policy_watch, 'held', lambda s: ''), mock.patch.object(policy_watch, 'is_held', lambda s: ''), \
         mock.patch.object(fb, '_news', []), mock.patch.object(fb, 'demand_counts', lambda now: {}), \
         mock.patch.object(fb, 'post_log', lambda p: log), mock.patch.object(fb, 'forecast_history', lambda now, save=None: None), \
         mock.patch.object(fb, 'learned_rules', lambda: {}):
        now = start.replace(minute=23, second=0, microsecond=0)
        while now < start + timedelta(days=days):
            for t in fb.plan('site', posted, entries, now, text=text, when=when, platform=platform):
                if t[0] in posted: continue
                entries.append({text: t[0] if platform == 'telegram' else f'{t[0]}\n{t[1]}', when: now.astimezone().isoformat()})
                posted += f'\n{t[0]}\n{t[1]}'; log[t[0]] = now.date().isoformat()
                out.append((now, t[0], t[2]))
            now += timedelta(hours=1)
    return out


def bank_days(posts, start, days, floor):
    """Whole days from `start` until a day has fewer than `floor` posts (the floor counts every post, data posts included,
    owner 2026-12-28), or none from the bank (a day of data posts alone is not the content mix)."""
    by_day, bank = {}, {}
    for when, tag, _ in posts:
        by_day[when.date()] = by_day.get(when.date(), 0) + 1
        if not tag.startswith(LIVE): bank[when.date()] = bank.get(when.date(), 0) + 1
    for i in range(days):
        d = (start + timedelta(days=i)).date()
        if by_day.get(d, 0) < floor or not bank.get(d): return i
    return days


def prerender(posts, start, ready_days):
    """Make every Reel due in the next `ready_days` days (cached by content in the motion cache; a cached one is free)."""
    made = 0
    for when, tag, maker in posts:
        if when >= start + timedelta(days=ready_days) or tag.startswith(LIVE): continue
        try:
            out = maker()
            made += isinstance(out, dict)
        except Exception as e:   # one bad render never stops the others; the posting run falls back as usual
            print(f'Not made ahead: {tag[:80]} ({type(e).__name__}: {str(e)[:200]})')
    return made


def script_days(platform='instagram'):
    """Days of new episode scripts in the bank (checked blueprints not yet posted), at one per daily slot."""
    import blueprint
    log = fb.post_log(platform) or {}
    left = [bp for bp in blueprint.bank() if not blueprint.check(bp) and f'Video: {blueprint.tag(bp)}' not in log]
    return round(len(left) / len(fb.playbook.floor().get('slots') or [0] * 6), 1), len(left)


def ready_until():
    """The last day the videos are made ready to (kept with the motion cache), and a way to move it on."""
    import motion_reel
    f = motion_reel.CACHE / 'ready-until.txt'
    def save(d): f.parent.mkdir(parents=True, exist_ok=True); f.write_text(d.isoformat())
    try: return datetime.fromisoformat(f.read_text().strip()).date(), save
    except (OSError, ValueError): return None, save


def refill(days_left, dry=False):
    """Ask Claude for a batch when the bank is under REFILL_UNDER days; alert the owner when that can't happen or it is very low."""
    if days_left >= REFILL_UNDER: return 'enough'
    token = bool(os.environ.get('CLAUDE_CODE_OAUTH_TOKEN_SET'))
    if token and not dry:
        try:
            policy_watch.gh('POST', f'/repos/{policy_watch.repo()}/actions/workflows/writer.yml/dispatches',
                            {'ref': 'main', 'inputs': {'refill': str(max(4, (REFILL_UNDER - days_left) * 3))}})
            asked = True
        except Exception as e:
            print('Refill not started:', e); asked = False
    else:
        asked = False
    if not asked or days_left < ALARM_UNDER:
        why = ('Claude was asked for more.' if asked else
               'Claude could not be asked: save CLAUDE_CODE_OAUTH_TOKEN in GitHub (Settings > Secrets and variables > Actions) so the writer can refill it.')
        if not dry:
            policy_watch.alert('content-bank', f'Content bank is down to {days_left} days',
                               f'The backup bank of planned posts lasts {days_left} days at the daily floor (it should be 14). {why}')
    return 'asked' if asked else 'alert'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--days', type=int, default=BANK_DAYS); ap.add_argument('--ready-days', type=int, default=READY_DAYS)
    ap.add_argument('--no-render', action='store_true'); ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    start, floor = datetime.now().astimezone(), fb.playbook.floor()['daily_floor']
    report = {}
    for p in PLATFORMS:
        log = fb.post_log(p) or {}
        posts = simulate(p, start, a.days, log)
        report[p] = bank_days(posts, start + timedelta(days=1), a.days - 1, floor)   # from tomorrow: today is part done
        made = 0
        if not a.no_render and p != 'telegram':
            until, save = ready_until()
            left = (until - start.date()).days if until else 0
            if left <= a.ready_days:   # 2 days or fewer ready: make the next 2 (a render already cached costs nothing)
                made = prerender(posts, start, left + 2)
                if p == 'instagram': save(start.date() + timedelta(days=left + 2))
            else: print(f'{p}: videos ready to {until}; nothing to make this run')
        print(f'{p}: {len(posts)} posts planned over {a.days} days; bank lasts {report[p]} days; {made} Reels made ahead')
    days, n = script_days()
    print(f'Script bank: {n} checked episode scripts not yet posted, {days} days at one per slot')
    low = min(min(report.values()), days)
    print('Bank:', json.dumps(report), '->', refill(low, a.dry_run))
    return 0


if __name__ == '__main__':
    sys.exit(main())
