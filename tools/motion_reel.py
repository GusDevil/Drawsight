#!/usr/bin/env python3
"""Motion Reels with voice and music (plan, Phase 5), on the stack Ian approved on 2026-12-28:
animation in Remotion (video/, free licence for a company of up to 3 people), rendered on GitHub's runners; the voice
made inside the runner with Kokoro (Apache-2.0 weights, voice af_heart; no outside AI); music made in code (music.py).

First template: the week's forecast as a ~30-second Reel. A hook on screen from the first frame (the likeliest round
and its chance; 3 openings rotate for the A/B test), then every kind of round with its chance and expected cutoff
(4 per page, numbers counting and bars filling), then the DrawSight end card. The voice reads a script made from the
same numbers; captions on screen follow it sentence by sentence (each sentence is voiced on its own, so its start
and end are exact). IRCC as the source and "not immigration advice" are spoken and on screen throughout, and the voice
is labelled as AI on screen and in the caption (Meta asks for a label on realistic-sounding AI audio).

Off unless MOTION_REELS=on (GitHub repository variable): Ian watches the first one before any posts. Whatever fails
(voice, music, render, the time budget), the caller posts today's silent card Reel instead, so posting never stops.
Usage: motion_reel.py [--week this|next] [--variant 0|1|2] [--out FILE.mp4]   (renders one Reel and its caption text)
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, wave
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIDEO = ROOT / 'video'
LAYOUT = json.loads((VIDEO / 'src/layout.json').read_text())
FONTS = ROOT / 'site/assets/fonts'
VOICE_DIR = Path(os.environ.get('KOKORO_DIR', Path.home() / '.cache/drawsight-voice'))
VOICE, VOICE_SPEED = 'af_heart', 1.15  # Kokoro's best-graded voice (A in VOICES.md); Apache-2.0 like the model
MODEL_FILES = {'kokoro-v1.0.onnx': '7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5',
               'voices-v1.0.bin': 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'}
BUDGET = float(os.environ.get('MOTION_BUDGET', 480))   # seconds for voice + music + render; past it, the card Reel goes out
CACHE = Path(os.environ.get('MOTION_CACHE', Path(tempfile.gettempdir()) / 'drawsight-motion'))   # one render serves every platform in a run
VERSION = 1   # bump when the look or script changes, so cached renders are not reused
LOW = 0.15    # kinds of round under this chance are read out together (all still on screen)
GAP, SCENE_GAP, LEAD, TAIL = 0.25, 0.45, 0.15, 1.5   # seconds of silence between sentences / scenes; before the voice; after it
SOURCE = 'Source: IRCC rounds of invitations · Not immigration advice'
END_LINES = ['Source: IRCC rounds of invitations. DrawSight estimates, not guarantees.',
             'Not IRCC, not the Government of Canada, and not immigration advice.', 'Voice: AI-generated.']
AI_LINE = 'The voice in this video is AI-generated.'   # for captions (Meta: label realistic-sounding AI audio)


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


def hooks(top, week, when='next week'):
    """The 3 openings (A/B/C) for a week's forecast: what shows in the first second and the first thing the voice says."""
    name, ch, cut = top['name'], pct(top['chance']), top['cutoff']
    return [
        {'big': ch, 'line': f'chance of a {name} round', 'sub': week, 'chance': top['chance'],
         'say': f'A {ch} chance of a {name} round {when}. Expected cutoff: about {cut}.'},
        {'big': 'Next round?', 'line': f'Most likely: {name}, {ch}', 'sub': week, 'chance': top['chance'],
         'say': f'Which Express Entry round is most likely {when}? {name}, at {ch}. Expected cutoff: about {cut}.'},
        {'big': str(cut), 'line': f'expected cutoff if IRCC holds a {name} round', 'sub': f'{ch} chance · {week}', 'chance': None,
         'say': f'About {cut}: the expected cutoff if IRCC holds a {name} round {when}. The chance: {ch}.'},
    ]


