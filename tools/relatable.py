#!/usr/bin/env python3
"""Pool moments and Behind the forecast: short motion Reels with personality (owner, Dec 28 2026: "short, relatable video
content to show personality and keep the feed from feeling too clinical", and story-driven pieces "done to perfection").

Scripts: content/reels/relatable.json (rules there). Template: video/src/RelatableMoment.tsx (kinetic type and drawn
icons, no people). Voice, captions, music, A/B openings, cache and time budget: tools/motion_reel.py, as every motion Reel.

- Pool moments: a relatable moment of the wait (refreshing the rounds page, the 60-day clock, explaining Express Entry
  at dinner...), light and warm, ending on one checked, useful line and the site.
- Behind the forecast: how DrawSight makes and scores its forecasts, misses included, from the site's own record.

Posting: one a day in the late-morning slot (HOUR, with WINDOW hours to catch an hourly run), Facebook, Instagram and YouTube,
in the file's order (the first not posted in the last REPEAT_DAYS). Pool moments wait on round days and the 2 days after
(many people just missed a cutoff); Behind the forecast waits on round day only. Both are playbook types.

Fallback: none on purpose. With MOTION_REELS off nothing is planned (these are made of timing, voice and motion; a silent
stack of text cards would read as exactly the clinical feed they are meant to break up), and a render that fails at post
time raises ValueError, so the poster logs it, skips the post and the daily floor fills from the queue instead.
Every number is checked against what the script cites (check()); a script that fails, or whose sources are on hold, waits.
Usage: relatable.py --id ID [--variant 0|1] [--out FILE.mp4]   (renders one sample and its caption text)
"""
import argparse, json, re, sys, time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion_reel as mr

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / 'content/reels/relatable.json'
QUEUE = ROOT / 'content/queue.json'
HOUR, WINDOW = 11, 2   # late morning: between the first example story (10) and the midday guide (12), clear of the 1 PM example and the 3 PM forecast Reel
SERIES = {'relatable': {'prefix': 'Pool moment: ', 'label': 'Pool moments', 'type': 'pool_moment', 'mood': 'relatable'},
          'behind': {'prefix': 'Behind the forecast: ', 'label': 'Behind the forecast', 'type': 'behind_forecast', 'mood': 'guide'}}
MOODS = ('happy', 'wink', 'wow', 'proud', 'serious', 'worried', 'thinking', 'relieved')   # empathy -> tension -> clarity -> relief
POSES = ('point', 'shrug')
MARK = re.compile(r'\*([^*]+)\*')
END = {'relatable': 'Source: IRCC on canada.ca. DrawSight is not immigration advice.',
       'behind': "Source: IRCC's rounds and DrawSight's saved forecasts. Not immigration advice."}
SITE_LINE = mr.SITE_LINE   # the one ask: check your own score on the site (owner, 2026-12-29)


def plain(text):
    return MARK.sub(r'\1', text)


def scripts(static=False):
    """The checked scripts, with Claude's newest episodes first (machine state `episodes`, tools/claude_steps.py) where the
    machine's state can be read; every episode passes check() like any script before it posts."""
    out = json.loads(FILE.read_text())['reels']
    if static: return out
    try:
        import machine_state
        eps = (machine_state.state('episodes') or {}) if machine_state.available() else {}
    except Exception as e:
        print('Episodes unavailable:', e); eps = {}
    return [{k: v for k, v in e.items() if k not in ('base', 'at')} for e in sorted(eps.values(), key=lambda e: e.get('at', ''), reverse=True)] + out


def tag(s):
    return f"Video: {SERIES[s['series']]['prefix']}{s['title']}"


def cited(s, queue, site='site'):
    """The texts a script may take numbers from, and the official sources it relies on (for policy holds).
    Raises KeyError when a cited queue item or round is gone (the script then waits)."""
    c, texts, sources = s.get('cites', {}), [], set()
    by_tag = {q['tag']: q for q in queue}
    for t in c.get('queue', []):
        it = by_tag[t]
        texts += [json.dumps({k: it.get(k) for k in ('title', 'hook', 'hooks', 'points', 'slides', 'caption', 'options', 'explanation')})]
        sources |= set(it.get('sources', []))
    if c.get('scorecard') or c.get('rounds'):
        load = lambda f: json.loads((Path(site) / 'data' / f).read_text())
        live = {x['round']: x for x in load('scorecard.json').get('live', [])}
        rounds = {r['n']: r for r in load('rounds.json')}
        for n in c.get('scorecard', []):
            x = live[n]
            texts += [str(n), str(x['actual']), x['date']] + [str(round(x[k])) for k in ('forecast', 'low', 'high')] + \
                     [str(abs(round(x['error']))), f"{x['size']:,}"] + ([f"{int(float(x['size_used'])):,}"] if re.fullmatch(r'[\d.]+', str(x['size_used'])) else [])   # 'any': no size assumed
        for n in c.get('rounds', []):
            r = rounds[n]
            texts += [str(n), str(r['cutoff']), f"{r['size']:,}", r['date']]
        sources.add('ircc_rounds_page')
    return texts, sorted(sources)


def caption(s):
    return '\n'.join([tag(s), s['body'], s['more'],
                      f"Source: {s['source']}. An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada."])


def sentences(s, hook):
    """Scenes: the hook; one per beat (0..n-1); the useful line (n); the end. `screen` is what the type shows."""
    out = [{'scene': 'hook', 'show': hook['say'], 'fr': hook.get('say_fr')}]   # say_fr: Claude's native French for its episodes (Facebook caption file, Instagram comment)
    out += [{'scene': i, 'show': b['say'], 'fr': b.get('say_fr')} for i, b in enumerate(s['beats'])]
    out += [{'scene': len(s['beats']), 'show': s['fact']['say'], 'fact': True},
            {'scene': 'end', 'show': END[s['series']]}, {'scene': 'end', 'show': SITE_LINE}]
    return out


