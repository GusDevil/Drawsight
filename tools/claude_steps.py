#!/usr/bin/env python3
"""Claude's jobs inside the machine besides guides and holds (owner's plan, Phase 6: Claude as brain and social media manager).

Run by tools/writer.py after its own jobs (.github/workflows/writer.yml), so all of it is off until the owner saves the
CLAUDE_CODE_OAUTH_TOKEN secret, and the template text keeps posting until then. Every step is on its own: no token, a
usage limit, a refusal, an unreadable answer or any error makes that step a logged skip and the next step still runs.
Nothing here posts: the posting runs only read what is saved here, and check it again before using it.

Daily (the lighter CLAUDE_DAILY_MODEL writes; CLAUDE_REVIEW_MODEL checks everything a step wrote in one batched call, and
a check that ran on the writer's model counts as failed):
1. story_fills: text for the [[slots]] of the next days' story posts (stories.ask_fills + check_fill + card fit), saved
   in machine state story_fills, where stories.posts() reads it. A fill that fails anything leaves the template text.
2. surprise_notes: after a round whose cutoff fell outside our saved range, a 'What changed' note written only from IRCC's
   own words (the round's entry in IRCC's rounds data, the Ministerial Instructions page, IRCC news releases), every claim
   quoted word for word and every number backed by a quote, then checked by the second model. Saved in
   content/surprise_notes.json with approved=false and a `draft` issue; draw_cycle.surprise() adds it only once the owner
   labels that issue `draft-approved` (never approved automatically). Nothing unconfirmed posts.
3. reel_scripts: the spoken lines of the motion Reels' pages (week forecast, round result, guide), one per template line,
   each with exactly the template line's numbers; the hook (owner's opening) and the end lines (source, not advice) stay
   as written. Saved in machine state reel_scripts by the template script's key; motion_reel.scripted() uses them at
   render time only if splice() and the Reel's own number guard pass again, otherwise the template lines.
4. hook_variants: 2 alternative cover lines for approved English carousels that have none yet, numbers only from the item,
   checked by the second model, saved as the item's `hooks` (the A/B openings that rotate by day, facebook_post.cover_hook).
   The verified tag, caption and slides are never changed.
Weekly, on CLAUDE_REVIEW_MODEL (the first writer run after 22:00 Toronto on Sunday, or the next one that can):
5a. care_failures: failed workflow runs on main in the last 7 days, read from their logs: likely cause and suggested fix,
    in one `machine-care` issue. It never edits code.
5b. care_ircc: what the policy watch found on IRCC's pages and news in the last 7 days, in plain words, with what relies on
    each source (from the source register and the queue, not from Claude) and whether it is held: one `machine-care` issue.
5c. care_review: the week's learning results in plain words, added to the Sunday social report as a comment.
Caps (content/playbook.json "claude"): Claude calls per run and items per step, to stay inside the Pro plan's usage.
Each step's outcome (ran / skipped / nothing to do) goes in the writer's machine state `steps`, for the report's status line.
"""
import json, os, re, sys, urllib.error, urllib.request
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools')); sys.path.insert(0, str(ROOT))
import playbook  # noqa: E402
import writer  # noqa: E402
from writer import BANNED, Skip, norm, numbers, parse_json  # noqa: E402

NOTES = ROOT / 'content/surprise_notes.json'
SITE = ROOT / 'site'
DEFAULTS = {'calls_per_run': 10, 'story_days': 2, 'stories_per_run': 3, 'story_retry_days': 7, 'reel_scripts_per_run': 4,
            'hook_items_per_run': 3, 'episodes_per_day': 2, 'care_failed_runs': 5, 'care_changes': 6, 'keep_days': 14,
            'blueprints_per_run': 2, 'blueprint_calls_per_run': 24}
BLUEPRINT_MODEL = os.environ.get('CLAUDE_BLUEPRINT_MODEL') or 'default'   # episodes need the stronger model; the checker is a different one
LINKISH = re.compile(r'https?:|www\.|\.com\b|[@#]', re.I)


def config():
    try: return {**DEFAULTS, **{k: v for k, v in (playbook.load().get('claude') or {}).items() if k in DEFAULTS}}
    except Exception as e: print('Claude step caps: playbook unreadable, defaults used:', e); return dict(DEFAULTS)


def worry():
    return re.compile(playbook.load()['worry_words'], re.I)


class Budget:
    """Claude calls left this run; past the cap a call is a Skip (that step stops, the next still runs and skips fast)."""
    def __init__(self, cap): self.cap, self.used = cap, 0

    def ask(self, model, system, user):
        if self.used >= self.cap: raise Skip(f'call cap reached ({self.cap} Claude calls this run)')
        self.used += 1
        return writer.ask(model, system, user)


def get_state(name):
    import machine_state
    return (machine_state.state(name) or {}) if machine_state.available() else {}


def put_state(name, data):
    import machine_state
    if machine_state.available(): machine_state.state(name, data)


def load_notes():
    try: return json.loads(NOTES.read_text())
    except FileNotFoundError: return {}


def save_notes(notes):
    NOTES.write_text(json.dumps(notes, indent=2, ensure_ascii=False) + '\n')


def line_problems(text, max_chars):
    """Checks every short line Claude writes must pass (one line, length, no advice, worry, links or handles)."""
    if not isinstance(text, str) or not text.strip() or '\n' in text.strip(): return ['must be one non-empty line']
    text, out = text.strip(), []
    if len(text) > max_chars: out.append(f'longer than {max_chars} characters')
    if BANNED.search(text): out.append(f'banned wording: {BANNED.search(text).group(0)!r}')
    if worry().search(text): out.append('worry or urgency wording')
    if LINKISH.search(text): out.append('no links, handles or hashtags')
    return out


VERIFY = ("You are an independent checker for DrawSight, an independent Express Entry information site (not IRCC, not "
          "immigration advice). For each piece, compare the NEW text with its source (the verified original text and facts given "
          "with it). It passes only if everything it says is supported by that source, it keeps the meaning, and it adds no new "
          "fact, number, promise, advice to a person, urgency or fear. Answer only with JSON: {\"<id>\": {\"pass\": true or false, "
          "\"why\": \"short reason\"}} for every id.")


