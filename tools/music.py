#!/usr/bin/env python3
"""Background music for DrawSight Reels, made from scratch in code (numpy synthesis: no samples, loops or outside service,
so no music rights to manage). Owner, 2026-12-28: "Music: machine". Three moods, from the samples Ian was sent
(drawsight-music-samples/make_samples.py, 2026-12-27), now cut to any length so a track ends with its video:
calm (guides), upbeat (round results), building ("likely this week"). MOOD_FOR picks the mood for each kind of Reel;
the MOTION_MUSIC variable (calm, upbeat, building or off) overrides it while Ian chooses.
Usage: music.py MOOD SECONDS OUT.wav
"""
import hashlib
import os, sys, wave

import numpy as np

SR = 48000
MOODS = ('calm', 'upbeat', 'building')
MOOD_FOR = {'guide': 'calm', 'round': 'upbeat', 'this_week': 'building', 'next_week': 'calm', 'relatable': 'upbeat'}   # relatable: Pool moments (tools/relatable.py)
rng = np.random.default_rng(7)


VARIANTS = ((0, 0), (11, 2), (23, -3), (37, 5), (41, -2), (53, 3))   # (melody seed, semitones): one mood, six different tracks
TRANSPOSE = 0


def mood_for(kind, piece=None):
    """The mood for a kind of Reel; None means no music. With `piece` (a post's tag or id) one of the mood's VARIANTS, picked by
    it, so videos don't all share one track (owner, 2026-12-29: fresh but recognisably ours): 'calm:3'."""
    pick = os.environ.get('MOTION_MUSIC', '').strip().lower()
    if pick == 'off': return None
    mood = pick if pick in MOODS else MOOD_FOR.get(kind, 'calm')
    if piece is None: return mood
    return f'{mood}:{int(hashlib.sha256(str(piece).encode()).hexdigest(), 16) % len(VARIANTS)}'


def t(n): return np.arange(n) / SR
def hz(m): return 440.0 * 2 ** ((m + TRANSPOSE - 69) / 12)

def lp(x, fc, q=0.0):
    """Static zero-phase low-pass in the frequency domain (gentle 12 dB/oct shape, optional resonance bump)."""
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    r = f / fc
    H = 1 / (1 + r ** 2) ** 1.0
    if q: H *= 1 + q * np.exp(-((f - fc) / (fc * 0.25)) ** 2)
    return np.fft.irfft(X * H, len(x))

def hp(x, fc):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    r = f / fc
    return np.fft.irfft(X * (r ** 2 / (1 + r ** 2)), len(x))

def saw(f, n, ph=0.0, harmonics=None):
    """Band-limited saw by additive synthesis."""
    tt = t(n); out = np.zeros(n)
    k_max = harmonics or int(min(40, (SR / 2.2) / f))
    for k in range(1, k_max + 1):
        out += np.sin(2 * np.pi * k * f * tt + k * ph) / k
    return out * 0.55

def adsr(n, a, d, s, r, hold=None):
    a, d, r = int(a * SR), int(d * SR), int(r * SR)
    hold = n - r if hold is None else int(hold * SR)
    env = np.zeros(n)
    a = max(a, 1); env[:min(a, n)] = np.linspace(0, 1, a)[:n]
    if a < n: env[a:min(a + d, n)] = np.linspace(1, s, d)[:max(0, min(a + d, n) - a)]
    if a + d < hold: env[a + d:hold] = s
    rel_start = env[hold - 1] if hold > 0 else s
    if hold < n: env[hold:min(hold + r, n)] = np.linspace(rel_start, 0, r)[:min(hold + r, n) - hold]
    return env

def place(buf, sig, start, gain=1.0):
    i = int(start * SR)
    if i >= len(buf): return
    sig = sig[:len(buf) - i]
    buf[i:i + len(sig)] += sig * gain

def pan(mono, p):  # p -1..1
    l = np.cos((p + 1) * np.pi / 4); r = np.sin((p + 1) * np.pi / 4)
    return np.stack([mono * l, mono * r])

