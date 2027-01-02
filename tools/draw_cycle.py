#!/usr/bin/env python3
"""Draw-cycle posts (owner's plan, Dec 28 2026, Phase 3) and the playbook rules the queue follows around rounds.

- build_up(): Sunday, from 10:00 Toronto: 'Likely this week: what to check' when a round next week is 50%+ likely.
- invited(): after each round's result is out: 'Invited? Your 60 days', what IRCC lists for the 60 days.
- missed(): the day after a round, from 10:00: 'Missed this one?', the next likely round and where CRS points come from.
- surprise(): the day after a round whose cutoff fell outside the range DrawSight saved before it, from 12:00: the
  forecast, range, IRCC's cutoff and size, and the miss in points. SLOT(why): an approved note in
  content/surprise_notes.json ({"<round>": {"why": ..., "points": [...], "sources": [...], "approved": true}}), written
  and checked later (the in-machine writer), adds 'What changed'; without one the post stands on the facts alone.
- apply(): plan()'s one hook. Adds the posts above, holds queue posts the playbook pauses in the current moment (calm
  after rounds: no quizzes, myths or light posts), and adds the keyword line where content/playbook.json allows it.
Every IRCC fact below was read on canada.ca on CHECKED (pages in FACTS); anything unconfirmed is not said.
"""
import json, re
from datetime import date, timedelta
from pathlib import Path

import playbook
from facebook_post import FEED, HOME, TYPES_SHORT, carousel_cards, day, explainer_card, forecast_line, week_items

ROOT = Path(__file__).resolve().parent.parent
NOTES = ROOT / 'content/surprise_notes.json'
CHECKED = 'Dec 29, 2026'
FACTS = {   # source id (work/model_lab/source_monitor.py) -> the canada.ca page and its 'Date modified' when read on CHECKED
    'ircc_apply_pr': 'Express Entry: apply for permanent residence (modified 2026-11-18)',
    'ircc_language_tests': 'Express Entry: language test results (modified 2026-10-16)',
    'ircc_eca': 'Express Entry: education credential assessment (modified 2026-10-16)',
    'ircc_submit_profile': 'Express Entry: submit a profile (modified 2026-11-18)',
    'ircc_category_selection': 'Express Entry: category-based selection (modified 2026-11-18)',
    'ircc_rounds_page': 'Express Entry: rounds of invitations (modified 2026-12-21)',
    'ircc_crs_criteria': 'Express Entry: CRS criteria (modified 2026-11-03)',
    'ircc_proof_of_funds': 'Express Entry: proof of funds (modified 2026-11-18)',
}
AFTER_DAYS, BUILD_UP_HOUR, MISSED_HOUR, SURPRISE_HOUR = 2, 10, 10, 12
INDEPENDENT = 'An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.'
ESTIMATES = "Chances are DrawSight estimates from the timing of IRCC's past rounds, not an IRCC schedule. Forecasts are estimates, not guarantees."


def name(r):
    return TYPES_SHORT.get(r.get('type'), r['name'])


def source(*pages):
    return f"Source: IRCC on canada.ca ({', '.join(pages)}, checked {CHECKED})."


def recent(rounds, posted, now, days=(0, AFTER_DAYS)):
    """Rounds whose result post is out, dated within `days` of today (inclusive)."""
    for r in sorted(rounds, key=lambda r: r['n']):
        since = (now.date() - date.fromisoformat(r['date'])).days
        if days[0] <= since <= days[1] and re.search(rf"Round #{r['n']}\b", posted): yield r


