#!/usr/bin/env python3
"""Story posts (owner's plan, Phase 4, approved Dec 28 2026): labelled example candidates, round stories with a reveal,
a weekly journey series, and DrawSight's forecast-versus-reality story.

Text and rules: content/stories/templates.json; example candidates: content/stories/characters.json (CRS points from the
site's own calculator, re-checked by tests/stories_test.py). Each post is a carousel made with the existing card makers
and returned as plan()'s (tag, caption, card maker, link), ending on "Where would you land?" with the CRS calculator as
the link (first comment on Facebook, link in bio on Instagram).

Mix (content/playbook.json "stories"): example carousels and the journey run on days between rounds (about 60% of posts);
on round days they wait and the round's data posts lead, with one round story after the result. tools/facebook_post.py
plan() calls posts() once; posts() never raises: anything wrong is printed and that story waits.

claude_slots: [[slot]] in a template is a piece Claude may write later (ask_fills(), through tools/writer.py ask()).
A fill posts only if it passes check_fill() and the cards still fit; otherwise the template text posts. Fills written
and reviewed in the repo (content/stories/fills.json, {tag: {slot: text}}) post the same way; a fill saved by the machine
for the same slot takes their place.
"""
import json, re
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHARS, TEMPLATES, FILLS = (ROOT / f'content/stories/{f}.json' for f in ('characters', 'templates', 'fills'))
FIELD, SLOT = re.compile(r'\{(\w+)(?::(\w+))?\}'), re.compile(r'\[\[(\w+)\]\]')
PRONOUN = re.compile(r'\b(he|she|him|her|his|hers)\b', re.I)   # example people get no gender guessed from a name
LINKISH = re.compile(r'https?:|www\.|\.com\b|[@#]', re.I)
PAUSED = ('round_live', 'round_aftermath', 'surprise')   # round days carry data; calm after rounds
WINDOW = 3   # hours a slot stays open, so an hourly run that misses one still catches it
REPEAT_DAYS = 21   # an example post in the durable post log waits this long before it can run again (39 examples at 3 a day: about 2 weeks before one could return)
_data = {}


def data():
    if not _data: _data.update(chars=json.loads(CHARS.read_text()), tpl=json.loads(TEMPLATES.read_text()))
    return _data['chars'], _data['tpl']


def day(iso):
    d = date.fromisoformat(iso[:10])
    return f'{d:%B} {d.day}, {d.year}'


def sub(text, v):
    """{field} and {field:arg} from v (an arg calls v[field](arg)); a missing field raises KeyError, so the story waits."""
    return FIELD.sub(lambda m: str(v[m[1]](m[2]) if m[2] else v[m[1]]), text)


def points(pts, v):
    """A point that is exactly {name} of a list expands to the list's items."""
    out = []
    for p in pts:
        m = FIELD.fullmatch(p)
        out += v[m[1]] if m and isinstance(v.get(m[1]), list) else [sub(p, v)]
    return out


# ---------- values ----------

def latest(rounds, rtype, today):
    past = [r for r in rounds if r.get('type') == rtype and r['date'] <= today.isoformat()]
    if not past: raise KeyError(f'no {rtype} round yet')
    return max(past, key=lambda r: r['n'])


def char_values(c, rounds, today):
    """Everything a template can say about one example, with IRCC's latest round of each type it might be in."""
    from facebook_post import TYPES_SHORT
    chars, tpl = data()
    s, cat = c['sections'], c['category']
    names = {'core': 'Core (age, education, language, work)', 'spouse': 'Partner', 'trans': 'Skill transferability', 'add': 'Additional points'}
    main = lambda t: c['rounds'][0] if t == 'main' else t   # {latest_line:main}: the first kind of round the example could be in
    gap = lambda t: c['crs'] - latest(rounds, main(t), today)['cutoff']
    return dict(
        name=c['name'], role=c['role'], role_short=c['role_short'], pool=c['pool'], feeling=c['feeling'], crs=c['crs'],
        profile_lines=c['profile_lines'], profile_line_1=c['profile_lines'][0],
        section_lines=[f"{names[k]}: {v}" for k, v in s.items()],
        section_sentence='Points: ' + ', '.join(f"{names[k].split(' (')[0].lower()} {v}" for k, v in s.items()) + f", total {c['crs']}.",
        category_name=cat['name'], category_line=cat['line'], category_rule=tpl['facts'][cat['fact']]['short'],
        what_if_label=c['what_if']['label'], what_if_crs=c['what_if']['crs'], gain=c['what_if']['crs'] - c['crs'],
        add=s['add'], checked=tpl['checked'], independent=tpl['independent'],
        wait_line=c['wait_line'], check_line=c['check_line'], season=c['season'],
        latest_line=lambda t: (lambda t: (lambda r: f"The last {TYPES_SHORT.get(t, t)} round: {day(r['date'])}, cutoff {r['cutoff']}")(latest(rounds, t, today)))(main(t)),
        vs_latest=lambda t: f"{abs(gap(t))} point{'' if abs(gap(t)) == 1 else 's'} {'above' if gap(t) > 0 else 'below'} it" if gap(t) else 'level with it')


