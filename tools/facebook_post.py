#!/usr/bin/env python3
"""Post to the DrawSight Facebook Page automatically, after each machine run.

Two kinds of post, each a picture card with a short caption and the site link in the first comment:
- every new IRCC round: its result and how DrawSight's forecast before it did;
- every Monday morning: the rounds expected that week, with each one's chance and forecast cutoff.
It also answers questions in comments with the matching DrawSight page (never personal advice) and hides comments
selling immigration services. A comment the Page has already replied to or hidden is never handled again.
Needs FB_PAGE_ID and FB_PAGE_TOKEN (a long-lived Page access token with pages_manage_posts, pages_read_engagement,
pages_show_list, pages_manage_engagement and pages_read_user_content). Without them it posts nothing and saves previews in --preview.
The Page's own recent posts are the record of what was posted (each carries "Round #N" or "Week of ..."), so a
failed or repeated run never posts the same thing twice.
Usage: facebook_post.py [--check] [--site site] [--preview DIR]
"""
import argparse, io, json, math, os, re, sys, time, urllib.error, urllib.parse, urllib.request, uuid
from datetime import date, datetime, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import playbook  # noqa: E402
import stories  # noqa: E402

GRAPH = 'https://graph.facebook.com/v26.0'
HOME = 'https://expressentrydrawsight.com/'
TYPES_SHORT = {'Healthcare': 'Healthcare and social services', 'CEC': 'Canadian Experience Class', 'French': 'French-language proficiency',
               'PNP': 'Provincial Nominee Program', 'Trades': 'Trades', 'Physicians': 'Physicians with Canadian work experience',
               'SeniorManagers': 'Senior managers with Canadian work experience', 'Researchers': 'Researchers with Canadian work experience',
               'STEM': 'STEM', 'Education': 'Education', 'Transport': 'Transport', 'Military': 'Skilled military recruits',
               'General': 'General (all programs)', 'FSW': 'Federal Skilled Worker', 'FST': 'Federal Skilled Trades',
               'Agriculture': 'Agriculture and agri-food'}   # the site's names (work/pipeline/export_site.py TYPES)
PAGES = {'CEC': 'cec-draws.html', 'French': 'french-draws.html', 'Healthcare': 'healthcare-draws.html',
         'PNP': 'pnp-draws.html', 'STEM': 'stem-draws.html', 'Trades': 'trade-draws.html'}
RECENT_DAYS = 7    # only rounds this recent are posted, so a first run never floods the Page with history
MAX_POSTS = 3
QUEUE_FILE = Path(__file__).resolve().parent.parent / 'content/queue.json'
MORNING, MIDDAY, AFTERNOON, EVENING, NIGHT = range(8, 12), range(12, 15), range(15, 17), range(17, 21), range(21, 22)   # Toronto time (owner, 2026-12-29: timing based on our location; 9 PM is the last sweet spot)
WORLD = ()   # no slots before Toronto's morning (owner, 2026-12-29: based on our location); rounds and IRCC news still post at any hour
FULL_WEEK, LATE = range(19, 20), range(20, 21)   # next week's full forecast, then Friday/monthly recaps
# Mornings carry the forecast post (Monday: the outlook); planned explainers go midday and evening, and in the
# afternoon too once this many verified posts wait. No fixed daily cap (owner, 2026-12-26): only the fatigue guard lowers
# it, when results show reach per post falling.
THIRD_SLOT_AT, DAILY_MAX, LOW_SUPPLY = 20, None, 14   # at least 4-5 posts a day; more as supply allows (the night slot is always on)
FEED = ('facebook', 'instagram', 'threads', 'bluesky')   # explainers go to the feed platforms, not the Telegram alerts
FONTS = Path(__file__).resolve().parent.parent / 'site/assets/fonts'
INK, PAPER, GOLD, SOFT, GREEN, RED = '#0F2347', '#F7F5F0', '#DCA744', '#B9C3D3', '#096A5C', '#B42318'


def day(iso):
    d = date.fromisoformat(iso)
    return f'{d:%B} {d.day}, {d.year}'


KINDS = (('Round #', 'round result'), ('Draw watch', 'forecast'), ('Category spotlight', 'forecast'), ("Next week's forecast", 'forecast'),
         ('Week of', 'forecast'), ('Week in review', 'track record'), ('Forecast record', 'track record'), ('IRCC update', 'IRCC news'),
         ('Quiz: ', 'quiz'), ('Video: Quiz: ', 'quiz'), ('Express Entry pool', 'pool data'), ("What's next after round", 'forecast'), ('Locked in: ', 'forecast'), ('This week so far: ', 'forecast'), ('Latest Express Entry cutoffs', 'cutoffs'), ('Express Entry in ', 'track record'),
         ('Video: Express Entry chances', 'forecast'), ('Video: Round #', 'round result'), ('Video: Latest Express Entry cutoffs', 'cutoffs'), ('Video: ', 'guide'))


def kind_of(title):
    return next((k for prefix, k in KINDS if title.startswith(prefix)), 'guide')


def track(link, src, tag, now):
    """Our own pages go through /go/<platform>/<kind-date>/<page> so the site counts each visit a post brings
    (the anchor survives the redirect); official IRCC links go straight to canada.ca."""
    if not link.startswith(HOME): return link
    page, _, anchor = link[len(HOME):].partition('#')
    post = f"{re.sub(r'[^a-z0-9]+', '-', kind_of(tag).lower()).strip('-')}-{now:%m%d}"
    return f'{HOME}go/{src}/{post}/{page}' + (f'#{anchor}' if anchor else '')


def link_line(link, tag, now):
    """The line that carries a post's link on Facebook (first comment on feed posts, end of the description on Reels)."""
    kind = ('Official IRCC announcement' if 'canada.ca' in link else 'Forecasts and your score chances' if re.search(r'(-draws|forecasts)\.html', link)
            else 'Check your own CRS score' if 'calculator.html' in link
            else 'Our full forecast record' if 'record.html' in link else 'Details and official IRCC links')
    return f'{kind}: {track(link, "fb", tag, now)}'


LINKISH = re.compile(r'https?://\S+|\b(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|ca|me|org|net|io)(?:/\S*)?\b', re.I)
CAPTION_LINKS = ((re.compile(r',? (?:free, )?(?:at|on) expressentrydrawsight\.com\.', re.I), {'facebook': ': the link is in the first comment.', 'instagram': ': link in bio.'}),
                 (re.compile(r'\bt\.me/DrawSight\b', re.I), {'facebook': 'our Telegram channel, DrawSight', 'instagram': 'our Telegram channel, DrawSight'}),
                 (re.compile(r'\b(?:on |at )?canada\.ca\b', re.I), {'facebook': "on the Government of Canada's website", 'instagram': "on the Government of Canada's website"}))


def no_links(caption, platform):
    """Facebook and Instagram captions carry no links or domains (owner's Meta brief, 2026-12-29): the site link goes in Facebook's
    first comment and Instagram's bio, sources are named in words, and anything left that reads as a link is dropped."""
    for pat, by in CAPTION_LINKS: caption = pat.sub(by[platform], caption)
    return re.sub(r'[ \t]{2,}', ' ', LINKISH.sub('', caption))


def link_comment(targets, msg, token, post=None):
    """The link line as a comment on the first target that takes it; False if none did."""
    post = post or (lambda target: graph('POST', f'{target}/comments', token, message=msg))
    for target in targets:
        try:
            post(target); print('Link comment posted.'); return True
        except RuntimeError as e:
            print('Posted without the link comment:', e)
    return False


# Queue items in French or Spanish (queue 'lang'): their caption's "... in the first comment." line is written in that language,
# and each platform rewrites it the way it rewrites the English one. Their not-advice line is in that language too.
LINK_WORDS = {'fr': {'comment': 'dans le premier commentaire.', 'bio': 'sur le site : lien dans la bio.', 'here': 'ici : {link}', 'below': 'ci-dessous.'},
              'es': {'comment': 'en el primer comentario.', 'bio': 'en el sitio: enlace en la bio.', 'here': 'aquí: {link}', 'below': 'abajo.'}}
NOT_ADVICE_IN = {'en': 'not immigration advice', 'fr': "pas un avis en matière d'immigration", 'es': 'no es asesoría de inmigración'}
END_CARD = {'en': ('Free Express Entry forecasts and guides', 'An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada'),
            'fr': ('Prévisions et guides Entrée express gratuits', "Une prévision éducative, pas une garantie. Pas un avis en matière d'immigration. Aucun lien avec IRCC ni le gouvernement du Canada"),
            'es': ('Pronósticos y guías gratuitos de Express Entry', 'Un pronóstico educativo, no una garantía. No es asesoría de inmigración. Sin vínculo con IRCC ni con el Gobierno de Canadá')}


def localized(caption, where, link=''):
    """A French or Spanish link line rewritten for a platform: 'bio' (Instagram), 'here' (Telegram, YouTube), 'below' (Reel text)."""
    for words in LINK_WORDS.values():
        caption = caption.replace(words['comment'], words[where].format(link=link))
    return caption


def lang_of(caption):
    return next((lang for lang, words in LINK_WORDS.items() if words['comment'] in caption), 'en')


def reel_description(caption, line):
    """Facebook refuses comments on Reels, so a Reel carries its link line under the caption."""
    return f"{localized(caption.replace('in the first comment', 'below'), 'below')}\n\n{line}"


def headline_row(fc):
    rows = fc.get('rows') or []
    want = fc.get('models_size')
    return min(rows, key=lambda r: abs(r['size'] - want)) if rows and want else (rows[0] if rows else None)


# ---------- what to post ----------

def round_post(r, call=None):
    lines = [f"New Express Entry round: Round #{r['n']}, {day(r['date'])}",
             f"{r['name']}: {r['size']:,} invitations, lowest score invited {r['cutoff']}."]
    if call and call.get('forecast') is not None:
        miss = abs(round(call['forecast'] - r['cutoff']))
        lines.append(f"DrawSight's forecast before the round: {round(call['forecast'])} "
                     f"({miss} point{'' if miss == 1 else 's'} off, {'inside' if call.get('in_range') else 'outside'} our range).")
    lines += ['Where do you stand for the next round? Forecasts and score chances for every category are in the first comment.',
              'Source: IRCC. Forecasts are estimates, not guarantees. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.']
    return '\n'.join(lines)


def week_items(week, key='p_before_week'):
    """Every kind of round in the forecast, most likely first: never a partial list (owner rule: no half-baked posts)."""
    out = []
    for e in sorted(week.get('expected', []), key=lambda e: -(e.get(key) or 0)):
        row = headline_row(e.get('forecast') or {})
        if row:
            out.append(dict(type=e.get('type'), name=e['name'], chance=e.get(key) or 0, size=row['size'], cutoff=round(row['cutoff']),
                            low=row['low'], high=row['high']))
    return out


def forecast_line(i):
    return f"{i['name']}: {round(i['chance'] * 100)}% · cutoff about {i['cutoff']} ({i['low']}–{i['high']}) · {i['size']:,} invitations"


def week_post(monday, items):
    lines = [f'Week of {day(monday)}: every kind of Express Entry round, with its chance and expected cutoff']
    lines += [forecast_line(i) for i in items]
    lines += ["Every category, round size and your score's chances are in the first comment.",
              'Forecasts are estimates from past IRCC rounds, not guarantees. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.']
    return '\n'.join(lines)


def week_review(rounds, scorecard, now):
    """Friday evening, after the evening explainer: the week's IRCC rounds with how each forecast did (only when there were rounds)."""
    if now.isoweekday() != 5 or now.hour not in LATE: return []
    monday = now.date() - timedelta(days=now.weekday())
    held = sorted((r for r in rounds if monday <= date.fromisoformat(r['date']) <= now.date()), key=lambda r: r['n'])
    if not held: return []
    calls = {c['round']: c for c in scorecard.get('live', [])}
    tag = f'Week in review: week of {day(monday.isoformat())}'
    lines, points = [], []
    for r in held[:4]:
        c = calls.get(r['n']) or {}
        miss = f", our forecast {round(c['forecast'])}" if c.get('forecast') is not None else ''
        lines.append(f"Round #{r['n']} ({r['name']}): {r['size']:,} invitations, lowest score {r['cutoff']}{miss}.")
        points.append(f"#{r['n']} {r['name']}: {r['size']:,} invited, cutoff {r['cutoff']}{miss}")
    caption = (f"{tag}\n" + '\n'.join(lines) + "\nEvery round and our full forecast record are in the first comment.\n"
               "Source: IRCC. Forecasts are estimates, not guarantees. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.")
    item = {'label': 'Week in review', 'title': f'Express Entry this week ({len(held)} round{"s" if len(held) != 1 else ""})',
            'points': points, 'source_line': 'Source: IRCC rounds; forecasts saved before each round. Not immigration advice.'}
    return [(tag, caption, lambda: explainer_card(item), HOME + 'record.html')]