def build_up(week, now):
    """Sunday: next week's rounds at 50%+ (the playbook's build-up chance) and four things IRCC says to keep current."""
    wk = (week or {}).get('next_week') or {}
    if now.isoweekday() != 7 or now.hour < BUILD_UP_HOUR or wk.get('monday') != (now.date() + timedelta(days=1)).isoformat(): return []
    likely = [i for i in week_items(wk, 'p_before_week') if i['chance'] >= playbook.load()['moment_windows']['build_up_chance']]
    if not likely: return []
    tag = f"Likely this week: week of {day(wk['monday'])}"
    checks = ['Language test results: less than 2 years old when you complete your profile and when you apply',
              'ECA (education outside Canada): less than 5 years old at both points',
              'Your profile: IRCC says you must update it if your situation changes',
              "Your category: IRCC finds eligible candidates from what's in your profile"]
    caption = (f"{tag}\nThe Express Entry rounds DrawSight's forecast puts at 50% or more in the week ahead:\n" +
               '\n'.join(forecast_line(i) for i in likely) + "\nFour things to check before Monday, from IRCC's own pages:\n" +
               '\n'.join(f'{k}. {c}' for k, c in enumerate(checks, 1)) +
               f"\nSave this for the week. Forecasts for every category are in the first comment.\n{ESTIMATES}\n"
               f"{source('language test, education assessment, submit a profile and category-based selection pages')} {INDEPENDENT}")
    short = lambda i: f"{i['name']}: {round(i['chance'] * 100)}% chance, cutoff about {i['cutoff']} ({i['low']}–{i['high']})"
    item = {'label': 'Likely this week', 'title': f"Week of {day(wk['monday'])}", 'checked': CHECKED,
            'hook': f"{len(likely)} round{'s' if len(likely) > 1 else ''} likely, 4 things to check. Swipe.",
            'slides': [{'title': 'Likely rounds (DrawSight estimates)', 'points': [short(i) for i in likely[k:k + 4]]} for k in range(0, len(likely), 4)] +
                      [{'title': 'What to check', 'points': ['Language test: under 2 years old', 'ECA: under 5 years old',
                                                             'Profile updated if your situation changed', 'Category: read from your profile']}]}
    return [(tag, caption, lambda: carousel_cards(item), HOME + 'forecasts.html')]


def invited(rounds, posted, now):
    """Once a round's result is out: what IRCC lists for the 60 days (the queue's 60-day guide is linked for the rest)."""
    out = []
    for r in recent(rounds, posted, now):
        tag = f"Invited? Your 60 days after round #{r['n']}"
        caption = (f"{tag}\nIRCC's round #{r['n']} ({name(r)}, {day(r['date'])}) invited {r['size']:,} candidates; the lowest score invited was {r['cutoff']}.\n"
                   "If you were invited, IRCC says your invitation to apply is valid for 60 days only. What to check:\n"
                   "1. Your personalized document checklist, shown once you complete the online form\n"
                   "2. Police certificates and proof of funds: IRCC says most applicants upload them\n"
                   "3. Proof of funds isn't needed for the Canadian Experience Class, or with a valid job offer and authorization to work in Canada\n"
                   "4. An immigration medical exam from a panel physician\n"
                   "5. Language results (under 2 years old) and ECA (under 5 years old) still valid when you apply\n"
                   "If you neither apply nor decline within 60 days, the invitation expires and your profile is removed from the pool.\n"
                   "Our full 60-day guide is in the first comment.\n"
                   f"{source('apply for permanent residence, proof of funds, language test and education assessment pages')} {INDEPENDENT}")
        item = {'label': f"After round #{r['n']}", 'title': 'Invited? Your 60 days', 'checked': CHECKED,
                'hook': f"{r['size']:,} invited, lowest score {r['cutoff']}. What IRCC lists for the next 60 days. Swipe.",
                'slides': [{'title': 'Your 60 days', 'points': ['IRCC: an invitation to apply is valid for 60 days only',
                                                                'No answer in 60 days: it expires and your profile leaves the pool',
                                                                'Decline: you go back into the pool; the cutoff changes each round']},
                           {'title': 'What to check', 'points': ['Your personalized document checklist',
                                                                 'Police certificates and proof of funds (most applicants)',
                                                                 'No proof of funds for the CEC, or with a valid job offer and work authorization',
                                                                 'An immigration medical exam from a panel physician']},
                           {'title': 'Still valid when you apply', 'points': ['Language test results: under 2 years old', 'ECA: under 5 years old',
                                                                              'Fees the system lists: processing, right of permanent residence, biometrics']}]}
        out.append((tag, caption, lambda item=item: carousel_cards(item), HOME + 'express-entry-documents.html'))
    return out