def facts_for(v, extra=()):
    """The facts a fill may use: IRCC's facts and every value this story carries (numbers in a fill must come from here)."""
    _, tpl = data()
    lines = [f['text'] for f in tpl['facts'].values()] + list(extra)
    for k, x in v.items():
        if callable(x): continue
        lines += x if isinstance(x, list) else [f'{k}: {x}']
    return lines


# ---------- stories ----------

def story(kind, tag, title, hook_default, slides, caption, v, slots, sources, link='calculator.html', label=None):
    """A story before rendering: template text, slots with their defaults, facts and sources."""
    _, tpl = data()
    t = tpl['templates'][kind]
    v = {**v, 'tag': tag}
    sl = {k: {**s, 'default': sub(s['default'], v) if 'default' in s else sub(hook_default, v)} for k, s in t['slots'].items() if k in slots}
    return {'type': t['type'], 'tag': tag, 'title': sub(title, v), 'hook': '[[hook]]',
            'slides': [{'title': sub(x['title'], v), 'points': points(x['points'], v)} for x in slides],
            'caption': [sub(l, v) if not isinstance(v.get(l.strip('{}')), list) else ' '.join(v[l.strip('{}')]) for l in caption],
            'slots': sl, 'facts': facts_for(v), 'sources': sources, 'link': link, 'label': label or tpl['label'], 'checked': tpl['checked']}


def example_story(c, angle, rounds, today):
    _, tpl = data()
    t = tpl['templates']['example_candidate']; a = t['angles'][angle]
    v = char_values(c, rounds, today)
    v['lines'] = [sub(l, v) for l in a['lines']]
    v['source_pages'] = a.get('source_pages', t['source_pages'])
    return story('example_candidate', sub(a['tag'], v), a['title'], a['hook_default'], a['slides'], t['caption'], v, ('hook', 'story'),
                 sorted(set(t['sources'] + a.get('sources', []))))


def round_story(r, chars, today):
    """The example nearest IRCC's cutoff among those who could be in this kind of round (within near_points; never level)."""
    _, tpl = data()
    t = tpl['templates']['round_story']
    near = [(abs(c['crs'] - r['cutoff']), c) for c in chars if r.get('type') in c['rounds'] and 0 < abs(c['crs'] - r['cutoff']) <= t['near_points']]
    if not near: return None
    c = min(near, key=lambda x: x[0])[1]
    v = char_values(c, [r], today)
    gap = c['crs'] - r['cutoff']
    end = t['invited' if gap > 0 else 'missed']
    v.update(n=r['n'], round_name=r['name'], size=f"{r['size']:,}", cutoff=r['cutoff'], date_long=day(r['date']), gap=abs(gap),
             gap_points=f"{abs(gap)} point{'' if abs(gap) == 1 else 's'}")
    v['outcome_line'] = sub(end['line'], v)
    return story('round_story', sub(t['tag'], v), t['title'], t['hook_default'], t['slides'] + end['slides'] + [t['end']], t['caption'], v,
                 ('hook', 'wait', 'story'), sorted(set(t['sources'] + end['sources'])))


