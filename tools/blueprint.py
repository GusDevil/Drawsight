#!/usr/bin/env python3
"""Episode blueprints: the machine's standard for every Reel it makes (owner, Dec 30, 2026).

A blueprint is one episode as data: a story told in full-frame animated scenes from the scene library in video/src/Blueprint.tsx,
Pin's lines for each scene, the one engagement ask, the follow line tied to value, the caption, the facts it rests on (each with its
IRCC source) and which legal end lines apply. Claude writes them (tools/claude_steps.py: episodes) to STANDARD below, check() refuses
any that miss it, and render() makes the Reel with tools/episode.py (voice af_bella, sound bus, captions at natural phrases).

The quality rule (owner, Dec 30): keep getting better and never slip backwards. "The 60-day clock" v3 (tools/episodes.py: clock) is
the floor, not a mould: each episode is fresh in its own packaging, better in some way and weaker in none.
Usage: blueprint.py check FILE.json | blueprint.py render FILE.json OUT.mp4"""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
KINDS = {'hook', 'character', 'cards', 'bars', 'dial', 'gauge', 'chalk', 'doors', 'fork', 'reset', 'clock', 'quote', 'burst'}
SETTINGS = {'bedroom', 'kitchen', 'office', 'classroom', 'hall', 'rooftop', 'night', 'paper', 'spot'}
CAST = set(json.load(open(ROOT / 'content/cast.json'))['people'])
MOODS = ('calm', 'upbeat', 'building')
FORMATS = ('story', 'data', 'forecast', 'howto')
LINK = re.compile(r'https?:|www\.|\.com\b|\.ca\b|[@#]', re.I)
WPS = 2.55   # Pin's pace, words a second, with pauses: for the length estimate before the voice exists

STANDARD = (Path(__file__).resolve().parent.parent / 'content/rulebook.md').read_text()   # the one rulebook: Claude writes and checks to it

SCHEMA = """Return JSON only, one object: {"id": "kebab-case", "title": "under 60 characters", "mood": "calm|upbeat|building",
"scenes": [{"id": "s1", "kind": one of hook, character, cards, bars, dial, gauge, chalk, doors, fork, reset, clock, quote, burst,
  ...that kind's fields..., "lines": [{"say": "what Pin says; | marks a caption break; spell numbers and letters the way they're
  said, like 'I R C C', 'C R S', 'six hundred'", "show": "the caption text if it differs from say, with digits and IRCC", "pause": 0.2 to 0.8}]}],
"ask": {"text": "the on-screen question, under 50 characters", "say": "Pin's line"},
"follow": {"text": "the outro's follow line, under 70 characters", "say": "Pin's line"},
"caption": "the post caption: 2 to 4 short lines, the hook first, no links, handles or hashtags",
"facts": [{"claim": "each factual claim the episode makes", "fact_id": "the id of the verified fact it comes from"}],
"legal": {"example": "the example person's name, or null", "estimate": true if any forecast or chance appears, "check": true if it
  explains a process or rule someone might act on}}
Scene kinds and their fields:
- hook: setting (bedroom, kitchen, office, classroom, hall, rooftop, night, paper, spot), words (2 to 6 short words shown big),
  gold (indexes of words in gold), big (an optional number slammed behind, like "60"), prop (phone, letter or none), phone_title,
  cast (optional example person id), pose, face.
- character: setting, cast (one of the example people ids), name, pose (up, rest, hold, point, wave, chin), face (smile, jaw,
  worried, tired, calm, determined), prop (phone, letter or none), pin_mood (happy, wow, proud), pin_pose (point, up, wave, rest).
- cards: title, items (2 to 5 of {label: under 26 characters, line: under 52 characters}), revealed one per line.
- bars: title, items (2 to 4 of {value: a number, label: under 12 characters, sub: under 18 characters}).
- dial: title, pct, center, low, high: only for DrawSight's forecast; shown as an estimate the whole time.
- gauge: from, to (CRS points), breakdown (under 34 characters), note (under 40 characters).
- chalk: title, rows (1 to 4 of {n: like "+ 50", why: under 46 characters}), total (like "= 476"), note, cast (optional).
- doors: title, sub, items (2 to 5 of {sign: under 16 characters, sub: optional under 16, badge: optional 2 letters}).
- fork: left and right, each {title: under 18 characters, lines: up to 4 of under 20 characters}.
- reset: words (2 to 6), gold, tone (crisis or spot): the turn at 20 to 25 seconds, Pin up close, a record scratch.
- clock: num (under 4 characters), label (under 12), note (under 44), tone (calm or alarm).
- quote: quote (IRCC's own words, under 120 characters), source.
- burst: items (3 to 6 of {title: under 20 characters, line: under 52 characters}), fireworks over a rooftop, one per line."""

