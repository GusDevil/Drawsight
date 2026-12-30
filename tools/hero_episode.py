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
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import episode  # noqa: E402
# (scene, line, speed, pause before): Pin's lines, in the brief's order
LINES = [
    ('s1', 'You got it. The invitation.', 0.98, 0.7),
    ('s2', 'Okay. Celebrate for exactly one second...', 1.06, 0.35),
    ('s3', '...because a clock just started. Sixty days to submit your application.', 1.04, 0.5),
    ('s4', 'Your passport.', 1.12, 0.45), ('s4', 'Police certificates.', 1.12, 0.2), ('s4', 'Your medical exam.', 1.12, 0.2),
    ('s4', 'Proof of funds.', 1.12, 0.2), ('s4', 'Reference letters.', 1.12, 0.2),
    ('s5', "Here's the one | that catches people out.", 1.0, 0.85),
    ('s6', 'Police certificates. From every country | you lived in | for six months or more, in the last ten years.', 1.08, 0.45),
    ('s6', 'And I R C C says they can take a long time to get.', 1.02, 0.25),
    ('s7', 'So know your list on day one. Sixty days. One checklist. You\'ve got this.', 1.02, 0.55),
    ('s8', 'Not immigration advice. Follow DrawSight for more.', 1.06, 0.4),
]
SHOW = {"And I R C C says they can take a long time to get.": "And IRCC says | they can take | a long time to get."}   # | marks a caption break


def voice(tmp):
    from kokoro_onnx import Kokoro
    tts = Kokoro(*mr.voice_files())
    style = tts.get_voice_style(mr.VOICE)
    clips, t, out = [], 0.0, []
    for scene, text, speed, pre in LINES:
        audio, sr = tts.create(text.replace(' | ', ' '), voice=style, speed=speed, lang='en-us')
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
                if len(ws) <= 5: n = len(ws)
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


def cue_sheet(sc, lines):
    s4 = [l for l in lines if l['scene'] == 's4']
    cues = [(0.05, 'heart'), (1.0, 'heart'), (0.35, 'notif'), (sc['s2']['start'] - 0.15, 'whoosh'), (sc['s2']['start'] + 0.5, 'pop'),
            (sc['s3']['start'], 'slam')]
    cues += [(sc['s3']['start'] + 0.6 + k, 'tick') for k in range(int(sc['s3']['end'] - sc['s3']['start'] - 0.6))]
    cues += [(sc['s4']['start'] - 0.1, 'whoosh')] + [(l['start'] + 0.15, 'check') for l in s4]
    cues += [(sc['s4']['start'] + 0.3 + 0.45 * k, 'flip') for k in range(int((sc['s4']['end'] - sc['s4']['start'] - 0.5) / 0.45))]
    cues += [(sc['s5']['start'], 'scratch'), (sc['s6']['start'] - 0.1, 'whoosh'), (sc['s7']['start'] + 0.2, 'chime'), (sc['s8']['start'], 'whoosh')]
    return sorted(cues)



def main(out):
    def extra(sc, lines):
        return {'checks': [l['start'] + 0.15 for l in lines if l['scene'] == 's4']}
    episode.run('HeroSixty', LINES, SHOW, cue_sheet, out, extra=extra, source='Source: IRCC, canada.ca · checked Dec 29, 2026 · Not immigration advice')


if __name__ == '__main__':
    main(sys.argv[1])