def next_likely(week, now):
    """The likeliest next round: the rest of this week on a weekday while one is possible, otherwise next week."""
    rest = (week or {}).get('this_week') or {}
    if now.isoweekday() < 5 and any((e.get('p_now') or 0) > 0 for e in rest.get('expected', [])):
        items, when = week_items(rest, 'p_now'), 'the rest of this week'
    else:
        wk = (week or {}).get('next_week') or {}
        items, when = week_items(wk, 'p_before_week'), f"the week of {day(wk['monday'])}" if wk.get('monday') else ''
    return (items[0], when) if items and when else (None, None)


POINTS = ['Official language test scores (CLB levels) in English or French',
          '25 or 50 more points with NCLC 7+ in all four French skills',
          'Canadian work experience or a qualifying job offer (not both)',
          'A Canadian post-secondary credential: 15 or 30 points',
          'A provincial or territorial nomination: 600 points',
          'A brother or sister in Canada, 18+, citizen or PR: 15 points']


def missed(rounds, week, posted, now):
    """The day after a round (once the forecast includes it): the round, the next likely round, where CRS points come from."""
    if now.hour < MISSED_HOUR: return []
    out = []
    for r in recent(rounds, posted, now, (1, AFTER_DAYS)):
        if (week or {}).get('made_at', '')[:10] < r['date']: continue   # the forecast hasn't taken this round in yet
        top, when = next_likely(week, now)
        tag = f"Missed this one? After round #{r['n']}"
        nxt = (f"Most likely next, by DrawSight's forecast: {top['name']} ({round(top['chance'] * 100)}% in {when}, cutoff about {top['cutoff']}).\n"
               if top else '')
        caption = (f"{tag}\nIRCC's round #{r['n']} ({name(r)}, {day(r['date'])}) invited {r['size']:,} candidates; the lowest score invited was {r['cutoff']}. "
                   "IRCC invites the highest-ranking candidates eligible for each round, and the cutoff changes from round to round.\n" + nxt +
                   "Where CRS points come from, by IRCC's criteria:\n" + '\n'.join(f'- {p}' for p in POINTS) +
                   "\nThe free CRS calculator, to see where your own points come from, is in the first comment.\n"
                   f"Forecasts are estimates, not guarantees. {source('rounds of invitations and CRS criteria pages')} {INDEPENDENT}")
        item = {'label': f"After round #{r['n']}", 'title': 'Missed this one?', 'checked': CHECKED,
                'hook': f"Lowest score invited: {r['cutoff']}. What's likely next, and where points come from. Swipe.",
                'slides': ([{'title': 'Most likely next (estimate)', 'points': [f"{top['name']}: {round(top['chance'] * 100)}% in {when}",
                                                                                 f"Cutoff about {top['cutoff']} (likely {top['low']}–{top['high']})"]}] if top else []) +
                          [{'title': 'Where CRS points come from', 'points': POINTS[:3]}, {'title': 'More CRS points', 'points': POINTS[3:]}]}
        out.append((tag, caption, lambda item=item: carousel_cards(item), HOME + 'calculator.html'))
    return out


def notes():
    """SLOT(why): approved, sourced explanations of surprise cutoffs, by round number; {} when there are none."""
    try:
        return {int(k): v for k, v in json.loads(NOTES.read_text()).items() if v.get('approved') and v.get('why') and v.get('sources')}
    except FileNotFoundError:
        return {}