def verified(c, pieces):
    """Ids of the pieces the second model passed, in one call. None pass when it ran on the writer's model."""
    if not pieces: return set()
    got = parse_json(c.budget.ask(writer.CHECKER_MODEL, VERIFY, json.dumps(pieces, ensure_ascii=False)))
    if not writer.independent():
        print(f'Checker ran the same model as the writer ({writer.USED.get(writer.WRITER_MODEL)}): nothing from this step is kept.'); return set()
    return {k for k, v in got.items() if k in pieces and isinstance(v, dict) and v.get('pass') is True}


def recently(c, name):
    """{key: date} a step tried in the last story_retry_days days (writer machine state), so a failure isn't re-asked every run."""
    tried, cut = c.st.setdefault(name, {}), (c.now.date() - timedelta(days=c.cfg['story_retry_days'])).isoformat()
    for k in [k for k, d in tried.items() if d < cut]: del tried[k]
    return tried


# ---------- 1. story fills ----------

def fits(s, fill):
    import stories
    from facebook_post import carousel_cards
    try: carousel_cards(stories.item_of(s, fill)[0]); return True
    except ValueError: return False


def story_fills(c):
    import stories
    fills, tried, today = get_state('story_fills'), recently(c, 'story_tried'), c.now.date()
    want = []
    for k in range(c.cfg['story_days']):   # every story the next days will post, judged as a whole-day listing
        d = today + timedelta(days=k)
        for s in stories.due(str(c.site), lambda h, d=d: datetime.combine(d, time(h, 23)), '', [], datetime.combine(d, time(12))):
            if s['tag'] not in fills and s['tag'] not in tried and s['tag'] not in {w['tag'] for w in want}: want.append(s)
    want = want[:c.cfg['stories_per_run']]
    if not want: return 'idle'
    got = []
    for s in want:
        f = {k: t for k, t in stories.ask_fills(s, c.budget.ask, writer.WRITER_MODEL).items() if fits(s, {k: t})}
        got.append((s, f))
    pieces = {f'{i}:{k}': {'new': t, 'template_text': s['slots'][k]['default'], 'facts': s['facts']} for i, (s, f) in enumerate(got) for k, t in f.items()}
    ok = verified(c, pieces)
    for i, (s, f) in enumerate(got):
        keep = {k: t for k, t in f.items() if f'{i}:{k}' in ok}
        if keep: fills[s['tag']] = keep
        tried[s['tag']] = today.isoformat()   # a story whose fills all failed keeps its template text; not asked again for a week
    print(f"Story fills: {sum(bool(f) for f in fills.values())} saved, {len(ok)} of {len(pieces)} pieces passed this run.")
    if not c.dry: put_state('story_fills', dict(list(fills.items())[-60:]))   # small: the state store has a size cap
    return 'ran'


# ---------- 2. surprise notes ----------

def surprise_rounds(site, now, notes):
    """IRCC rounds of the last 2 days whose cutoff fell outside the range saved before them, with no note yet."""
    import draw_cycle
    rounds = json.loads((site / 'data/rounds.json').read_text())
    calls = {x['round']: x for x in json.loads((site / 'data/scorecard.json').read_text()).get('live', [])}
    for r in rounds:
        cl = calls.get(r['n']) or {}
        if 0 <= (now.date() - date.fromisoformat(r['date'])).days <= draw_cycle.AFTER_DAYS and cl.get('forecast') is not None \
                and cl.get('in_range') is False and cl.get('low') is not None and str(r['n']) not in notes:
            yield r, cl


def official_texts(r, now):
    """IRCC's own words around a round: {source id: (url, text)}. A source that can't be read is left out."""
    from policy_watch import fetch, news_items, page_lines
    from work.model_lab.source_monitor import SOURCES
    src, out = {s['id']: s for s in SOURCES}, {}
    try:
        data = json.loads(fetch(src['ircc_rounds_complete']['url']))
        entry = next((e for e in (data.get('rounds', []) if isinstance(data, dict) else data) if str(e.get('drawNumber')) == str(r['n'])), None)
        if entry: out['ircc_rounds_complete'] = (src['ircc_rounds_complete']['url'], '\n'.join(f'{k}: {v}' for k, v in entry.items() if isinstance(v, (str, int))))
    except (OSError, ValueError) as e: print('IRCC rounds data unreadable:', e)
    for sid in ('ircc_rounds_page', 'ircc_ee_ministerial_instructions', 'ircc_category_selection'):
        try: out[sid] = (src[sid]['url'], '\n'.join(page_lines(fetch(src[sid]['url']))))
        except (OSError, ValueError) as e: print(f'{sid} unreadable:', e)
    try:
        news = news_items(fetch(src['ircc_news']['url']), now.astimezone(timezone.utc), days=14)
        if news: out['ircc_news'] = (src['ircc_news']['url'], '\n'.join(f"{n['title']} ({n['published'][:10]}): {n['summary']}" for n in news))
    except Exception as e: print('IRCC news unreadable:', e)
    return out


SURPRISE = ("You explain, for DrawSight (an independent Express Entry information site: not IRCC, not immigration advice), what IRCC's "
            "own published words say changed around an Express Entry round whose lowest invited score fell outside our forecast range. "
            "Use ONLY the official texts given. If they do not say anything that explains the round, answer {\"why\": \"\"}. Never guess, "
            "never give IRCC's reasons unless IRCC states them, no advice to anyone, no promises, no urgency. Every claim must be backed "
            "by a quote copied word for word from one source; every number you write must appear in one of your quotes. Answer only "
            "with JSON: {\"why\": \"one or two plain sentences, under 280 characters\", \"points\": [up to 3 card points, each under 80 "
            "characters], \"claims\": [{\"text\": \"claim\", \"quote\": \"exact words\", \"source\": \"source id\"}]}")