def script(week, items, hook):
    """Sentences as {scene, show}: scene 'hook', a page number, or 'end'. Template text from the forecast's own numbers:
    the voice reads each chance (the likeliest with its cutoff); the screen shows every chance, cutoff and size.
    CLAUDE SLOT: Claude will write `show` lines here later (same scenes, same numbers); check() still guards what it writes."""
    out = [{'scene': 'hook', 'show': hook['say']}]
    for p in range(0, len(items), 4):
        talk = [i for i in items[p:p + 4] if i is not items[0]]
        high = [i for i in talk if i['chance'] >= LOW]
        low = [i for i in talk if i['chance'] < LOW]
        line = ' '.join(f"{spoken_name(i['name'])}, {pct(i['chance'])}." for i in high)
        if low:
            under = max(5, -(-round(max(i['chance'] for i in low) * 100) // 5) * 5)   # the next multiple of 5 above the highest
            line += f" {listed([spoken_name(i['name']) for i in low])}: under {under}%{' each' if len(low) > 1 else ''}."
        out.append({'scene': p // 4, 'show': line.strip() or 'Every kind of round is on screen.'})
    out += [{'scene': 'end', 'show': 'Source: IRCC rounds. Estimates, not guarantees, and not immigration advice.'},
            {'scene': 'end', 'show': 'Every category: expressentrydrawsight.com.'}]
    return out


def say(text):
    """What the voice reads for a caption line: names said whole, dates as ordinals, the site's address as words."""
    text = spoken_day(text).replace('expressentrydrawsight.com', 'Express Entry DrawSight dot com')
    return text


def check(sentences, items, week):
    """Guards for any script (template now, Claude later): the source and the not-advice line are spoken, and every
    number spoken is one of the forecast's own (chances, cutoffs, ranges, sizes) or the week's date."""
    text = ' '.join(s['show'] for s in sentences)
    if 'IRCC' not in text or 'not immigration advice' not in text: raise ValueError('Script lacks the IRCC source or "not immigration advice".')
    ok = {str(round(i['chance'] * 100)) for i in items} | {str(i[k]) for i in items for k in ('cutoff', 'low', 'high')} \
        | {f"{i['size']:,}" for i in items} | {str(i['size']) for i in items} | set(re.findall(r'\d+', week))
    ok |= {str(n) for n in range(5, 101, 5)}   # "under N%" bands
    bad = [n for n in re.findall(r'\d[\d,]*', text) if n.rstrip(',') not in ok]
    if bad: raise ValueError(f'Script has numbers not in the forecast: {bad}')
    return sentences


def chunks(text, start, end, words=6):
    """A line's captions: its sentences, each cut into parts of up to `words` words (no one- or two-word tail),
    timed by their share of the line's letters."""
    parts = []
    for sent in re.split(r'(?<=[.?!])\s+', text.strip()):
        ws = sent.split()
        cut = [' '.join(ws[i:i + words]) for i in range(0, len(ws), words)]
        if len(cut) > 1 and len(cut[-1].split()) <= 2: cut[-2:] = [cut[-2] + ' ' + cut[-1]]
        parts += cut
    total, t, out = sum(len(p) for p in parts), start, []
    for p in parts:
        d = (end - start) * len(p) / total
        out.append({'start': round(t, 3), 'end': round(t + d, 3), 'text': p}); t += d
    return out


def timeline(sentences, durations):
    """Start and end of each sentence (seconds), the scene starts, the captions and the length, from voice durations."""
    t, prev = LEAD, None
    for s, d in zip(sentences, durations):
        if prev is not None: t += SCENE_GAP if s['scene'] != prev else GAP
        s['start'], s['end'] = round(t, 3), round(t + d, 3); t += d; prev = s['scene']
    pages = sorted({s['scene'] for s in sentences if isinstance(s['scene'], int)})
    first = lambda scene: min(s['start'] for s in sentences if s['scene'] == scene)
    caps = [c for s in sentences for c in chunks(s['show'], s['start'], s['end'])]
    return {'pages': {p: max(0.0, first(p) - 0.1) for p in pages}, 'end': max(0.0, first('end') - 0.1),
            'captions': caps, 'duration': round(t + TAIL, 3)}


def props(label, week, items, hook, tl):
    return {'duration': tl['duration'], 'label': label, 'week': week,
            'hook': {k: hook[k] for k in ('big', 'line', 'sub', 'chance')},
            'pages': [{'start': tl['pages'][p // 4], 'items': [{**i, 'pct': round(i['chance'] * 100)} for i in items[p:p + 4]]}
                      for p in range(0, len(items), 4)],   # pct: Python's rounding, as in the voice and every card
            'end': tl['end'], 'captions': tl['captions'], 'source': SOURCE, 'endLines': END_LINES}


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


def synthesize(sentences, out_wav):
    """Each sentence voiced on its own (exact caption timing); one mono WAV with the timeline's silences. Returns durations."""
    import numpy as np
    from kokoro_onnx import Kokoro
    tts = Kokoro(*voice_files())
    clips = []
    for s in sentences:
        audio, sr = tts.create(say(s['show']), voice=VOICE, speed=VOICE_SPEED, lang='en-us')
        audio = np.asarray(audio, dtype='float32')
        loud = np.flatnonzero(np.abs(audio) > 0.01)   # Kokoro pads each line with silence; the timeline sets the gaps
        pad = int(0.04 * sr)
        clips.append(audio[max(0, loud[0] - pad):loud[-1] + pad] if loud.size else audio)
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
    """Voice over music: the music sits ~14 LU under the voice and ducks further while it speaks (sidechain), then the whole is set to -14 LUFS, peaks under -1.5 dB."""
    if music_wav:
        graph = ('[0:a]aresample=48000,pan=stereo|c0=c0|c1=c0,asplit=2[v1][v2];[1:a]volume=0.12[m];'
                 '[m][v1]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=400[md];'
                 '[md][v2]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]')
        args = ['-i', str(voice_wav), '-i', str(music_wav), '-filter_complex', graph]
    else:
        args = ['-i', str(voice_wav), '-filter_complex', '[0:a]pan=stereo|c0=c0|c1=c0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]']
    run(['ffmpeg', '-y', '-loglevel', 'error', *args, '-map', '[a]', '-t', f'{duration:.3f}', '-ar', '48000', '-ac', '2', str(out_wav)], deadline, 'Audio mix')


def render(p, out_mp4, deadline):
    """Remotion draws the frames (silent); the voice and music are added afterwards with ffmpeg."""
    tmp = Path(out_mp4).with_suffix('.props.json'); tmp.write_text(json.dumps(p))
    args = ['npx', '--no-install', 'remotion', 'render', 'src/index.ts', 'WeekForecast', str(out_mp4), f'--props={tmp}',
            f'--public-dir={FONTS}', '--muted', '--crf=16', '--log=error']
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


def make(label, week, items, hook, mood, out, deadline):
    """Render one Reel to `out`. Raises on any failure (the caller falls back)."""
    sentences = check(script(week, items, hook), items, week)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        durations = synthesize(sentences, tmp / 'voice.wav')
        tl = timeline(sentences, durations)
        if not 3 <= tl['duration'] <= 90: raise ValueError(f"Reel would last {tl['duration']:.1f} s; Page reels must be 3-90 s.")
        music = None
        if mood:
            import music as m
            m.save(m.track(mood, tl['duration']), tmp / 'music.wav'); music = tmp / 'music.wav'
        mix(tmp / 'voice.wav', music, tl['duration'], tmp / 'mix.wav', deadline)
        render(props(label, week, items, hook, tl), tmp / 'frames.mp4', deadline)
        encode(tmp / 'frames.mp4', tmp / 'mix.wav', tl['duration'], out, deadline)
    return sentences, tl


def caption_text(tag, sentences):
    """A caption from the spoken script (for the sample): the same numbers, the source, the not-advice line and the AI-voice label."""
    body = [s['show'] for s in sentences if s['scene'] != 'end']
    return '\n'.join([tag, *body, "Every category and your score's chances are in the first comment.",
                      "Chances are DrawSight estimates from the timing of IRCC's past rounds; IRCC does not announce round dates. "
                      'DrawSight is independent: not IRCC, not the Government of Canada, and not immigration advice.', AI_LINE])


def week_reel(tag, label, week, items, kind, now):
    """MP4 bytes of the motion Reel for a week's forecast, or None (then the caller posts the card Reel).
    The opening rotates by day (A/B/C) and is recorded with the post; one render serves every platform in the run."""
    if not enabled() or not items: return None
    import variants
    i, hook = variants.pick(tag, 'week forecast reel', hooks(items[0], week, kind.replace('_', ' ')), now)
    import music
    mood = music.mood_for(kind)
    key = hashlib.sha256(json.dumps([VERSION, label, week, items, i, mood, VOICE], sort_keys=True).encode()).hexdigest()[:16]
    out = CACHE / f'{key}.mp4'
    if out.is_file(): return out.read_bytes()
    start = time.monotonic()
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        if not shutil.which('npx'): raise RuntimeError('Node (npx) is not installed.')
        make(label, week, items, hook, mood, out.with_suffix('.part.mp4'), start + BUDGET)
        out.with_suffix('.part.mp4').rename(out)
        print(f'Motion Reel rendered in {time.monotonic() - start:.0f} s (opening {chr(65 + i)}, music {mood or "off"}).')
        return out.read_bytes()
    except Exception as e:   # anything at all: the silent card Reel goes out instead
        print(f'Motion Reel not made ({type(e).__name__}: {str(e)[:300]}); posting the card Reel instead.')
        return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--week', choices=('this', 'next'), default='next')
    ap.add_argument('--variant', type=int); ap.add_argument('--out', default='motion-reel.mp4'); ap.add_argument('--site', default='site')
    a = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facebook_post import day, week_items
    import music
    data = json.load(open(f'{a.site}/data/week.json'))
    wk = data.get(f'{a.week}_week') or {}
    items = week_items(wk, 'p_now' if a.week == 'this' else 'p_before_week')
    if not items or not wk.get('monday'): raise SystemExit('No forecast for that week.')
    week = f"Week of {day(wk['monday'])}"
    label = 'This week in Express Entry' if a.week == 'this' else 'Next week in Express Entry'
    opts = hooks(items[0], week, f'{a.week} week')
    i = datetime.now().date().toordinal() % len(opts) if a.variant is None else a.variant
    mood = music.mood_for('this_week' if a.week == 'this' else 'next_week')
    t = time.monotonic()
    sentences, tl = make(label, week, items, opts[i], mood, Path(a.out), t + BUDGET)
    print(f'Rendered {a.out}: {tl["duration"]:.1f} s, opening {chr(65 + i)}, music {mood}, in {time.monotonic() - t:.0f} s.')
    Path(a.out).with_suffix('.txt').write_text(caption_text(f'Video: Express Entry chances, {week[0].lower() + week[1:]}', sentences) + '\n')


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