DESK_MIN = 0.15   # categories below this chance are not featured
FORECAST_TAGS = ('Week of', 'Draw watch', 'Category spotlight', "Next week's forecast", "What's next after round", 'Locked in: ', 'This week so far: ')   # held together with the outlook's sources
_desk_values = {}


def timing_facts(rounds, rtype, today):
    """Plain facts from IRCC's round history: days since the last round of this type and the median gap between recent ones."""
    dates = sorted(date.fromisoformat(r['date']) for r in rounds if r.get('type') == rtype)
    if not dates: return None
    recent = dates[-7:]
    gaps = sorted((b - a).days for a, b in zip(recent, recent[1:]))
    median = gaps[len(gaps) // 2] if gaps else None
    return (today - dates[-1]).days, median


def same_week_line(rounds, monday):
    """In unusual weeks (holidays), how often IRCC held any round over the same dates in each of the last 3 years."""
    held = []
    for y in range(monday.year - 3, monday.year):
        try: start = monday.replace(year=y)
        except ValueError: start = monday.replace(year=y, day=28)   # February 29
        held.append(any(start <= date.fromisoformat(r['date']) < start + timedelta(days=7) for r in rounds))
    if all(held): return ''
    end = monday + timedelta(days=6)
    return (f" Over the same dates ({monday:%B} {monday.day} to {end:%B} {end.day}) in each of the last 3 years, "
            f"IRCC held rounds in {sum(held)} of them.")


def why_line(name, facts):
    if not facts: return f'IRCC has not held a {name} round in the history DrawSight tracks.'
    since, median = facts
    return (f"IRCC's last {name} round was {since} days ago" + (f"; recent ones came a median {median} days apart." if median else '.'))



def outlook_day(week, now):
    """Mondays that open a forecast week carry the outlook; other Mondays (holiday weeks) get the daily forecast posts."""
    return now.isoweekday() == 1 and ((week or {}).get('this_week') or {}).get('monday') == now.date().isoformat()


def forecast_desk(week, rounds, now, posted_text=''):
    """One forecast post every morning (on a Monday that opens a forecast week, the outlook instead). In a draw week (a round at least
    50% likely), 'Draw watch' lists the chances still left this week; otherwise a 'Category spotlight' rotates through
    the categories by chance, for next week from Friday on. Each explains its chance with IRCC timing facts."""
    if outlook_day(week, now) or now.hour not in MORNING or not week: return []

    def likely(wk, key):
        out = []
        for e in sorted(wk.get('expected', []), key=lambda e: -(e.get(key) or 0)):
            row = headline_row(e.get('forecast') or {})
            if (e.get(key) or 0) >= DESK_MIN and row:
                out.append(dict(type=e['type'], name=e['name'], chance=e[key], size=row['size'], cutoff=round(row['cutoff']), low=row['low'], high=row['high']))
        return out
    # Tuesday-Thursday: this week while rounds are still likely; otherwise (and Friday-Sunday) the coming week
    cats, upcoming, wk = likely(week.get('this_week') or {}, 'p_now'), False, week.get('this_week') or {}
    if now.isoweekday() >= 5 or not cats:
        wk, upcoming = week.get('next_week') or {}, True
        cats = likely(wk, 'p_before_week')
    if not cats: return []
    today = now.date()
    when = f"the week of {day(wk['monday'])}" if upcoming and wk.get('monday') else 'the rest of this week'
    tail = ("Chances are DrawSight estimates from the timing of IRCC's past rounds; IRCC does not announce round dates. Forecasts are estimates, "
            "not guarantees. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.")
    if not upcoming and cats[0]['chance'] >= 0.5:   # draw week: the list of what is still likely; otherwise one category in depth
        tag = f'Draw watch: {day(today.isoformat())}'
        every = week_items(week.get('this_week') or {}, 'p_now')   # the full list, not just the likeliest
        lines = [forecast_line(c) for c in every]
        why = why_line(cats[0]['name'], timing_facts(rounds, cats[0]['type'], today))
        caption = f"{tag}\nEvery kind of Express Entry round and its chance in {when}:\n" + '\n'.join(lines) + f"\nWhy: {why}\nEvery category, round size and your score's chances are in the first comment.\n" + tail
        make = lambda: chance_cards('Draw watch', f'Chances {when}'.replace('Chances the ', 'Chances: '), every)
        link = HOME + 'forecasts.html'
    else:
        # featured on an earlier day in the last ~25 posts: wait. Today's own spotlights don't count, so every run of the morning
        # picks the same category and the post goes out once (a 9:01 run on Dec 26 2026 posted a second spotlight)
        recent = [c for c in cats if not re.search(rf"Category spotlight: {re.escape(c['name'])}, (?!{re.escape(day(today.isoformat()))})", posted_text)]
        c = recent[0] if recent else cats[today.toordinal() % len(cats)]   # the next likely round first, then the others in turn
        tag = f"Category spotlight: {c['name']}, {day(today.isoformat())}"
        why = why_line(c['name'], timing_facts(rounds, c['type'], today))
        caption = (f"{tag}\n{round(c['chance'] * 100)}% chance of a {c['name']} round in {when}. If IRCC holds one with {c['size']:,} invitations, "
                   f"DrawSight expects a cutoff of about {c['cutoff']} (likely {c['low']} to {c['high']}).\nWhy: {why}\n"
                   "This category's forecasts and history are in the first comment.\n" + tail)
        history = sorted((r for r in rounds if r.get('type') == c['type'] and r.get('cutoff')), key=lambda r: r['date'])
        make = lambda: spotlight_card(c, when, history)
        link = HOME + PAGES.get(c['type'], 'forecasts.html')
    if wk.get('monday') and (extra := same_week_line(rounds, date.fromisoformat(wk['monday']))):
        caption = caption.replace(f"\nWhy: {why}", f"\nWhy: {why}{extra}", 1)
    _desk_values[tag] = cats
    return [(tag, caption, make, link)]


def next_week_forecast(week, now, previous=None, rounds=()):
    """Every evening outside a draw week (and every Friday to Sunday): the full forecast for the coming week, with
    what changed since the last one. Not on outlook Mondays; in a draw week the morning Draw watch covers it."""
    if outlook_day(week, now) or now.hour not in FULL_WEEK or not week: return []
    this_week = [e for e in (week.get('this_week') or {}).get('expected', []) if (e.get('p_now') or 0) >= 0.5]
    if now.isoweekday() < 5 and this_week: return []
    wk = week.get('next_week') or {}
    items = week_items(wk)
    if not wk.get('monday') or not items: return []
    tag = f"Next week's forecast, every category, {day(now.date().isoformat())}"
    changes = []
    for i in items:
        was = (previous or {}).get(i['name'])
        if was and (abs(was[0] - i['chance']) >= 0.05 or abs(was[1] - i['cutoff']) >= 3):
            changes.append(f"{i['name']}: chance {round(was[0] * 100)}% to {round(i['chance'] * 100)}%, cutoff about {was[1]} to {i['cutoff']}")
    change_line = ('Changed since our last forecast: ' + '; '.join(changes) + '.') if changes else (
        'No change of 5 points of chance or 3 points of cutoff since our last forecast.' if previous else '')
    caption = week_post(wk['monday'], items).replace(f"Week of {day(wk['monday'])}: every kind of Express Entry round, with its chance and expected cutoff",
                                                      f"{tag}\nEvery kind of Express Entry round in the week of {day(wk['monday'])}, with its chance and expected cutoff:")
    assert caption.startswith(tag)
    if change_line: caption = caption.replace("\nEvery category", f"\n{change_line}\nEvery category", 1)
    if extra := same_week_line(rounds, date.fromisoformat(wk['monday'])):
        caption = caption.replace("\nEvery category", f"\n{extra.strip()}\nEvery category", 1)
    _desk_values['next_week'] = {i['name']: [i['chance'], i['cutoff']] for i in items}
    return [(tag, caption, lambda: chance_cards('Next week in Express Entry', f"Week of {day(wk['monday'])}", items), HOME + 'forecasts.html')]


def cutoff_board(rounds, now):
    """Sunday afternoon: the latest IRCC cutoff for every kind of round held in the past year, straight from IRCC's
    round data (a reference people keep). A carousel, four kinds of round per card."""
    if now.isoweekday() != 7 or now.hour not in AFTERNOON: return []
    latest = {}
    for r in sorted(rounds, key=lambda r: r['n']):
        if date.fromisoformat(r['date']) >= now.date() - timedelta(days=365): latest[r['type']] = r
    rows = sorted(latest.values(), key=lambda r: r['date'], reverse=True)
    if not rows: return []
    line = lambda r: f"{TYPES_SHORT.get(r['type'], r['type'])}: {r['cutoff']} on {day(r['date'])} ({r['size']:,} invited)"
    tag = f"Latest Express Entry cutoffs, {day(now.date().isoformat())}"
    item = {'label': 'Cutoff board', 'title': 'The latest cutoff for each kind of round', 'checked': day(now.date().isoformat()),
            'hook': f"{len(rows)} kinds of round, from IRCC's own data. Swipe for every one.",
            'slides': [{'title': 'Latest cutoffs', 'points': [line(r) for r in rows[i:i + 4]]} for i in range(0, len(rows), 4)]}
    caption = (f"{tag}\nThe most recent IRCC round of each kind, newest first:\n" + '\n'.join(line(r) for r in rows) +
               "\nA cutoff only tells you about rounds of the same kind. Forecasts for the next rounds are in the first comment.\n"
               "Source: IRCC rounds of invitations. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.")
    return [(tag, caption, lambda: carousel_cards(item), HOME + 'forecasts.html')]


def year_review(rounds, now):
    """January 3, late evening: last year's rounds in numbers, from IRCC's round data."""
    if (now.month, now.day) != (1, 3) or now.hour not in LATE: return []
    year = now.year - 1
    held = [r for r in rounds if r['date'].startswith(str(year))]
    if not held: return []
    by_type = {}
    for r in held: by_type[r['type']] = by_type.get(r['type'], 0) + r['size']
    top = sorted(by_type.items(), key=lambda x: -x[1])
    tag = f'Express Entry in {year}: the full year'
    lines = [f"{len(held)} rounds and {sum(by_type.values()):,} invitations to apply"] + [f"{TYPES_SHORT.get(t, t)}: {n:,} invitations" for t, n in top]
    item = {'label': f'{year} in review', 'title': f'Express Entry in {year}', 'checked': day(now.date().isoformat()),
            'hook': lines[0] + '. Swipe for each kind of round.',
            'slides': [{'title': 'Invitations by kind of round', 'points': lines[1:][i:i + 4]} for i in range(0, len(lines) - 1, 4)]}
    caption = (f"{tag}\n" + '\n'.join(lines) + "\nEvery round and our forecast record are in the first comment.\n"
               "Source: IRCC rounds of invitations. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.")
    return [(tag, caption, lambda: carousel_cards(item), HOME + 'record.html')]


def video_events(week, rounds, scorecard, posted_text, now):
    """Reels made from the day's data (owner: more Reels; they reach the most people): the week's chances every afternoon,
    each round's result an hour after its picture, and the cutoff board on Sunday afternoon."""
    out, today = [], now.date().isoformat()
    if now.hour in AFTERNOON and week:
        draw = any((e.get('p_now') or 0) >= 0.5 for e in (week.get('this_week') or {}).get('expected', [])) and now.isoweekday() < 5
        wk, key = ((week.get('this_week') or {}), 'p_now') if draw else ((week.get('next_week') or {}), 'p_before_week')
        items = week_items(wk, key)
        lines = '\n'.join(forecast_line(i) for i in items)
        same = bool(wk.get('monday')) and f"Video: Express Entry chances, week of {day(wk['monday'])}" in posted_text and lines in posted_text   # owner, 2026-12-29: only when the numbers change
        if items and wk.get('monday') and not same:
            tag = f"Video: Express Entry chances, week of {day(wk['monday'])}, {day(today)}"
            caption = (f"{tag}\nEvery kind of Express Entry round and its chance in the week of {day(wk['monday'])}:\n" + lines +
                       "\nEvery category and your score's chances are in the first comment.\nChances are DrawSight estimates from the timing of IRCC's past rounds; "
                       "IRCC does not announce round dates. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.")
            cards = lambda items=items, wk=wk: chance_cards('Chances this week' if draw else 'Chances next week', f"Week of {day(wk['monday'])}", items)
            out.append((tag, caption, lambda c=cards, items=items, wk=wk, draw=draw, tag=tag: week_video(
                tag, 'This week in Express Entry' if draw else 'Next week in Express Entry', wk, items, 'this_week' if draw else 'next_week', c, today, now),
                HOME + 'forecasts.html'))
    calls = {c['round']: c for c in (scorecard or {}).get('live', [])}
    for r in rounds:
        if date.fromisoformat(r['date']) >= now.date() - timedelta(days=RECENT_DAYS) and re.search(rf"Round #{r['n']}\b", posted_text) \
                and f"Video: Round #{r['n']}" not in posted_text:
            out.append((f"Video: Round #{r['n']}", f"Video: {round_post(r, calls.get(r['n']))}",
                        lambda r=r: round_video(f"Video: Round #{r['n']}", r, calls.get(r['n']), today, now), HOME + PAGES.get(r['type'], 'forecasts.html')))
    if now.isoweekday() == 7 and now.hour == 16:
        board = cutoff_board(rounds, now.replace(hour=15))
        if board:
            tag, caption, cards, link = board[0]
            out.append(('Video: ' + tag, 'Video: ' + caption, lambda c=cards: {'video': with_end_card(c(), [14] * len(c()), day(today), kind='round')}, link))
    return out


from motion_reel import AI_LINE as AI_VOICE_LINE  # noqa: E402  (one wording everywhere; added only when the Reel has the voice)


def voiced(caption, made):
    """The caption for what was actually made: the AI-voice line only on a motion Reel (never on the silent fallback)."""
    return f'{caption}\n{AI_VOICE_LINE}' if isinstance(made, dict) and made.get('ai_voice') else caption


def week_video(tag, label, wk, items, kind, cards, today, now):
    """The week's chances as a Reel: the motion Reel (voice, music; tools/motion_reel.py) when switched on and it renders
    in time, otherwise the silent card Reel, so the Reel always goes out."""
    from motion_reel import week_reel
    video = week_reel(tag, label, f"Week of {day(wk['monday'])}", items, kind, now)
    if video: return {'video': video, 'ai_voice': True}
    c = cards(); c = c if isinstance(c, list) else [c]
    return {'video': with_end_card(c, [12] * len(c), day(today), kind=kind)}


def round_video(tag, r, call, today, now):
    """A round's result as a Reel: the motion Reel (cutoff first, our forecast and the miss beside it) when switched on
    and it renders in time, otherwise the silent card Reel."""
    from motion_reel import round_reel
    video = round_reel(tag, r, call, day(r['date']), now)
    if video: return {'video': video, 'ai_voice': True}
    return {'video': with_end_card([round_card(r, call)], [14], day(today), kind='round')}


def guide_video(it):
    """A queue guide or quiz as a Reel: the motion Reel (slides animated, the voice reading them) when switched on and it
    renders in time, otherwise the card Reel (reel_video)."""
    from motion_reel import guide_reel
    video = guide_reel(it, datetime.now()) if it.get('lang', 'en') == 'en' else None   # the voice is English: French and Spanish guides get the card Reel
    return {'video': video, 'ai_voice': True} if video else {'video': reel_video(it)}


def after_round(week, rounds, posted_text, now):
    """After a round: once its result is out (with our forecast beside it), the recalculated chances for every kind of
    round, posted in the next run once the machine has re-forecast with the new round included."""
    out = []
    made = (week or {}).get('made_at', '')[:10]
    for r in sorted(rounds, key=lambda r: r['n']):
        if date.fromisoformat(r['date']) < now.date() - timedelta(days=2) or made < r['date']: continue
        if not re.search(rf"Round #{r['n']}\b", posted_text): continue   # the result goes first
        rest = (week.get('this_week') or {})
        draw_left = any((e.get('p_now') or 0) > 0 for e in rest.get('expected', [])) and now.isoweekday() < 5
        wk, key, when = (rest, 'p_now', 'the rest of this week') if draw_left else ((week.get('next_week') or {}), 'p_before_week', None)
        items = week_items(wk, key)
        if not items or not wk.get('monday'): continue
        when = when or f"the week of {day(wk['monday'])}"
        tag = f"What's next after round #{r['n']}"
        top = items[0]
        caption = (f"{tag}\nIRCC's round #{r['n']} ({r['name']}, {day(r['date'])}) is now in our forecasts. Updated chances for {when}:\n" +
                   '\n'.join(forecast_line(i) for i in items) + f"\nMost likely next: {top['name']} ({round(top['chance'] * 100)}%).\n"
                   "Every category and your score's chances are in the first comment.\nChances are DrawSight estimates from the timing of IRCC's past rounds; "
                   "IRCC does not announce round dates. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.")
        out.append((tag, caption, lambda items=items, r=r, when=when: chance_cards(f"After round #{r['n']}", f"Chances for {when}".replace('for the rest', 'rest'), items),
                    HOME + 'forecasts.html'))
    return out


INDEPENDENT = ("Forecasts are DrawSight estimates from IRCC's past rounds and pool, not guarantees; IRCC does not announce round dates. "
               "An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.")


def locked_in(week, now):
    """Draw week (owner, 2026-12-29): once the week's forecast is locked after IRCC's pool snapshot, one post says it is locked, when,
    and what it says, so the week's rounds can be checked against it. Written once per lock."""
    out = []
    for wk, key in (((week or {}).get('this_week') or {}, 'p_now'), ((week or {}).get('next_week') or {}, 'p_before_week')):
        lk = wk.get('lock') or {}
        if lk.get('basis') != 'pool_snapshot' or not wk.get('monday') or wk['monday'] < (now.date() - timedelta(days=now.weekday())).isoformat(): continue
        items = week_items(wk, key)
        if not items: continue
        tag = f"Locked in: forecasts for the week of {day(wk['monday'])}"
        caption = (f"{tag}\nIRCC's pool snapshot of {day(lk['snapshot_as_of'])} is in our models. These are the week's locked forecasts, "
                   f"saved {day(lk['locked_at'][:10])} at {lk['locked_at'][11:16]} Toronto time. We'll be scored on them, round by round:\n"
                   + '\n'.join(forecast_line(i) for i in items)
                   + "\nIf anything changes them before a round, it's posted as an update and the locked version stays on record.\n"
                   "Every category and your score's chances are in the first comment.\n" + INDEPENDENT)
        out.append((tag, caption, lambda items=items, wk=wk: chance_cards('Locked forecast', f"Week of {day(wk['monday'])}", items), HOME + 'forecasts.html'))
    return out


def week_so_far(week, rounds, posted_text, now):
    """Draw week (owner, 2026-12-29): after a second round in the same week, how the week's rounds fit together: each result beside
    the locked call, the invitations so far, and what is still likely. Posted after that round's result and its 'What's next'."""
    wk = (week or {}).get('this_week') or {}
    happened = sorted(wk.get('happened') or [], key=lambda r: r['n'])
    if len(happened) < 2 or not re.search(rf"What's next after round #{happened[-1]['n']}\b", posted_text): return []
    tag = f"This week so far: {len(happened)} rounds, week of {day(wk['monday'])}"
    def line(r):
        ours = r.get('ours') or {}
        call = (f"locked call {ours['forecast']:g} ({ours['low']:g}–{ours['high']:g}), {'inside' if ours.get('in_range') else 'outside'} the range"
                if ours.get('forecast') is not None else 'no locked call')
        return f"#{r['n']} {r['name']}, {day(r['date'])}: {r.get('size', 0):,} invited, cutoff {r['cutoff']} · {call}"
    left = week_items(wk, 'p_now') if now.isoweekday() < 5 else []
    caption = (f"{tag}\n" + '\n'.join(line(r) for r in happened)
               + f"\n{sum(r.get('size', 0) for r in happened):,} invitations this week so far. Each round invites the highest-ranked people it covers, "
               "so they leave the pool while new profiles keep arriving.\n"
               + (('Still possible this week:\n' + '\n'.join(forecast_line(i) for i in left) + '\n') if left else '')
               + "Every result and our full record are in the first comment.\n" + INDEPENDENT)
    items = left or week_items((week or {}).get('next_week') or {}, 'p_before_week')
    return [(tag, caption, lambda items=items: chance_cards('This week so far', f"{len(happened)} rounds this week", items), HOME + 'record.html')]


def month_record(scorecard, now):
    """Early each month (days 1-7, late evening): last month's live forecast record, misses included."""
    if now.day > 7 or now.isoweekday() == 5 or now.hour not in LATE: return []   # Fridays at this hour: the week review
    first = now.date().replace(day=1); last_month_end = first - timedelta(days=1); start = last_month_end.replace(day=1)
    calls = [c for c in scorecard.get('live', []) if c.get('forecast') is not None and c.get('actual') is not None
             and start.isoformat() <= c['date'] <= last_month_end.isoformat()]
    if not calls: return []
    month = f'{start:%B} {start.year}'
    errs = [abs(c['actual'] - c['forecast']) for c in calls]
    within5, inside = sum(e <= 5 for e in errs), sum(bool(c.get('in_range')) for c in calls)
    tag = f'Forecast record: {month}'
    worst = max(calls, key=lambda c: abs(c['actual'] - c['forecast']))
    points = [f"{len(calls)} rounds forecast before IRCC held them", f"{within5} within 5 points of the actual cutoff",
              f"{inside} inside our stated range", f"Average miss: {sum(errs) / len(errs):.1f} points; largest: round #{worst['round']} ({abs(worst['actual'] - worst['forecast']):.0f} points)"]
    caption = (f"{tag}\nHow DrawSight's forecasts did against IRCC's actual cutoffs in {month}: " + '; '.join(points) + ".\n"
               "We publish every forecast before the round and every miss after it. The full track record is in the first comment.\n"
               "Source: IRCC rounds; forecasts saved before each round. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.")
    item = {'label': 'Our track record', 'title': f'Forecast record: {month}', 'points': points,
            'source_line': 'IRCC rounds vs forecasts saved before each round. Not immigration advice.'}
    return [(tag, caption, lambda: explainer_card(item), HOME + 'record.html')]


def due(rounds, scorecard, week, posted_text, now):
    """Posts still to make, as (tag, caption, card maker, link)."""
    calls = {c['round']: c for c in scorecard.get('live', [])}
    out = []
    for r in sorted(rounds, key=lambda r: r['n']):
        if date.fromisoformat(r['date']) >= now.date() - timedelta(days=RECENT_DAYS) and not re.search(rf"Round #{r['n']}\b", posted_text):
            out.append((f"Round #{r['n']}", round_post(r, calls.get(r['n'])), lambda r=r: round_card(r, calls.get(r['n'])),
                        HOME + PAGES.get(r['type'], 'forecasts.html')))
    monday = (week or {}).get('monday')
    if monday == now.date().isoformat() and 8 <= now.hour < 13 and f'Week of {day(monday)}' not in posted_text:
        items = week_items(week)
        if items:
            out.append((f'Week of {day(monday)}', week_post(monday, items), lambda: week_card(monday, items), HOME + 'forecasts.html'))
    return out[:MAX_POSTS]


def planned_today(entries, tags, now, text='message', when='created_time'):
    """How many planned posts (entries containing one of `tags`) went out today, local time."""
    return sum(1 for e in entries if (ts := local_time(e, when)) and ts.date() == now.date() and any(t in (e.get(text) or '') for t in tags))


def posted_today_from(entries, tags, now, text='message', when='created_time'):
    return planned_today(entries, tags, now, text, when) > 0


def last_label(queue, entries, text='message'):
    """Label of the most recent planned post (entries are newest first), so the next one can differ."""
    for e in entries:
        for it in queue:
            if it['tag'] in (e.get(text) or ''): return it.get('label')
    return None


REEL_AFTER_DAYS, REEL_PLATFORMS = 1, ('facebook', 'instagram', 'youtube')   # owner: more Reels, sooner (reach and payouts)
VIDEO_FIRST = ('facebook', 'instagram')   # owner, 2026-12-29: on these, video in every format; pictures only where a video doesn't fit
DATA_CAROUSEL = "Next week's forecast, every category"   # owner, 2026-12-29: video for everything, carousels only where needed and minimal: this full table, Sundays only
VIDEO_FIRST_SKIP = ('Video: ', 'Quiz: ', 'Round #')   # already video or with their own Reel; a round's result posts as a picture first, for speed


def reel_first(it, platform):
    """A guide that goes out as its Reel in place of its carousel."""
    return platform in REEL_PLATFORMS and bool(it.get('reel_only'))   # guides keep their carousel too: one guide, two posts, supply for the floor


SKIP_SPOKEN = re.compile(r'first comment|link in bio|DrawSight is independent|An educational forecast|not immigration advice|^Source|^Sources|#', re.I)


def spoken_lines(caption, most=5):
    """What Pin says over a card video: the caption's own lines in order (its facts), without the link, source and disclaimer lines,
    which are on the cards and in the caption. The voice reads numbers and links the human way (delivery.py)."""
    lines = [l.strip() for l in caption.split('\n') if l.strip() and not SKIP_SPOKEN.search(l)]
    return lines[:most]


def as_video(t, today):
    """A picture post as a short video of its own cards (each long enough to read, music, the DrawSight end card); same tag and words."""
    tag, caption, card, link = t
    if tag.startswith(VIDEO_FIRST_SKIP) or (tag.startswith(DATA_CAROUSEL) and today.isoweekday() == 7): return t
    def make():
        c = card()
        if isinstance(c, dict): return c
        cs = c if isinstance(c, list) else [c]
        import reels
        video = with_end_card(cs, [14] * len(cs), day(today.isoformat()), script=spoken_lines(caption))
        return {'video': video, 'ai_voice': reels.LAST_VOICED}
    return tag, caption, make, link
VIDEO_ONLY = ('youtube',)   # platforms that only take videos: every guide's Reel is offered there straight away
# owner, Dec 30, 2026: the old card templates are retired. Planned posts are now episodes (tools/blueprint.py), full-frame animated
# Reels written to the owner's standard; the queue's verified guides stay as the facts those episodes are built from. Data posts
# (rounds, forecasts, pool and news) still post as they are. False brings the guides, stories and Pool moments back.
CARDS_RETIRED = os.environ.get('CARDS_RETIRED', 'yes') != 'no'
REPEAT_DAYS = 56   # an evergreen guide can run again 8 weeks after it last ran on that platform, if its sources are unchanged


def local_time(e, when):
    try:
        return datetime.fromisoformat(e.get(when, '').replace('Z', '+00:00').replace('+0000', '+00:00')).astimezone()
    except ValueError:
        return None


def reel_items(queue, posted_text, entries, now, text='message', when='created_time', log=None, platform='facebook'):
    """Each carousel guide also becomes a Reel (Reels reach the most people who don't follow us yet), offered at
    least REEL_AFTER_DAYS after the carousel went out on that platform, so followers don't get the same thing twice in a row."""
    out, log = [], log or {}
    for it in queue:
        if not it.get('approved'): continue
        if platform in VIDEO_ONLY:   # no carousel goes there first; never re-uploaded (not evergreen)
            out.append({**it, 'tag': f"Video: {it['tag']}", 'caption': f"Video: {it.get('caption', it['tag'])}", 'label': f"{it['label']} video",
                        'platforms': [platform], 'format': 'reel', 'evergreen': False, 'priority': min(it.get('priority', 3), 5)})
            continue
        reel_only = reel_first(it, platform)   # owner, 2026-12-29: a post that goes out as its Reel instead of its carousel
        if not reel_only and it['tag'] not in posted_text and it['tag'] not in log: continue
        firsts = [] if reel_only else  [t.date() for e in entries if it['tag'] in (e.get(text) or '') and not (e.get(text) or '').startswith('Video: ')
                  if (t := local_time(e, when))] + ([date.fromisoformat(log[it['tag']])] if it['tag'] in log else [])
        if firsts and max(firsts) > now.date() - timedelta(days=REEL_AFTER_DAYS): continue
        base = {k: v for k, v in it.items() if k not in ('at', 'extra', 'reel_at')} if 'at' in it or 'reel_at' in it else it   # a post set for an hour is a one-off: its Reel joins the usual plan
        if 'reel_at' in it: base = {**base, 'at': it['reel_at'], 'extra': True}   # unless the Reel itself is set for an hour (owner, 2026-12-29)
        out.append({**base, 'tag': f"Video: {it['tag']}", 'caption': f"Video: {it.get('caption', it['tag'])}", 'label': f"{it['label']} video",
                    'platforms': [p for p in it.get('platforms', FEED) if p in REEL_PLATFORMS], 'format': 'reel',
                    'priority': min(it.get('priority', 3), 5)})   # a post dated to its day (priority 9) doesn't make its Reel jump the queue
    return out


def learned_quiz_hours(learned, platform):
    """Quizzes go in the evening to start (people browse at leisure); a slot that wins in results replaces it."""
    slot = ((learned or {}).get('quiz_slot') or {}).get(platform)
    return {'midday': MIDDAY, 'afternoon': AFTERNOON, 'night': NIGHT}.get(slot, EVENING)


def ready_items(queue, posted_text, now, platform='facebook', log=None):
    """Approved, due, for this platform, and not posted: neither among the platform's recent posts nor in the machine's
    durable post log, except evergreen guides whose last run was REPEAT_DAYS or more ago."""
    log = log or {}
    def unposted(it):
        if it['tag'] in posted_text: return False
        last = log.get(it['tag'])
        return not last or (it.get('evergreen') and date.fromisoformat(last) <= now.date() - timedelta(days=REPEAT_DAYS))
    import motion_reel   # a post the motion Reels replace (replaced_by: a content/reels/relatable.json id) waits while they run; it fills its slot while they're off
    gone = motion_reel.enabled()
    return [it for it in queue if it.get('approved') and it['after'] <= now.date().isoformat() <= it.get('until', '9999-12-31') and not (gone and it.get('replaced_by'))
            and not (reel_first(it, platform) and it.get('format') != 'reel')   # its Reel goes in its place (reel_items)
            and (platform in (ps := it.get('platforms', FEED)) or (platform == 'telegram' and set(ps) & set(FEED) and it.get('format') != 'reel')) and unposted(it)]   # Telegram: the feed's posts too (owner, 2026-12-28: 6 a day on each platform)


def queue_due(queue, posted_text, entries, now, platform='facebook', text='message', when='created_time', demand=None, log=None, learned=None, moment=None):
    """The planned post for this run, if any: one midday and one in the evening, a third in the afternoon once
    THIRD_SLOT_AT approved posts wait; none past the fatigue guard's cap, if results set one; never one already posted; never the
    same kind (label) twice in a row when another is available; higher priority (plus demand) first, then queue order.
    Every platform also keeps the playbook's daily floor (owner, 2026-12-28: at least 6 posts a day on each platform): while
    it is behind the floor's share of the day and its last post is old enough, the next verified post goes out (behind())."""
    queue = queue + reel_items(queue, posted_text, entries, now, text, when, log, platform)
    ready = ready_items(queue, posted_text, now, platform, log)
    supply = len(ready)   # all verified content waiting, quizzes and posts set for a day or hour included, decides the extra slots
    quiz_today = planned_today(entries, [q['tag'] for q in queue if q.get('options')], now, text, when)
    ready = [it for it in ready if not it.get('options') or (now.hour in learned_quiz_hours(learned, platform) and not quiz_today)]
    ready = [it for it in ready if not playbook.worried(it.get('caption'))]   # never a post that sells worry (playbook rule)
    if (mix := story_mix(entries, queue, now, moment, when, text)) is not None:   # between rounds: stories hold their share (owner, Dec 29: about 60%)
        story = set(playbook.load()['stories']['story_types'])
        ready = [it for it in ready if playbook.type_of(it['tag'], queue) in story or it.get('extra') or 'at' in it or mix or behind(entries, now, when, moment)]   # an hour or day Ian set isn't held
    learned = learned or {}
    cap = learned.get('daily_max', {}).get(platform, DAILY_MAX)
    if not ready or (cap and planned_today(entries, [''], now, text, when) >= cap): return []
    first = {'morning': MORNING, 'afternoon': AFTERNOON}.get(learned.get('slot', {}).get(platform), MIDDAY)   # results showed queue posts do better then (evening is always a slot)
    if extra := [it for it in ready if it.get('extra') and (now.hour >= it['at'] if 'at' in it else now.hour in first)]:   # owner, 2026-12-27: a dated post goes out on top of the day's plan; `at` (Toronto hour, owner 2026-12-28) sets its hour
        return [max(extra, key=lambda it: (it.get('priority', 3), -extra.index(it)))]
    ready = [it for it in ready if not it.get('extra')]
    if not ready: return []
    active = [first, EVENING] + ([AFTERNOON] if first != AFTERNOON and supply >= THIRD_SLOT_AT and now.isoweekday() != 7 else []) \
             + [NIGHT]   # night posts now, without waiting for audience data (owner, 2026-12-29); Sunday afternoon: cutoff board
    extra_tags = [q['tag'] for q in queue if q.get('extra')]   # a guide's tag is part of its Reel's, so set posts are left out by their start
    early = now.hour < MORNING.start   # the world slots before Toronto's morning count on their own, so the day's plan stays as it was
    allowed = sum(now.hour >= w.start for w in (WORLD if early else active)) if any(now.hour in w for w in (WORLD if early else active)) else 0
    in_slots = [e for e in entries if (ts := local_time(e, when)) and (ts.hour < MORNING.start) == early   # a night-time launch adds to the day
                and not any((e.get(text) or '').startswith(t) for t in extra_tags)]
    if planned_today(in_slots, [q['tag'] for q in queue if not q.get('extra')], now, text, when) >= allowed and (early or not behind(entries, now, when, moment)): return []
    prev = last_label([q for q in queue if not q.get('extra')], entries, text)   # extras don't change the day's plan
    demand = demand or {}
    boost = lambda it: min(sum(demand.get(t, 0) for t in it.get('topics', [])), 5) * 0.4   # what people are asking about
    fmt = lambda it: 'reel' if it.get('format') == 'reel' else 'carousel' if it.get('slides') else 'image'
    proven = lambda it: (1 if learned.get('format', {}).get(platform) == fmt(it) else 0) + playbook.tilt(it['tag'], queue, platform, learned, now)   # the format and types that held up in results
    return [max(ready, key=lambda it: (it.get('priority', 3) + boost(it) + proven(it) - (1.5 if prev and it.get('label') == prev else 0),
                                       fmt(it) == 'reel', -ready.index(it)))]   # owner, 2026-12-29: at the same score a Reel goes first; other formats keep posting beside them


def story_mix(entries, queue, now, moment, when='created_time', text='message'):
    """Between rounds: True while one more non-story post keeps today's story share at the playbook's target, False when it
    wouldn't; None in other moments (round days and the calm after: data leads, nothing is held for the mix)."""
    if moment not in ('quiet', 'build_up', 'policy_change'): return None   # plan() passes the moment it just worked out
    try: pb = playbook.load()['stories']
    except Exception as e: print('Story mix skipped:', e); return None   # a broken playbook never stops posting
    today = [(e.get(text) or '').split('\n', 1)[0] for e in entries if (ts := local_time(e, when)) and ts.date() == now.date()]
    stories = sum(playbook.type_of(t, queue) in pb['story_types'] for t in today)
    return stories >= pb['target_story_share_between_rounds'] * (len(today) + 1)


DRAW_WEEK = {'build_up', 'round_live', 'round_aftermath', 'surprise'}


def behind(entries, now, when='created_time', moment=None):
    """True while the platform has fewer posts today than the floor's even share of the day so far (Toronto hours fill_from
    to fill_until) and its last post is at least min_gap_minutes old, so floor posts spread out instead of bunching."""
    f = playbook.floor()
    if moment in DRAW_WEEK:   # draw week: more posts, closer together (owner, 2026-12-29)
        f = {**f, 'daily_floor': f.get('draw_week_floor', f['daily_floor']), 'min_gap_minutes': f.get('draw_week_gap_minutes', f['min_gap_minutes'])}
    if not f['fill_from'] <= now.hour <= f['fill_until']: return False
    today = sorted(ts for e in entries if (ts := local_time(e, when)) and ts.date() == now.date())
    slots = PEAK or f.get('slots')   # the day's sweet spots (playbook), or our followers' own busiest hours once Meta reports them
    if slots: share = math.ceil(f['daily_floor'] * sum(h <= now.hour for h in slots) / len(slots))
    else: share = math.ceil(f['daily_floor'] * (now.hour - f['fill_from'] + 1) / (f['fill_until'] - f['fill_from'] + 1))
    return len(today) < min(share, f['daily_floor']) and (not today or now.astimezone() - today[-1] >= timedelta(minutes=f['min_gap_minutes']))


FILL = re.compile(r'\{(chance|cutoff|size):(\w+)\}')


def with_forecast(it, week):
    """A planned post that quotes the forecast ({chance:PNP}, {cutoff:CEC}) gets the latest numbers for its `week` when it
    goes out, never numbers written days earlier. None (the post waits) if that week's forecast or a category is missing."""
    text = json.dumps(it)
    if not FILL.search(text): return it
    wk, key = next(((w, k) for k, w in (('p_now', week.get('this_week') or {}), ('p_before_week', week.get('next_week') or {}))
                    if w.get('monday') and w['monday'] == it.get('week')), (None, None))
    vals = {i['type']: i for i in week_items(wk, key)} if wk else {}
    if any(t not in vals for _, t in FILL.findall(text)): return None
    return json.loads(FILL.sub(lambda m: f"{round(vals[m[2]]['chance'] * 100)}%" if m[1] == 'chance' else f"{vals[m[2]][m[1]]:,}", text))


def queued(it):
    """A queue item as a post (tag, caption, card maker, link). Items with `slides` become carousels: the maker
    returns a list of cards (summary first, then one card per slide), which every poster handles."""
    if it.get('question'):   # a genuine question about what to explain next (never "comment YES" bait, never about anyone's own case)
        it = {**it, 'caption': it['caption'].replace('\nSource:', f"\n{it['question']}\nSource:", 1)}
    if it.get('format') == 'reel': return (it['tag'], it['caption'], lambda: guide_video(it), HOME + it['link'])
    if it.get('options'): return (it['tag'], it['caption'], lambda: quiz_cards(it), HOME + it['link'])
    return (it['tag'], it['caption'], (lambda: carousel_cards(it)) if it.get('slides') else (lambda: explainer_card(it)), HOME + it['link'])


def quiz_cards(it):
    """An interactive quiz: the question with its options, then (swipe) the answer and why, from the official page."""
    letters = 'ABCD'
    q = {'label': 'Quiz  ·  swipe for the answer', 'title': it['title'], 'checked': it['checked'], 'fit': False,
         'points': [f"{letters[i]}. {o}" for i, o in enumerate(it['options'])]}
    a = {'label': 'Answer', 'title': f"{letters[it['answer']]}. {it['options'][it['answer']]}", 'checked': it['checked'],
         'points': [it['explanation']]}
    return [explainer_card(q), explainer_card(a)]


def with_end_card(cards, words, checked, lang='en', kind='guide', script=None):
    """MP4: the cards, each long enough to read, then a DrawSight card (in the post's language), over music for `kind`."""
    from reels import reel
    title, independent = END_CARD.get(lang, END_CARD['en'])
    end = {'label': 'DrawSight', 'title': title, 'checked': checked, 'pin': True, 'points': ['expressentrydrawsight.com', 'Instagram @drawsight · Telegram t.me/DrawSight · Facebook: DrawSight', independent],
           **({'source_line': ' '} if lang != 'en' else {})}   # the English footer line has no place on a French or Spanish card
    if not script: return reel(cards + [explainer_card(end)], words + [12], kind)
    return reel(cards + [explainer_card(end)], words + [12], kind, script=script, end_seconds=1.5)


def reel_video(it):
    """A guide as a Reel: a carousel's cards (cover without "swipe"), a quiz (question, a pause to guess, the answer), or a single card."""
    lang = it.get('lang', 'en')
    if it.get('options'):
        return with_end_card(quiz_cards(it), [len(f"{it['title']} {' '.join(it['options'])}".split()) + 8, len(it['explanation'].split())], it['checked'], lang)
    if not it.get('slides'):
        return with_end_card([explainer_card(it)], [len(f"{it['title']} {' '.join(it['points'])}".split())], it['checked'], lang)
    hook = cover_hook(it)
    texts = [f"{it['title']} {hook or ''}"] + [f"{sl['title']} {' '.join(sl['points'])}" for sl in it['slides']]
    cover = explainer_card({**it, 'points': [re.sub(r'\s*(Swipe|Faites défiler|Desliza)[^.]*\.', '', hook or '').strip() or it['title']]})   # no "swipe" in a video
    return with_end_card([cover] + carousel_cards(it)[1:], [len(t.split()) for t in texts], it['checked'], lang)


def cover_hook(it, now=None):
    """The cover's line. An item may carry `hooks` (2 more openings, written and verified with it): then the openings
    rotate by day and the one used is recorded with the post (A/B test of opening cards, by series = label)."""
    if not it.get('hooks'): return it.get('hook')
    import variants
    return variants.pick(it['tag'], it['label'], [it.get('hook')] + list(it['hooks']), now or datetime.now())[1]


def carousel_cards(it):
    n = len(it['slides'])
    import motion_reel
    cast = motion_reel.cast_for(it).get('person')
    cover = {**it, 'points': [cover_hook(it) or 'Swipe for the details'], 'pin': cast or True}   # a cover, so slide 1 never repeats the summary
    return [explainer_card(cover)] + [explainer_card({'label': f"{it.get('card_label') or it['label']}  ·  {i}/{n}", 'title': sl['title'], 'points': sl['points'],
                                                   'checked': it['checked'], 'source_line': it.get('source_line')}) for i, sl in enumerate(it['slides'], 1)]


NEWS_POST = re.compile(r'express entry|comprehensive ranking|\bcrs\b|category-based|invitations? to apply|immigration levels|'
                       r'levels plan|provincial nominee|unauthori[sz]ed (paid )?(immigration )?(advice|representative)', re.I)
_news = None


def news_posts(now, platform):
    """IRCC's own Express Entry announcements from the last two days, posted as soon as they appear: the title,
    IRCC's own summary and the official link, nothing interpreted (explanations follow once verified)."""
    global _news
    if platform not in FEED + ('telegram',): return []
    if _news is None:
        from policy_watch import SOURCES, fetch, news_items
        try:
            src = next(s for s in SOURCES if s['id'] == 'ircc_news')
            _news = [i for i in news_items(fetch(src['url']), now.astimezone(), days=2) if NEWS_POST.search(i['title'] + ' ' + i['summary'])]
        except Exception as e:  # the feed being down never stops other posts
            print('IRCC news feed unavailable:', e); _news = []
    out = []
    for i in _news:
        tag = f"IRCC update: {i['title'][:150]}"
        summary = i['summary'][:400].rsplit(' ', 1)[0] + ('…' if len(i['summary']) > 400 else '')
        caption = (f"{tag}\n{summary}\nRead IRCC's official announcement: the link is in the first comment. "
                   "We'll explain what it means on our What's changed page once we have checked the details.\n"
                   "Source: IRCC. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.")
        item = {'label': 'IRCC update', 'fit': True, 'title': i['title'][:150], 'points': [summary] if summary else [],
                'source_line': f"Source: IRCC news release, {day(i['published'][:10])}. Not immigration advice."}
        out.append((tag, caption, lambda item=item: explainer_card(item), i['link']))
    return out


POOL_DAYS = 10   # a new pool snapshot is posted only while it is this fresh


def pool_post(pool, now):
    """IRCC's latest published pool distribution, posted as soon as the machine has it: totals straight from IRCC's
    score bands, and the change since the previous snapshot."""
    latest, series = pool.get('latest') or {}, pool.get('series') or []
    asof = latest.get('asof')
    if not asof or date.fromisoformat(asof) < now.date() - timedelta(days=POOL_DAYS): return []
    bands = latest.get('bands', {})
    total = sum(bands.values())
    above = bands.get('601-1200', 0) + bands.get('501-600', 0)
    prev = next((x for x in reversed(series) if x['date'] < asof and x.get('total')), None)
    tag = f'Express Entry pool on {day(asof)}'
    lines = [f'{total:,} candidates in the pool', f"{above:,} with a CRS score above 500 ({bands.get('601-1200', 0):,} above 600)",
             f"{bands.get('491-500', 0):,} between 491 and 500, and {bands.get('481-490', 0):,} between 481 and 490"]
    if prev:
        change = total - prev['total']
        lines.append(f"{'Up' if change > 0 else 'Down'} {abs(change):,} since {day(prev['date'])}" if change else f"Unchanged since {day(prev['date'])}")
    caption = (f"{tag}\nIRCC's latest published distribution: " + '; '.join(lines) + '.\n'
               "Where does your score sit? The full distribution and the CRS calculator are in the first comment.\n"
               "Source: IRCC. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.")
    item = {'label': 'Pool update', 'title': f'The Express Entry pool on {day(asof)}', 'points': lines,
            'source_line': f'Source: IRCC pool data as of {day(asof)}. Not immigration advice.'}
    return [(tag, caption, lambda: explainer_card(item), HOME + 'pool.html')]


def forecast_history(now, save=None):
    """The last saved next-week forecast before today (for 'what changed'); with `save`, today's values are kept.
    Private machine state, so it only works inside the GitHub workflow; elsewhere there is simply no change line."""
    try:
        import machine_state
        if not machine_state.available(): return None
        hist = machine_state.state('forecasts') or {}
        today = now.date().isoformat()
        if save and hist.get(today) != save:
            hist[today] = save
            machine_state.state('forecasts', dict(sorted(hist.items())[-30:]))
        past = [d for d in hist if d < today]
        return hist[max(past)] if past else None
    except Exception as e:   # the forecast still posts without the comparison
        print(f'Forecast history unavailable: {e}')
        return None


def post_log(platform):
    """The machine's durable record of planned posts per platform ({tag: last date}). Recent posts read from a platform
    only reach back a few days, so without this a guide would run again once it scrolled out of view."""
    try:
        import machine_state
        return (machine_state.state('posted') or {}).get(platform, {}) if machine_state.available() else {}
    except Exception as e:
        print(f'Post log unavailable: {e}')
        return None


PEAK = None   # Toronto hours when our Instagram followers are most online (learned['peak_hours'], from Meta's online_followers)


def learned_rules():
    """What the results report adopted (state/learned.json); empty until 3 weeks of results exist or outside the workflow."""
    global PEAK
    try:
        import machine_state
        learned = machine_state.state('learned') or {} if machine_state.available() else {}
        PEAK = learned.get('peak_hours') or None
        return learned
    except Exception as e:
        print(f'Learned rules unavailable: {e}')
        return {}


def after_post(tag, platform='facebook'):
    """Record a planned post in the durable log; remember what a next-week forecast said, so tomorrow's can say what changed."""
    import variants
    variants.record(tag, date.today().isoformat())   # the opening this post used (A/B), for social_report.py
    if tag.startswith("Next week's forecast") and _desk_values.get('next_week'):
        forecast_history(datetime.now(), save=_desk_values['next_week'])
    queue = json.load(open(QUEUE_FILE)) if QUEUE_FILE.exists() else []
    try: playbook.record(tag, platform, queue)   # type and moment, so results are learned per post type
    except Exception as e: print(f'Playbook log not updated for {tag}: {e}')
    if tag.startswith(('Video: ', 'Example: ')) or any(it['tag'] == tag for it in queue):   # example stories too (stories.REPEAT_DAYS)
        try:
            import machine_state
            if not machine_state.available(): return
            log = machine_state.state('posted') or {}
            log.setdefault(platform, {})[tag] = date.today().isoformat()
            machine_state.state('posted', log)
        except Exception as e:   # the post is out; a missed log entry only risks a repeat, so say so loudly
            print(f'WARNING: post log not updated for {tag}: {e}')


# One clear ask on every post (owner, 2026-12-29: funnel people to the site and our platforms). Forecasts, rounds and other
# timely data ask for a follow (the site's own "Get round alerts" wording); everything else (stories, guides, quizzes,
# checklists) points to the site. Instagram can't link in a caption, so it says "link in bio". French and Spanish posts
# ask in their language. A post that already makes the ask keeps its own.
FOLLOW_TYPES = {'round_result', 'whats_next', 'draw_watch', 'week_in_review', 'forecast_record', 'category_spotlight', 'next_week_forecast',
                'cutoff_board', 'likely_this_week', 'monday_outlook', 'pool_update', 'ircc_update', 'surprise_explainer', 'missed_this_one', 'invited_60_days'}
FOLLOW_TAGS = ('Express Entry chances', 'Express Entry pool', 'Latest Express Entry cutoffs')
HANDLES = {'facebook': 'Facebook', 'instagram': 'Instagram @drawsight', 'telegram': 'Telegram t.me/DrawSight'}
SITE_ASK = {'en': ('Check your own CRS score, free, at expressentrydrawsight.com.', 'Check your own CRS score, free: link in bio.'),
            'fr': ('Calculez votre propre score CRS gratuitement sur expressentrydrawsight.com.', 'Calculez votre propre score CRS gratuitement : lien dans la bio.'),
            'es': ('Calcule su propio puntaje CRS gratis en expressentrydrawsight.com.', 'Calcule su propio puntaje CRS gratis: enlace en la bio.')}


def follow_ask(platform):
    here = {'facebook': 'follow this Page', 'instagram': 'follow @drawsight', 'telegram': 'stay in this channel'}.get(platform, 'follow DrawSight')
    elsewhere = ' and '.join(h for p, h in HANDLES.items() if p != platform)
    return f'Get round alerts: {here}, and find us on {elsewhere}.'


def with_ask(t, platform, queue):
    """The post with its one ask, put just above its last line (the source and not-advice line)."""
    tag, caption, *rest = t
    base = tag.removeprefix('Video: ')
    lang = next((q.get('lang', 'en') for q in queue if q['tag'] == base), 'en')
    try: kind = playbook.type_of(tag, queue)
    except Exception: kind = None   # a broken playbook never stops posting: the tag alone decides
    follow = lang == 'en' and (kind in FOLLOW_TYPES or base.startswith(FOLLOW_TAGS + FORECAST_TAGS + ('Round #', 'IRCC update')))
    if follow and ('Get round alerts' in caption or 't.me/DrawSight' in caption): return t
    if not follow and ('expressentrydrawsight.com' in caption or 'link in bio' in caption): return t
    ask = follow_ask(platform) if follow else SITE_ASK.get(lang, SITE_ASK['en'])[platform == 'instagram']
    lines = caption.split('\n')
    calc = next((i for i, l in enumerate(lines) if 'calculator' in l and 'first comment' in l), None)
    if not follow and calc is not None:   # "Where would you land? The CRS calculator is in the first comment." becomes the ask itself
        lines[calc] = re.sub(r'\s*[^.?!]*calculator[^.?!]*first comment\.', ' ' + ask, lines[calc]).strip()
        return (tag, '\n'.join(lines), *rest)
    return (tag, '\n'.join(lines[:-1] + [ask, lines[-1]]) if len(lines) > 1 else f'{caption}\n{ask}', *rest)


def plan(site, posted, entries, now, text='message', when='created_time', platform='facebook', launch=False):
    """Everything due on one platform: new rounds, the Monday outlook and today's planned post, minus anything
    paused by an open policy hold. `posted`/`entries` are that platform's own recent posts (the record of what went out).
    launch=True (owner, once): today's forecast post, next week's forecast and a planned guide go out now, whatever the hour."""
    at = (lambda h: now.replace(hour=h, minute=23)) if launch else (lambda h: now)
    from policy_watch import held, is_held  # an official page changed and is not yet re-verified: dependent posts wait
    load = lambda f: json.load(open(f'{site}/data/{f}'))
    todo = due(load('rounds.json'), load('scorecard.json'), load('week.json').get('this_week'), posted, now)
    todo += [t for t in news_posts(now, platform) if t[0] not in posted]   # IRCC announcements go out immediately
    todo += [t for t in pool_post(load('pool.json'), now) if t[0] not in posted]   # new IRCC pool data, immediately
    if platform in REEL_PLATFORMS:   # the day's scheduled episodes (content/schedule.json), each at its own hour, like the urgent posts
        import episodes; todo += [t for t in episodes.posts(site, posted, entries, now, text, when, platform) if t[0] not in posted]
    if platform in REEL_PLATFORMS:   # a round, pool or news post whose template Ian approved goes out as its video (tools/triggered.py)
        try: import triggered; todo = triggered.upgrade(todo, load('rounds.json'), load('pool.json'), _news, platform)
        except Exception as e: print('Template videos skipped:', repr(e)[:160])
    urgent = {t[0] for t in todo}   # rounds, IRCC news and pool data: right away, at any hour, on top of the day's slots
    if os.environ.get('POSTING') == 'urgent_only':   # owner, 2026-12-29: scheduled posts paused while the new videos are rebuilt; rounds, IRCC news and pool data still post
        print('POSTING=urgent_only: rounds, IRCC news, pool data, the scheduled episodes and checked episode blueprints post; the old cards do not.')
        if platform in REEL_PLATFORMS and not episodes.reserved(now) and behind(entries, now, when):   # an open slot on a normal day: the next checked episode
            import blueprint; todo += [t for t in blueprint.posts(site, posted, entries, now, text, when, platform, post_log(platform))[:1] if t[0] not in posted]
        if platform in REEL_PLATFORMS:   # owner, Dec 30: next week's forecast between draw weeks and the locked draw-week forecast, as the template video Ian approves (never as cards)
            try:
                import triggered; wk = load('week.json')
                fc = [t for t in next_week_forecast(wk, at(19), None, load('rounds.json')) + locked_in(wk, now) if t[0] not in posted]
                if (why := is_held('facebook_week_ahead')): print('Forecast videos paused:', why)   # the template's yes never skips a source hold
                else: todo += triggered.forecast_videos(fc, wk, week_items)
            except Exception as e: print('Forecast videos skipped:', repr(e)[:160])
        return [with_ask(t, platform, []) for t in todo]
    todo += [t for t in week_review(load('rounds.json'), load('scorecard.json'), now) if t[0] not in posted]   # Friday recap
    todo += [t for t in forecast_desk(load('week.json'), load('rounds.json'), at(9), posted) if t[0] not in posted]   # daily forecast post
    todo += [t for t in after_round(load('week.json'), load('rounds.json'), posted, now) if t[0] not in posted]   # recalculated chances after a round
    todo += [t for t in locked_in(load('week.json'), now) if t[0] not in posted]   # draw week: the week's locked forecast, once
    todo += [t for t in week_so_far(load('week.json'), load('rounds.json'), posted, now) if t[0] not in posted]   # draw week: how its rounds fit together
    todo += [t for t in month_record(load('scorecard.json'), now) if t[0] not in posted]   # monthly accuracy report
    todo += [t for t in cutoff_board(load('rounds.json'), now) if t[0] not in posted]   # Sunday reference card
    todo += [t for t in year_review(load('rounds.json'), now) if t[0] not in posted]   # January 3
    if not CARDS_RETIRED: todo += stories.posts(site, lambda h: now, posted, entries, now, text, when, platform)   # example, round, journey and forecast stories, judged by the real hour (not launch's); never raises
    if platform in REEL_PLATFORMS:   # Reels only where video goes
        todo += [t for t in video_events(load('week.json'), load('rounds.json'), load('scorecard.json'), posted, now) if t[0] not in posted]
    prev = forecast_history(now) if at(19).hour in FULL_WEEK else None
    todo += [t for t in next_week_forecast(load('week.json'), at(19), prev, load('rounds.json')) if t[0] not in posted]   # outside draw weeks
    queue = json.load(open(QUEUE_FILE)) if QUEUE_FILE.exists() else []
    try: import draw_cycle; todo, queue = draw_cycle.apply(site, todo, queue, posted, now, platform, _news or [])   # Phase 3: draw-cycle posts, calm after rounds
    except Exception as e: print('Draw-cycle step skipped:', e)   # never stops the rest of the plan
    log = post_log(platform) if queue else {}
    if log is None:   # without the durable log a guide could repeat: planned posts wait, everything else still goes
        print('Planned posts skipped this run: the post log could not be read.'); queue = []
    elif platform in REEL_PLATFORMS and CARDS_RETIRED:   # the episodes (tools/blueprint.py): the machine's Reels, to the owner's standard; never raises
        import blueprint   # a day with schedule rows keeps its slots on draw-week days too: no other episode fills an unapproved one
        if not episodes.reserved(now): todo += [t for t in blueprint.posts(site, posted, entries, now, text, when, platform, log) if t[0] not in posted]
    elif platform in REEL_PLATFORMS:   # Pool moments / Behind the forecast: one motion Reel a day at midday, never raises
        import relatable; todo += [t for t in relatable.posts(site, posted, entries, now, text, when, platform, log) if t[0] not in posted]
    if platform == 'facebook' and now.hour == 21 and queue and len(ready_items(queue, posted, now, platform, log)) < LOW_SUPPLY:
        from policy_watch import alert   # fewer posts, never weaker ones: ask for more verified content
        alert('content-supply', 'Fewer than 14 verified posts are waiting', 'The machine posts fewer planned posts rather than weaker ones. '
              'Write and verify more guides (content/queue.json) so every platform can keep its 6 posts a day.')
    fresh = {t for i in (_news or []) for t in topics_of(i['title'] + ' ' + i['summary']) if t != 'general'}
    try: playbook.MOMENT[platform] = playbook.moment(site, now, _news or [])   # known before the queue pick: types that wait after rounds gain no points
    except Exception as e: print('Playbook moment unknown before the queue pick:', e)
    if launch and planned_today(entries, [q['tag'] for q in queue], now, text, when): queue = []   # one launch guide a day, even if run twice
    week = load('week.json')   # an item quoting a forecast that isn't there yet never takes a slot from another post
    for it in [] if CARDS_RETIRED else queue_due([q for q in queue if not set(q.get('topics', [])) & fresh and with_forecast(q, week) is not None], posted, entries, at(12), platform, text, when,
                        demand_counts(now) if queue else None, log, learned_rules() if queue else None, playbook.MOMENT.get(platform)):   # same topic as a fresh IRCC announcement: waits up to 2 days
        why = held(it['sources'])
        if why: print(f"Planned post '{it['tag']}' paused:", why)
        else: todo.append(queued(with_forecast(it, week)))
    if any(t[0].startswith(FORECAST_TAGS) for t in todo) and (why := is_held('facebook_week_ahead')):
        print('Week ahead post paused:', why)
        todo = [t for t in todo if not t[0].startswith(FORECAST_TAGS)]
    try: playbook.MOMENT[platform] = playbook.moment(site, now, _news or [])   # recorded with each post, for learning per type
    except Exception as e: print('Playbook moment skipped:', e)
    if not launch and playbook.MOMENT.get(platform) not in DRAW_WEEK:   # owner, 2026-12-29: exactly 6 slots on a normal day, at Toronto's sweet spots
        rest = sorted((t for t in todo if t[0] not in urgent), key=lambda t: platform in REEL_PLATFORMS and not t[0].startswith('Video: '))   # video first: a Reel takes the slot when one is due
        if platform in REEL_PLATFORMS and episodes.reserved(now): rest = []   # a scheduled day: its episodes are the day's slots
        todo = [t for t in todo if t[0] in urgent] + (rest[:1] if rest and behind(entries, now, when) else [])
    if platform in VIDEO_FIRST: todo = [as_video(t, now.date()) for t in todo]
    return [with_ask(t, platform, queue) for t in todo]


# ---------- picture cards ----------

def font(size, bold=False):
    return ImageFont.truetype(str(FONTS / f"atkinson-hyperlegible-latin-{700 if bold else 400}-normal.woff2"), size)


def wrap(d, text, f, width):
    lines = ['']
    for w in text.split():
        t = (lines[-1] + ' ' + w).strip()
        if d.textlength(t, font=f) <= width or not lines[-1]: lines[-1] = t
        else: lines.append(w)
    return lines


def canvas(label):
    im = Image.new('RGB', (1080, 1080), INK); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1080, 14], fill=GOLD)
    d.text((80, 80), label.upper(), font=font(36, True), fill=GOLD)
    d.text((80, 1010), 'DrawSight  ·  expressentrydrawsight.com', font=font(34, True), fill=GOLD, anchor='ls')
    return im, d