LIMITS = {('cards', 'label'): 26, ('cards', 'line'): 52, ('bars', 'label'): 12, ('bars', 'sub'): 18, ('doors', 'sign'): 16, ('doors', 'sub'): 16,
          ('burst', 'title'): 20, ('burst', 'line'): 52, ('chalk', 'why'): 46}


def phrases(line):
    """Caption phrases of a line, as tools/episode.py breaks them: at | first, then at full stops and commas."""
    return [p for p in re.split(r'(?<=[.,?!…])\s+|\s*\|\s*', (line.get('show') or line['say']).strip()) if p]


def seconds(bp):
    """Estimated length from the words Pin says, the pauses and the 2.2 s outro tail."""
    ls = [l for s in bp['scenes'] for l in s['lines']] + [{'say': bp['ask']['say']}, {'say': bp['follow']['say']}]
    return sum(len(l['say'].replace('|', ' ').split()) / WPS + float(l.get('pause', 0.3)) for l in ls) + 2.2


def check(bp, facts=None):
    """Every way the blueprint misses the standard; [] when it passes. `facts`: the verified fact ids it may cite."""
    bad = []
    try:
        sc = bp['scenes']
        if not (4 <= len(sc) <= 12): bad.append(f'{len(sc)} scenes: 4 to 12')
        if sc[0]['kind'] != 'hook': bad.append('the first scene must be the hook')
        said = [l['say'] for x in sc for l in x['lines']] + [bp['ask']['say'], bp['follow']['say']]
        bad += [f'say the number in words: {t!r}' for t in said if re.search(r'\d', t)]   # the voice refuses digits
        first = sc[0]['lines'][0]['say'].replace('|', ' ').split()
        if len(first) > 12: bad.append('the hook line runs past 12 words')
        t, cast_at, reset_at = 0.0, None, None
        for s in sc:
            if s['kind'] not in KINDS: bad.append(f"scene {s['id']}: unknown kind {s['kind']}")
            if s.get('setting') and s['setting'] not in SETTINGS: bad.append(f"scene {s['id']}: unknown setting {s['setting']}")
            if s.get('cast') and s['cast'] not in CAST: bad.append(f"scene {s['id']}: {s['cast']} isn't in the cast")
            if s.get('cast') and cast_at is None: cast_at = t
            if s['kind'] == 'reset' and reset_at is None: reset_at = t
            if not s.get('lines'): bad.append(f"scene {s['id']}: no lines")
            for l in s.get('lines', []):
                for ph in phrases(l):
                    if len(ph.split()) > 8: bad.append(f"scene {s['id']}: caption phrase over 8 words, break it with |: {ph!r}")
                t += len(l['say'].replace('|', ' ').split()) / WPS + float(l.get('pause', 0.3))
            for it in s.get('items', []) + s.get('rows', []):
                for k, v in it.items():
                    lim = LIMITS.get((s['kind'], k))
                    if lim and len(str(v)) > lim: bad.append(f"scene {s['id']}: {k} over {lim} characters: {v!r}")
            if s['kind'] == 'dial' and not bp['legal'].get('estimate'): bad.append('a forecast dial needs legal.estimate')
        story = bp.get('format', 'story') == 'story'   # owner, Dec 30: not every post is a story; data, forecast and how-to posts don't force one
        if story and (cast_at is None or cast_at > 8): bad.append('no example person in the first 8 seconds (the relatable moment)')
        if story and (reset_at is None or not 14 <= reset_at <= 34): bad.append(f'the reset scene must turn the story at 20 to 25 s (estimated {reset_at})')
        if bp.get('format', 'story') not in FORMATS: bad.append(f"format {bp.get('format')}: one of {', '.join(FORMATS)}")
        total = seconds(bp)
        if not 25 <= total <= 120: bad.append(f'estimated {total:.0f} s: 25 to 120')
        if (zone := bp.get('zone_s')) and total > zone * 1.15: bad.append(f'estimated {total:.0f} s: over its slot zone of {zone} s')
        texts = [json.dumps(s, ensure_ascii=False) for s in sc] + [bp['ask']['text'], bp['ask']['say'], bp['follow']['text'], bp['follow']['say'], bp['caption']]
        if any(LINK.search(x) for x in texts): bad.append('a link, handle or hashtag in the episode or caption')
        if len(bp['ask']['text']) > 50 or '?' not in bp['ask']['text']: bad.append('the ask must be one question under 50 characters')
        if len(bp['follow']['text']) > 70: bad.append('the follow line runs past 70 characters')
        if bp.get('mood', 'calm').split(':')[0] not in MOODS: bad.append(f"mood {bp.get('mood')}")
        if not bp.get('facts'): bad.append('no facts listed')
        if facts is not None:
            for f in bp.get('facts', []):
                if f.get('fact_id') not in facts: bad.append(f"fact {f.get('claim', '')[:60]!r} cites no verified fact")
        ex = bp['legal'].get('example')
        if any(s.get('cast') for s in sc) and not ex: bad.append('an example person appears: legal.example')
    except (KeyError, IndexError, TypeError, AttributeError, ValueError) as e:
        bad.append(f'wrong shape: {e!r}')
    return bad


