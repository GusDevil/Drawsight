#!/usr/bin/env python3
"""Vertical videos (Reels) and Story pictures from DrawSight's own cards.

A Reel is the carousel's cards, one after another, on a 9:16 frame, with every line of text inside the area that
both Reels (clear of the top 14% and bottom 35%) and the 4:5 feed preview show. Each card stays on screen long
enough to read. Under the cards plays DrawSight's own code-made music (tools/music.py: no samples, so no music
rights to manage; silent only if numpy is missing or MOTION_MUSIC is off; owner, 2026-12-29: every Reel has sound). These are the fallback:
when MOTION_REELS is on, the week's chances, round result and guide Reels are motion Reels with voice and music (tools/motion_reel.py).
Specs met (Meta, checked 2026-12-26): MP4 with the moov atom first, H.264 4:2:0, closed GOP of 2 s, 30 fps,
1080x1920, AAC stereo 48 kHz 128 kbps, 3-90 seconds (Facebook Page reels; Instagram allows longer).
"""
import io, subprocess, tempfile, time
LAST_VOICED = False   # whether the last reel() carried Pin's voice (the caption says so only then)
from pathlib import Path

from PIL import Image

INK = (15, 35, 71)
W, H, FPS, FADE = 1080, 1920, 30, 0.4
CARD_SIZE, CARD_TOP = 900, 300   # x 90-990 (its text inside x 960, clear of the right-hand buttons), y 300-1200: inside the safe area and the 4:5 feed crop