def note_problems(d, texts):
    out = []
    if not d.get('claims'): return ['no claims']
    quoted = ''
    for cl in d['claims']:
        q, sid = cl.get('quote', ''), cl.get('source')
        if not q or sid not in texts or norm(q) not in norm(texts[sid][1]): out.append(f'quote not found word for word in {sid}: {q[:100]!r}')
        else: quoted += ' ' + q
    text = ' '.join([d['why'], *d.get('points', [])])
    if missing := numbers(text) - numbers(quoted): out.append(f"numbers not backed by a quote: {', '.join(sorted(missing))}")
    out += line_problems(d['why'], 300)
    pts = d.get('points', [])
    if not isinstance(pts, list) or len(pts) > 3: out.append('at most 3 points')
    else: out += [p for x in pts for p in line_problems(x, 90)]
    if not out and pts:
        from facebook_post import explainer_card
        try: explainer_card({'label': 'Round', 'title': 'What changed', 'points': pts, 'checked': 'today'})
        except ValueError as e: out.append(str(e))
    return out


def surprise_notes(c):
    hits = list(surprise_rounds(c.site, c.now, c.notes))
    if not hits: return 'idle'
    from policy_watch import gh, repo
    r, cl = hits[0]   # one a run: rounds rarely surprise twice in two days, and each needs its own check
    texts = official_texts(r, c.now)
    if not texts: raise Skip("none of IRCC's sources could be read")
    facts = f"Round #{r['n']} ({r['name']}, {r['date']}): {r['size']:,} invitations, lowest score invited {r['cutoff']}. Our forecast {round(cl['forecast'])}, range {cl['low']} to {cl['high']}."
    user = facts + '\n\n' + '\n\n'.join(f'SOURCE {sid} ({u}):\n{t[:15000]}' for sid, (u, t) in texts.items())
    d = parse_json(c.budget.ask(writer.WRITER_MODEL, SURPRISE, user))
    if not str(d.get('why', '')).strip():
        print(f"Surprise note: IRCC's texts don't explain round #{r['n']}; the post stands on the facts alone.")
        c.notes[str(r['n'])] = {'approved': False, 'why': '', 'none': True}; return 'ran'   # not asked again
    d['why'] = ' '.join(str(d['why']).split())
    problems = note_problems(d, texts)
    if not problems:
        v = parse_json(c.budget.ask(writer.CHECKER_MODEL, writer.CHECK, user + f"\n\nPOST:\n{d['why']} {' '.join(d.get('points', []))}"))
        if v.get('verdict') != 'pass' or v.get('problems'): problems = [f'checker: {p}' for p in v.get('problems', [])] or ['checker did not pass it']
        elif not writer.independent(): problems = [f'checker ran the same model as the writer ({writer.USED.get(writer.WRITER_MODEL)})']
    if problems:
        print(f"Surprise note for round #{r['n']} discarded:\n- " + '\n- '.join(problems))
        c.notes[str(r['n'])] = {'approved': False, 'why': '', 'discarded': problems[:5]}; return 'ran'
    sources = sorted({cl['source'] for cl in d['claims']})
    note = {'why': d['why'], 'points': d.get('points', []), 'sources': sources, 'claims': d['claims'], 'approved': False, 'drafted_by': 'machine'}
    body = (f"Label this issue `draft-approved` to add this 'What changed' note to the post on round #{r['n']}, or `draft-rejected` to drop it. "
            "It is never approved automatically.\n\n" + facts + f"\n\n**What changed:** {note['why']}\n\n" + '\n'.join(f'- {p}' for p in note['points']) +
            "\n\nClaims and IRCC's own words behind them:\n" + '\n'.join(f"- {x['text']}\n  > {x['quote']} ({texts[x['source']][0]})" for x in d['claims']) +
            f"\n\nPassed: word-for-word quotes, numbers, wording, card fit, and an independent check by {writer.USED.get(writer.CHECKER_MODEL, writer.CHECKER_MODEL)}.")
    if c.dry: print(f'Would save a pending note and open an issue:\n{body}'); return 'ran'
    issue = gh('POST', f'/repos/{repo()}/issues', {'title': f"Draft note: what changed, round #{r['n']}", 'body': body, 'labels': ['draft', 'surprise-note']})
    c.notes[str(r['n'])] = {**note, 'draft_issue': issue['number']}
    return 'ran'


# ---------- 3. Reel scripts ----------

def reel_candidates(site, queue, now):
    """(composition, template sentences, recheck) for the motion Reels the next posting runs can make."""
    import motion_reel as m
    from facebook_post import FILL, RECENT_DAYS, day, week_items
    week = json.loads((site / 'data/week.json').read_text())
    for part, key, kind in (('this_week', 'p_now', 'this_week'), ('next_week', 'p_before_week', 'next_week')):
        wk = week.get(part) or {}
        items = week_items(wk, key)
        if items and wk.get('monday'):
            label = f"Week of {day(wk['monday'])}"
            hook = m.hooks(items[0], label, kind.replace('_', ' '))[m.WEEK_OPENING]
            yield 'WeekForecast', m.check(m.script(label, items, hook), items, label), lambda ss, i=items, w=label: m.check(ss, i, w)
    calls = {x['round']: x for x in json.loads((site / 'data/scorecard.json').read_text()).get('live', [])}
    for r in json.loads((site / 'data/rounds.json').read_text()):
        if date.fromisoformat(r['date']) >= now.date() - timedelta(days=RECENT_DAYS):
            fc, when = m.forecast_call(calls.get(r['n']), r['cutoff']), day(r['date'])
            ss = m.round_script(r, fc, m.round_hooks(r, when)[0])   # the page lines don't depend on the opening
            yield 'RoundResult', m.round_check(ss, r, fc, when), lambda ss, r=r, fc=fc, w=when: m.round_check(ss, r, fc, w)
    guides = [it for it in queue if it.get('approved') and it.get('lang', 'en') == 'en' and (it.get('slides') or it.get('options'))
              and not FILL.search(json.dumps(it))]   # shortcut: guides quoting the forecast change daily, so they keep the template lines
    for it in sorted(guides, key=lambda it: (-it.get('priority', 3), it['after'])):
        hooks = m.guide_hooks(it)
        if hooks: yield 'GuideExplainer', m.guide_check(m.guide_script(it, hooks[0]), it), lambda ss, it=it: m.guide_check(ss, it)


