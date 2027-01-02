#!/usr/bin/env python3
"""Motion Reels with voice and music (plan, Phase 5), on the stack Ian approved on 2026-12-28:
animation in Remotion (video/, free licence for a company of up to 3 people), rendered on GitHub's runners; the voice
made inside the runner with Kokoro (Apache-2.0 weights, voice af_bella; no outside AI); music made in code (music.py).

Templates (one Remotion composition each, video/src/): WeekForecast (the week's chances), RoundResult (a round's
cutoff with our forecast beside it) and GuideExplainer (a queue guide or quiz, slide by slide). All share the voice,
captions, music, A/B openings, cache and fallback below.

WeekForecast: the week's forecast as a ~30-second Reel. A hook on screen from the first frame ("Next round?" and the
likeliest round with its chance: opening B, Ian's pick on Dec 28, 2026, after watching A/B/C), then every kind of round with its chance and expected cutoff
(4 per page, numbers counting and bars filling), then the DrawSight end card. The voice reads a script made from the
same numbers; captions on screen follow it sentence by sentence (each sentence is voiced on its own, so its start
and end are exact). IRCC as the source and "not immigration advice" are spoken and on screen throughout, and the voice
is labelled as AI on screen and in the caption (Meta asks for a label on realistic-sounding AI audio).

Off unless MOTION_REELS=on (GitHub repository variable): Ian watches the first one before any posts. Whatever fails
(voice, music, render, the time budget), the caller posts today's silent card Reel instead, so posting never stops.
Usage: motion_reel.py [--kind week|round|guide] [--week this|next] [--round N] [--tag GUIDE_TAG] [--variant 0|1|2] [--out FILE.mp4]
       (renders one sample Reel and its caption text)
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, wave
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIDEO = ROOT / 'video'
LAYOUT = json.loads((VIDEO / 'src/layout.json').read_text())
FONTS = ROOT / 'site/assets/fonts'
VOICE_DIR = Path(os.environ.get('KOKORO_DIR', Path.home() / '.cache/drawsight-voice'))
VOICE, VOICE_SPEED = 'af_bella', 1.06  # Pin's voice, the owner's pick (Dec 30, A/B with af_heart); Apache-2.0 like the model. delivery.py sets each line's pace around it
MODEL_FILES = {'kokoro-v1.0.onnx': '7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5',
               'voices-v1.0.bin': 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'}
BUDGET = float(os.environ.get('MOTION_BUDGET', 480))   # seconds for voice + music + render; past it, the card Reel goes out
RUN_BUDGET = float(os.environ.get('MOTION_RUN_BUDGET', 600))   # all renders in one workflow run (every poster step), inside the job's 20 minutes
CACHE = Path(os.environ.get('MOTION_CACHE', Path(tempfile.gettempdir()) / 'drawsight-motion'))   # one render serves every platform in a run
VERSION = 11  # bump when the look or script changes, so cached renders are not reused
LOW = 0.15    # kinds of round under this chance are read out together (all still on screen)
MAX_SECONDS = 90   # Facebook Page reels: 3-90 s
LONGEST = 60   # the longest slot's length (owner, 2026-12-29: 35-60 s, a guide): longer Reels lose spoken headings, then speak a little quicker
BEAT = 3.0   # the longest a caption stays on screen
GAP, SCENE_GAP, LEAD, TAIL = 0.25, 0.45, 0.15, 1.5   # seconds of silence between sentences / scenes; before the voice; after it
SOURCE = 'IRCC rounds · Educational forecast · Not advice · Not affiliated with IRCC'   # owner, Jan 2: on screen the whole video
AI_LINE = 'Narration in this video is AI-generated.'   # the one AI-voice line: end card and caption, only on a voiced Reel (Meta: label realistic-sounding AI audio)
# The one ask each Reel ends on, said and on the end card (owner, 2026-12-29): forecasts and rounds ask for a follow,
# guides and stories point to the site. The end card also shows the site and our handles (HANDLES_LINE).
FOLLOW_LINE = 'Follow DrawSight for the result of every round.'
SITE_LINE = 'Check your own CRS score, free, at expressentrydrawsight.com.'
HANDLES_LINE = 'Instagram @drawsight · Telegram t.me/DrawSight · Facebook: DrawSight'
END_LINES = ['Source: IRCC rounds of invitations. DrawSight estimates, not guarantees.',
             'An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.', AI_LINE]


def enabled():
    return os.environ.get('MOTION_REELS', '').strip().lower() == 'on'


def pct(c):
    return f'{round(c * 100)}%'


SHORT = {'French-language proficiency': 'French', 'Healthcare and social services': 'Healthcare', 'Skilled military recruits': 'Military'}


def spoken_name(name):
    """A short name for the voice and captions; the screen lists every full name."""
    return SHORT.get(name, name.replace(' with Canadian work experience', ''))


def spoken_day(text):
    """'January 4, 2027' reads as 'January 4th' (the year is on screen)."""
    return re.sub(r'\b([A-Z][a-z]+) (\d{1,2}), \d{4}', lambda m: f"{m[1]} {m[2]}{'th' if 10 < int(m[2]) % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(int(m[2]) % 10, 'th')}", text)


def listed(names):
    return ', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else names[0]


# French (Canada) for the template lines, as IRCC's French pages name things: Entrée express, ronde, note SCG, note limite.
# Only the Facebook caption file and Instagram's French comment carry it (owner, 2026-12-29); a name with no French here gives no French line.
FR_NAME = {'French': 'Compétence en français', 'Healthcare': 'Santé et services sociaux', 'Military': 'Recrues militaires', 'Physicians': 'Médecins',
           'Senior managers': 'Cadres supérieurs', 'Researchers': 'Chercheurs', 'STEM': 'STIM', 'Trades': 'Métiers spécialisés',
           'Education': "Métiers de l'éducation", 'Transport': 'Métiers des transports', 'Canadian Experience Class': "Catégorie de l'expérience canadienne",
           'Provincial Nominee Program': 'Programme des candidats des provinces'}
FR_WHEN = {'next week': 'la semaine prochaine', 'this week': 'cette semaine'}
FR_FOLLOW = 'Suivez DrawSight pour le résultat de chaque ronde.'


def fr_pct(c): return f'{round(c * 100)} %'


def fr_list(names): return ', '.join(names[:-1]) + ' et ' + names[-1] if len(names) > 1 else names[0]


def fr_name(name):
    """The French for a spoken name, or None (then that line has no French)."""
    return FR_NAME.get(spoken_name(name)) or FR_NAME.get(name)


WEEK_OPENING = 1   # Ian watched A/B/C samples and chose B, the "Next round?" hook (Dec 28, 2026): the week Reel always opens with it


def hooks(top, week, when='next week'):
    """The 3 openings tested (A/B/C) for a week's forecast: what shows in the first second and the first thing the voice
    says. Only B (WEEK_OPENING) goes out now; A and C stay for --variant samples and the record of the test."""
    name, ch, cut = top['name'], pct(top['chance']), top['cutoff']
    fn, fch, fw = fr_name(top['name']), fr_pct(top['chance']), FR_WHEN.get(when)
    fr = lambda t: t if fn and fw else None
    out = [
        {'big': ch, 'line': f'chance of a {name} round', 'sub': week, 'chance': top['chance'],
         'say': f'A {ch} chance of a {name} round {when}. Expected cutoff: about {cut}.'},
        {'big': 'Next round?', 'line': f'Most likely: {name}, {ch}', 'sub': week, 'chance': top['chance'],
         'say': f'Which Express Entry round is most likely {when}? {name}, at {ch}. Expected cutoff: about {cut}.'},
        {'big': str(cut), 'line': f'expected cutoff if IRCC holds a {name} round', 'sub': f'{ch} chance · {week}', 'chance': None,
         'say': f'About {cut}: the expected cutoff if IRCC holds a {name} round {when}. The chance: {ch}.'},
    ]
    frs = [f"Une probabilité de {fch} d'une ronde {fn} {fw}. Note limite prévue : environ {cut}.",
           f"Quelle ronde Entrée express est la plus probable {fw}? {fn}, à {fch}. Note limite prévue : environ {cut}.",
           f"Environ {cut} : la note limite prévue si IRCC tient une ronde {fn} {fw}. La probabilité : {fch}."]
    return [{**h, 'say_fr': fr(f)} for h, f in zip(out, frs)]


def script(week, items, hook):
    """Sentences as {scene, show}: scene 'hook', a page number, or 'end'. Template text from the forecast's own numbers:
    the voice reads each chance (the likeliest with its cutoff); the screen shows every chance, cutoff and size.
    CLAUDE SLOT: scripted() swaps in Claude's page lines when saved (same scenes, same numbers); check() still guards them."""
    out = [{'scene': 'hook', 'show': hook['say'], 'fr': hook.get('say_fr')}]
    for p in range(0, len(items), 4):
        talk = [i for i in items[p:p + 4] if i is not items[0]]
        high = [i for i in talk if i['chance'] >= LOW]
        low = [i for i in talk if i['chance'] < LOW]
        line = ' '.join(f"{spoken_name(i['name'])}, {pct(i['chance'])}." for i in high)
        fr = ' '.join(f"{fr_name(i['name'])}, {fr_pct(i['chance'])}." for i in high)
        if low:
            under = max(5, -(-round(max(i['chance'] for i in low) * 100) // 5) * 5)   # the next multiple of 5 above the highest
            line += f" {listed([spoken_name(i['name']) for i in low])}: under {under}%{' each' if len(low) > 1 else ''}."
            fr += f" {fr_list([str(fr_name(i['name'])) for i in low])} : moins de {under} %{' chacune' if len(low) > 1 else ''}."
        ok = all(fr_name(i['name']) for i in talk)
        out.append({'scene': p // 4, 'show': line.strip() or 'Every kind of round is on screen.',
                    'fr': (fr.strip() or 'Chaque type de ronde est à l’écran.') if ok else None})
    out += [{'scene': 'end', 'show': 'Source: IRCC rounds. Estimates, not guarantees, and not immigration advice.',
             'fr': "Source : rondes d'IRCC. Des estimations, pas des garanties, et pas un conseil en immigration."},
            {'scene': 'end', 'show': FOLLOW_LINE, 'fr': FR_FOLLOW}]
    return out


SAID_AS_WORDS = {'STEM', 'IELTS', 'CELPIP'}   # short forms people say as a word; every other one is read letter by letter


def spelled(text):
    """Short forms read letter by letter: "IRCC" as "I R C C", never as a word (owner, 2026-12-29); likewise CRS, CEC,
    ECA, PNP, NOC, LMIA. Only the voice changes: the screen keeps "IRCC"."""
    return re.sub(r"\b[A-Z]{2,6}\b", lambda m: m[0] if m[0] in SAID_AS_WORDS else ' '.join(m[0]), text)


def say(text):
    """What the voice reads for a caption line: names said whole, dates as ordinals, the site's address as words,
    "604–811" as "604 to 811", "round #461" as "round 461", short forms letter by letter."""
    import delivery
    text = delivery.read_aloud(spoken_day(text))   # links, handles, dollars, NOC codes: content/… read-aloud list in delivery.py
    return spelled(re.sub(r'(\d)\s*[–-]\s*(\d)', r'\1 to \2', text).replace('#', ''))


def guard(sentences, ok, what):
    """Guards for any script (template now, Claude later): the source and the not-advice line are spoken, and every
    number spoken is one of `ok` (the data's own numbers)."""
    text = ' '.join(s['show'] for s in sentences)
    if 'IRCC' not in text or 'not immigration advice' not in text.lower(): raise ValueError('Script lacks the IRCC source or "not immigration advice".')
    bad = [n for n in re.findall(r'\d[\d,]*', text) if n.rstrip(',') not in ok]
    if bad: raise ValueError(f'Script has numbers not in {what}: {bad}')
    return sentences


def rewritable(s):
    """Page lines Claude may reword: not the opening, the end lines (source, not advice) or a quiz's answer line."""
    return isinstance(s['scene'], int) and not s.get('answer')


def page_lines(sentences):
    return [s['show'] for s in sentences if rewritable(s)]


def script_key(composition, sentences):
    """A template script's key: its composition and page lines, so saved lines only ever replace the same template text."""
    return composition + ':' + hashlib.sha256(json.dumps(page_lines(sentences), ensure_ascii=False).encode()).hexdigest()[:16]


def splice(sentences, lines):
    """`sentences` with their page lines replaced by `lines` (same count, one plain line each, not much longer than the
    template's, so the Reel stays inside its 90 s). Raises ValueError; the caller's number guard runs after it."""
    old = page_lines(sentences)
    if not isinstance(lines, list) or len(lines) != len(old): raise ValueError(f'needs exactly {len(old)} lines')
    new = [' '.join(x.split()) if isinstance(x, str) else '' for x in lines]
    for n, o in zip(new, old):
        if not n or len(n) > len(o) + 40: raise ValueError(f'line empty or too long: {n[:80]!r}')
        if re.search(r'https?:|www\.|\.com\b|[@#]', n): raise ValueError(f'no links, handles or hashtags: {n[:80]!r}')
    it = iter(new)
    return [{**s, 'show': next(it)} if rewritable(s) else s for s in sentences]


def scripted(composition, sentences, recheck, saved=None):
    """Claude's lines for this template script (machine state reel_scripts, written and checked by tools/claude_steps.py),
    if they still pass splice() and `recheck` (the Reel's own number guard); otherwise the template sentences."""
    try:
        if saved is None:
            import machine_state
            saved = (machine_state.state('reel_scripts') or {}) if machine_state.available() else {}
        got = saved.get(script_key(composition, sentences))
        return recheck(splice(sentences, got['lines'])) if got else sentences
    except Exception as e:   # anything at all: the template lines, already checked
        print(f"{composition}: Claude's lines not used ({type(e).__name__}: {str(e)[:200]}); template lines kept.")
        return sentences


def numbers(*texts):
    """Every number written in the texts, as written and without thousands commas."""
    found = {n.rstrip(',') for t in texts for n in re.findall(r'\d[\d,]*', str(t))}
    return found | {n.replace(',', '') for n in found}


def check(sentences, items, week):
    """The week's script: every number is one of the forecast's own (chances, cutoffs, ranges, sizes) or the week's date."""
    ok = {str(round(i['chance'] * 100)) for i in items} | {str(i[k]) for i in items for k in ('cutoff', 'low', 'high')} \
        | {f"{i['size']:,}" for i in items} | {str(i['size']) for i in items} | set(re.findall(r'\d+', week))
    ok |= {str(n) for n in range(5, 101, 5)}   # "under N%" bands
    return guard(sentences, ok, 'the forecast')


def chunks(text, start, end, words=6, fr=None):
    """A line's captions: its sentences, each cut into parts of up to `words` words (no one- or two-word tail),
    timed by their share of the line's letters."""
    parts = []
    for sent in re.split(r'(?<=[.?!])\s+', text.strip()):
        ws = sent.split()
        cut = [' '.join(ws[i:i + words]) for i in range(0, len(ws), words)]
        if len(cut) > 1 and len(cut[-1].split()) <= 2: cut[-2:] = [cut[-2] + ' ' + cut[-1]]
        parts += cut
    total = sum(len(p) for p in parts)
    while True:   # a new caption every 3 s at most: the owner's beat (2026-12-29: something changes every 2.5-3 s)
        slow = next((i for i, p in enumerate(parts) if (end - start) * len(p) / total > BEAT and len(p.split()) > 1), None)
        if slow is None: break
        ws = parts[slow].split(); parts[slow:slow + 1] = [' '.join(ws[:len(ws) // 2]), ' '.join(ws[len(ws) // 2:])]
        total = sum(len(p) for p in parts)
    t, out = start, []
    for p in parts:
        d = (end - start) * len(p) / total
        out.append({'start': round(t, 3), 'end': round(t + d, 3), 'text': p}); t += d
    if fr:   # the French line, cut into as many parts as the English, in order (each part's words in proportion)
        fw, n = fr.split(), len(out)
        cuts = [round(len(fw) * sum(len(o['text']) for o in out[:i]) / total) for i in range(n + 1)]
        for i, o in enumerate(out): o['fr'] = ' '.join(fw[cuts[i]:cuts[i + 1]])
    return out


LAST_SRT = LAST_SRT_FR = LAST_FR = None   # the last Reel reel() handed out: its English and French caption tracks (SRT) and its French summary, or None
FRENCH_FILE = ROOT / 'content/french.json'
FRENCH = json.loads(FRENCH_FILE.read_text())['lines'] if FRENCH_FILE.is_file() else {}   # English line -> native French, written once


def srt(captions):
    """SubRip text of a Reel's captions, for Facebook's caption track (Graph API /{video_id}/captions)."""
    ts = lambda t: f"{int(t // 3600):02}:{int(t % 3600 // 60):02}:{int(t % 60):02},{int(round(t % 1 * 1000)) % 1000:03}"
    return ''.join(f"{i}\n{ts(c['start'])} --> {ts(c['end'])}\n{c['text']}\n\n" for i, c in enumerate(captions, 1))


def timeline(sentences, durations):
    """Start and end of each sentence (seconds), the scene starts, the captions and the length, from voice durations."""
    t, prev = LEAD, None
    for s, d in zip(sentences, durations):
        if prev is not None: t += max(SCENE_GAP if s['scene'] != prev else GAP, s.get('pre', 0))   # delivery.py: a beat before a fact, a joke, the sign-off
        t += s.get('pause', 0)   # a quiz's time to guess before the answer
        s['start'], s['end'] = round(t, 3), round(t + d, 3); t += d; prev = s['scene']
    pages = sorted({s['scene'] for s in sentences if isinstance(s['scene'], int)})
    first = lambda scene: min(s['start'] for s in sentences if s['scene'] == scene)
    caps = [c for s in sentences for c in chunks(s['show'], s['start'], s['end'], fr=s.get('fr'))]
    return {'pages': {p: max(0.0, first(p) - 0.1) for p in pages}, 'end': max(0.0, first('end') - 0.1),
            'captions': caps, 'duration': round(t + TAIL, 3)}


def props(label, week, items, hook, tl):
    return {'duration': tl['duration'], 'label': label, 'week': week,
            'hook': {k: hook[k] for k in ('big', 'line', 'sub', 'chance')},
            'pages': [{'start': tl['pages'][p // 4], 'items': [{**i, 'pct': round(i['chance'] * 100)} for i in items[p:p + 4]]}
                      for p in range(0, len(items), 4)],   # pct: Python's rounding, as in the voice and every card
            'end': tl['end'], 'captions': tl['captions'], 'source': SOURCE, 'endLines': END_LINES}


# ---------- RoundResult: a round's cutoff, with our forecast beside it ----------

def round_name(name):
    """A spoken name for an IRCC round ("Researchers with Canadian Work Experience, 2026-Version 2" -> "Researchers")."""
    name = re.sub(r' (with Canadian work experience|occupations)$', '', re.sub(r',?\s*\d{4}-Version \d+$', '', name), flags=re.I)
    return next((v for k, v in SHORT.items() if k.lower() == name.lower()), name)   # IRCC's capitals vary ("French-Language")


def forecast_call(call, cutoff):
    """Our forecast for the round as the screen and the voice give it, or None when the machine made none."""
    if not call or call.get('forecast') is None: return None
    return {'value': round(call['forecast']), 'low': round(call['low']), 'high': round(call['high']),
            'miss': abs(round(call['forecast'] - cutoff)), 'inside': bool(call.get('in_range'))}


def round_hooks(r, when):
    """3 openings (A/B/C); each shows the cutoff as the big number from the first frame (the date is on screen)."""
    n, name, cut, size = r['n'], round_name(r['name']), r['cutoff'], f"{r['size']:,}"
    sub = f"{r['name']} · {size} invitations · {when}"
    fn, fsize = fr_name(name), f"{r['size']:,}".replace(',', ' ')
    fr = lambda t: t if fn else None
    return [{'big': str(cut), 'line': 'lowest score invited', 'sub': sub,
             'say': f"{cut}: the lowest score invited in IRCC's {name} round, with {size} invitations.",
             'say_fr': fr(f"{cut} : la note la plus basse invitée à la ronde {fn} d'IRCC, avec {fsize} invitations.")},
            {'big': str(cut), 'line': f'What score did round #{n} take?', 'sub': sub,
             'say': f"What score did IRCC's {name} round take? {cut}, with {size} invitations.",
             'say_fr': fr(f"Quelle note a été retenue à la ronde {fn} d'IRCC? {cut}, avec {fsize} invitations.")},
            {'big': str(cut), 'line': f'Round #{n} is in', 'sub': sub,
             'say': f"Round {n} is in: {name}, {size} invitations, lowest score invited {cut}.",
             'say_fr': fr(f"La ronde {n} est sortie : {fn}, {fsize} invitations, note la plus basse invitée {cut}.")}]


def round_script(r, fc, hook):
    """Sentences: the hook; our forecast and the miss, named plainly (scene 0); what's next (scene 1); the end.
    CLAUDE SLOT: scripted() swaps in Claude's page lines when saved (same scenes, same numbers); round_check() guards them."""
    out = [{'scene': 'hook', 'show': hook['say'], 'fr': hook.get('say_fr')}]
    if fc:
        off = 'Exactly on the cutoff' if fc['miss'] == 0 else f"{fc['miss']} point{'' if fc['miss'] == 1 else 's'} off"
        foff = 'Pile sur la note limite' if fc['miss'] == 0 else f"{fc['miss']} point{'' if fc['miss'] == 1 else 's'} d'écart"
        out += [{'scene': 0, 'show': f"Our forecast before the round: {fc['value']}, likely {fc['low']}–{fc['high']}.",
                 'fr': f"Notre prévision avant la ronde : {fc['value']}, probablement entre {fc['low']} et {fc['high']}."},
                {'scene': 0, 'show': f"{off}, {'inside' if fc['inside'] else 'outside'} our range.", 'verdict': True,
                 'fr': f"{foff}, {'dans' if fc['inside'] else 'en dehors de'} notre fourchette."}]
    else:
        out.append({'scene': 0, 'show': 'DrawSight made no forecast for this round.', 'fr': "DrawSight n'avait pas fait de prévision pour cette ronde."})
    out += [{'scene': 1, 'show': "What's next: updated chances for every kind of round, with this one included.",
             'fr': 'La suite : des probabilités à jour pour chaque type de ronde, en tenant compte de celle-ci.'},
            {'scene': 'end', 'show': 'Source: IRCC rounds of invitations. Estimates, not guarantees, and not immigration advice.',
             'fr': "Source : rondes d'invitations d'IRCC. Des estimations, pas des garanties, et pas un conseil en immigration."},
            {'scene': 'end', 'show': FOLLOW_LINE, 'fr': FR_FOLLOW}]
    return out


def round_check(sentences, r, fc, when):
    ok = numbers(r['n'], r['cutoff'], f"{r['size']:,}", r['name'], when, *((fc or {}).values()))
    return guard(sentences, ok, "IRCC's round and our forecast")


def round_props(r, fc, hook, when, tl, sentences):
    verdict = next((s['start'] for s in sentences if s.get('verdict')), None)
    return {'duration': tl['duration'], 'label': f"Express Entry round #{r['n']}", 'hook': {k: hook[k] for k in ('big', 'line', 'sub')},
            'name': r['name'], 'when': when, 'cutoff': r['cutoff'], 'size': r['size'], 'forecast': fc,
            'compare': tl['pages'][0], 'verdict': max(0.0, verdict - 0.1) if verdict else None, 'next': tl['pages'][1],
            'nextLine': 'Updated chances for every kind of round, with this one included', 'end': tl['end'],
            'captions': tl['captions'], 'source': SOURCE, 'endLines': END_LINES}


def round_reel(tag, r, call, when, now):
    """The motion Reel for a round's result (RoundResult), or None (then the card Reel)."""
    fc = forecast_call(call, r['cutoff'])
    return reel(tag, 'round result reel', round_hooks(r, when), now, 'round', 'RoundResult',
                lambda hook: scripted('RoundResult', round_check(round_script(r, fc, hook), r, fc, when), lambda ss: round_check(ss, r, fc, when)),
                lambda hook: lambda tl, ss: round_props(r, fc, hook, when, tl, ss), [r, fc, when])


# ---------- GuideExplainer: a queue guide, carousel or quiz, slide by slide ----------

QUIZ_PAUSE = 3.0   # seconds to guess, a countdown on screen, before the answer
LETTERS = 'ABCD'


def sentence(text):
    text = ' '.join(str(text).split())
    return text if text[-1:] in '.?!' else text + '.'


def unnumbered(title):
    """"2-3. Your test results" is read as "Your test results" (the slide's number is on screen)."""
    return re.sub(r'^\d+(-\d+)?\.\s*', '', title)


def cover_line(hook):
    return re.sub(r'\s*Swipe[^.]*\.?', '', hook or '').strip()   # no "swipe" in a video


WH = re.compile(r'(What|Why|How|Who|Which|When|Where)\b', re.I)


def lowered(text):
    return text[0].lower() + text[1:] if text[1:2].islower() else text   # "How many" -> "how many"; "IRCC's" stays


def question(title):
    """The title as a hook-style opening, in the spirit of the week Reel's "Next round?" (Ian's pick, Dec 28, 2026): a
    question or a number on screen and spoken first. Only the title's own words are rearranged; no fact or number is added.
    A title with neither and no question form ("Federal Skilled Trades: the basics") stays as written."""
    if title.startswith('Myth: '): return f'Myth or fact? {title[6].upper()}{title[7:]}'
    if '?' in title or re.search(r'\d', title): return title
    head, colon, clause = title.rpartition(': ')
    if WH.match(clause): return f"{head}: do you know {lowered(clause)}?" if colon else f'Do you know {lowered(clause)}?'
    return title


def guide_hooks(it):
    """The openings tested for a guide or quiz Reel (A/B, rotating by day; the one used is recorded with the post), each
    {title: the big line on screen from frame 0 and spoken first, cover: the line under it}. A guide: question first (the
    title as a question, its own opening line under it; one per written alternative line), then, where the opening line
    holds a number, number first (that line big, the title under it). A quiz: its question, then "Quick quiz: " and it."""
    lead = question(it['title'])
    if it.get('options'): return [{'title': lead, 'cover': ''}, {'title': f'Quick quiz: {lowered(lead)}', 'cover': ''}]
    lines = [cover_line(h) for h in [it.get('hook')] + list(it.get('hooks') or [])]
    return [{'title': lead, 'cover': c} for c in lines] + [{'title': lines[0], 'cover': it['title']} for _ in [0] if re.search(r'\d', lines[0])]


def guide_slides(it):
    """The item as slides: its carousel slides, or its points as one slide (a single-card guide)."""
    return it['slides'] if it.get('slides') else [{'title': it['title'], 'points': it['points']}]


CAST = json.loads((ROOT / 'content' / 'cast.json').read_text())   # Pin and the example people's looks (owner, 2026-12-29)
PEOPLE = {c['name']: c['id'] for c in json.loads((ROOT / 'content' / 'stories' / 'characters.json').read_text())['characters']}


def cast_for(it):
    """Who stands on the cover: always Pin; an example story's person beside Pin, tagged 'Example' in the drawing."""
    m = re.match(r'(?:Video: )?Example: (\w+),', it.get('tag', ''))
    pid = PEOPLE.get(m[1]) if m else None
    look = CAST['people'].get(pid) if pid else None
    return {'person': {'name': m[1], **{k: look[k] for k in ('skin', 'hair', 'shirt', 'style')}}} if look else {}


_LOG = {}   # what Pin has said lately (jokes, frames), kept in the machine's private state between runs when it can


def cast_log():
    if not _LOG:
        _LOG.update({'jokes': {}, 'frames': {}})
        try:
            import machine_state
            if machine_state.available(): _LOG.update(machine_state.state('cast_log') or {})
        except Exception as e:
            print('Cast log unavailable:', e)
    return _LOG


def remember(kind, key, value):
    log = cast_log(); log[kind][key] = value
    try:
        import machine_state
        if machine_state.available(): machine_state.state('cast_log', log)
    except Exception as e:
        print('Cast log not saved:', e)


def humour_ok(it, now, site=None):
    """Humour of any kind (a joke, a sign, a wink): never in other languages, quizzes, scam or money posts, nor in the 2 days
    after a round, when many people just missed a cutoff."""
    h = CAST['humour']
    if it.get('lang', 'en') != 'en' or it.get('options') or it.get('label') in h['no_jokes_for']['labels'] \
            or set(it.get('topics', [])) & set(h['no_jokes_for']['topics']):
        return False
    try:
        rounds = json.loads((Path(site or ROOT / 'site') / 'data' / 'rounds.json').read_text())
        return not any(0 <= (now.date() - datetime.fromisoformat(r['date']).date()).days <= 2 for r in rounds)
    except (OSError, ValueError, KeyError):
        return False   # can't tell whether a round just happened: no humour


def gag_for(it, now, site=None):
    """Pin's face on the cover and, where humour fits, a small sign Pin holds up (owner, 2026-12-29: humour isn't only jokes).
    Serious face on scam and money posts; no sign shown twice in a row."""
    if not humour_ok(it, now, site):
        serious = it.get('label') in CAST['humour']['no_jokes_for']['labels'] or set(it.get('topics', [])) & set(CAST['humour']['no_jokes_for']['topics'])
        return {'mood': 'serious' if serious else 'happy'}
    signs = CAST['humour']['beyond_jokes']['signs']
    last = cast_log()['frames'].get('sign')
    options = [x for x in signs if x['text'] != last] or signs
    pick = options[int(hashlib.sha256(f"{it['tag']}{now.date()}".encode()).hexdigest(), 16) % len(options)]
    remember('frames', 'sign', pick['text'])
    return {'mood': pick['mood'], 'sign': pick['text']}


def joke_for(it, now, site=None):
    """Pin's joke for a guide's opening, or None: never in other languages, never on scam or money posts, never in the 2 days
    after a round (people who just missed a cutoff). The topic's jokes first, then the rest, and none told in the last
    no_repeat_days (owner, 2026-12-29: variety, never the same joke twice)."""
    h = CAST['humour']
    if not humour_ok(it, now, site): return None
    told = cast_log()['jokes']
    fresh = lambda j: j['text'] not in told or (now.date() - datetime.fromisoformat(told[j['text']]).date()).days >= h['no_repeat_days']
    spin = int(hashlib.sha256(it['tag'].encode()).hexdigest(), 16)
    ranked = sorted(h['jokes'], key=lambda j: (j['topic'] not in it.get('topics', []), (spin + h['jokes'].index(j)) % len(h['jokes'])))
    pick = next((j for j in ranked if fresh(j)), None)
    if pick: remember('jokes', pick['text'], now.date().isoformat())
    return pick and pick['text']


def frames_for(it, now):
    """Pin's opener, turn and closer around the verified text: rotated so a post never opens, turns or closes like the one
    before it (owner, 2026-12-29: no mirror copies). Example stories open by introducing their person."""
    f, log = CAST['host_frames'], cast_log()['frames']
    spin = int(hashlib.sha256(f"{it['tag']}{now.date()}".encode()).hexdigest(), 16)
    out = {}
    for kind, pool in (('opener', [o['text'] for o in f['openers']]), ('turn', f['turns']), ('closer', f['closers'])):
        options = [x for x in pool if x != log.get(kind)] or pool
        out[kind] = options[spin % len(options)]; remember('frames', kind, out[kind])
    person = cast_for(it).get('person')
    if person: out['intro'] = f['example_intros'][spin % len(f['example_intros'])].format(name=person['name'])
    return out


def guide_script(it, hook, joke=None, frames=None):
    """Sentences from the item's own verified text: the cover (title and opening line), each slide's title and points
    (one sentence each, so each point slides in as the voice reaches it), or for a quiz the question and options, a pause,
    then the answer and why. CLAUDE SLOT: scripted() swaps in Claude's page lines when saved; guide_check() guards them."""
    if it.get('options'):
        out = [{'scene': 'hook', 'show': sentence(hook['title'])},
               {'scene': 'hook', 'show': ' '.join(f"{LETTERS[i]}: {sentence(o)}" for i, o in enumerate(it['options']))},
               {'scene': 0, 'show': f"The answer: {LETTERS[it['answer']]}, {sentence(it['options'][it['answer']])}", 'pause': QUIZ_PAUSE, 'answer': True}]
        out += [{'scene': 0, 'show': x} for x in re.split(r'(?<=[.?!])\s+', it['explanation'].strip()) if x]
    else:
        frames = frames or {}
        out = [{'scene': 'hook', 'show': sentence(t)} for t in (hook['title'], hook['cover']) if t]
        if it.get('label', '').startswith('Example'):   # said as well as shown
            out.append({'scene': 'hook', 'show': frames.get('intro') or 'This is an example, not a real person.'})
        if joke: out.append({'scene': 'hook', 'show': joke, 'joke': True})   # Pin's opening joke; the slides that follow are the verified text
        if frames.get('opener'): out.append({'scene': 'hook', 'show': frames['opener'], 'frame': True})
        for k, sl in enumerate(guide_slides(it) if it.get('slides') else [{'title': None, 'points': it['points']}]):
            if sl['title']: out.append({'scene': k, 'show': sentence(unnumbered(sl['title'])), 'title': True})
            for j, pt in enumerate(sl['points']):
                if pt[:1].islower() and out[-1].get('points'):   # "...your profile" + "and again when you apply...": one spoken sentence
                    out[-1] = {**out[-1], 'show': f"{out[-1]['show'][:-1]}, {sentence(pt)}", 'points': out[-1]['points'] + [j]}
                else:
                    out.append({'scene': k, 'show': sentence(pt), 'points': [j]})
        last = max((x['scene'] for x in out if isinstance(x['scene'], int)), default=None)
        if frames.get('turn') and last:   # a turn before the last slide (only when there is more than one)
            i = next(n for n, x in enumerate(out) if x['scene'] == last)
            out.insert(i, {'scene': last, 'show': frames['turn'], 'frame': True})
        if frames.get('closer') and last is not None: out.append({'scene': last, 'show': frames['closer'], 'frame': True})
    return out + [{'scene': 'end', 'show': "Source: IRCC's official pages. DrawSight guides are not immigration advice."},
                  {'scene': 'end', 'show': SITE_LINE}]


def guide_check(sentences, it):
    ok = numbers(it['title'], it.get('hook'), *(it.get('hooks') or []), *it.get('points', []), *it.get('options', []), it.get('explanation', ''),
                 *(x for sl in it.get('slides', []) for x in [sl['title'], *sl['points']]), it['checked'])
    return guard(sentences, ok, "the guide's verified text")


def guide_props(it, hook, tl, sentences):
    at = lambda s: max(0.0, s['start'] - 0.15)
    base = {'duration': tl['duration'], 'label': it['label'].replace(' video', ''), 'title': hook['title'], 'cover': hook['cover'],
            'end': tl['end'], 'captions': tl['captions'], 'source': f"IRCC, checked {it['checked']} · Not advice · Not affiliated with IRCC",
            'endLines': [f"Source: IRCC's official pages, checked {it['checked']}.", END_LINES[1], END_LINES[2]], 'cast': cast_for(it)}
    if it.get('options'):
        ans = next(s for s in sentences if s.get('answer'))
        return {**base, 'quiz': {'options': it['options'], 'answer': it['answer'], 'explanation': it['explanation'],
                                 'pause': round(ans['start'] - QUIZ_PAUSE, 3), 'reveal': at(ans)}, 'slides': []}
    slides = guide_slides(it) if it.get('slides') else [{'title': '', 'points': it['points']}]
    return {**base, 'quiz': None, 'slides': [
        {'start': tl['pages'][k], 'title': sl['title'] if it.get('slides') else '',
         'points': [{'text': pt, 'at': at(next(s for s in sentences if s['scene'] == k and j in s.get('points', ())))} for j, pt in enumerate(sl['points'])]}
        for k, sl in enumerate(slides)]}


def guide_reel(it, now):
    """The motion Reel for a queue guide or quiz (GuideExplainer), or None (then the card Reel). Numbers in the item
    are already the latest forecast's (with_forecast fills them before this runs)."""
    gag = gag_for(it, now)
    return reel(it['tag'], it['label'], guide_hooks(it), now, 'guide', 'GuideExplainer',
                lambda hook: scripted('GuideExplainer', guide_check(guide_script(it, hook, joke_for(it, now), frames_for(it, now)), it), lambda ss: guide_check(ss, it)),
                lambda hook: lambda tl, ss: {**guide_props(it, hook, tl, ss), 'gag': gag},
                {k: it.get(k) for k in ('tag', 'label', 'title', 'hook', 'hooks', 'points', 'slides', 'options', 'answer', 'explanation', 'checked')})


# ---------- making it ----------

def voice_files():
    """The Kokoro model and voices, downloaded by the workflow (cached) and checked here against known checksums."""
    for name, want in MODEL_FILES.items():
        p = VOICE_DIR / name
        if not p.is_file(): raise RuntimeError(f'Voice model missing: {p}')
        h = hashlib.sha256()
        with open(p, 'rb') as f:
            for block in iter(lambda: f.read(1 << 20), b''): h.update(block)
        if h.hexdigest() != want: raise RuntimeError(f'Voice model checksum mismatch: {name}')
    return [str(VOICE_DIR / n) for n in MODEL_FILES]


def synthesize(sentences, out_wav, tight=False):
    """Each line voiced as delivery.py says it should be (owner, 2026-12-29: human, with pauses, talking to what it says):
    its intent sets the pace, the pause before it and the voice's colour, and long lines are said in phrases with short
    breaths. `tight` quickens it a little when a Reel would run past MAX_SECONDS. One mono WAV; returns durations."""
    import numpy as np
    from kokoro_onnx import Kokoro
    import delivery
    tts = Kokoro(*voice_files())
    warn = sum(bool(delivery.WARN.search(s['show'])) for s in sentences if s['scene'] != 'end') >= 2   # a scam or safety Reel: calm all through
    styles, clips, sr = {}, [], 24000
    for s in sentences:
        how = delivery.intent(s, warn)
        speed, pre, blend = delivery.STYLE[how]
        if 'voice' in s: blend = {s['voice']: 1.0}   # a cast member speaks in their own voice
        key = tuple(sorted(blend.items()))
        if key not in styles: styles[key] = sum(w * tts.get_voice_style(v) for v, w in blend.items())
        s['how'], s['pre'] = how, pre * (0.5 if tight else 1)
        parts = []
        for text, pause in delivery.phrases(s.get('spoken', s['show']), how):
            audio, sr = tts.create(say(text), voice=styles[key], speed=speed * VOICE_SPEED * (1.12 if tight else 1), lang='en-us')
            audio = np.asarray(audio, dtype='float32')
            loud = np.flatnonzero(np.abs(audio) > 0.01)   # Kokoro pads each piece with silence; the pauses are ours
            pad = int(0.04 * sr)
            parts += [np.zeros(int(pause * (0.5 if tight else 1) * sr), dtype='float32'), audio[max(0, loud[0] - pad):loud[-1] + pad] if loud.size else audio]
        clips.append(np.concatenate(parts[1:] if parts and not parts[0].size else parts))
    durations = [len(c) / sr for c in clips]
    placed = [dict(s) for s in sentences]
    tl = timeline(placed, durations)
    track = np.zeros(int(tl['duration'] * sr) + sr, dtype='float32')
    for s, c in zip(placed, clips):
        i = int(round(s['start'] * sr)); track[i:i + len(c)] = c
    track = track[:int(tl['duration'] * sr)]
    with wave.open(str(out_wav), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(track, -1, 1) * 32767).astype('<i2').tobytes())
    return durations


def run(args, deadline, what):
    left = deadline - time.monotonic()
    if left <= 5: raise TimeoutError(f'No time left for {what}.')
    try:
        subprocess.run(args, check=True, timeout=left, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f'{what} failed: {(e.stderr or e.stdout or "")[-600:]}') from None


def mix(voice_wav, music_wav, duration, out_wav, deadline):
    """Voice over music: the music sits ~14 LU under the voice and ducks further while it speaks (sidechain), then the whole is set to -14 LUFS, true peak -2 dB (the AAC encode adds a few tenths; the posted file stays under -1.5)."""
    if music_wav:
        graph = ('[0:a]aresample=48000,pan=stereo|c0=c0|c1=c0,asplit=2[v1][v2];[1:a]volume=0.12[m];'
                 '[m][v1]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=400[md];'
                 '[md][v2]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-2:LRA=11,aresample=48000[a]')
        args = ['-i', str(voice_wav), '-i', str(music_wav), '-filter_complex', graph]
    else:
        args = ['-i', str(voice_wav), '-filter_complex', '[0:a]pan=stereo|c0=c0|c1=c0,loudnorm=I=-14:TP=-2:LRA=11,aresample=48000[a]']
    run(['ffmpeg', '-y', '-loglevel', 'error', *args, '-map', '[a]', '-t', f'{duration:.3f}', '-ar', '48000', '-ac', '2', str(out_wav)], deadline, 'Audio mix')


def render(composition, p, out_mp4, deadline):
    """Remotion draws the frames (silent); the voice and music are added afterwards with ffmpeg."""
    tmp = Path(out_mp4).with_suffix('.props.json'); tmp.write_text(json.dumps(p))
    args = ['npx', '--no-install', 'remotion', 'render', 'src/index.ts', composition, str(out_mp4), f'--props={tmp}',
            f'--public-dir={FONTS}', '--muted', '--crf=16', '--x264-preset=veryfast', '--log=error']   # an intermediate: encode() makes the final file
    if os.environ.get('MOTION_BROWSER'): args.append(f"--browser-executable={os.environ['MOTION_BROWSER']}")
    left = deadline - time.monotonic()
    if left <= 5: raise TimeoutError('No time left for the render.')
    try:
        subprocess.run(args, cwd=VIDEO, check=True, timeout=left, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f'Remotion render failed: {(e.stderr or e.stdout or "")[-600:]}') from None


def encode(video, audio, duration, out, deadline):
    """Meta's Reel specs (same as reels.py): H.264 high 4:2:0, 30 fps, closed GOP of 2 s, AAC stereo 48 kHz 128 kbps, moov first."""
    run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(video), '-i', str(audio), '-map', '0:v', '-map', '1:a',
         '-c:v', 'libx264', '-preset', 'medium', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-r', '30', '-g', '60', '-keyint_min', '60',
         '-sc_threshold', '0', '-b:v', '6M', '-maxrate', '8M', '-bufsize', '10M', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-ac', '2',
         '-t', f'{duration:.3f}', '-movflags', '+faststart', str(out)], deadline, 'Final encode')


def make(composition, sentences, build, mood, out, deadline):
    """Render one Reel to `out`: `sentences` (already checked) voiced, `build(timeline, sentences)` gives the
    composition's props. Raises on any failure (the caller falls back). Prints the time each step took."""
    took, mark = [], time.monotonic()
    def step(name):
        nonlocal mark
        took.append(f'{name} {time.monotonic() - mark:.0f} s'); mark = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        import delivery
        sentences = [{**s, 'fr': s.get('fr') or FRENCH.get(s['show']), 'show': delivery.for_the_ear(s['show'])} for s in sentences]   # said as people say it; the French caption file where we have it
        if composition == 'GuideExplainer': delivery.full_name_first(sentences)   # IRCC's full name the first time in guides and safety Reels
        long = lambda d: timeline([dict(s) for s in sentences], d)['duration'] > MAX_SECONDS
        durations = synthesize(sentences, tmp / 'voice.wav')
        if timeline([dict(s) for s in sentences], durations)['duration'] > LONGEST and any(s.get('title') for s in sentences):
            sentences = [s for s in sentences if not s.get('title')]   # past the longest slot's 60 s: slide headings stay on screen, unsaid; every point is still said
            durations = synthesize(sentences, tmp / 'voice.wav')
        if long(durations) or timeline([dict(s) for s in sentences], durations)['duration'] > LONGEST:
            durations = synthesize(sentences, tmp / 'voice.wav', tight=True)   # a little quicker, shorter pauses
        if long(durations):   # still too long: Pin's framing lines and joke step aside; the verified text always stays
            sentences = [s for s in sentences if not (s.get('frame') or s.get('joke'))]
            durations = synthesize(sentences, tmp / 'voice.wav', tight=True)
        step('voice')
        tl = timeline(sentences, durations)
        if not 3 <= tl['duration'] <= MAX_SECONDS: raise ValueError(f"Reel would last {tl['duration']:.1f} s; DrawSight Reels last 3-{MAX_SECONDS} s.")
        music = None
        if mood:
            import music as m
            m.save(m.track(mood, tl['duration']), tmp / 'music.wav'); music = tmp / 'music.wav'
        mix(tmp / 'voice.wav', music, tl['duration'], tmp / 'mix.wav', deadline); step('music and mix')
        Path(out).with_suffix('.srt').write_text(srt(tl['captions']))   # Facebook's caption tracks (the poster uploads them)
        if all(x.get('fr') for x in sentences): Path(out).with_suffix('.fr.srt').write_text(srt([{**c, 'text': c.get('fr') or ''} for c in tl['captions'] if c.get('fr')]))
        if all(x.get('fr') for x in sentences if x['scene'] != 'end') and (end := [x['fr'] for x in sentences if x['scene'] == 'end' and x.get('fr')]):
            Path(out).with_suffix('.fr.txt').write_text('En français : ' + ' '.join([x['fr'] for x in sentences if x['scene'] != 'end'] + end[:1]))   # Instagram's French first comment
        tl['captions'] = [{k: v for k, v in c.items() if k != 'fr'} for c in tl['captions']]   # owner, 2026-12-29: one English line on screen; French only as Facebook's caption file
        render(composition, build(tl, sentences), tmp / 'frames.mp4', deadline); step('frames')
        encode(tmp / 'frames.mp4', tmp / 'mix.wav', tl['duration'], out, deadline); step('encode')
    print(f"{composition}: {tl['duration']:.1f} s long; {', '.join(took)}.")
    return sentences, tl


def caption_text(tag, sentences):
    """A caption from the spoken script (for the sample): the same numbers, the source, the not-advice line and the AI-voice label."""
    body = [s['show'] for s in sentences if s['scene'] != 'end']
    return '\n'.join([tag, *body, "Every category and your score's chances are in the first comment.",
                      "Chances are DrawSight estimates from the timing of IRCC's past rounds; IRCC does not announce round dates. "
                      'An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.', AI_LINE])


def spent(add=0.0):
    """Seconds spent rendering in this workflow run, across the poster steps (Facebook, Instagram, YouTube are separate processes)."""
    f = CACHE / f"spent-{os.environ.get('GITHUB_RUN_ID', 'local')}"
    total = (float(f.read_text()) if f.is_file() else 0.0) + add
    if add: f.write_text(f'{total:.1f}')
    return total


def reel(tag, series, options, now, kind, composition, sentences_for, build, key_data, fixed=None):
    """MP4 bytes of a motion Reel, or None (then the caller posts the card Reel). The opening (one of `options`) rotates
    by day, or is always `fixed`, and is recorded with the post; one render serves every platform in the run (cache by content); renders stop
    once the run's budget is used. `sentences_for(opening)` gives the checked script, `build(opening)` the props maker."""
    if not enabled() or not options: return None
    import variants, music
    i, opening = variants.pick(tag, series, options, now, fixed)
    mood = music.mood_for(kind, tag)
    key = hashlib.sha256(json.dumps([VERSION, composition, key_data, i, mood, VOICE], sort_keys=True, default=str).encode()).hexdigest()[:16]
    global LAST_SRT, LAST_SRT_FR, LAST_FR
    out = CACHE / f'{key}.mp4'
    LAST_SRT = out.with_suffix('.srt').read_text() if out.with_suffix('.srt').is_file() else None
    LAST_SRT_FR = out.with_suffix('.fr.srt').read_text() if out.with_suffix('.fr.srt').is_file() else None
    LAST_FR = out.with_suffix('.fr.txt').read_text() if out.with_suffix('.fr.txt').is_file() else None
    if out.is_file(): return out.read_bytes()
    start = time.monotonic()
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        left = min(BUDGET, RUN_BUDGET - spent())
        if left < 60: raise TimeoutError(f'This run has used its {RUN_BUDGET:.0f} s for motion Reels.')
        if not shutil.which('npx'): raise RuntimeError('Node (npx) is not installed.')
        make(composition, sentences_for(opening), build(opening), mood, out.with_suffix('.part.mp4'), start + left)
        out.with_suffix('.part.mp4').rename(out)
        for ext in ('.srt', '.fr.srt', '.fr.txt'):
            if out.with_suffix('.part' + ext).is_file(): out.with_suffix('.part' + ext).rename(out.with_suffix(ext))
        LAST_SRT, LAST_SRT_FR, LAST_FR = ((out.with_suffix(e).read_text() if out.with_suffix(e).is_file() else None) for e in ('.srt', '.fr.srt', '.fr.txt'))
        print(f'Motion Reel ({composition}) rendered in {time.monotonic() - start:.0f} s (opening {chr(65 + i)}, music {mood or "off"}).')
        return out.read_bytes()
    except Exception as e:   # anything at all: the silent card Reel goes out instead
        print(f'Motion Reel ({composition}) not made ({type(e).__name__}: {str(e)[:300]}); posting the card Reel instead.')
        return None
    finally:
        spent(time.monotonic() - start)


def week_reel(tag, label, week, items, kind, now):
    """The motion Reel for a week's forecast (WeekForecast), or None."""
    if not items: return None
    return reel(tag, 'week forecast reel', hooks(items[0], week, kind.replace('_', ' ')), now, kind, 'WeekForecast',
                lambda hook: scripted('WeekForecast', check(script(week, items, hook), items, week), lambda ss: check(ss, items, week)),
                lambda hook: lambda tl, ss: props(label, week, items, hook, tl), [label, week, items], fixed=WEEK_OPENING)


def sample(kind, out, variant=None, site='site', week_of='next', round_n=None, tag=None):
    """Render one sample Reel from the site's data or the queue (for Ian to watch before the switch goes on)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facebook_post import day, week_items, with_forecast, round_post, QUEUE_FILE
    import music
    pick = lambda opts: opts[datetime.now().date().toordinal() % len(opts) if variant is None else variant]
    if kind == 'week':
        wk = json.load(open(f'{site}/data/week.json')).get(f'{week_of}_week') or {}
        items = week_items(wk, 'p_now' if week_of == 'this' else 'p_before_week')
        if not items or not wk.get('monday'): raise SystemExit('No forecast for that week.')
        week = f"Week of {day(wk['monday'])}"
        label = 'This week in Express Entry' if week_of == 'this' else 'Next week in Express Entry'
        hook = hooks(items[0], week, f'{week_of} week')[WEEK_OPENING if variant is None else variant]
        ss, comp, build = check(script(week, items, hook), items, week), 'WeekForecast', lambda tl, ss: props(label, week, items, hook, tl)
        mood = music.mood_for('this_week' if week_of == 'this' else 'next_week')
        caption = lambda ss: caption_text(f'Video: Express Entry chances, {week[0].lower() + week[1:]}', ss)
    elif kind == 'round':
        rounds = json.load(open(f'{site}/data/rounds.json'))
        r = next(x for x in rounds if x['n'] == round_n) if round_n else max(rounds, key=lambda x: x['n'])
        call = {c['round']: c for c in json.load(open(f'{site}/data/scorecard.json')).get('live', [])}.get(r['n'])
        fc, when = forecast_call(call, r['cutoff']), day(r['date'])
        hook = pick(round_hooks(r, when))
        ss, comp, build = round_check(round_script(r, fc, hook), r, fc, when), 'RoundResult', lambda tl, ss: round_props(r, fc, hook, when, tl, ss)
        mood, caption = music.mood_for('round'), lambda ss: f"Video: {round_post(r, call)}\n{AI_LINE}"
    else:
        week = json.load(open(f'{site}/data/week.json'))
        it = next(q for q in json.load(open(QUEUE_FILE)) if (q['tag'] == tag if tag else q.get('slides')))
        it = with_forecast(it, week)
        if it is None: raise SystemExit("That guide quotes a forecast that isn't there yet.")
        hook = pick(guide_hooks(it))
        ss, comp, build = guide_check(guide_script(it, hook, joke_for(it, datetime.now(), site), frames_for(it, datetime.now())), it), 'GuideExplainer', lambda tl, ss: guide_props(it, hook, tl, ss)
        mood, caption = music.mood_for('guide'), lambda ss: f"Video: {it['caption']}\n{AI_LINE}"
    t = time.monotonic()
    ss, tl = make(comp, ss, build, mood, Path(out), t + BUDGET)
    print(f'Rendered {out}: {tl["duration"]:.1f} s, music {mood}, in {time.monotonic() - t:.0f} s.')
    Path(out).with_suffix('.txt').write_text(caption(ss) + '\n')  # the caption the machine posts with it


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--kind', choices=('week', 'round', 'guide'), default='week')
    ap.add_argument('--week', choices=('this', 'next'), default='next'); ap.add_argument('--round', type=int); ap.add_argument('--tag')
    ap.add_argument('--variant', type=int); ap.add_argument('--out', default='motion-reel.mp4'); ap.add_argument('--site', default='site')
    a = ap.parse_args()
    sample(a.kind, a.out, a.variant, a.site, a.week, a.round, a.tag)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
