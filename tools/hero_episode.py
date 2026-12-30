#!/usr/bin/env python3
"""Hero episode "The 60-day clock" (HeroSixty, video/src/HeroSixty.tsx): Pin's voice line by line (Kokoro), a beat sheet whose
scene times follow the voice, a mouth track per frame from the voice's loudness (Pin's lip movement), code-made sound effects
(heartbeat, whooshes, slam, ticks, checks, record scratch, chime) and a music bed ducked under the voice, then the render.

Facts (IRCC on canada.ca, checked Dec 29, 2026): "Your invitation to apply is valid for 60 days only" (Apply for permanent
residence through Express Entry, modified 2026-11-18); police certificates for "every country you (or a family member) stayed in
during the last 10 years for 6 months in a row or longer" and "It can take a long time to get police certificates" (Express Entry:
Police certificates, modified 2026-10-16); passport and proof of work experience are profile documents (Documents, 2026-10-16);
proof of funds and police certificates are uploaded by most applicants; a medical exam is required (Apply page).
Usage: hero_episode.py OUT.mp4
"""
import json, subprocess, sys, tempfile, time, wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion_reel as mr, music  # noqa: E402

FPS, SR = 30, 48000
# (scene, line, speed, pause before): Pin's lines, in the brief's order
LINES = [
    ('s1', 'You got it. The invitation.', 0.98, 0.7),
    ('s2', 'Okay. Celebrate for exactly one second...', 1.06, 0.35),
    ('s3', '...because a clock just started. Sixty days to submit your application.', 1.04, 0.5),
    ('s4', 'Your passport.', 1.12, 0.45), ('s4', 'Police certificates.', 1.12, 0.2), ('s4', 'Your medical exam.', 1.12, 0.2),
    ('s4', 'Proof of funds.', 1.12, 0.2), ('s4', 'Reference letters.', 1.12, 0.2),
    ('s5', "Here's the one that catches people out.", 1.0, 0.85),
    ('s6', 'Police certificates. From every country you lived in for six months or more, in the last ten years.', 1.08, 0.45),
    ('s6', 'And I R C C says they can take a long time to get.', 1.02, 0.25),
    ('s7', 'So know your list on day one. Sixty days. One checklist. You\'ve got this.', 1.02, 0.55),
    ('s8', 'Not immigration advice. Follow DrawSight for more.', 1.06, 0.4),
]
SHOW = {"And I R C C says they can take a long time to get.": "And IRCC says they can take a long time to get."}


def voice(tmp):
    from kokoro_onnx import Kokoro
    tts = Kokoro(*mr.voice_files())
    style = tts.get_voice_style(mr.VOICE)
    clips, t, out = [], 0.0, []
    for scene, text, speed, pre in LINES:
        audio, sr = tts.create(text, voice=style, speed=speed, lang='en-us')
        a = np.asarray(audio, dtype='float32'); loud = np.flatnonzero(np.abs(a) > 0.01)
        a = a[max(0, loud[0] - 960):loud[-1] + 960] if loud.size else a
        a = np.interp(np.arange(0, len(a), sr / SR), np.arange(len(a)), a).astype('float32')   # 24 kHz -> 48 kHz
        t += pre
        out.append({'scene': scene, 'text': SHOW.get(text, text), 'start': round(t, 3), 'end': round(t + len(a) / SR, 3)})
        clips.append((t, a)); t += len(a) / SR
    total = t + 2.2   # the outro: Pin waves, the domain shows for the last 1.5 s
    track = np.zeros(int(total * SR) + SR, dtype='float32')
    for s, a in clips: i = int(s * SR); track[i:i + len(a)] += a
    return out, track[:int(total * SR)], total


def scenes(lines, total):
    """Each scene's start: its first line's start, a little before; the brief's beat order."""
    order = ['s1', 's2', 's3', 's4', 's5', 's6', 's7', 's8']
    first = {s: min(l['start'] for l in lines if l['scene'] == s) for s in order}
    starts = {s: 0.0 if s == 's1' else round(first[s] - 0.35, 3) for s in order}
    return {s: {'start': starts[s], 'end': starts[order[i + 1]] if i + 1 < len(order) else round(total, 3)} for i, s in enumerate(order)}


def mouth(track, total):
    """Pin's mouth opening per frame, 0-1, from the voice's loudness (smoothed a little so it doesn't flicker)."""
    n = int(total * FPS); hop = SR // FPS
    rms = np.array([np.sqrt(np.mean(track[i * hop:(i + 1) * hop] ** 2)) if (i + 1) * hop <= len(track) else 0 for i in range(n)])
    m = np.clip(rms / (np.percentile(rms[rms > 0], 90) if (rms > 0).any() else 1), 0, 1)
    return [round(float(x), 3) for x in np.convolve(m, [0.25, 0.5, 0.25], mode='same')]


def captions(lines):
    """Bold captions of 2-5 words, timed by their share of each line's letters."""
    out = []
    for l in lines:
        ws = l['text'].replace('...', '… ').split()
        parts, i = [], 0
        while i < len(ws):
            n = 4 if len(ws) - i > 5 else len(ws) - i
            if len(ws) - i - n == 1: n -= 1
            parts.append(' '.join(ws[i:i + n])); i += n
        total, t = sum(len(p) for p in parts), l['start']
        for p in parts:
            d = (l['end'] - l['start']) * len(p) / total
            out.append({'start': round(t, 3), 'end': round(t + d, 3), 'text': p}); t += d
    return out


# ---------- sound design (all made here: no samples) ----------

def env(n, a=0.005, r=0.2):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / r)


def tone(f, secs, r=0.2, a=0.003, sweep=None):
    n = int(secs * SR); t = np.arange(n) / SR
    fr = f if sweep is None else np.linspace(f, sweep, n)
    return np.sin(2 * np.pi * np.cumsum(np.full(n, 1.0) * fr) / SR) * env(n, a, r)