REEL = ("You rewrite the narration of short DrawSight videos (an independent Express Entry information site: not IRCC, not "
        "immigration advice) so it sounds natural when spoken: warm, plain, calm. For each script you get its spoken lines in order. "
        "Return exactly the same number of lines, in the same order, each saying the same thing as its original line: keep every number "
        "exactly as written, add no fact, no advice, no promise, no urgency, no links. Answer only with JSON: {\"<script id>\": [\"line\", ...]}.")


def reel_scripts(c):
    import motion_reel as m
    saved, tried = get_state('reel_scripts'), recently(c, 'reel_tried')
    todo = []
    for comp, ss, recheck in reel_candidates(c.site, c.queue, c.now):
        key = m.script_key(comp, ss)
        if key not in saved and key not in tried and key not in {t[0] for t in todo} and m.page_lines(ss): todo.append((key, ss, recheck))
        if len(todo) >= c.cfg['reel_scripts_per_run']: break
    if not todo: return 'idle'
    lines = m.page_lines
    got = parse_json(c.budget.ask(writer.WRITER_MODEL, REEL, json.dumps({k: lines(ss) for k, ss, _ in todo}, ensure_ascii=False)))
    for key, _, _ in todo: tried[key] = c.now.date().isoformat()   # a script that fails keeps its template lines; asked again in a week
    passed = {}
    for key, ss, recheck in todo:
        try: new = recheck(m.splice(ss, got.get(key)))
        except (ValueError, TypeError) as e: print(f'Reel script {key}: template lines kept ({e})'); continue
        passed[key] = lines(new)
    pieces = {f'{key}:{j}': {'new': n, 'original': o} for key, ss, _ in todo if key in passed for j, (n, o) in enumerate(zip(passed[key], lines(ss)))}
    ok = verified(c, pieces)
    for key, new in passed.items():
        if all(f'{key}:{j}' in ok for j in range(len(new))):   # a script is used whole or not at all
            saved[key] = {'lines': new, 'at': c.now.date().isoformat()}
    print(f"Reel scripts: {sum(k in saved for k, _, _ in todo)} of {len(todo)} saved.")
    if not c.dry: put_state('reel_scripts', dict(sorted(saved.items(), key=lambda kv: kv[1].get('at', ''))[-80:]))
    return 'ran'


# ---------- 3b. episodes: new Pool moments on facts we already checked ----------

EPISODE = ("You are the showrunner, comedy writer and data journalist of DrawSight, an independent Express Entry information site "
           "(not IRCC, not immigration advice). Its host is Pin, a gold map pin: warm, calm, a bit of a nerd about official sources. "
           "For each base you get a verified IRCC fact and what it cites. Write one NEW 30-40 second Pool moment around that fact, "
           "a relatable everyday moment for people waiting in the Express Entry pool. Arc: empathy (we've all been there), tension, "
           "clarity (the fact), relief. Humour punches up at paperwork and waiting, never down at candidates, their scores, "
           "countries or chances. No advice to a person, no promise, no urgency or fear, no links, handles or hashtags, no number "
           "the base doesn't already use. Return JSON only: {\"<base id>\": {\"title\": \"...\", \"hooks\": [2 x {\"big\": \"under 40 "
           "characters, *one* word or phrase in asterisks\", \"line\": \"under 50 characters\", \"say\": \"one spoken sentence\", \"say_fr\": \"the same sentence in natural Canadian French\"}], "
           "\"beats\": [3 x {\"screen\": \"under 40 characters, *one* stressed word\", \"say\": \"one or two spoken sentences\", \"say_fr\": \"the same in natural Canadian French (IRCC's French terms: Entrée express, ronde, SCG)\", "
           "\"mood\": one of worried, thinking, wow, relieved, proud, wink, \"pose\": point or shrug or omit}]}}. The fact itself is "
           "added after your beats, word for word, so don't restate it.")
EP_CHECK = ("You are an independent checker for DrawSight, an independent Express Entry information site (not IRCC, not immigration "
            "advice). Each piece is a short comedy script and the verified fact it leads to. It passes only if: it doesn't mock or "
            "belittle candidates, their scores, countries or chances; it gives no advice to a person, promise, urgency or fear; every "
            "factual claim in it is in the verified fact; and nothing could mislead someone about Express Entry. Answer only with JSON: "
            "{\"<id>\": {\"pass\": true or false, \"why\": \"short reason\"}} for every id.")


