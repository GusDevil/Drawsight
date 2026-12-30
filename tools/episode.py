#!/usr/bin/env python3
"""DrawSight's episode engine for full-frame animated Reels (video/src/kit.tsx and one composition per episode): Pin's voice line by
line (Kokoro), scene times that follow the voice, Pin's mouth per frame (opening from loudness, shape from the spectrum), captions
broken at natural phrases (a | in a line forces a break), code-made sound effects and a ducked music bed, then the render.
Each episode (tools/hero_episode.py, tools/episodes.py) gives its lines, its cue sheet and its composition."""
import json, re, subprocess, sys, tempfile, time, wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion_reel as mr, music  # noqa: E402

FPS, SR = 30, 48000
# Pin's voice sits warm in the mix: rumble cut, less boxiness, a little presence, gentle compression, a small room
VOICE_CHAIN = ('highpass=f=80,equalizer=f=280:t=q:w=1:g=-2.5,equalizer=f=3200:t=q:w=1.2:g=2,'
               'acompressor=threshold=0.1:ratio=2.5:attack=8:release=120:makeup=1.4,aecho=0.8:0.5:28|41:0.08|0.05')

def voice(LINES, SHOW, outro=2.2, who=None):
    from kokoro_onnx import Kokoro
    tts = Kokoro(*mr.voice_files())
    style = tts.get_voice_style(who or mr.VOICE)
    clips, t, out = [], 0.0, []
    for scene, text, speed, pre in LINES:
        audio, sr = tts.create(text.replace(' | ', ' '), voice=style, speed=speed, lang='en-us')
        a = np.asarray(audio, dtype='float32'); loud = np.flatnonzero(np.abs(a) > 0.01)
        a = a[max(0, loud[0] - 960):loud[-1] + 960] if loud.size else a
        a = np.interp(np.arange(0, len(a), sr / SR), np.arange(len(a)), a).astype('float32')   # 24 kHz -> 48 kHz
        f = min(len(a) // 4, int(0.015 * SR)); ramp = np.linspace(0, 1, f, dtype='float32')
        a[:f] *= ramp; a[-f:] *= ramp[::-1]   # 15 ms fades: no clicks at the clip edges
        t += pre
        out.append({'scene': scene, 'text': SHOW.get(text, text), 'start': round(t, 3), 'end': round(t + len(a) / SR, 3)})
        clips.append((t, a)); t += len(a) / SR
    total = t + outro   # the outro: Pin waves, the domain shows for the last 1.5 s
    track = np.zeros(int(total * SR) + SR, dtype='float32')
    for s, a in clips: i = int(s * SR); track[i:i + len(a)] += a
    return out, track[:int(total * SR)], total


def scenes(lines, total):
    """Each scene's start: its first line's start, a little before; the brief's beat order."""
    order = list(dict.fromkeys(l['scene'] for l in lines))
    first = {s: min(l['start'] for l in lines if l['scene'] == s) for s in order}
    starts = {s: 0.0 if s == order[0] else round(first[s] - 0.35, 3) for s in order}
    return {s: {'start': starts[s], 'end': starts[order[i + 1]] if i + 1 < len(order) else round(total, 3)} for i, s in enumerate(order)}


def shapes(track, total):
    """Pin's mouth shape per frame from the voice's sound: 0 closed, 1 open (ah), 2 round (oh, oo), 3 wide (ee). Low, middle
    and high bands of each frame's spectrum stand in for the vowel; a free stand-in for phoneme lip sync."""
    n, hop = int(total * FPS), SR // FPS
    f = np.fft.rfftfreq(hop * 2, 1 / SR)
    out = []
    for i in range(n):
        seg = track[i * hop:i * hop + hop * 2]
        if len(seg) < hop * 2 or np.sqrt(np.mean(seg ** 2)) < 0.012: out.append(0); continue
        X = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
        lo, mid, hi = (X[(f >= a) & (f < b)].sum() for a, b in ((200, 700), (700, 1600), (1600, 4000)))
        out.append(2 if lo > 2.5 * mid else 3 if hi > 0.6 * (lo + mid) else 1)
    return out


def mouth(track, total):
    """Pin's mouth opening per frame, 0-1, from the voice's loudness (smoothed a little so it doesn't flicker)."""
    n = int(total * FPS); hop = SR // FPS
    rms = np.array([np.sqrt(np.mean(track[i * hop:(i + 1) * hop] ** 2)) if (i + 1) * hop <= len(track) else 0 for i in range(n)])
    m = np.clip(rms / (np.percentile(rms[rms > 0], 90) if (rms > 0).any() else 1), 0, 1)
    return [round(float(x), 3) for x in np.convolve(m, [0.25, 0.5, 0.25], mode='same')]


WEAK = {'a', 'an', 'the', 'to', 'for', 'of', 'in', 'on', 'and', 'or', 'you', 'your', 'they', 'that', 'can', 'with', 'from', 'by',
        'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'ten', 'long', 'every', 'each', 'is', 'are', 'it', 'at', 'up', 'our'}


STARTS = {'in', 'for', 'from', 'and', 'or', 'but', 'because', 'so', 'to', 'with', 'by', 'when', 'if', 'then', 'that', 'which', 'who'}


def captions(lines):
    """Bold captions of 2-5 words, broken at the line's own phrases (full stops, commas) first, timed by their share of letters."""
    import re
    out = []
    for l in lines:
        parts = []
        for phrase in re.split(r'(?<=[.,?!…])\s+|\s*\|\s*', l['text'].strip()):
            ws = phrase.split()
            while ws:
                if len(ws) <= 8: n = len(ws)   # a whole phrase stays whole (two lines in the box at most); the scripts mark longer ones with |
                else:   # 2-5 words, never ending on a word that leads into the next (a, the, for, six...)
                    def cost(n):   # lower is better: no dangling lead-in word, break before a new phrase, even halves
                        return (3 if ws[n - 1].lower().strip(',') in WEAK else 0) - (2 if ws[n].lower() in STARTS else 0) + abs(n - min(5, len(ws) / 2)) * 0.5
                    n = min((n for n in range(2, 6) if len(ws) - n >= 2), key=cost)
                parts.append(' '.join(ws[:n])); ws = ws[n:]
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
    'stamp': lambda: over(tone(70, 0.5, 0.15, sweep=45) * 1.3, noise(0.18, 100, 2500, r=0.05, a=0.001, seed=8) * 1.2),
    'riser': lambda: noise(1.2, 400, 9000, r=10, a=1.1, seed=9) * np.linspace(0, 1, int(1.2 * SR)) ** 2 + tone(200, 1.2, 10, a=1.0, sweep=900) * 0.15,
    'firework': lambda: over(noise(0.9, 60, 3000, r=0.35, a=0.002, seed=10) * 1.3, np.concatenate([np.zeros(int(0.15 * SR)), noise(0.8, 3000, 10000, r=0.3, a=0.01, seed=11) * 0.5])),
    'bell': lambda: over(tone(880, 1.2, 0.5), tone(1320, 1.2, 0.35) * 0.4, tone(2217, 1.0, 0.2) * 0.2) * 0.3,
    'cricket': lambda: np.concatenate([tone(4400, 0.05, 0.02) * 0.25 * (1 + np.sin(np.linspace(0, 60, int(0.05 * SR)))) for _ in range(3)] + [np.zeros(int(0.25 * SR))]) * 0.6,
    'chalk': lambda: noise(0.35, 2500, 9000, r=10, a=0.01, seed=12) * (0.5 + 0.5 * np.sin(np.linspace(0, 40, int(0.35 * SR)))) * 0.35,
    'door': lambda: over(tone(140, 0.6, 0.25, sweep=90) * 0.5, noise(0.5, 200, 1500, r=0.2, a=0.05, seed=13) * 0.4),
    'boom': lambda: over(tone(45, 1.4, 0.5, sweep=30) * 1.4, noise(0.6, 30, 300, r=0.25, a=0.002, seed=14)),
    'tap': lambda: tone(1600, 0.04, 0.012) * 0.35,
    'ding': lambda: tone(1568, 0.8, 0.3) * 0.3,
}


def sfx_track(cues, total, voice=None, below_db=12):
    """The effects bus: each effect soft-limited (no clipping), then the bus set `below_db` under the voice's level."""
    out = np.zeros(int(total * SR) + SR, dtype='float32')
    for at, name in cues:
        x = SFX[name](); x = np.tanh(1.5 * x / max(1e-6, np.abs(x).max())) / np.tanh(1.5)
        i = int(max(0, at) * SR); out[i:i + len(x)] += x[:len(out) - i]
    out = out[:int(total * SR)]
    if voice is not None and np.abs(out).max() > 0:
        rms = lambda y: np.sqrt(np.mean(y[np.abs(y) > 0.003] ** 2)) if (np.abs(y) > 0.003).any() else 1e-6
        out *= rms(voice) / rms(out) * 10 ** (-below_db / 20)
        out = np.tanh(out * 1.2) / 1.2   # a last soft ceiling
    return out


def master(voice_wav, music_wav, sfx_wav, total, out_wav, music_gain=0.09):
    """Voice on top; music and effects each ducked under it (sidechain); then a two-pass, linear loudness pass to -14 LUFS,
    true peak -1.5 dB, which keeps the mix's own dynamics instead of squashing them."""
    pre = Path(out_wav).with_suffix('.pre.wav')
    graph = (f'[0:a]aresample=48000,{VOICE_CHAIN},pan=stereo|c0=c0|c1=c0,asplit=3[v1][v2][v3];'
             f'[1:a]aresample=48000,volume={music_gain}[m];[m][v1]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=450[md];'
             '[2:a]aresample=48000,pan=stereo|c0=c0|c1=c0[s];[s][v2]sidechaincompress=threshold=0.02:ratio=4:attack=5:release=250[sd];'
             '[v3][md][sd]amix=inputs=3:normalize=0:duration=first[a]')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(voice_wav), '-i', str(music_wav), '-i', str(sfx_wav), '-filter_complex', graph,
                    '-map', '[a]', '-t', f'{total:.3f}', '-ar', '48000', '-ac', '2', str(pre)], check=True)
    meas = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(pre), '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'],
                          capture_output=True, text=True).stderr
    m = json.loads(meas[meas.rindex('{'):meas.rindex('}') + 1])
    ln = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(pre), '-af', ln + ',aresample=48000', '-ar', '48000', '-ac', '2', str(out_wav)], check=True)


