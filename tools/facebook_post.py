#!/usr/bin/env python3
"""Post to the DrawSight Facebook Page automatically, after each machine run.

Two kinds of post, each a picture card with a short caption and the site link in the first comment:
- every new IRCC round: its result and how DrawSight's forecast before it did;
- every Monday morning: the rounds expected that week, with each one's chance and forecast cutoff.
Needs FB_PAGE_ID and FB_PAGE_TOKEN (a long-lived Page access token with pages_manage_posts, pages_read_engagement,
pages_show_list and pages_manage_engagement). Without them it posts nothing and saves previews in --preview.
The Page's own recent posts are the record of what was posted (each carries "Round #N" or "Week of ..."), so a
failed or repeated run never posts the same thing twice.
Usage: facebook_post.py [--check] [--site site] [--preview DIR]
"""
import argparse, io, json, os, re, sys, urllib.error, urllib.parse, urllib.request, uuid
from datetime import date, datetime, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

GRAPH = 'https://graph.facebook.com/v26.0'
HOME = 'https://expressentrydrawsight.com/'
PAGES = {'CEC': 'cec-draws.html', 'French': 'french-draws.html', 'Healthcare': 'healthcare-draws.html',
         'PNP': 'pnp-draws.html', 'STEM': 'stem-draws.html', 'Trades': 'trade-draws.html'}
RECENT_DAYS = 7    # only rounds this recent are posted, so a first run never floods the Page with history
MAX_POSTS = 3
WEEK_MIN_CHANCE = 0.3
FONTS = Path(__file__).resolve().parent.parent / 'site/assets/fonts'
INK, PAPER, GOLD, SOFT, GREEN, RED = '#0F2347', '#F7F5F0', '#DCA744', '#B9C3D3', '#096A5C', '#B42318'


def day(iso):
    d = date.fromisoformat(iso)
    return f'{d:%B} {d.day}, {d.year}'


def headline_row(fc):
    rows = fc.get('rows') or []
    want = fc.get('models_size')
    return min(rows, key=lambda r: abs(r['size'] - want)) if rows and want else (rows[0] if rows else None)


# ---------- what to post ----------

def round_post(r, call=None):
    lines = [f"New Express Entry round: Round #{r['n']}, {day(r['date'])}",
             f"{r['name']}: {r['size']:,} invitations, lowest score invited {r['cutoff']}."]
    if call and call.get('forecast') is not None:
        miss = abs(round(call['forecast'] - r['cutoff']))
        lines.append(f"DrawSight's forecast before the round: {round(call['forecast'])} "
                     f"({miss} point{'' if miss == 1 else 's'} off, {'inside' if call.get('in_range') else 'outside'} our range).")
    lines += ['Where do you stand for the next round? Forecasts and score chances for every category are in the first comment.',
              'Source: IRCC. Forecasts are estimates, not guarantees. DrawSight is independent: not IRCC, not the Government of Canada, and not immigration advice.']
    return '\n'.join(lines)


def week_items(week):
    out = []
    for e in sorted(week.get('expected', []), key=lambda e: -(e.get('p_before_week') or 0)):
        row = headline_row(e.get('forecast') or {})
        if (e.get('p_before_week') or 0) >= WEEK_MIN_CHANCE and row:
            out.append(dict(name=e['name'], chance=e['p_before_week'], size=row['size'], cutoff=round(row['cutoff']),
                            low=row['low'], high=row['high']))
    return out[:4]


def week_post(monday, items):
    lines = [f'Week of {day(monday)}: the Express Entry rounds we expect']
    lines += [f"{i['name']}: {round(i['chance'] * 100)}% chance of a round; expected cutoff about {i['cutoff']} "
              f"for {i['size']:,} invitations (likely {i['low']} to {i['high']})." for i in items]
    lines += ["Every category, round size and your score's chances are in the first comment.",
              'Forecasts are estimates from past IRCC rounds, not guarantees. DrawSight is independent: not IRCC, not the Government of Canada, and not immigration advice.']
    return '\n'.join(lines)


def due(rounds, scorecard, week, posted_text, now):
    """Posts still to make, as (tag, caption, card maker, link)."""
    calls = {c['round']: c for c in scorecard.get('live', [])}
    out = []
    for r in sorted(rounds, key=lambda r: r['n']):
        if date.fromisoformat(r['date']) >= now.date() - timedelta(days=RECENT_DAYS) and not re.search(rf"Round #{r['n']}\b", posted_text):
            out.append((f"Round #{r['n']}", round_post(r, calls.get(r['n'])), lambda r=r: round_card(r, calls.get(r['n'])),
                        HOME + PAGES.get(r['type'], 'forecasts.html')))
    monday = (week or {}).get('monday')
    if monday == now.date().isoformat() and 8 <= now.hour < 13 and f'Week of {day(monday)}' not in posted_text:
        items = week_items(week)
        if items:
            out.append((f'Week of {day(monday)}', week_post(monday, items), lambda: week_card(monday, items), HOME + 'forecasts.html'))
    return out[:MAX_POSTS]


# ---------- picture cards ----------

def font(size, bold=False):
    return ImageFont.truetype(str(FONTS / f"atkinson-hyperlegible-latin-{700 if bold else 400}-normal.woff2"), size)


def wrap(d, text, f, width):
    lines = ['']
    for w in text.split():
        t = (lines[-1] + ' ' + w).strip()
        if d.textlength(t, font=f) <= width or not lines[-1]: lines[-1] = t
        else: lines.append(w)
    return lines


def canvas(label):
    im = Image.new('RGB', (1080, 1080), INK); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1080, 14], fill=GOLD)
    d.text((80, 80), label.upper(), font=font(36, True), fill=GOLD)
    d.text((80, 1010), 'DrawSight  ·  expressentrydrawsight.com', font=font(34, True), fill=GOLD, anchor='ls')
    return im, d