def reverb(st, decay=2.2, mix=0.25, pre=0.02, bright=6000):
    n_ir = int(SR * decay * 1.5)
    out = []
    for ch in range(2):
        ir = rng.standard_normal(n_ir) * np.exp(-6.9 * t(n_ir) / decay)
        ir = lp(ir, bright); ir[:int(pre * SR)] = 0; ir /= np.sqrt((ir ** 2).sum())
        L = st.shape[1] + n_ir
        y = np.fft.irfft(np.fft.rfft(st[ch], L) * np.fft.rfft(ir, L), L)[:st.shape[1]]
        out.append(y)
    wet = np.stack(out)
    return st * (1 - mix) + wet * mix * 1.4

def delay(st, beat, fb=0.35, mix=0.2):
    d = int(beat * SR); y = st.copy(); w = np.zeros_like(st)
    tap = st.copy()
    for i in range(1, 6):
        tap = np.roll(tap, d, axis=1); tap[:, :d] = 0; tap *= fb
        tap = np.stack([lp(tap[0], 4000), lp(tap[1], 4000)]) if i == 1 else tap
        w += tap[::-1] if i % 2 else tap  # ping-pong
    return y + w * mix

# ---------- instruments ----------
def pad(chord, dur, bright=1800, detune=0.12):
    n = int(dur * SR); x = np.zeros(n)
    for m in chord:
        for d in (-detune, 0, detune):
            x += saw(hz(m) * 2 ** (d / 12), n, ph=rng.uniform(0, 6.28))
    x = lp(x, bright) * adsr(n, dur * 0.35, 0.3, 0.85, dur * 0.4)
    return x / (len(chord) * 3)

def epiano(m, dur, vel=1.0):
    n = int(dur * SR); tt = t(n); f = hz(m)
    mod = np.sin(2 * np.pi * f * 14 * tt) * 1.6 * np.exp(-tt * 9)
    car = np.sin(2 * np.pi * f * tt + mod) + 0.3 * np.sin(2 * np.pi * f * 2 * tt) * np.exp(-tt * 3)
    return car * np.exp(-tt * 2.2) * adsr(n, 0.004, 0.1, 1, 0.08) * vel * 0.5

def pluck(m, dur, bright=5000, vel=1.0):
    n = int(dur * SR); x = saw(hz(m), n) + 0.5 * saw(hz(m) * 2 ** (0.07 / 12), n, 1.0)
    tt = t(n)
    a = lp(x, bright); b = lp(x, 500)   # filter envelope by crossfading two filtered copies
    e = np.exp(-tt * 14)
    return (a * e + b * (1 - e)) * np.exp(-tt * 5) * adsr(n, 0.002, 0.05, 1, 0.05) * vel * 0.45

def bass(m, dur, vel=1.0):
    n = int(dur * SR); tt = t(n); f = hz(m)
    x = np.sin(2 * np.pi * f * tt) + 0.35 * lp(saw(f, n, harmonics=12), 900)
    return x * adsr(n, 0.005, 0.12, 0.7, 0.06) * vel * 0.6

def sub_bass(m, dur):
    n = int(dur * SR); tt = t(n)
    return np.sin(2 * np.pi * hz(m) * tt) * adsr(n, 0.02, 0.2, 0.8, 0.2) * 0.5

def kick(vel=1.0, soft=False):
    n = int(0.45 * SR); tt = t(n)
    f = 48 + 110 * np.exp(-tt * (28 if not soft else 20))
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-tt * (7 if not soft else 9))
    click = lp(rng.standard_normal(n), 3500) * np.exp(-tt * 250) * (0.25 if not soft else 0.08)
    return np.tanh((body + click) * 1.6) * vel * 0.8

def clap(vel=1.0):
    n = int(0.3 * SR); tt = t(n); nz = rng.standard_normal(n)
    env = sum(np.exp(-np.clip(tt - o, 0, None) * 60) * (tt >= o) for o in (0, 0.011, 0.022)) + 0.5 * np.exp(-np.clip(tt - 0.03, 0, None) * 14) * (tt >= 0.03)
    return hp(lp(nz, 6000), 900) * env * vel * 0.35