def episodes(c):
    """Up to `episodes_per_day` new Pool moments a day, each built on a static script's checked fact (the fact, cites,
    source and link are copied, never written by Claude); saved in machine state `episodes`, used by tools/relatable.py."""
    import relatable
    saved, today = get_state('episodes'), c.now.date().isoformat()
    if sum(v.get('at') == today for v in saved.values()) >= c.cfg['episodes_per_day']: return 'idle'
    bases = sorted((s for s in relatable.scripts(static=True) if s['series'] == 'relatable'),
                   key=lambda s: sum(v.get('base') == s['id'] for v in saved.values()))[:1]   # the least-used fact first
    if not bases: return 'idle'
    b = bases[0]
    got = parse_json(c.budget.ask(writer.WRITER_MODEL, EPISODE, json.dumps({b['id']: {'fact': b['fact']['say'], 'body': b['body']}}, ensure_ascii=False)))
    d = got.get(b['id']) if isinstance(got, dict) else None
    if not isinstance(d, dict): return 'ran'
    n = 1 + sum(v.get('base') == b['id'] for v in saved.values())
    ep = {**{k: b[k] for k in ('series', 'motif', 'fact', 'cites', 'body', 'more', 'source', 'link')}, 'id': f"ep-{b['id']}-{n}",
          'title': str(d.get('title', ''))[:70], 'hooks': d.get('hooks'), 'beats': d.get('beats')}
    try:
        if not ep['title'] or len(ep['hooks'] or []) != 2 or len(ep['beats'] or []) != 3: raise ValueError('wrong shape')
        for h in ep['hooks'] + ep['beats']:
            for k, v in h.items():
                if not isinstance(v, str) or LINKISH.search(v) or BANNED.search(v): raise ValueError(f'{k}: {v[:60]!r}')
            if len(relatable.plain(h.get('big') or h.get('screen') or '')) > 44: raise ValueError('screen text too long')
        for h in ep['hooks']: relatable.check(ep, h, c.queue, str(c.site))
    except (ValueError, TypeError, KeyError) as e:
        print(f"Episode on '{b['id']}' discarded: {e}"); return 'ran'
    script = ' / '.join([ep['hooks'][0]['say'], *(x['say'] for x in ep['beats'])])
    piece = {ep['id']: {'script': script, 'verified fact': b['fact']['say']}}
    ok = parse_json(c.budget.ask(writer.CHECKER_MODEL, EP_CHECK, json.dumps(piece, ensure_ascii=False)))
    if not writer.independent() or not (isinstance(ok.get(ep['id']), dict) and ok[ep['id']].get('pass') is True):
        print(f"Episode on '{b['id']}' not kept by the checker."); return 'ran'
    saved[ep['id']] = {**ep, 'base': b['id'], 'at': today}
    if not c.dry: put_state('episodes', dict(sorted(saved.items(), key=lambda kv: kv[1].get('at', ''))[-60:]))
    print(f"Episode saved: {ep['id']} ({ep['title']}).")
    return 'ran'


# ---------- 3b. episode blueprints: the machine's Reels, to the owner's standard (tools/blueprint.py) ----------
BP_WRITE = None   # built on first use from tools/blueprint.py (STANDARD + SCHEMA), so the standard lives in one place
BP_CHECK = ("You are an independent checker for DrawSight, an independent Express Entry information site (not IRCC, not immigration "
            "advice). You get one episode blueprint (its scenes, Pin's lines, the ask, the caption and the claims it lists), the verified "
            "facts it may use, and DrawSight's rulebook. First, it fails outright if any factual claim, spoken or shown, isn't supported by "
            "a verified fact in meaning, if it advises a person, promises, frightens or mocks anyone, or if anything could mislead. Then "
            "score it 1 to 5 on each of the 11 lines of the rulebook's section 10 (Script review before render), strictly, as an expert "
            "producer would; explain every score under 4 in a few words. Answer only with JSON: {\"pass\": true or false (false only for the "
            "outright failures), \"why\": \"short reason\", \"scores\": {\"goal\": n, \"facts\": n, \"weight\": n, \"hook\": n, \"structure\": n, "
            "\"twist\": n, \"story\": n, \"speech\": n, \"layers\": n, \"ending\": n, \"comprehension\": n}, \"fix\": [\"what to fix for each score under 4\"]}")


def review_ok(verdict):
    """Whether the checker's verdict clears the rulebook's bar (content/rulebook.md, section 10 and its limits)."""
    import episode
    L = episode.LIMITS
    sc = (verdict or {}).get('scores') or {}
    vals = [v for v in sc.values() if isinstance(v, (int, float))]
    return bool(verdict and verdict.get('pass') is True and len(vals) == 11 and min(vals) >= L['review_min_each'] and sum(vals) >= L['review_min_total'])


def bp_topics(c, saved, known):
    """Topics for new episodes, least covered first: the approved queue items (each a verified guide) and the facts register."""
    used = {}
    for v in saved.values():
        for f in v.get('facts', []): used[f.get('fact_id')] = used.get(f.get('fact_id'), 0) + 1
    ids = [k for k in known if not k.startswith('q-')] + [k for k in known if k.startswith('q-')]
    return sorted(ids, key=lambda k: used.get(k, 0))