def journey_story(chars, rounds, today):
    """This week's episode: each example's 4 beats run in turn, one a week from the series start."""
    _, tpl = data()
    t = tpl['templates']['weekly_journey']
    w = (today - date.fromisoformat(t['start'])).days // 7
    if w < 0: return None
    c = chars[(w // 4) % len(chars)]; b = w % 4; beat = c['beats'][b]
    nxt = c if b < 3 else chars[(w // 4 + 1) % len(chars)]
    v = char_values(c, rounds, today)
    v.update(k=b + 1, k_next=(b + 2) if b < 3 else 1, beat_title=sub(beat['title'], v))
    v['beat_title_lower'] = v['beat_title'][0].lower() + v['beat_title'][1:]
    v['next'] = beat['next'] if b < 3 else f"a new example: {nxt['pool']}"
    pts = points(beat['points'], v)
    v['beat_sentences'] = ' '.join(p.rstrip('.') + '.' for p in pts)
    slides = [{'title': beat['title'], 'points': beat['points']},
              {'title': t['next']['title'], 'points': [f"Week {v['k_next']} of {nxt['name']}'s series", t['next']['points'][1]]}]
    return story('weekly_journey', sub(t['tag'], v), t['title'], t['hook_default'], slides, t['caption'], v, ('hook', 'story'),
                 sorted({f['source'] for f in tpl['facts'].values()}))


def forecast_story(call, r):
    """DrawSight's saved forecast against IRCC's real cutoff; the miss is named plainly."""
    _, tpl = data()
    t = tpl['templates']['forecast_vs_reality']
    f = round(call['forecast']); err = abs(f - call['actual'])
    inside = bool(call.get('in_range'))
    v = dict(n=call['round'], round_name=r['name'], size=f"{r['size']:,}", actual=call['actual'], forecast=f, low=round(call['low']), high=round(call['high']),
             date_long=day(r['date']), made_long=day(call['made_at']), checked=tpl['checked'], independent=tpl['independent'], err=err)
    v['miss_title'] = 'Right on the cutoff' if err == 0 else f'{err} points off, inside our range' if inside else f'We missed: {err} points off'
    v['range_line'] = f"{'Inside' if inside else 'Outside'} our likely range of {v['low']} to {v['high']}"
    v['miss_sentence'] = ('Our forecast matched the cutoff.' if err == 0 else f"That's {err} points off, inside our range." if inside
                          else f"We missed this one: {err} points off, outside our range.")
    return story('forecast_vs_reality', sub(t['tag'], v), t['title'], t['hook_default'], t['slides'], t['caption'], v, ('hook', 'story'),
                 t['sources'], label='Forecast vs reality')


# ---------- fills and rendering ----------

def check_fill(st, slot, text):
    """Problems with a fill for one slot; empty means it may post (the cards are checked when it renders)."""
    from playbook import load
    from writer import BANNED, numbers
    s = st['slots'].get(slot)
    if not s: return [f'no slot {slot!r}']
    if not isinstance(text, str) or not text.strip() or '\n' in text.strip(): return ['must be one non-empty line']
    text = text.strip(); out = []
    if len(text) > s['max_chars']: out.append(f"longer than {s['max_chars']} characters")
    if BANNED.search(text): out.append(f"banned wording: {BANNED.search(text).group(0)!r}")
    if re.search(load()['worry_words'], text, re.I): out.append('worry or urgency wording')
    if PRONOUN.search(text): out.append(f"pronoun {PRONOUN.search(text).group(0)!r}: use the example's name")
    if LINKISH.search(text): out.append('no links, handles or hashtags')
    if missing := numbers(text) - numbers(' '.join(st['facts'])): out.append(f"numbers not in the facts: {', '.join(sorted(missing))}")
    return out


def item_of(st, fill):
    put = lambda s: SLOT.sub(lambda m: fill.get(m[1]) or st['slots'][m[1]]['default'], s)
    hook = put(st['hook'])
    return ({'tag': st['tag'], 'label': st['label'], 'title': st['title'], 'points': [hook], 'hook': hook, 'checked': st['checked'],   # tag: who stands on the cover
             'slides': [{'title': x['title'], 'points': [put(p) for p in x['points']]} for x in st['slides']]},
            '\n'.join(put(l) for l in st['caption']))


def render(st, fills=None):
    """(tag, caption, card maker, link). Fills that fail a check, or make a card overflow, are dropped: the template text posts.
    A Reel (st['reel']) is the same carousel made as every guide Reel is: the voiced motion Reel with music when motion
    Reels are on, else the card Reel (with music); its caption is led by 'Video: '."""
    from facebook_post import HOME, carousel_cards, guide_video
    if st.get('reel'):
        tag, caption, _, link = render({**st, 'tag': st['tag'].removeprefix('Video: '), 'reel': False}, fills)
        item = item_of({**st, 'tag': tag}, {k: t.strip() for k, t in (fills or {}).items() if not check_fill(st, k, t)})[0]
        return (st['tag'], f'Video: {caption}', lambda: guide_video({**item, 'tag': st['tag']}), link)
    fill = {k: t.strip() for k, t in (fills or {}).items() if not check_fill(st, k, t)}
    if fill:
        try: carousel_cards(item_of(st, fill)[0])
        except ValueError as e: print(f"Story {st['tag']}: Claude's text doesn't fit the cards ({e}); template text posts."); fill = {}
    item, caption = item_of(st, fill)
    return (st['tag'], caption, lambda: carousel_cards(item), HOME + st['link'])


def ask_fills(st, ask, model):
    """Claude's text for a story's slots (tools/writer.py ask(model, system, user)); only fills that pass check_fill() are kept.
    writer.Skip (Claude unavailable) goes up to the caller."""
    from writer import parse_json
    system = ("You write short pieces for DrawSight's social story posts (an independent Express Entry information site: not IRCC, not "
              "immigration advice). The people are made-up examples and are labelled so. Use only the facts given; every number must be "
              "one of theirs. Plain, warm words; no advice to anyone, no promises, no urgency or fear, no links, hashtags or calls to "
              "share or comment; use the example's name, never he or she. Answer only with JSON: {\"slot id\": \"text\"}.")
    user = json.dumps({'post': st['tag'], 'slots': {k: {'where': s['where'], 'what': s['what'], 'max_chars': s['max_chars'], 'template_text': s['default']}
                                                    for k, s in st['slots'].items()}, 'facts': st['facts']}, ensure_ascii=False)
    try: got = parse_json(ask(model, system, user))
    except ValueError as e: print(f"Story {st['tag']}: no usable answer ({e})"); return {}
    return {k: t.strip() for k, t in got.items() if k in st['slots'] and not check_fill(st, k, t)}


def saved_fills():
    """Fills for later runs, {tag: {slot: text}}: the repo's reviewed fills (content/stories/fills.json), with any the
    machine saved (state 'story_fills') in their place slot by slot. Whatever can't be read is left out."""
    out = {}
    try: out = {k: dict(v) for k, v in json.loads(FILLS.read_text())['fills'].items()}
    except Exception as e: print('Repo story fills unavailable:', e)
    try:
        import machine_state
        for tag, f in ((machine_state.state('story_fills') or {}) if machine_state.available() else {}).items(): out.setdefault(tag, {}).update(f)
    except Exception as e:
        print('Saved story fills unavailable:', e)
    return out


# ---------- what's due ----------

def today_count(entries, prefix, now, text, when):
    from facebook_post import local_time
    return sum(1 for e in entries if (ts := local_time(e, when)) and ts.date() == now.date() and (e.get(text) or '').startswith(prefix))


def due(site, at, posted, entries, now, text='message', when='created_time', platform='facebook', log=None):
    """Story posts due this run (st dicts). `at(h)` is the time to judge slot hour h by (plan() passes the real time;
    a caller listing a whole day can pass the slot's hour). `log` is the durable post log {tag: date}: an example post
    in it waits REPEAT_DAYS, so examples don't come back once a platform's recent posts no longer show them."""
    import playbook
    chars, tpl = data()
    cs = chars['characters']
    pb = json.loads(playbook.FILE.read_text())['stories']   # only this section: the rest of the playbook can be broken and stories still post
    load = lambda f: json.loads(Path(f'{site}/data/{f}').read_text())
    rounds, today = load('rounds.json'), now.date()
    try: moment = playbook.moment(site, now)
    except Exception as e: print('Stories: moment unknown, read as quiet:', e); moment = 'quiet'
    from facebook_post import learned_rules
    hours = ((learned_rules().get('story_hours') or {}).get(platform)) or pb['example_hours']   # results can move the slots
    out = []
    def recent(tag):
        try: return (today - date.fromisoformat((log or {}).get(tag, '')[:10])).days < REPEAT_DAYS
        except ValueError: return False
    if moment not in PAUSED:
        angles = list(tpl['templates']['example_candidate']['angles'])
        combos = [(angles[i % len(angles)], cs[i % len(cs)]) for i in range(len(angles) * len(cs))]   # back-to-back posts differ in person and angle (3 and 13 share no factor, so every pair comes up)
        seen = set()
        for h in hours:   # one example a run; a whole-day listing sees one per slot
            t = at(h)
            if t in seen or not any(t.hour in range(x, x + WINDOW) for x in hours): continue
            seen.add(t)
            done, allowed = today_count(entries, 'Example: ', t, text, when) + len(out), sum(t.hour >= x for x in hours)
            if done >= allowed: continue
            start = (t.date().toordinal() * len(hours) + done) % len(combos)
            for a, c in combos[start:] + combos[:start]:
                st = example_story(c, a, rounds, today)
                if st['tag'] not in posted and st['tag'] not in {s['tag'] for s in out} and not recent(st['tag']): out.append(st); break
        if platform in ('facebook', 'instagram', 'youtube'):   # an earlier day's example carousel as a Reel (new people, one more story slot)
            from facebook_post import local_time
            ran = {e.get(text, '').split('\n', 1)[0]: ts.date() for e in entries if (ts := local_time(e, when))} | \
                  {k: date.fromisoformat(v[:10]) for k, v in (log or {}).items() if k.startswith('Example: ')}
            mine = {f"Video: {example_story(c, a, rounds, today)['tag']}" for a, c in combos}   # not the queue's 'Video: Example: …' Reels
            done = [ts.hour for e in entries if (ts := local_time(e, when)) and ts.date() == today and (e.get(text) or '').split('\n', 1)[0] in mine]
            for h in pb.get('example_reel_hours', []):
                t = at(h)   # one Reel per slot, none caught up later, so a missed slot doesn't bunch them at night
                if t.hour not in range(h, h + WINDOW) or any(x in range(h, h + WINDOW) for x in done) or any(s.get('reel') for s in out): continue
                for a, c in combos:
                    st = example_story(c, a, rounds, today); vt = f"Video: {st['tag']}"
                    if ran.get(st['tag']) and ran[st['tag']] < today and vt not in posted and vt not in (log or {}) and vt not in {s['tag'] for s in out}:
                        out.append({**st, 'tag': vt, 'reel': True}); break
        j = tpl['templates']['weekly_journey']
        t = at(pb['journey_hour'])
        if t.isoweekday() in j['days'] and t.hour in range(pb['journey_hour'], pb['journey_hour'] + WINDOW) and (st := journey_story(cs, rounds, today)):
            out.append(st)
    t = at(pb['round_story_hour'])
    for r in rounds:   # after IRCC's own result: the evening of the round, or the next morning
        rd = date.fromisoformat(r['date'])
        if (rd == today and t.hour in range(pb['round_story_hour'], 23)) or (rd == today - timedelta(days=1) and t.hour in range(9, 13)):
            if st := round_story(r, cs, today): out.append(st)
    t = at(pb['forecast_story_hour'])
    if t.hour in range(pb['forecast_story_hour'], pb['forecast_story_hour'] + WINDOW):
        by_n = {r['n']: r for r in rounds}
        for call in load('scorecard.json').get('live', []):
            if call.get('forecast') is not None and call['round'] in by_n and 1 <= (today - date.fromisoformat(call['date'])).days <= pb['forecast_story_days']:
                out.append(forecast_story(call, by_n[call['round']]))
    return [s for s in out if s['tag'] not in posted]


def posts(site, at, posted, entries, now, text='message', when='created_time', platform='facebook'):
    """plan()'s story posts. Never raises: a story that can't be made, or whose sources are on hold, waits."""
    try:
        from policy_watch import held
        from facebook_post import post_log
        fills, out = saved_fills(), []
        for st in due(site, at, posted, entries, now, text, when, platform, post_log(platform)):
            if why := held(st['sources']): print(f"Story '{st['tag']}' paused:", why); continue
            out.append(render(st, fills.get(st['tag'].removeprefix('Video: '))))
        return out
    except Exception as e:   # the machine keeps posting everything else
        print('Story posts skipped this run:', repr(e)); return []