def snare(vel=1.0):
    n = int(0.25 * SR); tt = t(n)
    tone = np.sin(2 * np.pi * 190 * tt) * np.exp(-tt * 30)
    nz = hp(lp(rng.standard_normal(n), 8000), 1200) * np.exp(-tt * 22)
    return (0.5 * tone + nz) * vel * 0.35

def hat(vel=1.0, open_=False):
    n = int((0.35 if open_ else 0.06) * SR); tt = t(n)
    x = hp(rng.standard_normal(n), 7500)
    return x * np.exp(-tt * (9 if open_ else 70)) * vel * 0.18

def shaker(vel=1.0):
    n = int(0.09 * SR); tt = t(n)
    return hp(lp(rng.standard_normal(n), 11000), 5000) * np.sin(np.pi * tt / tt[-1]) ** 2 * vel * 0.08

def riser(dur):
    n = int(dur * SR); tt = t(n); x = rng.standard_normal(n)
    # sweep: crossfade a series of band-limited copies
    out = np.zeros(n); steps = 12
    for i in range(steps):
        fc = 400 * (12000 / 400) ** (i / (steps - 1))
        w = np.clip(1 - abs(tt / dur * (steps - 1) - i), 0, 1)
        out += lp(x, fc) * w
    return hp(out, 300) * (tt / dur) ** 2 * 0.25

def impact():
    n = int(2.5 * SR); tt = t(n)
    boom = np.sin(2 * np.pi * np.cumsum(38 + 60 * np.exp(-tt * 6)) / SR) * np.exp(-tt * 1.6)
    nz = lp(rng.standard_normal(n), 2500) * np.exp(-tt * 3)
    return np.tanh((boom + 0.25 * nz) * 1.3) * 0.7

# ---------- mixing ----------
def stereo(n): return np.zeros((2, n))

def duck(st, beat_times, depth=0.45, rel=0.18):
    g = np.ones(st.shape[1]); tt = t(int(rel * SR))
    shape = 1 - depth * np.exp(-tt / (rel / 4))
    for bt in beat_times:
        i = int(bt * SR); seg = shape[:max(0, st.shape[1] - i)]
        g[i:i + len(seg)] = np.minimum(g[i:i + len(seg)], seg)
    return st * g

def master(st, fade_in=0.4, fade_out=2.5):
    st = np.stack([hp(st[0], 30), hp(st[1], 30)])
    st[:, :int(fade_in * SR)] *= np.linspace(0, 1, int(fade_in * SR))
    st[:, -int(fade_out * SR):] *= np.linspace(1, 0, int(fade_out * SR)) ** 1.5
    st /= np.max(np.abs(st)) + 1e-9
    return np.tanh(st * 1.15) / np.tanh(1.15)   # gentle saturation / glue


# ---------- track 1: calm (guides) ----------
def calm(LEN):
    N = int(SR * LEN)
    bpm = 78; b = 60 / bpm; bar = 4 * b
    # Dmaj9 - Bm9 - Gmaj9 - A6/9 (D major, warm and reassuring)
    prog = [[50, 57, 61, 64, 66], [47, 54, 57, 61, 64], [43, 50, 54, 57, 62], [45, 52, 54, 59, 64]]
    roots = [38, 35, 31, 33]
    n = N; P, K, M, B = stereo(n), stereo(n), stereo(n), stereo(n)
    bars = int(LEN / bar) + 1
    arp_pat = [0, 2, 3, 4, 3, 2, 1, 2]
    for i in range(bars):
        c = prog[i % 4]; s = i * bar
        p = pad([m + 12 for m in c[1:4]], bar * 1.15, bright=1400)
        place(P[0], p, s, 0.9); place(P[1], np.roll(p, 300), s, 0.9)
        place(B[0], sub_bass(roots[i % 4], bar), s, 0.55); place(B[1], sub_bass(roots[i % 4], bar), s, 0.55)
        if i >= 1:
            for j, k in enumerate(arp_pat):
                m = c[k] + 12 + (12 if j == 4 else 0)
                st = pan(epiano(m, b * 1.6, 0.55 + 0.15 * (j % 2 == 0)), np.sin(j) * 0.5)
                place(M[0], st[0], s + j * b / 2); place(M[1], st[1], s + j * b / 2)
        if i >= 2:
            for beat in range(4):
                if beat in (0, 2): place(K[0], kick(0.55, soft=True), s + beat * b); place(K[1], kick(0.55, soft=True), s + beat * b)
                for sub in range(2):
                    sh = pan(shaker(0.7 if sub else 1.0), 0.3); place(K[0], sh[0], s + beat * b + sub * b / 2); place(K[1], sh[1], s + beat * b + sub * b / 2)
    M = delay(M, b * 0.75, 0.4, 0.25)
    mix = P * 0.5 + M * 0.55 + B * 0.6 + K * 0.6
    return master(reverb(mix, 3.0, 0.32))