def blueprints(c):
    """New episode blueprints: `blueprints_per_run` a run, or the content buffer's batch (REFILL_BATCH) when the bank runs low.
    Claude (the stronger model) writes each to the standard, tools/blueprint.py's check() refuses any that miss it, and a second,
    different model checks every claim against the verified facts. Kept in machine state `blueprints` (the newest 120)."""
    import blueprint
    global BP_WRITE
    BP_WRITE = BP_WRITE or (blueprint.STANDARD + "\n\n" + blueprint.SCHEMA + "\nYou get the topic's verified facts (id: text), the example "
               "people you may cast (always tagged as examples; one per episode is best), and the recent episodes' titles and shapes. "
               "Make yours fresh in its packaging: a different setting, scene order and twist from the recent ones. Use only the facts given; "
               "list every claim with the fact id it comes from.")
    saved, known = get_state('blueprints'), blueprint.facts(c.queue)
    batch = int(os.environ.get('REFILL_BATCH') or 0)
    want = min(max(c.cfg['blueprints_per_run'], batch), 8)
    budget = Budget(c.cfg['blueprint_calls_per_run'])
    recent = [{'title': v['title'], 'shape': [x['kind'] + ':' + x.get('setting', '') for x in v['scenes']]} for v in list(saved.values())[-12:]]
    cast = sorted(json.load(open(ROOT / 'content/cast.json'))['people'])
    made = 0
    for topic in bp_topics(c, saved, known)[:want * 2]:
        if made >= want: break
        group = {topic: known[topic]['says']}
        group.update({k: v['says'] for k, v in known.items() if k != topic and set(v.get('sources', [])) & set(known[topic].get('sources', []))} if not topic.startswith('q-') else {})
        try:
            bp = parse_json(budget.ask(BLUEPRINT_MODEL, BP_WRITE, json.dumps({'topic': topic, 'verified facts': dict(list(group.items())[:8]),
                                                                              'cast': cast, 'recent episodes': recent}, ensure_ascii=False)))
        except Skip: break
        if not isinstance(bp, dict): continue
        bad = blueprint.check(bp, set(known))
        if bad:   # the rulebook: one rewrite with the misses named, then it's dropped
            try:
                bp = parse_json(budget.ask(BLUEPRINT_MODEL, BP_WRITE, json.dumps({'topic': topic, 'verified facts': dict(list(group.items())[:8]),
                                                                                  'cast': cast, 'recent episodes': recent, 'your last draft': bp,
                                                                                  'fix these misses': bad[:8]}, ensure_ascii=False)))
            except Skip: break
            bad = blueprint.check(bp, set(known)) if isinstance(bp, dict) else ['not JSON']
            if bad: print(f"Blueprint on '{topic}' discarded after one rewrite: {bad[0]}"); continue
        ok, tries = None, 0
        while True:   # the rulebook's review (section 10): scored by a different model; under the bar, rewritten at most twice, then dropped
            try:
                ok = parse_json(budget.ask(writer.CHECKER_MODEL if BLUEPRINT_MODEL != writer.CHECKER_MODEL else writer.WRITER_MODEL, BP_CHECK,
                                           json.dumps({'blueprint': bp, 'verified facts': {f['fact_id']: known[f['fact_id']]['says'] for f in bp['facts'] if f.get('fact_id') in known},
                                                       'rulebook': blueprint.STANDARD}, ensure_ascii=False)))
            except Skip: ok = None; break
            ok = ok if isinstance(ok, dict) else None
            print(f"Blueprint on '{topic}' review {tries}: {json.dumps((ok or {}).get('scores'))} {str((ok or {}).get('why', ''))[:120]}")
            if review_ok(ok) or not ok or ok.get('pass') is not True or tries >= blueprint.episode_limits()['review_rewrites']: break
            tries += 1
            try:
                nbp = parse_json(budget.ask(BLUEPRINT_MODEL, BP_WRITE, json.dumps({'topic': topic, 'verified facts': dict(list(group.items())[:8]), 'cast': cast,
                                                                                   'recent episodes': recent, 'your last draft': bp, 'review scores': ok.get('scores'),
                                                                                   'fix these': ok.get('fix')}, ensure_ascii=False)))
            except Skip: break
            if not isinstance(nbp, dict) or blueprint.check(nbp, set(known)): break
            bp = nbp
        if not review_ok(ok):
            print(f"Blueprint on '{topic}' dropped by the review: {str((ok or {}).get('why', ''))[:160]}"); continue
        bid = f"{bp.get('id', topic)}-{c.now:%Y%m%d%H%M}"
        if any(v['title'] == bp['title'] for v in saved.values()): continue
        saved[bid] = {**bp, 'id': bid, 'at': c.now.isoformat(timespec='minutes'), 'topic': topic, 'review': ok.get('scores')}
        recent.append({'title': bp['title'], 'shape': [x['kind'] for x in bp['scenes']]}); made += 1
        print(f"Blueprint saved: {bid} ({bp['title']}, about {blueprint.seconds(bp):.0f} s).")
    if made and not c.dry: put_state('blueprints', dict(sorted(saved.items(), key=lambda kv: kv[1].get('at', ''))[-120:]))
    return 'ran' if made else 'idle'


# ---------- 4. cover-line A/B variants ----------

HOOKS = ("You write alternative cover lines for DrawSight carousels (an independent Express Entry information site: not IRCC, not "
         "immigration advice). For each post you get its verified text. Write 2 different cover lines, each one line under 110 characters, "
         "that open a gap the slides close: a plain question the post answers, or a specific number with its meaning, using only what the "
         "post says. Every number must be one the post already uses. No fear, urgency, promise, advice to a person, links or hashtags. "
         "If the original line asks people to swipe, keep a short 'Swipe.' at the end. Answer only with JSON: {\"<post id>\": [\"line 1\", \"line 2\"]}.")


def hook_variants(c):
    from facebook_post import FILL, explainer_card
    tried = recently(c, 'hooks_tried')
    items = [it for it in c.queue if it.get('approved') and it.get('slides') and it.get('hook') and not it.get('hooks')
             and it.get('lang', 'en') == 'en' and not FILL.search(it['hook']) and it['tag'] not in tried][:c.cfg['hook_items_per_run']]
    if not items: return 'idle'
    text = lambda it: ' '.join([it['title'], it['hook'], *it.get('points', []), *(f"{s['title']} {' '.join(s['points'])}" for s in it['slides'])])
    rules = ' '.join(playbook.load()['craft']['hook'])   # the playbook's own hook craft rules, so they change in one place
    got = parse_json(c.budget.ask(writer.WRITER_MODEL, HOOKS + ' Playbook rules for hooks: ' + rules, json.dumps({str(i): {'title': it['title'], 'cover_line': it['hook'], 'post': text(it)}
                                                                                  for i, it in enumerate(items)}, ensure_ascii=False)))
    for it in items: tried[it['tag']] = c.now.date().isoformat()
    cand = {}
    for i, it in enumerate(items):
        alts = got.get(str(i))
        alts = [' '.join(a.split()) for a in alts if isinstance(a, str)] if isinstance(alts, list) else []
        good = []
        for a in alts[:2]:
            bad = line_problems(a, 125) + ([f'numbers not in the post: {sorted(numbers(a) - numbers(text(it)))}'] if numbers(a) - numbers(text(it)) else []) \
                + (['same as the original'] if norm(a) == norm(it['hook']) else []) + (['no swipe line'] if 'swipe' in it['hook'].lower() and 'swipe' not in a.lower() else [])
            if not bad:
                try: explainer_card({**it, 'points': [a]})
                except ValueError as e: bad = [str(e)]
            if bad: print(f"Cover line for {it['tag'][:60]!r} dropped: {'; '.join(bad)}")
            else: good.append(a)
        if len(good) == 2 and norm(good[0]) != norm(good[1]): cand[i] = good
    ok = verified(c, {f'{i}:{j}': {'new': a, 'original_cover_line': items[i]['hook'], 'post': text(items[i])} for i, g in cand.items() for j, a in enumerate(g)})
    for i, g in cand.items():
        if {f'{i}:0', f'{i}:1'} <= ok: items[i].update(hooks=g, hooks_by=f"claude {c.now.date().isoformat()}")   # both, so each A/B series has 3 openings
    print(f"Cover lines: {sum({f'{i}:0', f'{i}:1'} <= ok for i in cand)} of {len(items)} posts got A/B openings.")
    return 'ran'