def check(mp4):
    """Loudness, true peak, range and clipped samples of a finished file."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(mp4), '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    tail = r[r.rindex('Summary:'):]
    get = lambda k: float(re.search(k + r':\s+(-?[\d.]+)', tail).group(1))
    pcm = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', str(mp4), '-f', 's16le', '-ac', '1', '-ar', '48000', '-'], capture_output=True).stdout
    x = np.frombuffer(pcm, '<i2')
    return {'lufs': get('I'), 'true_peak_db': get('Peak'), 'range_lu': get('LRA'), 'clipped_samples': int((np.abs(x.astype(int)) >= 32700).sum())}


def save(x, path, ch=1):
    pcm = (np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w: w.setnchannels(ch); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())



def run(comp, LINES, SHOW, cue_sheet, out, mood='upbeat:3', extra=None, source='Source: IRCC, canada.ca · Not immigration advice', outro=2.2, music_gain=0.09, frames=True, music_shape=None, who=None):
    """Voice, scene times, mouth, captions, sound design and music, then the render of composition `comp` to `out`.
    cue_sheet(scenes, lines) gives [(seconds, sfx name)]; extra(scenes, lines) gives more props for the composition."""
    tmp = Path(tempfile.mkdtemp())
    lines, track, total = voice(LINES, SHOW, outro, who)
    sc = scenes(lines, total)
    save(track, tmp / 'voice.wav')
    bed = music.track(mood, total)
    if music_shape:   # the music's own arc: [(seconds, gain)], e.g. out for a crisis, a swell on the win
        pts = sorted(music_shape(sc, lines)); n = bed.shape[-1]   # bed is (2, n) at music.SR
        g = np.interp(np.arange(n) / music.SR, [x for x, _ in pts], [y for _, y in pts]).astype('float32')
        bed = bed * g[None, :]
    music.save(bed, tmp / 'music.wav')
    save(sfx_track(cue_sheet(sc, lines), total, track), tmp / 'sfx.wav')
    master(tmp / 'voice.wav', tmp / 'music.wav', tmp / 'sfx.wav', total, tmp / 'audio.wav', music_gain)
    props = {'duration': round(total, 3), 'scenes': sc, 'mouth': mouth(track, total), 'shapes': shapes(track, total), 'captions': captions(lines),
             'speaking': [[l['start'], l['end']] for l in lines], 'lines': lines, 'source': source, **(extra(sc, lines) if extra else {})}
    (tmp / 'props.json').write_text(json.dumps(props))
    print(json.dumps({'total': total, 'scenes': sc}))
    if not frames: return props, tmp
    mr.render(comp, props, tmp / 'frames.mp4', time.monotonic() + 1800)
    mr.encode(tmp / 'frames.mp4', tmp / 'audio.wav', total, Path(out), time.monotonic() + 1200)
    print('Rendered', out, 'from', tmp, json.dumps(check(out)))
    return props