def legal_lines(bp):
    import episodes
    lg = bp['legal']
    names = sorted({s.get('name') or s['cast'].title() for s in bp['scenes'] if s.get('cast')})
    ex = None if not names else names[0] if len(names) == 1 else 'The people shown are examples, not real people'
    return episodes.legal(lg.get('source', 'IRCC, canada.ca'), example=ex, estimate=bool(lg.get('estimate')), check=bool(lg.get('check')))


def caption(bp):
    """The post caption: the episode's own lines, then the legal footer; no links (the Facebook link goes in the first comment)."""
    import episodes
    return bp['caption'].strip() + '\n' + bp['ask']['text'] + '\n\n' + episodes.legal_caption(legal_lines(bp))   # Meta: a real question invites comments


CUES = {'hook': [(0.0, 'whoosh'), (0.4, 'boom')], 'character': [(-0.1, 'whoosh'), (0.6, 'pop')], 'cards': [(-0.1, 'whoosh')], 'bars': [(-0.1, 'whoosh')],
        'dial': [(-0.1, 'whoosh'), (0.2, 'riser')], 'gauge': [(-0.1, 'whoosh')], 'chalk': [(0.1, 'chalk'), (1.0, 'chalk')], 'doors': [(-0.1, 'whoosh'), (0.2, 'door')],
        'fork': [(-0.1, 'whoosh')], 'reset': [(0.0, 'scratch'), (0.5, 'heart')], 'clock': [(0.0, 'slam'), (1.0, 'tick'), (2.0, 'tick')], 'quote': [(-0.1, 'whoosh'), (0.3, 'flip')],
        'burst': []}
PER_ITEM = {'cards': 'flip', 'bars': 'pop', 'doors': 'pop', 'burst': 'firework', 'chalk': 'chalk'}