# ---------- track 2: upbeat (round results) ----------
def upbeat(LEN):
    N = int(SR * LEN)
    bpm = 118; b = 60 / bpm; bar = 4 * b
    # F - C/E - Dm - Bb (bright, confident pop/house)
    prog = [[53, 57, 60, 65], [52, 55, 60, 64], [50, 57, 60, 65], [46, 53, 58, 62]]
    roots = [41, 40, 38, 46 - 12]
    n = N; D, Bs, C, L = stereo(n), stereo(n), stereo(n), stereo(n)
    bars = int(LEN / bar) + 1
    kicks = []
    hook = [(0, 72), (0.75, 69), (1.5, 72), (2.0, 74), (2.5, 72), (3.0, 69), (3.5, 67)]
    for i in range(bars):
        s = i * bar; c = prog[i % 4]; r = roots[i % 4]
        for beat in range(4):
            tb = s + beat * b
            place(D[0], kick(0.9), tb); place(D[1], kick(0.9), tb); kicks.append(tb)
            if beat in (1, 3): cl = clap(0.9); place(D[0], cl, tb); place(D[1], np.roll(cl, 200), tb)
            hh = pan(hat(0.8), 0.35); place(D[0], hh[0], tb + b / 2); place(D[1], hh[1], tb + b / 2)
            hh2 = pan(hat(0.35), -0.3); place(D[0], hh2[0], tb + b / 4 * 3); place(D[1], hh2[1], tb + b / 4 * 3)
            # offbeat bass
            bb = bass(r + (12 if beat == 3 else 0), b * 0.45, 0.9); place(Bs[0], bb, tb + b / 2); place(Bs[1], bb, tb + b / 2)
        # chord stabs on the off-beats
        for off in (0.5, 1.5, 2.25, 3.5):
            for m in c:
                st = pluck(m + 12, b * 0.6, 3500, 0.35)
                place(C[0], st, s + off * b, 0.6); place(C[1], np.roll(st, 150), s + off * b, 0.6)
        if i >= 2:
            for off, m in hook:
                m2 = m + (-2 if i % 4 == 3 and m == 72 else 0)
                st = pan(pluck(m2 + 12, b * 0.7, 7000, 0.6), 0.15)
                place(L[0], st[0], s + off * b); place(L[1], st[1], s + off * b)
    C = duck(C, kicks, 0.5); Bs = duck(Bs, kicks, 0.6)
    L = delay(L, b * 0.75, 0.35, 0.3)
    mix = D * 0.75 + Bs * 0.7 + reverb(C, 1.6, 0.25) * 0.5 + reverb(L, 1.8, 0.28) * 0.5
    return master(mix)