def frame(png):
    """A square card centred in the safe area of a 9:16 frame."""
    card = Image.open(io.BytesIO(png)).convert('RGB').resize((CARD_SIZE, CARD_SIZE), Image.LANCZOS)
    im = Image.new('RGB', (W, H), INK); im.paste(card, ((W - CARD_SIZE) // 2, CARD_TOP))
    return im


def story(png):
    """A Story picture (JPEG, 9:16) of one card."""
    out = io.BytesIO(); frame(png).save(out, 'JPEG', quality=92); return out.getvalue()


def seconds_for(words):
    """Time to read a card: 2.5 s plus a quarter second a word, 3 to 7 s."""
    return max(3.0, min(7.0, 2.5 + 0.25 * words))


MUSIC_CACHE = Path.home() / '.cache/drawsight-music'


def music_bed(kind):
    """A 90 s WAV of the music for this kind of Reel (made once per mood, then cut to each Reel), or None for silence."""
    try:
        import music
        from datetime import date
        mood = music.mood_for(kind, f'{kind}{date.today().toordinal()}')   # a different track from day to day
        if not mood: return None
        out = MUSIC_CACHE / f"{mood.replace(':', '-')}-90.wav"
        if not out.is_file():
            MUSIC_CACHE.mkdir(parents=True, exist_ok=True)
            music.save(music.track(mood, 90), out.with_suffix('.part.wav')); out.with_suffix('.part.wav').rename(out)
        return out
    except Exception as e:   # no numpy, a full disk: the Reel still goes out, silent
        print(f'Reel music unavailable ({type(e).__name__}: {e}); the card Reel is silent.')
        return None


def voiced_track(script, kind, tmp):
    """Pin's voice reading `script` (a few lines) over the music, ducked under speech, at -14 LUFS (owner's brief, 2026-12-29:
    every video speaks). (wav path, seconds), or None when the voice tools aren't there; the music-only bed is used then."""
    try:
        import motion_reel as mr, wave
        if not (script and mr.enabled()): return None
        voice = Path(tmp) / 'voice.wav'
        mr.synthesize([{'show': line, 'scene': 'end' if i == len(script) - 1 else i} for i, line in enumerate(script)], voice)
        with wave.open(str(voice)) as w: secs = w.getnframes() / w.getframerate()
        out = Path(tmp) / 'voiced.wav'
        mr.mix(voice, music_bed(kind), secs + 1.2, out, time.monotonic() + 120)
        return out, secs + 1.2
    except Exception as e:   # the video still goes out, with its music
        print(f'Card video voice not made ({type(e).__name__}: {str(e)[:200]}); music only.'); return None


def reel(cards, words, kind='guide', script=None, end_seconds=None):
    """MP4 bytes: `cards` are PNG bytes, `words` the number of words on each (sets how long it stays); `kind` picks the music's mood.
    `script`: lines Pin says over the cards (the cards then stay as long as the voice needs); `end_seconds`: the last card (the
    domain and handles) stays only that long, as an overlay on the way out, not a long static end card."""
    durs = [seconds_for(w) for w in words]
    if end_seconds: durs[-1] = end_seconds + FADE
    tmp_voice = tempfile.mkdtemp()
    global LAST_VOICED
    voiced = voiced_track(script, kind, tmp_voice)
    LAST_VOICED = bool(voiced)
    if voiced:   # stretch the cards (not the end) to the voice, keeping their proportions
        need = voiced[1] + FADE * (len(durs) - 1) - durs[-1]
        body = sum(durs[:-1]) or 1.0
        if need > body: durs = [d * need / body for d in durs[:-1]] + [durs[-1]]
    total = sum(durs) - FADE * (len(durs) - 1)
    if not 3 <= total <= 90: raise ValueError(f'Reel would last {total:.1f} s; Page reels must be 3-90 s.')
    with tempfile.TemporaryDirectory() as tmp:
        args = ['ffmpeg', '-y', '-loglevel', 'error']
        for i, (c, d) in enumerate(zip(cards, durs)):
            p = Path(tmp) / f'{i}.png'; frame(c).save(p)
            args += ['-loop', '1', '-framerate', str(FPS), '-t', f'{d:.2f}', '-i', str(p)]
        bed = voiced[0] if voiced else music_bed(kind)
        args += ['-i', str(bed)] if bed else ['-f', 'lavfi', '-t', f'{total:.2f}', '-i', 'anullsrc=channel_layout=stereo:sample_rate=48000']
        chain, last, offset = [], '[0:v]', 0.0
        for i in range(1, len(cards)):
            offset += durs[i - 1] - FADE
            chain.append(f'{last}[{i}:v]xfade=transition=slideleft:duration={FADE}:offset={offset:.2f}[v{i}]'); last = f'[v{i}]'
        # a thin gold bar fills under the card as the video plays: viewers see how long is left (helps them finish)
        chain.append(f'color=c=0xDCA744:s={W}x10:r={FPS}[bar];{last}[bar]overlay=x=-w+w*t/{total:.2f}:y={CARD_TOP + CARD_SIZE + 12}:shortest=1,format=yuv420p[out]')
        if voiced:   # Pin's voice over the ducked music, already at -14 LUFS
            chain.append(f'[{len(cards)}:a]apad,atrim=0:{total:.2f},afade=t=out:st={max(0.0, total - 0.8):.2f}:d=0.8,aresample=48000[a]')
        elif bed:   # faded in and out, set to -18 LUFS: a bed under reading, quieter than a voiced Reel's -14
            chain.append(f'[{len(cards)}:a]atrim=0:{total:.2f},afade=t=in:d=0.5,afade=t=out:st={max(0.0, total - 1.5):.2f}:d=1.5,'
                         f'loudnorm=I=-18:TP=-2:LRA=11,aresample=48000[a]')
        out = Path(tmp) / 'reel.mp4'
        args += ['-filter_complex', ';'.join(chain), '-map', '[out]', '-map', '[a]' if bed else f'{len(cards)}:a',
                 '-c:v', 'libx264', '-preset', 'veryfast', '-profile:v', 'high', '-r', str(FPS), '-g', str(2 * FPS),
                 '-keyint_min', str(2 * FPS), '-sc_threshold', '0', '-b:v', '5M', '-maxrate', '8M', '-bufsize', '10M',
                 '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-ac', '2', '-t', f'{total:.2f}', '-movflags', '+faststart', str(out)]
        subprocess.run(args, check=True)
        return out.read_bytes()


def save_pack(tag, caption, video, folder='packs'):
    """A ready-to-post pack for platforms posted by hand (TikTok until an approved route exists): the Reel and its caption
    (no links; 'link in bio'), saved for the workflow to keep as a downloadable artifact. Once per Reel."""
    import re
    from instagram_post import ig_caption
    name = re.sub(r'[^a-z0-9]+', '-', tag.lower()).strip('-')[:60]
    out = Path(folder); out.mkdir(exist_ok=True)
    if (out / f'{name}.mp4').exists(): return
    (out / f'{name}.mp4').write_bytes(video)
    (out / f'{name}.txt').write_text(ig_caption(caption) + '\n')