def _plan(bp):
    lines = [(s['id'], l['say'], float(l.get('speed', 1.0)), float(l.get('pause', 0.35))) for s in bp['scenes'] for l in s['lines']]
    lines += [('ask', bp['ask']['say'], 1.0, 0.45), ('outro', bp['follow']['say'], 1.0, 0.35)]
    show = {}
    for l in [l for s in bp['scenes'] for l in s['lines'] if l.get('show')]:
        show[l['say']] = l['show']
        import episode   # the captions come phrase by phrase (episode.phrases), so each phrase needs its shown form
        said, shown = episode.phrases(l['say']), episode.phrases(l['show'])
        if len(said) == len(shown): show.update(zip(said, shown))
        else: print(f"Captions for {l['say'][:50]!r} keep the spoken words: its shown form splits differently")
    kinds = {s['id']: s for s in bp['scenes']}

    def cues(sc, ls):
        c = []
        for sid, s in kinds.items():
            st = sc[sid]['start']
            c += [(st + d, n) for d, n in CUES.get(s['kind'], [])]
            if s['kind'] in PER_ITEM:
                mine = [l['start'] for l in ls if l['scene'] == sid]
                n = len(s.get('items') or s.get('rows') or [])
                c += [(x - (0.45 if s['kind'] == 'burst' else 0.25), PER_ITEM[s['kind']]) for x in (mine[1:] if len(mine) == n + 1 else mine[:n])]
        c += [(sc['ask']['start'] + 0.1, 'ding'), (sc['outro']['start'] - 0.1, 'whoosh')]
        return sorted(c)

    def music(sc, ls):   # the bed dips out for the reset and swells after it
        pts = [(0, 0.3), (1.0, 1.0)]
        for sid, s in kinds.items():
            if s['kind'] == 'reset':
                a, b = sc[sid]['start'], sc[sid]['end']; pts += [(a - 0.05, 1.0), (a, 0.0), (b - 0.3, 0.0), (b + 0.8, 1.2)]
        return pts + [(sc['outro']['end'], 1.2)]
    letters = [('I R C C', 'IRCC'), ('C R S', 'CRS'), ('N C L C', 'NCLC'), ('C L B', 'CLB'), ('E C A', 'ECA'), ('T E F', 'TEF'), ('T C F', 'TCF')]
    def shown(ph):   # a phrase's caption: its written form if the script gave one, else the spoken words with spelled letters joined
        out = show.get(ph)
        if out is None:
            out = ph
            for a_, b_ in letters: out = out.replace(a_, b_)
        return out
    return lines, shown, cues, music


def key(bp):
    """The render's cache key: the blueprint's content and the engine's version."""
    import episode
    return hashlib.sha256((json.dumps(bp, sort_keys=True) + episode.__doc__ + str(ENGINE)).encode()).hexdigest()[:16]


ENGINE = 2   # Jan 2: the neutral disclaimer under the brand tag and on the end card; older renders must not post


def episode_limits():
    import episode
    return episode.LIMITS


def render(bp, out, voice='af_bella'):
    """Render one checked blueprint to `out` (mp4); returns the props (captions, scenes) as tools/episode.py made them."""
    import episode
    bad = check(bp)
    if bad: raise ValueError('Blueprint misses the standard: ' + '; '.join(bad[:5]))
    lines, show, cues, music = _plan(bp)
    bpp = {'scenes': bp['scenes'], 'ask': {'text': bp['ask']['text'], 'sub': bp['ask'].get('sub', 'Tell us in the comments')}, 'follow': bp['follow']['text']}
    return episode.run('Blueprint', lines, show, cues, out, mood=bp.get('mood', 'calm') if ':' in bp.get('mood', '') else f"{bp.get('mood', 'calm')}:{int(key(bp), 16) % 6}",
                       music_shape=music, who=voice, extra=lambda sc, ls: {'legal': legal_lines(bp), 'bp': bpp})



# ---------- the machine: verified facts, the bank, rendering ahead and posting ----------
BANK_DIR = ROOT / 'content/episodes'   # checked blueprints kept in the repo (the seed bank, and any the owner approves)


def facts(queue=None):
    """{fact id: {'says', 'sources'}}: content/facts.json (read on canada.ca) and the approved, checked queue items' text."""
    out = {k: v for k, v in json.load(open(ROOT / 'content/facts.json')).items() if not k.startswith('_')}
    for it in queue if queue is not None else json.load(open(ROOT / 'content/queue.json')):
        if it.get('approved') and it.get('checked'):
            out['q-' + re.sub(r'[^a-z0-9]+', '-', it['tag'].lower()).strip('-')[:60]] = {'says': it['caption'].split('\nSource:')[0], 'sources': it.get('sources', [])}
    return out