def png(im):
    b = io.BytesIO(); im.save(b, 'PNG'); return b.getvalue()


def round_card(r, call=None):
    im, d = canvas(f"Express Entry round #{r['n']}")
    d.text((80, 135), day(r['date']), font=font(44), fill=PAPER)
    y = 215
    for line in wrap(d, r['name'], font(58, True), 920)[:2]:
        d.text((80, y), line, font=font(58, True), fill=PAPER); y += 70
    d.text((80, y + 235), str(r['cutoff']), font=font(240, True), fill=PAPER, anchor='ls')
    d.text((80, y + 295), 'lowest score invited', font=font(44), fill=SOFT, anchor='ls')
    d.text((80, y + 365), f"{r['size']:,} invitations", font=font(52, True), fill=PAPER, anchor='ls')
    if call and call.get('forecast') is not None:
        miss = abs(round(call['forecast'] - r['cutoff'])); inside = call.get('in_range')
        d.rounded_rectangle([60, 790, 1020, 950], radius=24, fill=PAPER)
        d.text((100, 855), f"Our forecast before the round: {round(call['forecast'])}", font=font(44, True), fill=INK, anchor='ls')
        d.text((100, 915), f"{miss} point{'' if miss == 1 else 's'} off, {'inside' if inside else 'outside'} our range",
               font=font(40), fill=GREEN if inside else RED, anchor='ls')
    return png(im)


def week_card(monday, items):
    im, d = canvas('This week in Express Entry')
    d.text((80, 135), f'Week of {day(monday)}', font=font(52, True), fill=PAPER)
    y = 250
    for i in items:
        d.text((80, y), wrap(d, i['name'], font(46, True), 920)[0], font=font(46, True), fill=PAPER)
        d.text((80, y + 62), f"{round(i['chance'] * 100)}% chance of a round  ·  expected cutoff about {i['cutoff']}",
               font=font(36), fill=SOFT)
        d.text((80, y + 108), f"for {i['size']:,} invitations, likely {i['low']}–{i['high']}", font=font(36), fill=SOFT)
        y += 180
    d.text((80, 955), 'Forecasts are estimates, not guarantees.', font=font(30), fill=SOFT, anchor='ls')
    return png(im)


# ---------- Facebook ----------

def graph(verb, path, token, files=None, **params):
    params['access_token'] = token
    if files:  # multipart upload for a picture
        b = uuid.uuid4().hex; body = b''
        for k, v in params.items():
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        for k, (name, data) in files.items():
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{name}"\r\nContent-Type: image/png\r\n\r\n'.encode() + data + b'\r\n'
        req = urllib.request.Request(f'{GRAPH}/{path}', data=body + f'--{b}--\r\n'.encode(), method='POST',
                                     headers={'Content-Type': f'multipart/form-data; boundary={b}'})
    elif verb == 'POST':
        req = urllib.request.Request(f'{GRAPH}/{path}', data=urllib.parse.urlencode(params).encode(), method='POST')
    else:
        req = urllib.request.Request(f'{GRAPH}/{path}?{urllib.parse.urlencode(params)}')
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:  # report Meta's reason, never the token
        err = json.loads(e.read() or b'{}').get('error', {})
        raise RuntimeError(f"Facebook refused {verb} {path}: HTTP {e.code} {err.get('message', '')}") from None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--site', default='site'); ap.add_argument('--preview', default='')
    ap.add_argument('--check', action='store_true', help='confirm the Page key and picture upload work; nothing is shown on the Page')
    a = ap.parse_args()
    page, token = os.environ.get('FB_PAGE_ID', '').strip(), os.environ.get('FB_PAGE_TOKEN', '').strip()
    if a.check:
        if not (page and token): raise SystemExit('FB_PAGE_ID and FB_PAGE_TOKEN are not set.')
        print('Connected to Facebook Page:', graph('GET', page, token, fields='name').get('name'))
        last = json.load(open(f'{a.site}/data/rounds.json'))[-1]  # proves the card renders here and uploads, without showing it
        photo = graph('POST', f'{page}/photos', token, files={'source': ('card.png', round_card(last))}, published='false')
        graph('POST', photo['id'], token, method='delete')
        print('Test picture uploaded unpublished and deleted: posting works.'); return 0
    load = lambda f: json.load(open(f'{a.site}/data/{f}'))
    posted = ''
    if page and token:
        posted = '\n'.join(p.get('message', '') for p in graph('GET', f'{page}/posts', token, fields='message', limit=25).get('data', []))
    todo = due(load('rounds.json'), load('scorecard.json'), load('week.json').get('this_week'), posted, datetime.now())
    if not todo: print('Nothing new to post.'); return 0
    failed = 0
    for tag, caption, card, link in todo:
        if not (page and token):
            print(f'Facebook not set up; would post {tag}:\n{caption}\n')
            if a.preview:
                Path(a.preview).mkdir(parents=True, exist_ok=True)
                (Path(a.preview) / f"{re.sub(r'[^A-Za-z0-9]+', '-', tag)}.png").write_bytes(card())
            continue
        try:
            post = graph('POST', f'{page}/photos', token, files={'source': ('card.png', card())}, caption=caption)
            print('Posted', tag)
        except RuntimeError as e:
            print(e); failed += 1; continue
        try:  # the link goes in the first comment, which Facebook's feed favours over links in the post itself
            graph('POST', f"{post.get('post_id') or post['id']}/comments", token, message=f'Forecasts and your score chances: {link}')
        except RuntimeError as e:
            print('Posted without the link comment:', e)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
