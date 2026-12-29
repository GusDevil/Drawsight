#!/usr/bin/env python3
"""Subtitles in DrawSight's other live languages (i18n/languages.json: French, Hindi, Chinese) on its Facebook Reels.
The voice and the captions drawn on the video stay English; viewers pick a language in Facebook's caption menu.

1. motion_reel.reel() saves each rendered Reel's spoken lines with their timing beside the video (save_lines).
2. facebook_post, after posting a Reel, remembers its video id and lines in machine state 'subtitles' (remember).
3. claude_steps.reel_subtitles translates the lines still missing in each language: every number exactly as in the English,
   checked by the second model, saved in the same state ('tr': language -> English line -> translation).
4. Every Facebook posting run sends each remembered Reel the languages whose lines are all translated (upload_pending),
   with Graph POST /{video-id}/captions (an SRT file named <name>.<locale>.srt). A Reel waits up to KEEP_DAYS for its lines.
Instagram's publishing API has no caption tracks, so Instagram Reels keep the English captions only.
"""
import hashlib, json, os, re, tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINES = Path(os.environ.get('MOTION_CACHE', Path(tempfile.gettempdir()) / 'drawsight-motion')) / 'lines'
KEEP_DAYS = 14


def languages():
    """[(code, Facebook locale)] of the live languages."""
    reg = json.loads((ROOT / 'i18n/languages.json').read_text())
    return [(l['code'], l['fb_locale']) for l in reg['languages'] if l['status'] == 'live']


def key(video):
    return hashlib.sha256(video).hexdigest()[:24]


def save_lines(video, sentences):
    """The Reel's shown lines with their start and end (seconds), beside the render, for remember()."""
    rows = [{'start': s['start'], 'end': s['end'], 'text': ' '.join(str(s.get('show') or '').split())} for s in sentences if s.get('show')]
    LINES.mkdir(parents=True, exist_ok=True)
    (LINES / f'{key(video)}.json').write_text(json.dumps(rows, ensure_ascii=False))


def lines_of(video):
    p = LINES / f'{key(video)}.json'
    return json.loads(p.read_text()) if p.is_file() else None


def numbers(text):
    """The numbers a line states, as written in English (1,590 and 1 590 and 1590 are the same number)."""
    t = re.sub(r'(?<=\d)[,\s\u00a0\u202f](?=\d{3}(?!\d))', '', text)
    return sorted(re.findall(r'\d+(?:[.,]\d+)?', t.replace(',', '.')))


def stamp(t):
    ms = round(t * 1000)
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def srt(rows, tr):
    """The SRT text in one language, or None if any line has no translation yet."""
    if not rows or any(r['text'] not in tr for r in rows):
        return None
    return '\n'.join(f"{i}\n{stamp(r['start'])} --> {stamp(r['end'])}\n{tr[r['text']]}\n" for i, r in enumerate(rows, 1))


def load(state):
    s = state or {}
    return {'pending': s.get('pending', {}), 'tr': s.get('tr', {})}


def remember(state, video_id, video, today):
    """Adds a posted Reel to the pending list (if its lines were saved); returns the new state."""
    s, rows = load(state), lines_of(video)
    if rows:
        s['pending'][str(video_id)] = {'at': today.isoformat(), 'lines': rows, 'done': []}
    return s


def missing(state):
    """{language: [English lines without a translation]} for the pending Reels."""
    s = load(state)
    want = {r['text'] for p in s['pending'].values() for r in p['lines']}
    return {code: sorted(t for t in want if t not in s['tr'].get(code, {})) for code, _ in languages()}


def upload_pending(state, send, today):
    """Sends every pending Reel the languages now complete; `send(video_id, filename, srt_bytes)` does the upload.
    Returns the new state: finished and expired Reels are dropped, a failed send is tried again next run."""
    s = load(state)
    langs = languages()
    for vid, p in list(s['pending'].items()):
        for code, locale in langs:
            if code in p['done']:
                continue
            text = srt(p['lines'], s['tr'].get(code, {}))
            if text is None:
                continue
            try:
                send(vid, f'drawsight.{locale}.srt', text.encode())
                p['done'].append(code)
                print(f'Subtitles ({code}) added to Reel {vid}.')
            except Exception as e:   # never stops posting; tried again next run
                print(f'Subtitles ({code}) not added to Reel {vid}: {e}')
        if set(p['done']) >= {c for c, _ in langs} or date.fromisoformat(p['at']) < today - timedelta(days=KEEP_DAYS):
            del s['pending'][vid]
    used = {r['text'] for p in s['pending'].values() for r in p['lines']}
    if len(s['tr']) and sum(len(v) for v in s['tr'].values()) > 3000:   # keep the state small: lines no pending Reel needs go first
        s['tr'] = {c: {k: v for k, v in t.items() if k in used} for c, t in s['tr'].items()}
    return s


if __name__ == '__main__':
    rows = [{'start': 0.5, 'end': 2.25, 'text': 'Round 461 invited 3,500 people.'}, {'start': 2.4, 'end': 4.0, 'text': 'Cutoff 515.'}]
    tr = {'Round 461 invited 3,500 people.': 'La ronde 461 a invité 3 500 personnes.', 'Cutoff 515.': 'Note limite : 515.'}
    out = srt(rows, tr)
    assert out.startswith('1\n00:00:00,500 --> 00:00:02,250\nLa ronde 461'), out
    assert srt(rows, {}) is None
    assert numbers('3,500 et 1 590 $') == numbers('3 500 and 1,590') == ['1590', '3500']
    print('subtitles: self-check passed')