def bank(saved=None):
    """Every checked blueprint the machine may post, oldest first: the repo's (content/episodes) then Claude's (machine state)."""
    out = []
    for f in sorted(BANK_DIR.glob('*.json')):
        if f.name.startswith('test-'): continue
        try: out.append(json.load(open(f)))
        except ValueError as e: print(f'Blueprint {f.name} unreadable: {e}')
    if saved is None:
        try:
            import machine_state
            saved = (machine_state.state('blueprints') or {}) if machine_state.available() else {}
        except Exception as e: print('Blueprints in machine state unread:', e); saved = {}
    return out + [v for _, v in sorted(saved.items(), key=lambda kv: kv[1].get('at', ''))]


def sources(bp, known=None):
    known = known or facts()
    return sorted({s for f in bp.get('facts', []) for s in known.get(f.get('fact_id'), {}).get('sources', [])})


def tag(bp):
    return f"Video: {bp['title']}"


def video(bp, approved=False):
    """The Reel for the poster ({'video', 'ai_voice'}); one render per blueprint, kept in the motion cache. ValueError when it can't be made."""
    import time
    import motion_reel as mr
    out = mr.CACHE / f'bp-{key(bp)}.mp4'
    if not out.is_file():
        left = min(mr.BUDGET * 4, mr.RUN_BUDGET - mr.spent())
        if left < 300: raise ValueError(f"{tag(bp)}: not enough render time left in this run")
        mr.CACHE.mkdir(parents=True, exist_ok=True)
        start = time.monotonic()
        try:
            props = render(bp, out.with_suffix('.part.mp4'))
            out.with_suffix('.srt').write_text(mr.srt(props['captions']))
            out.with_suffix('.props.json').write_text(json.dumps({'scenes': props['scenes'], 'qa': props.get('qa')}))
            out.with_suffix('.part.mp4').rename(out)
        except Exception as e:
            raise ValueError(f'{tag(bp)}: not made ({type(e).__name__}: {str(e)[:200]})') from None
        finally:
            mr.spent(time.monotonic() - start)
    if not approved:   # approved: Ian approved this script for its slot (content/approvals.json); the render checks above still applied
        import gates   # self-approval: script review (saved when written), render checks, frame review
        gates.gate(f'bp-{key(bp)}', out, None, tag(bp), saved_review=bp.get('review'))
    mr.LAST_SRT = out.with_suffix('.srt').read_text() if out.with_suffix('.srt').is_file() else None
    mr.LAST_SRT_FR = mr.LAST_FR = None
    return {'video': out.read_bytes(), 'ai_voice': True}


def posts(site, posted, entries, now, text='message', when='created_time', platform='facebook', log=None):
    """plan()'s episode for this run: the oldest checked blueprint not posted in REPEAT_DAYS whose sources hold no open policy watch.
    One a run; the day's slots decide when it goes. Never raises."""
    try:
        if platform not in ('facebook', 'instagram', 'youtube'): return []
        from datetime import timedelta
        from facebook_post import REPEAT_DAYS, HOME
        from policy_watch import held
        known, log = facts(), log or {}
        import gates; approvals = gates.store()
        cut = (now.date() - timedelta(days=REPEAT_DAYS)).isoformat()
        for bp in bank():
            t = tag(bp)
            if t in posted or log.get(t, '') > cut: continue
            if bad := check(bp, set(known)): print(f"Episode '{bp.get('id')}' waits: {bad[0]}"); continue
            if why := held(sources(bp, known)): print(f"Episode '{bp.get('id')}' paused:", why); continue
            if not bp.get('review'): print(f"Episode '{bp.get('id')}' waits: no saved script review"); continue
            if (rec := approvals.get(f'bp-{key(bp)}')) and not rec.get('approved'): continue   # failed a gate: never posts
            return [(t, caption(bp), lambda bp=bp: video(bp), HOME + bp.get('link', ''))]
        return []
    except Exception as e:   # the machine keeps posting everything else
        print('Episodes skipped this run:', repr(e)); return []


if __name__ == '__main__':
    bp = json.load(open(sys.argv[2]))
    if sys.argv[1] == 'check':
        bad = check(bp); print('\n'.join(bad) or f'passes ({seconds(bp):.0f} s estimated)'); sys.exit(1 if bad else 0)
    render(bp, sys.argv[3])