# ---------- track 3: building ("likely this week") ----------
def building(LEN):
    N = int(SR * LEN)
    bpm = 100; b = 60 / bpm; bar = 4 * b
    # Am - F - C - G, tension rising: pulse, then drums, then riser and snare roll into an impact
    prog = [[57, 60, 64], [53, 57, 60], [48, 55, 60, 64], [55, 59, 62]]
    roots = [45, 41, 36, 43]
    n = N; P, Pu, D, Fx = stereo(n), stereo(n), stereo(n), stereo(n)
    drop = max(2, min(8, round(0.62 * LEN / bar))) * bar   # the build lands ~60% in (8 bars, ~19 s, on a 30 s track)
    bars = int(LEN / bar) + 1
    for i in range(bars):
        s = i * bar; c = prog[i % 4]; r = roots[i % 4]
        bright = 900 + 2600 * min(i, 8) / 8 if s < drop else 4200
        p = pad([m for m in c] + [c[0] + 12], bar * 1.1, bright=bright)
        place(P[0], p, s, 0.8); place(P[1], np.roll(p, 400), s, 0.8)
        # 16th-note pulse, louder as it builds
        steps = 16
        for j in range(steps):
            vel = (0.25 + 0.6 * min(s / drop, 1)) * (1 if j % 4 == 0 else 0.6)
            m = c[j % len(c)] + 12
            st = pan(pluck(m, b / 4 * 0.9, 1200 + 4000 * min(s / drop, 1), vel), 0.4 * (1 if j % 2 else -1))
            place(Pu[0], st[0], s + j * b / 4); place(Pu[1], st[1], s + j * b / 4)
        if s >= 2 * bar:
            for beat in range(4):
                tb = s + beat * b
                if s < drop - bar:
                    if beat in (0, 2) or s >= 4 * bar: place(D[0], kick(0.75), tb); place(D[1], kick(0.75), tb)
                    if s >= 4 * bar: hh = pan(hat(0.6), 0.3); place(D[0], hh[0], tb + b / 2); place(D[1], hh[1], tb + b / 2)
                    if beat in (1, 3) and s >= 4 * bar: place(D[0], snare(0.6), tb); place(D[1], snare(0.6), tb)
                elif s >= drop:
                    place(D[0], kick(0.95), tb); place(D[1], kick(0.95), tb)
                    if beat in (1, 3): cl = clap(1.0); place(D[0], cl, tb); place(D[1], np.roll(cl, 200), tb)
                    for q in (0.5,): hh = pan(hat(0.9, open_=True), 0.3); place(D[0], hh[0], tb + b * q); place(D[1], hh[1], tb + b * q)
                    bb = bass(r, b * 0.9, 0.9); place(D[0], bb, tb, 0.8); place(D[1], bb, tb, 0.8)
    # last bar before the drop: snare roll speeding up + riser
    roll_start = drop - bar
    k = 0; tcur = roll_start
    while tcur < drop - 0.02:
        frac = (tcur - roll_start) / bar
        step = b / 2 if frac < 0.5 else b / 4 if frac < 0.8 else b / 8
        place(D[0], snare(0.35 + 0.6 * frac), tcur); place(D[1], snare(0.35 + 0.6 * frac), tcur)
        tcur += step
    r_ = riser(bar * 2); place(Fx[0], r_, drop - bar * 2); place(Fx[1], np.roll(r_, 500), drop - bar * 2)
    im = impact(); place(Fx[0], im, drop); place(Fx[1], im, drop)
    # a quiet gap right before the drop
    gap = int(0.12 * SR); i0 = int(drop * SR) - gap
    for buf in (P, Pu):
        buf[:, i0:i0 + gap] *= np.linspace(1, 0.15, gap)
    Pu = delay(Pu, b * 0.75, 0.3, 0.2)
    mix = reverb(P, 2.5, 0.3) * 0.5 + Pu * 0.45 + D * 0.7 + reverb(Fx, 2.5, 0.35) * 0.6
    return master(mix)



def track(mood, seconds):
    """Stereo float array (2, n) at SR, exactly `seconds` long, the same every time for the same mood and length."""
    global rng, TRANSPOSE
    mood, _, v = str(mood).partition(':')
    if mood not in MOODS: raise ValueError(f'Unknown mood {mood!r}; one of {MOODS}.')
    if not 3 <= seconds <= 180: raise ValueError(f'Music length {seconds:.1f} s is outside 3-180 s.')
    seed, TRANSPOSE = VARIANTS[int(v) % len(VARIANTS)] if v else VARIANTS[0]
    rng = np.random.default_rng(7 + seed)
    try: st = globals()[mood](seconds)
    finally: TRANSPOSE = 0
    return st[:, :int(SR * seconds)]


def save(st, path):
    pcm = (np.clip(st.T, -1, 1) * 32767 * 0.97).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


if __name__ == '__main__':
    save(track(sys.argv[1], float(sys.argv[2])), sys.argv[3])