# ---------- 5. weekly machine care ----------

def week_of(now):
    """The Sunday whose weekly steps are due: today from 22:00 on Sunday (after the 21:00 social report), else the last one."""
    back = now.isoweekday() % 7 if not (now.isoweekday() == 7 and now.hour < 22) else 7
    return (now.date() - timedelta(days=back)).isoformat()


def weekly(fn):
    """Runs `fn` once per week; marked done only when it finishes, so a skipped week is caught up on the next run."""
    def step(c):
        wk = week_of(c.now)
        if c.st.setdefault('weekly', {}).get(fn.__name__) == wk: return 'idle'
        out = fn(c, wk)
        if not c.dry: c.st['weekly'][fn.__name__] = wk
        return out
    step.__name__ = fn.__name__
    return step


def gh_log(path):
    """A job's log as text: GitHub answers with a short-lived redirect, followed without our token."""
    from policy_watch import API
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    req = urllib.request.Request(API + path, headers={'Authorization': f"Bearer {os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')}",
                                                      'Accept': 'application/vnd.github+json', 'User-Agent': 'DrawSight-machine-care'})
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=30) as r: return r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        if e.code not in (301, 302, 303, 307, 308) or not e.headers.get('Location'): raise
        with urllib.request.urlopen(urllib.request.Request(e.headers['Location'], headers={'User-Agent': 'DrawSight-machine-care'}), timeout=60) as r:
            return r.read().decode('utf-8', 'replace')


def failed_runs(now, cap):
    """The latest failed run on main of each workflow in the last 7 days, with its failed steps and the end of their logs."""
    from policy_watch import gh, repo
    since = (now.date() - timedelta(days=7)).isoformat()
    runs = (gh('GET', f'/repos/{repo()}/actions/runs?branch=main&status=failure&created=%3E%3D{since}&per_page=50') or {}).get('workflow_runs', [])
    latest = {}
    for r in sorted(runs, key=lambda r: r['created_at'], reverse=True): latest.setdefault(r['name'], r)
    out = []
    for r in list(latest.values())[:cap]:
        jobs = [j for j in (gh('GET', f"/repos/{repo()}/actions/runs/{r['id']}/jobs?per_page=30") or {}).get('jobs', []) if j.get('conclusion') == 'failure']
        steps = [f"{j['name']} > {s['name']}" for j in jobs for s in j.get('steps', []) if s.get('conclusion') == 'failure']
        try: log = '\n'.join(gh_log(f"/repos/{repo()}/actions/jobs/{jobs[0]['id']}/logs").splitlines()[-150:]) if jobs else ''
        except (OSError, urllib.error.HTTPError) as e: log = f'(log unreadable: {e})'
        n = sum(x['name'] == r['name'] for x in runs)
        out.append({'workflow': r['name'], 'url': r['html_url'], 'when': r['created_at'], 'failures_this_week': n, 'failed_steps': steps,
                    'log_end': writer.redact(log, 12000)})
    return out


CARE = ("You look after DrawSight's automated GitHub Actions machine. For each failed run you get the failed steps and the end of the "
        "log. Say plainly what most likely went wrong and what change would fix it (a person makes the change; you never do). If the "
        "log doesn't show the cause, say so. Answer only with JSON: {\"<id>\": {\"cause\": \"1-2 sentences\", \"fix\": \"1-2 sentences\", "
        "\"sure\": \"high\" or \"medium\" or \"low\"}}.")


def open_care_issue(c, title, body):
    from policy_watch import gh, repo
    if c.dry: print(f'Would open: {title}\n{body}'); return
    if any(i['title'] == title for i in gh('GET', f'/repos/{repo()}/issues?labels=machine-care&state=all&per_page=30') or []): return
    try: gh('POST', f'/repos/{repo()}/labels', {'name': 'machine-care', 'color': '5319e7', 'description': "Claude's weekly look after the machine"})
    except urllib.error.HTTPError as e:
        if e.code != 422: raise
    gh('POST', f'/repos/{repo()}/issues', {'title': title, 'body': body, 'labels': ['machine-care']})


@weekly
def care_failures(c, wk):
    runs = failed_runs(c.now, c.cfg['care_failed_runs'])
    if not runs: return 'idle'
    got = parse_json(c.budget.ask(writer.CHECKER_MODEL, CARE, json.dumps({str(i): r for i, r in enumerate(runs)}, ensure_ascii=False)))
    lines = [f"Failed runs on main in the 7 days to {wk}, the latest of each workflow. Claude's reading of the logs ({writer.USED.get(writer.CHECKER_MODEL, writer.CHECKER_MODEL)}); "
             "it changes nothing itself: any fix goes through a pull request you approve.", '']
    for i, r in enumerate(runs):
        a = got.get(str(i)) if isinstance(got.get(str(i)), dict) else {}
        lines += [f"### {r['workflow']} ({r['failures_this_week']} failed this week)", f"Latest: {r['url']} ({r['when'][:16].replace('T', ' ')} UTC)",
                  f"Failed steps: {', '.join(r['failed_steps']) or 'not shown'}", f"- Likely cause ({str(a.get('sure', 'low'))[:6]} confidence): {str(a.get('cause') or 'no reading')[:500]}",
                  f"- Suggested fix: {str(a.get('fix') or 'none given')[:500]}", '']
    open_care_issue(c, f'Machine care: failed runs, week to {wk}', '\n'.join(lines))
    return 'ran'


IRCC = ("You summarise changes DrawSight's policy watch found on Government of Canada pages and IRCC news. For each one you get the "
        "watch's issue text (the official lines added and removed, or IRCC's release). Say in plain words what changed and what a "
        "reader of DrawSight's posts would need to check, using only that text; if it looks cosmetic, say so. Answer only with JSON: "
        "{\"<id>\": {\"what\": \"1-2 sentences\", \"check\": \"1 sentence\"}}.")