def png(im):
    b = io.BytesIO(); im.save(b, 'PNG'); return b.getvalue()


def round_card(r, call=None):
    im, d = canvas(f"Express Entry round #{r['n']}")
    d.text((80, 135), day(r['date']), font=font(44), fill=PAPER)
    y = 215
    for line in wrap(d, r['name'], font(58, True), 920)[:2]:
        d.text((80, y), line, font=font(58, True), fill=PAPER); y += 70
    d.text((80, y + 235), str(r['cutoff']), font=font(240, True), fill=PAPER, anchor='ls')
    d.text((80, y + 295), 'lowest score invited', font=font(44), fill=SOFT, anchor='ls')
    d.text((80, y + 365), f"{r['size']:,} invitations", font=font(52, True), fill=PAPER, anchor='ls')
    if call and call.get('forecast') is not None:
        miss = abs(round(call['forecast'] - r['cutoff'])); inside = call.get('in_range')
        d.rounded_rectangle([60, 790, 1020, 950], radius=24, fill=PAPER)
        d.text((100, 855), f"Our forecast before the round: {round(call['forecast'])}", font=font(44, True), fill=INK, anchor='ls')
        d.text((100, 915), f"{miss} point{'' if miss == 1 else 's'} off, {'inside' if inside else 'outside'} our range",
               font=font(40), fill=GREEN if inside else RED, anchor='ls')
    return png(im)