def surprise(rounds, scorecard, posted, now, why=None):
    """The day after a round whose cutoff fell outside our saved range: the facts and the miss, named plainly."""
    if now.hour < SURPRISE_HOUR: return []
    calls, why, out = {c['round']: c for c in (scorecard or {}).get('live', [])}, notes() if why is None else why, []
    for r in recent(rounds, posted, now, (1, AFTER_DAYS)):
        c = calls.get(r['n']) or {}
        if c.get('forecast') is None or c.get('in_range') is not False or c.get('low') is None: continue
        fc, miss = round(c['forecast']), abs(round(r['cutoff'] - c['forecast']))
        side = 'above' if r['cutoff'] > c['forecast'] else 'below'
        tag = f"Why the cutoff surprised us: round #{r['n']}"
        facts = [f"IRCC's round #{r['n']} ({name(r)}, {day(r['date'])}): {r['size']:,} invitations, lowest score invited {r['cutoff']}.",
                 f"DrawSight's forecast before the round: {fc} (likely {c['low']} to {c['high']}). The cutoff came in {miss} point{'' if miss == 1 else 's'} {side} our forecast, outside our range: a miss."]
        used = str(c.get('size_used') or '')
        size_off = used.isdigit() and int(used) != r['size']
        if size_off: facts.append(f"Our forecast assumed about {int(used):,} invitations; IRCC invited {r['size']:,}.")
        note = why.get(r['n'])
        if note: facts.append(f"What changed: {note['why']}")   # SLOT(why), filled only by an approved, sourced note
        caption = (f"{tag}\n" + '\n'.join(facts) + "\nWe publish every forecast before a round and every miss after it. Our full record is in the first comment.\n"
                   f"Source: IRCC rounds of invitations on canada.ca; forecast saved before the round. {INDEPENDENT}")
        item = {'label': f"Round #{r['n']}", 'title': 'Why the cutoff surprised us', 'checked': CHECKED,
                'hook': f"Our forecast missed by {miss} points. What we know. Swipe.",
                'slides': [{'title': 'The round (IRCC)', 'points': [name(r), day(r['date']), f"{r['size']:,} invitations", f"Lowest score invited: {r['cutoff']}"]},
                           {'title': 'Our forecast', 'points': [f"{fc}, likely {c['low']} to {c['high']}", f"{miss} points {side}: outside our range"] +
                            ([f"Assumed about {int(used):,} invitations"] if size_off else [])}] +
                          ([{'title': 'What changed', 'points': note['points']}] if note and note.get('points') else [])}
        out.append((tag, caption, lambda item=item: carousel_cards(item), HOME + 'record.html'))
    return out


def keyword_line(platform):
    """The keyword call to action, only on platforms content/playbook.json switches it on for (off where Meta demotes it)."""
    k = playbook.load().get('keyword_cta') or {}
    return k['line'] if k.get('platforms', {}).get(platform) else None


def with_line(caption, line):
    return caption.replace('\nSource:', f'\n{line}\nSource:', 1) if line and '\nSource:' in caption else caption


def apply(site, todo, queue, posted, now, platform, news=()):
    """plan()'s hook: (todo + draw-cycle posts, the queue minus what the moment pauses). Each step fails on its own."""
    if platform not in FEED: return todo, queue
    load = lambda f: json.loads(Path(f'{site}/data/{f}').read_text())
    rounds, week, sc = load('rounds.json'), load('week.json'), load('scorecard.json')
    made = []
    for step in (lambda: build_up(week, now), lambda: invited(rounds, posted, now), lambda: missed(rounds, week, posted, now),
                 lambda: surprise(rounds, sc, posted, now)):
        try: made += step()
        except Exception as e: print('Draw-cycle post skipped:', e)
    line = keyword_line(platform)
    made = [(t, with_line(c, line) if t.startswith('Missed this one?') else c, m, l) for t, c, m, l in made if t not in posted]
    try:
        types = playbook.load()['types']
        moment = playbook.moment(site, now, news)
        held = [it for it in queue if not (it.get('extra') or 'at' in it) and moment in types[playbook.type_of(it['tag'], queue)].get('paused_in', [])]
        if held: print(f"Calm after a round ({moment}): {len(held)} quiz, myth and light posts wait")
        queue = [({**it, 'caption': with_line(it['caption'], line)} if line and 'crs' in it.get('topics', []) else it) for it in queue if it not in held]
    except Exception as e:
        print('Calm-tone step skipped:', e)
    return todo + made, queue