def noise(secs, lo=200, hi=4000, r=0.2, a=0.02, seed=1):
    n = int(secs * SR); x = np.random.default_rng(seed).standard_normal(n)
    X = np.fft.rfft(x); f = np.fft.rfftfreq(n, 1 / SR); X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, n) / 3 * env(n, a, r)


def whoosh(secs=0.45, seed=2):
    n = int(secs * SR); x = noise(secs, 300, 6000, r=10, a=0.001, seed=seed)
    shape = np.sin(np.linspace(0, np.pi, n)) ** 2
    return x * shape * 1.4


def over(*xs):
    """Layers of different lengths, summed."""
    out = np.zeros(max(len(x) for x in xs), dtype='float64')
    for x in xs: out[:len(x)] += x
    return out


SFX = {
    'heart': lambda: np.concatenate([tone(55, 0.25, 0.08) * 1.2, np.zeros(int(0.12 * SR)), tone(50, 0.3, 0.1)]),
    'notif': lambda: np.concatenate([tone(1320, 0.12, 0.08), tone(1760, 0.3, 0.15)]) * 0.35,
    'whoosh': lambda: whoosh(),
    'pop': lambda: over(noise(0.12, 800, 7000, r=0.03, a=0.001, seed=4) * 0.9, tone(900, 0.1, 0.04, sweep=1400) * 0.3),
    'slam': lambda: over(tone(48, 0.9, 0.35, sweep=34) * 1.4, noise(0.4, 40, 400, r=0.12, a=0.001, seed=5)),
    'tick': lambda: tone(2200, 0.03, 0.01) * 0.45,
    'check': lambda: over(tone(1200, 0.08, 0.04) * 0.3, tone(1800, 0.12, 0.06) * 0.2),
    'scratch': lambda: noise(0.5, 500, 5000, r=0.5, a=0.002, seed=6) * np.sin(np.linspace(0, 9 * np.pi, int(0.5 * SR))) ** 2 * 1.2,
    'chime': lambda: (tone(523.25, 1.4, 0.6) + tone(659.25, 1.4, 0.6) * 0.8 + tone(783.99, 1.4, 0.6) * 0.6) * 0.25,
    'flip': lambda: noise(0.09, 1500, 8000, r=0.03, a=0.001, seed=7) * 0.5,
}


def cue_sheet(sc, lines):
    s4 = [l for l in lines if l['scene'] == 's4']
    cues = [(0.05, 'heart'), (1.0, 'heart'), (0.35, 'notif'), (sc['s2']['start'] - 0.15, 'whoosh'), (sc['s2']['start'] + 0.5, 'pop'),
            (sc['s3']['start'], 'slam')]
    cues += [(sc['s3']['start'] + 0.6 + k, 'tick') for k in range(int(sc['s3']['end'] - sc['s3']['start'] - 0.6))]
    cues += [(sc['s4']['start'] - 0.1, 'whoosh')] + [(l['start'] + 0.15, 'check') for l in s4]
    cues += [(sc['s4']['start'] + 0.3 + 0.45 * k, 'flip') for k in range(int((sc['s4']['end'] - sc['s4']['start'] - 0.5) / 0.45))]
    cues += [(sc['s5']['start'], 'scratch'), (sc['s6']['start'] - 0.1, 'whoosh'), (sc['s7']['start'] + 0.2, 'chime'), (sc['s8']['start'], 'whoosh')]
    return sorted(cues)


def sfx_track(cues, total):
    out = np.zeros(int(total * SR) + SR, dtype='float32')
    for at, name in cues:
        x = SFX[name](); i = int(max(0, at) * SR); out[i:i + len(x)] += x[:len(out) - i]
    return out[:int(total * SR)]


def save(x, path, ch=1):
    pcm = (np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w: w.setnchannels(ch); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def main(out):
    tmp = Path(tempfile.mkdtemp())
    lines, track, total = voice(tmp)
    sc = scenes(lines, total)
    cues = cue_sheet(sc, lines)
    save(track, tmp / 'voice.wav')
    music.save(music.track('upbeat:3', total), tmp / 'music.wav')
    mr.mix(tmp / 'voice.wav', tmp / 'music.wav', total, tmp / 'mix.wav', time.monotonic() + 1200)
    save(sfx_track(cues, total), tmp / 'sfx.wav')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(tmp / 'mix.wav'), '-i', str(tmp / 'sfx.wav'), '-filter_complex',
                    '[1:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=0.55[s];[0:a][s]amix=inputs=2:normalize=0:duration=first,'
                    'loudnorm=I=-14:TP=-2:LRA=11,aresample=48000[a]', '-map', '[a]', '-ar', '48000', '-ac', '2', str(tmp / 'audio.wav')], check=True)
    s4 = [l for l in lines if l['scene'] == 's4']
    props = {'duration': round(total, 3), 'scenes': sc, 'mouth': mouth(track, total), 'captions': captions(lines),
             'speaking': [[l['start'], l['end']] for l in lines], 'checks': [l['start'] + 0.15 for l in s4],
             'source': 'Source: IRCC, canada.ca · checked Dec 29, 2026 · Not immigration advice'}
    (tmp / 'props.json').write_text(json.dumps(props))
    print(json.dumps({'total': total, 'scenes': sc}, indent=1))
    mr.render('HeroSixty', props, tmp / 'frames.mp4', time.monotonic() + 1200)
    mr.encode(tmp / 'frames.mp4', tmp / 'audio.wav', total, Path(out), time.monotonic() + 1200)
    print('Rendered', out, 'from', tmp)


if __name__ == '__main__':
    main(sys.argv[1])