def check(s, hook, queue, site='site'):
    """The script for one opening, or ValueError: every number spoken, on screen or in the caption is in what the script
    cites; the source and "not immigration advice" are spoken; the caption carries both; no worry words."""
    texts, _ = cited(s, queue, site)
    ok = mr.numbers(*texts)
    ss = sentences(s, hook)
    screen = [hook['big'], hook['line'], *(b['screen'] for b in s['beats']), s['fact']['screen']]
    for b in s['beats']:   # Pin's faces and poses in video/src/cast.tsx
        if b.get('mood', 'happy') not in MOODS or b.get('pose', 'point') not in POSES: raise ValueError(f"{s['id']}: unknown mood or pose {b}")
    mr.guard(ss + [{'show': x['fr']} for x in ss if x.get('fr')] + [{'show': plain(t)} for t in screen], ok, 'what the script cites')   # the French too
    mr.guard([{'show': caption(s)}], ok | mr.numbers(s['source']), 'what the script cites')   # the source line's page dates
    import playbook
    if playbook.worried(caption(s)): raise ValueError(f"{s['id']}: the caption has urgency words")
    return ss


def props(s, hook, tl, ss):
    """RelatableMoment's props: each beat's start (its scene's start) and its screen text, the useful line, the end."""
    n = len(s['beats'])
    return {'duration': tl['duration'], 'label': SERIES[s['series']]['label'], 'motif': s['motif'],
            'source': 'Source: IRCC · Not immigration advice', 'hook': {'big': hook['big'], 'line': hook['line']},
            'beats': [{'start': tl['pages'][i], 'screen': b['screen'], **{k: b[k] for k in ('mood', 'pose') if b.get(k)}} for i, b in enumerate(s['beats'])],
            'fact': {'start': tl['pages'][n], 'screen': s['fact']['screen'], 'source': s['source']},
            'end': tl['end'], 'captions': tl['captions'], 'endLines': [END[s['series']], mr.END_LINES[1], mr.AI_LINE], 'cast': {}, 'gag': {'mood': 'wow'}}   # Pin hosts the opening, wide-eyed


def video(s, queue, now, site='site'):
    """The Reel for the poster ({'video', 'ai_voice'}), or ValueError (the poster skips it; no card version)."""
    made = mr.reel(tag(s), SERIES[s['series']]['label'], s['hooks'], now, SERIES[s['series']]['mood'], 'RelatableMoment',
                   lambda hook: check(s, hook, queue, site), lambda hook: lambda tl, ss: props(s, hook, tl, ss), s)
    if not made: raise ValueError(f"{tag(s)}: the motion Reel wasn't made, so it is skipped this run (no card version).")
    return {'video': made, 'ai_voice': True}


def posts(site, posted, entries, now, text='message', when='created_time', platform='facebook', log=None):
    """plan()'s Reel for this run: at most one a day, at the midday slot, when motion Reels are on. Never raises."""
    try:
        if platform not in ('facebook', 'instagram', 'youtube') or not mr.enabled(): return []
        if not HOUR <= now.hour < HOUR + WINDOW: return []
        from facebook_post import local_time, REPEAT_DAYS, HOME
        prefixes = tuple(f"Video: {v['prefix']}" for v in SERIES.values())
        if any((ts := local_time(e, when)) and ts.date() == now.date() and (e.get(text) or '').startswith(prefixes) for e in entries): return []
        import playbook
        from policy_watch import held
        try: moment = playbook.moment(site, now)
        except Exception as e: print('Pool moments: moment unknown, nothing planned:', e); return []
        types, queue, log = playbook.load()['types'], json.loads(QUEUE.read_text()), log or {}
        cut = (now.date() - timedelta(days=REPEAT_DAYS)).isoformat()
        for s in scripts():
            t = tag(s)
            if moment in types[SERIES[s['series']]['type']]['paused_in'] or t in posted or log.get(t, '') > cut: continue
            try:
                for h in s['hooks']: check(s, h, queue, site)
                _, sources = cited(s, queue, site)
            except (KeyError, ValueError) as e:
                print(f"Pool moment '{s['id']}' waits: {e!r}"); continue
            if why := held(sources): print(f"Pool moment '{s['id']}' paused:", why); continue
            return [(t, caption(s), lambda s=s: video(s, queue, now, site), HOME + s['link'])]
        return []
    except Exception as e:   # the machine keeps posting everything else
        print('Pool moments skipped this run:', repr(e)); return []


def sample(sid, out, variant=None, site='site'):
    """Render one script to `out` (and its caption to .txt), for the owner to watch."""
    from datetime import datetime
    import music
    s = next(x for x in scripts() if x['id'] == sid)
    hook = s['hooks'][date.today().toordinal() % len(s['hooks']) if variant is None else variant]
    ss = check(s, hook, json.loads(QUEUE.read_text()), site)
    t = time.monotonic()
    ss, tl = mr.make('RelatableMoment', ss, lambda tl, ss: props(s, hook, tl, ss), music.mood_for(SERIES[s['series']]['mood'], s['id']), Path(out), t + mr.BUDGET)
    Path(out).with_suffix('.txt').write_text(f"{caption(s)}\n{mr.AI_LINE}\n")
    print(f'Rendered {out}: {tl["duration"]:.1f} s in {time.monotonic() - t:.0f} s ({datetime.now():%H:%M}).')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--id', required=True); ap.add_argument('--variant', type=int)
    ap.add_argument('--out', default='relatable.mp4'); ap.add_argument('--site', default='site')
    a = ap.parse_args(); sample(a.id, a.out, a.variant, a.site)