@weekly
def care_ircc(c, wk):
    from policy_watch import HOLD, WATCH, gh, repo
    since = (date.fromisoformat(wk) - timedelta(days=7)).isoformat()
    issues = [i for i in gh('GET', f'/repos/{repo()}/issues?labels={WATCH}&state=all&since={since}T00:00:00Z&per_page=50') or []
              if i.get('created_at', '')[:10] >= since][:c.cfg['care_changes']]
    if not issues: return 'idle'
    got = parse_json(c.budget.ask(writer.CHECKER_MODEL, IRCC, json.dumps({str(i['number']): {'title': i['title'], 'text': (i.get('body') or '')[:5000]} for i in issues}, ensure_ascii=False)))
    lines = [f"What the policy watch found in the 7 days to {wk}, in plain words ({writer.USED.get(writer.CHECKER_MODEL, writer.CHECKER_MODEL)}). "
             "What relies on each source comes from the source register and the queue; holds are the policy watch's own and are released only as before.", '']
    for i in issues:
        a = got.get(str(i['number'])) if isinstance(got.get(str(i['number'])), dict) else {}
        m = re.search(r'sources=(\S*)', i.get('body') or '')
        deps = [d[0] for d in writer.dependents(set(filter(None, (m.group(1) if m else '').split(','))), c.queue)]
        held = i.get('state') == 'open' and HOLD in {l['name'] for l in i.get('labels', [])}
        lines += [f"### #{i['number']} {i['title']}", f"- What changed: {str(a.get('what') or 'no summary')[:500]}", f"- What to check: {str(a.get('check') or '-')[:300]}",
                  f"- Relies on it: {', '.join(deps[:12]) or 'nothing listed'}{' ...' if len(deps) > 12 else ''}",
                  f"- {'Held: content relying on it waits until the issue is closed.' if held else 'Not holding anything now.'}", '']
    open_care_issue(c, f'Machine care: IRCC changes, week to {wk}', '\n'.join(lines))
    return 'ran'


REVIEW = ("You explain DrawSight's weekly learning results to its owner in plain words: which post types and times earned the most "
          "follows, website visits, sends, saves and views per person reached, what the planner changed or kept, and what to watch next "
          "week. Use only the numbers given; say clearly when there is too little data. No more than 8 short bullet lines. Answer only "
          "with JSON: {\"lines\": [\"...\"]}.")


@weekly
def care_review(c, wk):
    from policy_watch import gh, repo
    title = f'Weekly social report: week to {wk}'
    issue = next((i for i in gh('GET', f'/repos/{repo()}/issues?labels=social-report&state=all&per_page=10') or [] if i['title'] == title), None)
    if not issue: raise Skip(f"the Sunday report ({title}) isn't open yet")   # not marked done: tried again next run
    learned = {k: v for k, v in get_state('learned').items() if k != 'week_before'}
    got = parse_json(c.budget.ask(writer.CHECKER_MODEL, REVIEW, json.dumps({'report': (issue.get('body') or '')[:20000], 'learned': learned}, ensure_ascii=False, default=str)))
    lines = [str(x)[:300] for x in got.get('lines', []) if isinstance(x, str)][:8]
    if not lines: raise ValueError('no review lines')
    body = f"**This week in plain words (Claude, {writer.USED.get(writer.CHECKER_MODEL, writer.CHECKER_MODEL)})**\n\n" + '\n'.join(f'- {x}' for x in lines)
    if c.dry: print(f"Would comment on #{issue['number']}:\n{body}"); return 'ran'
    gh('POST', f"/repos/{repo()}/issues/{issue['number']}/comments", {'body': body})
    return 'ran'


# ---------- run ----------

STEPS = (blueprints, surprise_notes, care_failures, care_ircc, care_review)   # owner, Dec 30: the old Reel and card steps retired


def run_all(queue, notes, st, dry=False, now=None, site=SITE, steps=STEPS):
    """Every step, each on its own. Outcomes go in st['steps'] (kept keep_days) for the weekly report's status line."""
    cfg = config()
    c = SimpleNamespace(queue=queue, notes=notes, st=st, dry=dry, now=now or datetime.now(), site=Path(site), cfg=cfg, budget=Budget(cfg['calls_per_run']))
    log = [e for e in st.get('steps', []) if e.get('at', '') >= (c.now.date() - timedelta(days=cfg['keep_days'])).isoformat()]
    off = not os.environ.get('CLAUDE_CODE_OAUTH_TOKEN')   # nothing is read or fetched: every step is a logged skip
    for step in steps:
        try:
            if off: raise Skip('no CLAUDE_CODE_OAUTH_TOKEN secret (Claude is off; template text keeps posting)')
            result, why = step(c), ''
        except Skip as e:
            result, why = 'skipped', str(e)
        except Exception as e:   # an error in one step is a skip of that step; posting and the other steps go on
            result, why = 'skipped', f'{type(e).__name__}: {e}'
        if result != 'idle' or why:
            print(f"Claude step {step.__name__}: {result}{' (' + writer.redact(why, 300) + ')' if why else ''}")
            log.append({'at': c.now.isoformat(timespec='minutes'), 'step': step.__name__, 'result': result, 'why': writer.redact(why, 200)})
    st['steps'] = log[-200:]
    return log


def status_line(on, steps, today):
    """The weekly report's one line on Claude's steps over the last 7 days."""
    if not on: return 'Claude steps: off (no token)'
    week = [e for e in steps or [] if e.get('at', '')[:10] > (date.fromisoformat(today) - timedelta(days=7)).isoformat()]
    ran, skipped = sum(e['result'] == 'ran' for e in week), sum(e['result'] == 'skipped' for e in week)
    why = sorted({e['why'][:60] for e in week if e['result'] == 'skipped' and e.get('why')})[:2]
    return f"Claude steps: on, {ran} steps ran, {skipped} skipped" + (f" (e.g. {'; '.join(why)})" if why else '')