TRACK = '#22365E'   # bar track: a lighter navy, so the gold fill reads at a glance


def chance_bar(d, x, y, width, chance, height=16):
    d.rounded_rectangle([x, y, x + width, y + height], radius=height // 2, fill=TRACK)
    if chance > 0: d.rounded_rectangle([x, y, x + max(height, round(width * chance)), y + height], radius=height // 2, fill=GOLD)


def chances_card(label, heading, items, note='Forecasts are estimates, not guarantees.'):
    """Up to 4 kinds of round: name and chance, a gold bar for the chance, then the expected cutoff and size."""
    im, d = canvas(label)
    d.text((80, 135), heading, font=font(48, True), fill=PAPER)
    y = 245
    for i in items[:4]:
        pct = f"{round(i['chance'] * 100)}%"
        size = next((z for z in (42, 38, 34, 30) if d.textlength(i['name'], font=font(z, True)) <= 760), 30)   # full name, smaller if long
        d.text((80, y + (42 - size) // 2), fitted(d, i['name'], font(size, True), 760, 1)[0], font=font(size, True), fill=PAPER)
        d.text((1000, y), pct, font=font(42, True), fill=GOLD, anchor='ra')
        chance_bar(d, 80, y + 60, 920, i['chance'])
        d.text((80, y + 92), f"Cutoff about {i['cutoff']} (likely {i['low']}–{i['high']})  ·  {i['size']:,} invitations", font=font(32), fill=SOFT)
        y += 168
    d.text((80, 955), note, font=font(30), fill=SOFT, anchor='ls')
    return png(im)


def chance_cards(label, heading, items):
    """All kinds of round, 4 per card: one card, or a carousel when there are more."""
    pages = [items[i:i + 4] for i in range(0, len(items), 4)] or [[]]
    if len(pages) == 1: return chances_card(label, heading, pages[0])
    return [chances_card(label, f'{heading}  ({k} of {len(pages)})', p) for k, p in enumerate(pages, 1)]


def week_card(monday, items):
    return chance_cards('This week in Express Entry', f'Week of {day(monday)}', items)


def spotlight_card(c, when, history):
    """One kind of round: its chance (with a bar), the expected cutoff, and a line of its recent IRCC cutoffs."""
    im, d = canvas('Category spotlight')
    title = fitted(d, c['name'], font(56, True), 920, 2)
    y = 140
    for line in title: d.text((80, y), line, font=font(56, True), fill=PAPER); y += 68
    y += 20
    d.text((80, y), f"{round(c['chance'] * 100)}% chance of a round", font=font(44, True), fill=GOLD)
    d.text((80, y + 56), f"in {when}", font=font(32), fill=SOFT)
    chance_bar(d, 80, y + 104, 920, c['chance'])
    d.text((80, y + 140), f"Expected cutoff about {c['cutoff']} (likely {c['low']}–{c['high']})", font=font(34), fill=PAPER)
    pts = history[-8:]
    if len(pts) >= 2:   # recent cutoffs straight from IRCC's rounds
        top, x0, x1, ybase, h = y + 220, 110, 970, y + 470, 170
        lo, hi = min(p['cutoff'] for p in pts), max(p['cutoff'] for p in pts)
        span = max(hi - lo, 1)
        xy = [(x0 + (x1 - x0) * k / (len(pts) - 1), ybase - h * (p['cutoff'] - lo) / span) for k, p in enumerate(pts)]
        d.text((80, top), f"Last {len(pts)} IRCC cutoffs", font=font(30), fill=SOFT)
        d.line(xy, fill=GOLD, width=5)
        for k, ((px, py), p) in enumerate(zip(xy, pts)):
            d.ellipse([px - 8, py - 8, px + 8, py + 8], fill=GOLD)
            low = all(py >= xy[j][1] for j in (k - 1, k + 1) if 0 <= j < len(xy))   # a local low: label under the dot
            d.text((px, py + 18) if low else (px, py - 16), str(p['cutoff']), font=font(26, True), fill=PAPER, anchor='mt' if low else 'ms')
        d.text((x0, ybase + 46), day(pts[0]['date']), font=font(26), fill=SOFT, anchor='ls')
        d.text((x1, ybase + 46), day(pts[-1]['date']), font=font(26), fill=SOFT, anchor='rs')
    d.text((80, 955), 'DrawSight forecasts from IRCC round data. Not immigration advice.', font=font(30), fill=SOFT, anchor='ls')
    return png(im)


def fitted(d, text, f, width, lines=3):
    """Machine-made text (IRCC titles and summaries) shortened at a word with an ellipsis to fit; the full text is in the caption."""
    out = wrap(d, text, f, width)
    while len(out) > lines and ' ' in text:
        text = text.rsplit(' ', 1)[0].rstrip(',;:') ; out = wrap(d, text + '…', f, width)
    return out


def explainer_card(it):
    im, d = canvas(it.get('card_label') or it['label'])   # card_label: the label in the post's language (the queue label stays as the type)
    y = 140
    title = fitted(d, it['title'], font(64, True), 920) if it.get('fit') else wrap(d, it['title'], font(64, True), 920)
    if len(title) > 3 or len(it['points']) > 4: raise ValueError(f"Card text overflows (title or points): {it['title'][:60]}")   # never clip
    for line in title:
        d.text((80, y), line, font=font(64, True), fill=PAPER); y += 78
    y += 30
    for point in it['points']:
        lines = fitted(d, point, font(38), 860) if it.get('fit') else wrap(d, point, font(38), 860)
        if len(lines) > 3: raise ValueError(f"Card text overflows (a point is over 3 lines): {it['title'][:60]}")
        d.ellipse([80, y + 14, 96, y + 30], fill=GOLD)
        for line in lines:
            d.text((120, y), line, font=font(38), fill=PAPER); y += 48
        y += 22
    if y > 915: raise ValueError(f"Card text overflows into the footer: {it['title'][:60]}")   # design QA: never clip text
    top = max(600, y + 15)   # Pin, the host, waves from a cover or closing card in the room under the text (owner, 2026-12-29)
    look = it.get('pin') if isinstance(it.get('pin'), dict) else None   # an example story's person stands beside Pin
    r = min(78, (925 - top) / 3.45, (890 - top) / 3.5 if look else 99)
    if it.get('pin') and r >= 50:
        from cast_art import pin, person
        pin(d, 680 if look else 905, top, r)
        if look: person(d, 900, top, r * 0.92, look, look['name'], font(22, True))
    d.text((80, 955), it.get('source_line') or f"Source: IRCC, checked {it['checked']}. Not immigration advice.", font=font(30), fill=SOFT, anchor='ls')
    return png(im)


# ---------- comments ----------

SCAM = re.compile(r'whats\s?app|telegram|wa\.me|t\.me/|\+\d[\d\s().-]{7,}\d|\b\d{3}[\s.-]?\d{3}[\s.-]?\d{4}\b|'  # contact channels, phones
                  r'\b(dm|inbox|message|contact|call|text) (me|us)\b|apply through (me|us)|our (agency|consultancy|office)|'
                  r'we (can )?help you (get|with)', re.I)  # people selling services
QUESTION = re.compile(r'\?|^\s*(how|when|what|will|can|could|is|are|does|do|should|where|which|why|any)\b', re.I)
PERSONAL = re.compile(r"\b(will i|would i|should i|am i|do i (have|stand|qualify)|my chances|my (crs|score|points) (is|are|of)|"
                      r"i (have|got|scored) (a |an )?\d)", re.I)  # asking about their own case
TOPICS = [(r'health|nurs|caregiver|doctor|physician', 'healthcare-draws.html', 'the latest healthcare forecasts and draw history'),
          (r'french|fran[cç]ais|francophone|\btef\b|\btcf\b', 'french-draws.html', 'the latest French-language forecasts and draw history'),
          (r'\bpnp\b|provinc|nominat', 'pnp-draws.html', 'the latest PNP forecasts and draw history'),
          (r'\bcec\b|canadian experience', 'cec-draws.html', 'the latest CEC forecasts and draw history'),
          (r'\bstem\b', 'stem-draws.html', 'the latest STEM forecasts and draw history'),
          (r'trade', 'trade-draws.html', 'the latest trades forecasts and draw history'),
          (r'proof of funds|settlement fund', 'proof-of-funds.html', 'our proof of funds guide (with links to IRCC)'),
          (r'document|police cert|\beca\b|credential assess', 'express-entry-documents.html', 'our documents guide (with links to IRCC)'),
          (r'calculat|\bcrs\b|points|score', 'calculator.html', 'the CRS score calculator')]
DEMAND_TOPICS = [('healthcare', r'health|nurs|caregiver|doctor|physician'), ('french', r'french|fran[cç]ais|francophone|\btef\b|\btcf\b'),
                 ('pnp', r'\bpnp\b|provinc|nominat'), ('cec', r'\bcec\b|canadian experience'), ('stem', r'\bstem\b'),
                 ('trades', r'trade'), ('funds', r'proof of funds|settlement fund|bank|money'),
                 ('documents', r'document|police|passport|\beca\b|credential'), ('scams', r'consultant|agent|scam|fraud|lawyer'),
                 ('eligibility', r'eligib|qualif|\bfsw\b|\bfst\b|program'), ('changes', r'lmia|job offer|categor|new rule|change'),
                 ('crs', r'calculat|\bcrs\b|points|score'), ('timing', r'when|next draw|next round')]
DEMAND_DAYS, DEMAND_KEEP = 14, 500


def topics_of(text):
    """What a question is about, for the brain's demand signals (several topics can apply)."""
    return [t for t, pat in DEMAND_TOPICS if re.search(pat, text or '', re.I)] or ['general']


def record_demand(topics, now):
    """Add the topics of questions just answered to the machine's private demand log (best effort)."""
    import machine_state
    if not topics or not machine_state.available(): return
    try:
        log = machine_state.state('demand').get('asked', [])
        log += [{'topic': t, 'at': now.date().isoformat()} for t in topics]
        machine_state.state('demand', {'asked': log[-DEMAND_KEEP:]})
    except (RuntimeError, OSError, ValueError) as e:
        print('Demand log not updated:', e)


def demand_counts(now):
    """Questions per topic over the last two weeks, from the private demand log; {} when unavailable."""
    import machine_state
    if not machine_state.available(): return {}
    try:
        log = machine_state.state('demand').get('asked', [])
    except (RuntimeError, OSError, ValueError):
        return {}
    since = (now.date() - timedelta(days=DEMAND_DAYS)).isoformat()
    out = {}
    for e in log:
        if e.get('at', '') >= since: out[e['topic']] = out.get(e['topic'], 0) + 1
    return out


NOT_ADVICE = 'An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada. (Automated reply.)'
TOKEN_HELP = "The Facebook Page token was refused, so DrawSight cannot post to Facebook or Instagram until it is replaced. Make a new never-expiring Page token (steps in docs/BUILD_PLAN.md, 'Page token'), update the FB_PAGE_TOKEN secret, run the facebook-check workflow, then close this issue."
COMMENT_DAYS, MAX_REPLIES = 7, 10
KEYWORD = re.compile(r'^\W*(crs|calculator)\W*$', re.I)   # a one-word comment asking for the calculator (keyword call to action)


# Reply templates for common comments (Phase 8). Each ends with the not-advice line, none comments on anyone's own case, and
# every link is our own page or IRCC's. They go out only through classify(), so the MAX_REPLIES cap and "answer once" still apply.
IRCC_ROUNDS = 'https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/rounds-invitations.html'
IRCC_SCAMS = 'https://www.canada.ca/en/immigration-refugees-citizenship/services/protect-fraud/internet-email-telephone.html'  # checked 2026-12-29
REPLIES = {
    'calculator': "Here's the free CRS score calculator: {home}calculator.html It shows where CRS points come from; it can't assess your own case.",
    'profile': ("We can't advise on individual cases, but you can compare your score with the expected cutoffs here: {url} "
                "Enter your score in the CRS calculator ({home}calculator.html) and the forecasts show your chance in each round. "
                "For advice on your own profile, please speak with a licensed immigration consultant (CICC register) or a lawyer."),
    'next_round': ("IRCC decides when each round happens and how many people it invites. {what_cap} are here: {url} "
                   "and confirmed results are on IRCC's rounds page: " + IRCC_ROUNDS),
    'scam': ("We can't tell whether a particular message or offer is genuine. IRCC explains how to spot fake emails, calls and "
             "websites that claim to be from IRCC: " + IRCC_SCAMS + " Our scam-safety checklist: {home}immigration-scams.html"),
    'question': "Thanks for asking! You'll find {what} here: {url}",
    'thanks': "Thank you! The latest forecasts for every category are here: {home}forecasts.html",
}
PROFILE = re.compile(r"\b(check|assess|review|evaluate|look at|see) (my|our) (profile|case|file|application|crs|score|points)\b|"
                     r"\b(am i|are we|is my (husband|wife|spouse|partner)) (eligible|qualified)\b|\bmy chances?\b", re.I)
SCAM_QUESTION = re.compile(r"\b(scam|scammer|fraud|fake|legit|legitimate|genuine|real or)\b", re.I)
NEXT_ROUND = re.compile(r"\b(next|upcoming) (draw|round)|\bwhen\b.*\b(draw|round)", re.I)
THANKS = re.compile(r"\b(thanks?|thank you|thx|merci|helpful|great (info|update|post)|appreciate)\b", re.I)


def reply_text(kind, url='', what=''):
    """One template from REPLIES, filled in, with the not-advice line last."""
    return REPLIES[kind].format(home=HOME, url=url, what=what, what_cap=what[:1].upper() + what[1:]) + ' ' + NOT_ADVICE


def classify(text):
    """('hide', None) for service selling, ('reply', text) for a question or a thank-you, ('skip', None) otherwise."""
    if not text or not text.strip(): return 'skip', None
    if SCAM.search(text): return 'hide', None
    if KEYWORD.match(text):   # the link only: the calculator shows where points come from, never an assessment of their case
        return 'reply', reply_text('calculator')
    url, what = HOME + 'forecasts.html', 'the latest forecasts for every category'
    for pat, page, desc in TOPICS:
        if re.search(pat, text, re.I):
            url, what = HOME + page, desc; break
    if PROFILE.search(text) or (QUESTION.search(text) and PERSONAL.search(text)):
        return 'reply', reply_text('profile', url)   # "check my profile" needs no question mark
    if not QUESTION.search(text):
        short = len(text.split()) <= 12   # a plain thank-you, not a long comment that happens to say thanks
        return ('reply', reply_text('thanks')) if short and THANKS.search(text) else ('skip', None)
    if SCAM_QUESTION.search(text): return 'reply', reply_text('scam')
    if NEXT_ROUND.search(text):
        if what.startswith('the CRS'): url, what = HOME + 'forecasts.html', 'the latest forecasts for every category'
        return 'reply', reply_text('next_round', url, what)
    return 'reply', reply_text('question', url, what)


def comment_actions(comments, page_id):
    """Turn a post's top-level comments into (comment id, action, reply) for those not handled yet."""
    out = []
    for c in comments:
        if (c.get('from') or {}).get('id') == page_id or c.get('is_hidden'): continue          # our own, or already hidden
        if any((r.get('from') or {}).get('id') == page_id for r in (c.get('comments') or {}).get('data', [])): continue  # answered
        action, reply = classify(c.get('message', ''))
        if action != 'skip': out.append((c['id'], action, reply))
    return out


def answer_comments(page, token, posts, now):
    done, asked, texts = 0, [], {}
    for post in posts:
        if done >= MAX_REPLIES: break
        if not post.get('id') or not post.get('created_time'): continue   # an entry the feed returned without an id (Dec 30 run): nothing to answer on
        if datetime.fromisoformat(post['created_time'][:19]) < now - timedelta(days=COMMENT_DAYS): continue
        comments = graph('GET', f"{post['id']}/comments", token, filter='toplevel', limit=50,
                         fields='id,message,is_hidden,from{id},comments.limit(25){from{id}}').get('data', [])
        texts.update({c['id']: c.get('message', '') for c in comments})
        for cid, action, reply in comment_actions(comments, page):
            if done >= MAX_REPLIES: break
            if action == 'hide': graph('POST', cid, token, is_hidden='true'); print('Hid a comment selling services')
            else: graph('POST', f'{cid}/comments', token, message=reply); print('Answered a question'); asked.append(cid)
            done += 1
    record_demand([t for cid in asked for t in topics_of(texts.get(cid, ''))], now)


# ---------- Facebook ----------

def graph(verb, path, token, files=None, **params):
    params['access_token'] = token
    if files:  # multipart upload for a picture
        b = uuid.uuid4().hex; body = b''
        for k, v in params.items():
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        for k, (name, data) in files.items():
            kind = 'image/jpeg' if name.endswith('.jpg') else 'application/x-subrip' if name.endswith('.srt') else 'image/png'
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{name}"\r\nContent-Type: {kind}\r\n\r\n'.encode() + data + b'\r\n'
        req = urllib.request.Request(f'{GRAPH}/{path}', data=body + f'--{b}--\r\n'.encode(), method='POST',
                                     headers={'Content-Type': f'multipart/form-data; boundary={b}'})
    elif verb in ('POST', 'DELETE'):
        req = urllib.request.Request(f'{GRAPH}/{path}', data=urllib.parse.urlencode(params).encode(), method=verb)
    else:
        req = urllib.request.Request(f'{GRAPH}/{path}?{urllib.parse.urlencode(params)}')
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:  # report Meta's reason, never the token
        err = json.loads(e.read() or b'{}').get('error', {})
        code = f" (code {err.get('code')}, subcode {err.get('error_subcode')})" if err.get('code') else ''
        raise RuntimeError(f"Facebook refused {verb} {path}: HTTP {e.code} {err.get('message', '')}{code}") from None


def reel_live(video_id, token, tries=36, wait=5, get=None, sleep=time.sleep):
    """A Reel exists as a post only once Facebook has processed and published it, which takes a while after the
    finish call; a comment sent before then is refused as 'does not exist'. True once publishing is complete."""
    get = get or (lambda: graph('GET', video_id, token, fields='status').get('status') or {})
    for _ in range(tries):
        try:
            st = get()
        except RuntimeError as e:   # a failed status check never stops the other posts; the description keeps the link
            print('Reel status check failed:', e); return False
        if (st.get('publishing_phase') or {}).get('status') == 'complete' or st.get('video_status') == 'published': return True
        if st.get('video_status') == 'error' or 'error' in (st.get('processing_phase') or {}): return None   # None: Facebook refused it (not just slow)
        sleep(wait)
    return False



def rupload(url, token, data):
    """Send a video to Meta's upload host (rupload.facebook.com) in one piece."""
    req = urllib.request.Request(url, data=data, method='POST',
                                 headers={'Authorization': f'OAuth {token}', 'offset': '0', 'file_size': str(len(data))})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            out = json.load(resp)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'Video upload refused: HTTP {e.code} {e.read()[:200]!r}') from None
    if not out.get('success'): raise RuntimeError(f'Video upload not accepted: {out}')
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--site', default='site'); ap.add_argument('--preview', default='')
    ap.add_argument('--check', action='store_true', help='confirm the Page key and picture upload work; nothing is shown on the Page')
    ap.add_argument('--launch', action='store_true', help="post today's forecast, next week's forecast and a guide now, whatever the hour")
    a = ap.parse_args()
    page, token = os.environ.get('FB_PAGE_ID', '').strip(), os.environ.get('FB_PAGE_TOKEN', '').strip()
    if a.check:
        if not (page and token): raise SystemExit('FB_PAGE_ID and FB_PAGE_TOKEN are not set.')
        print('Connected to Facebook Page:', graph('GET', page, token, fields='name').get('name'))
        last = json.load(open(f'{a.site}/data/rounds.json'))[-1]  # proves the card renders here and uploads, without showing it
        photo = graph('POST', f'{page}/photos', token, files={'source': ('card.png', round_card(last))}, published='false')
        graph('POST', photo['id'], token, method='delete')
        print('Test picture uploaded unpublished and deleted: posting works.')
        for post in graph('GET', f'{page}/posts', token, fields='id', limit=1).get('data', []):  # read-only
            graph('GET', f"{post['id']}/comments", token, fields='id,message,from{id}', limit=1)
            print('Reading comments works.')
        return 0
    posted, posts = '', []
    if page and token:
        try:
            posts = graph('GET', f'{page}/posts', token, fields='id,message,created_time', limit=25).get('data', [])
        except RuntimeError as e:
            if 'access token' in str(e).lower():
                from policy_watch import alert
                alert('facebook-token', 'Facebook Page token refused: posting stopped', f'{e}\n\n' + TOKEN_HELP)
            raise
        try:  # Page reels may not be listed among posts; they count too
            reels = graph('GET', f'{page}/video_reels', token, fields='id,description,created_time', limit=25).get('data', [])
            seen = {p.get('message', '') for p in posts}
            posts += [{'message': r.get('description', ''), 'created_time': r['created_time']} for r in reels
                      if r.get('description') and r['description'] not in seen]
        except RuntimeError as e:
            print('Could not list Page reels:', e)
        posted = '\n'.join(p.get('message', '') for p in posts)
    todo = plan(a.site, posted, posts, datetime.now(), launch=a.launch)
    failed = 0
    if not todo: print('Nothing new to post.')
    for tag, caption, card, link in todo:
        caption = no_links(caption, 'facebook')   # the link goes in the first comment
        if not (page and token):
            print(f'Facebook not set up; would post {tag}:\n{caption}\n')
            if a.preview:
                Path(a.preview).mkdir(parents=True, exist_ok=True)
                (Path(a.preview) / f"{re.sub(r'[^A-Za-z0-9]+', '-', tag)}.png").write_bytes(card())
            continue
        msg = link_line(link, tag, datetime.now())
        try:
            import motion_reel; motion_reel.LAST_SRT = motion_reel.LAST_SRT_FR = None
            cards = card()
            if isinstance(cards, dict):  # a Reel: start an upload session, send the video, publish
                session = graph('POST', f'{page}/video_reels', token, upload_phase='start')
                rupload(session['upload_url'], token, cards['video'])
                done = graph('POST', f'{page}/video_reels', token, video_id=session['video_id'], upload_phase='finish',
                             video_state='PUBLISHED', description=voiced(caption, cards))
                # a Reel's post_id comes back bare; comments need the full page_post id (bare one: error #12)
                pid = str(done.get('post_id') or '')
                post = {'id': (pid if '_' in pid else f"{page}_{pid}") if pid else session['video_id'], 'video': session['video_id']}
                if motion_reel.LAST_SRT:   # English caption track, so Facebook's own caption tools get clean text (owner, 2026-12-29: Meta's translation)
                    for loc, text in (('en_US', motion_reel.LAST_SRT), ('fr_CA', motion_reel.LAST_SRT_FR)):
                        if not text: continue
                        try: graph('POST', f"{session['video_id']}/captions", token, files={'captions_file': (f'drawsight.{loc}.srt', text.encode())}, default_locale='en_US')
                        except (RuntimeError, ValueError, KeyError) as e: print(f'Caption track {loc} not added:', e)
                from reels import save_pack; save_pack(tag, caption, cards['video'])   # the same Reel, ready for TikTok by hand
                try:   # the Reel as a Page video Story too (owner, 2026-12-29: video first, Stories included)
                    vs = graph('POST', f'{page}/video_stories', token, upload_phase='start')
                    rupload(vs['upload_url'], token, cards['video'])
                    graph('POST', f'{page}/video_stories', token, video_id=vs['video_id'], upload_phase='finish'); print('Video Story posted:', tag)
                except (RuntimeError, ValueError, KeyError) as e:
                    print('Video Story not posted:', e)
            elif isinstance(cards, list):  # carousel: unpublished photos attached to one post
                ids = [graph('POST', f'{page}/photos', token, files={'source': ('card.png', c)}, published='false')['id'] for c in cards]
                post = graph('POST', f'{page}/feed', token, message=caption,
                             **{f'attached_media[{i}]': json.dumps({'media_fbid': x}) for i, x in enumerate(ids)})
            else:
                post = graph('POST', f'{page}/photos', token, files={'source': ('card.png', cards)}, caption=caption)
            print('Posted', tag); after_post(tag, 'facebook')
            if not isinstance(cards, dict):
                try:  # every feed post also as a Page Story, first card (a story photo must be a fresh, unpublished upload)
                    from reels import story
                    photo = graph('POST', f'{page}/photos', token, files={'source': ('story.jpg', story(cards[0] if isinstance(cards, list) else cards))}, published='false')
                    graph('POST', f'{page}/photo_stories', token, photo_id=photo['id']); print('Story posted:', tag)
                except (RuntimeError, ValueError) as e:
                    print('Story not posted:', e)
        except (RuntimeError, ValueError) as e:   # one bad post never stops the others
            print(e); failed += 1; continue
        # the link goes in the first comment, which Facebook's feed favours over links in the post itself
        targets = [post.get('post_id') or post['id']]
        reel = isinstance(cards, dict)
        if reel:   # a Reel takes comments only once Facebook has published it: its post, then the video itself
            live = reel_live(post['video'], token)
            if live is None: print(f'Facebook could not process the Reel: {tag}'); failed += 1   # counted, so the run's posting check raises an alert
            targets = list(dict.fromkeys(targets + [post['video']])) if live else []
        if not link_comment(targets, msg, token) and reel:   # no comment: the link goes in the Reel's text instead
            try:
                graph('POST', post['video'], token, description=reel_description(voiced(caption, cards), msg)); print("Link added to the Reel's text instead.")
            except RuntimeError as e:
                print('Reel posted without its link:', e)
    if page and token:
        try:
            answer_comments(page, token, posts, datetime.now())
        except RuntimeError as e:  # comments never stop the posts
            print('Comment handling stopped:', e)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
