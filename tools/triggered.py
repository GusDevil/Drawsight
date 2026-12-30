#!/usr/bin/env python3
"""Triggered posts as episodes (owner, Dec 30, 2026): the post that goes out the moment official data changes, written by code from
IRCC's data, to the same rulebook and through the same gates (tools/gates.py) as every other video. No Claude is needed to fill them.

Families, what triggers each, and what it fills:
- round:    a new round on IRCC's rounds page (site/data/rounds.json gains a row). Its type and name, date and time in Toronto time,
            invitations, lowest score invited, tie-breaking rule, the same type's two rounds before it (with dates), and what it means.
- pool:     a new CRS score distribution (site/data/pool.json 'latest' changes). Total in the pool, the top bands, the change since the
            last snapshot, and what a band means.
- news:     an IRCC announcement (tools/facebook_post.py news items). The official title, its date, one plain line of what it says;
            the link goes in the Facebook first comment.
- category: a change to the category list or a category's rules (site/data/categories_2026.json). What changed, who it affects.
- forecast: a new weekly forecast (site/data/week.json). The likeliest rounds next week as DrawSight's estimate, never a promise.
Each family has 3 packagings (setting, cast, hook and line pools), picked by the item's id so a week of rounds doesn't look the same.
These jump the queue (urgent): they post as soon as they're made and approved, at any hour.
Template wording is reviewed once, as a template (TEMPLATE_REVIEW below, filled only by an independent reviewer's verdict).
"""
import hashlib, json, re, sys
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
ET = ZoneInfo('America/Toronto')

# Ian approves each family's wording once (content/approvals.json 'templates', his words quoted). An approved family's posts pass the
# script gate with no Claude; the render checks, and Claude's frame review when Claude is there, still apply. Approval is tied to the
# family's wording (a hash of its code): any change to the wording needs his approval again. Without approval, rounds, news and pool data
# keep their existing posts.
FAMILIES = {'round': 'round_bp', 'pool': 'pool_bp', 'news': 'news_bp'}

ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'twenty thirty forty fifty sixty seventy eighty ninety'.split()


def words(n):
    """A number as Pin says it: 688 'six eighty-eight', 717 'seven seventeen', 2,500 'two thousand five hundred', 6,000 'six thousand'."""
    n = int(n)
    def two(x): return ONES[x] if x < 20 else TENS[x // 10 - 2] + ('' if x % 10 == 0 else '-' + ONES[x % 10])
    if n < 100: return two(n)
    if n < 1000:
        h, r = divmod(n, 100)
        return f'{ONES[h]} hundred' if r == 0 else f'{ONES[h]} {two(r)}' if r >= 10 else f'{ONES[h]} oh {ONES[r]}'
    t, r = divmod(n, 1000)
    head = f'{words(t)} thousand'
    if r == 0: return head
    h, rest = divmod(r, 100)
    return f"{head} {ONES[h]} hundred" + (f' {two(rest)}' if rest else '') if h else f'{head} and {two(r)}'


def count(n):
    """A count of people: 717 'seven hundred seventeen' (a score stays 'six eighty-eight')."""
    n = int(n)
    if 100 <= n < 1000 and n % 100:
        h, r = divmod(n, 100); return f'{ONES[h]} hundred {words(r)}'
    return words(n)


def amount(n):
    """A count as said in a sentence: 234,258 'about two hundred thirty-four thousand'; under 10,000 exactly."""
    n = int(n)
    if n < 10000: return count(n)
    t = round(n / 1000)
    h, r = divmod(t, 100)
    return 'about ' + ((f'{ONES[h]} hundred ' if h else '') + (words(r) if r else '')).strip() + ' thousand'


def pick(seed, options):
    return options[int(hashlib.sha256(str(seed).encode()).hexdigest(), 16) % len(options)]


def et(stamp):
    """IRCC's UTC stamp ('2026-12-07T11:14:56Z' or '2026-12-07 11:14:56') as Toronto time: 'Dec 7, 6:14 AM ET'."""
    d = datetime.fromisoformat(stamp.replace('Z', '+00:00').replace(' ', 'T'))
    d = d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d
    return d.astimezone(ET).strftime('%b %-d, %-I:%M %p ET')


def day(iso):
    return date.fromisoformat(iso[:10]).strftime('%b %-d, %Y')


ORD = ('first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth '
       'seventeenth eighteenth nineteenth twentieth').split()


def nth(n):
    """5 'fifth', 23 'twenty-third', 30 'thirtieth'."""
    if n <= 20: return ORD[n - 1]
    t, r = divmod(n, 10)
    return (TENS[t - 2][:-1] + 'ieth') if r == 0 else f'{TENS[t - 2]}-{ORD[r - 1]}'


def day_say(iso):
    """'2026-12-13' as Pin says it: 'December thirteenth'."""
    d = date.fromisoformat(iso[:10]); return f"{d.strftime('%B')} {nth(d.day)}"


def et_say(stamp):
    """IRCC's UTC stamp as Pin says it, in Toronto time: 'December seventh, six fourteen in the morning, Eastern'."""
    d = datetime.fromisoformat(stamp.replace('Z', '+00:00').replace(' ', 'T'))
    d = (d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d).astimezone(ET)
    h = d.hour % 12 or 12
    m = '' if d.minute == 0 else f' oh {ONES[d.minute]}' if d.minute < 10 else f' {words(d.minute)}'
    part = 'in the morning' if d.hour < 12 else 'in the afternoon' if d.hour < 18 else 'in the evening'
    return f"{d.strftime('%B')} {nth(d.day)}, {ONES[h]}{m} {part}, Eastern"


def band_say(b):
    """'501-600' as said: 'five oh one and six hundred'."""
    lo, hi = b.split('-'); return f'{words(lo)} and {words(hi)}'


def L(say, show=None, pause=0.3):
    return {'say': say, **({'show': show} if show else {}), 'pause': pause}


FOLLOW = {'text': 'Follow: every round, explained the day it lands.', 'say': 'Follow, | and get every round explained, | the day it lands.'}


def round_bp(r, rounds, when=None):
    """A round, explained: what it was, the four lines that matter, how it compares, and what it means for the viewer."""
    same = [x for x in rounds if x['type'] == r['type'] and x['n'] < r['n']][-2:]
    v = pick(r['n'], [('office', 'luc', 'Luc'), ('kitchen', 'rosa', 'Rosa'), ('night', 'kai', 'Kai')])
    name, kind = r['name'].split(',')[0], r['type']
    hook = pick(r['n'] + 1, [
        (['Round', str(r['n']), 'just', 'landed.'], [3], f"Round {words(r['n'])} just landed. | Here's what it says.", f"Round {r['n']} just landed. | Here's what it says."),
        ([str(r['cutoff']), 'was', 'the', 'line.'], [0], f"{words(r['cutoff']).capitalize()} was the line this time. | Here's what that means.", f"{r['cutoff']} was the line this time. | Here's what that means."),
        ([f"{r['size']:,}", 'invited.'], [0], f"{count(r['size']).capitalize()} people were just invited. | Here's who, and how.", f"{r['size']:,} people were just invited. | Here's who, and how."),
    ])
    when = when or (et(r['when']) if r.get('when') else day(r['date']))
    when_say = et_say(r['when']) if r.get('when') else day_say(r['date'])
    scenes = [
        {'id': 's1', 'kind': 'hook', 'setting': v[0], 'words': hook[0], 'gold': hook[1], 'big': str(r['cutoff']), 'prop': 'phone',
         'phone_title': 'Rounds of invitations', 'lines': [L(hook[2], hook[3], 0.5)]},
        {'id': 's2', 'kind': 'character', 'setting': v[0], 'cast': v[1], 'name': v[2], 'face': 'calm', 'prop': 'phone', 'pin_mood': 'happy', 'pin_pose': 'point',
         'lines': [L(f"{v[2]} sees the alert. | A {name} round.", f"{v[2]} sees the alert. | A {name} round.")]},
        {'id': 's3', 'kind': 'cards', 'title': f"Round {r['n']} · {name}"[:40], 'items': [
            {'label': 'Date and time', 'line': when}, {'label': 'Invitations', 'line': f"{r['size']:,}"},
            {'label': 'Lowest score invited', 'line': f"CRS {r['cutoff']}"}],
         'lines': [L('First, three lines.', pause=0.4),
                   L(f"When it happened. | {when_say}.", f'When it happened. | {when}.'),
                   L(f"How many were invited. | {count(r['size']).capitalize()}.", f"How many were invited. | {r['size']:,}."),
                   L(f"The lowest score invited. | {words(r['cutoff']).capitalize()}. | The C R S score of the last person in.",
                     f"The lowest score invited. | {r['cutoff']}. | The CRS score of the last person in.")]
},
        {'id': 's4', 'kind': 'reset', 'words': ['Only', 'if', "you're", 'in', 'it.'], 'gold': [0], 'tone': 'spot',
         'lines': [L(f"But here's the part people miss. | This was a {name} round. | It only invites people who qualify for it.", pause=0.5)]},
    ]
    more = ([L(f"Rank needed. | {count(r['rank']).capitalize()} or above. | That's your place in the pool, against everyone else. | It helps when scores are tied or bunched.",
                f"Rank needed. | {r['rank']:,} or above. | That's your place in the pool, against everyone else. | It helps when scores are tied or bunched.")] if r.get('rank') else []) \
        + ([L(f"And the tie-breaking rule. | If more than one person | has the lowest score, | the cut-off is based on | the date and time | they submitted their profile. | Here, before {et_say(r['tie'])}.",
              f"And the tie-breaking rule. | If more than one person | has the lowest score, | the cut-off is based on | the date and time | they submitted their profile. | Here, before {et(r['tie'])}.")] if r.get('tie') else [])
    if more:
        scenes.append({'id': 's4b', 'kind': 'cards', 'title': 'The rest of the round', 'items':
            ([{'label': 'Rank needed', 'line': f"{r['rank']:,} or above"}] if r.get('rank') else []) + ([{'label': 'Tie-breaking rule', 'line': et(r['tie'])}] if r.get('tie') else []),
            'lines': more})
    if same:
        scenes.append({'id': 's5', 'kind': 'bars', 'title': f'{name}: the last three', 'items': [
            {'value': x['cutoff'], 'label': str(x['cutoff']), 'sub': day(x['date'])[:-6]} for x in same + [r]],
            'lines': [L('The last three like it, | this one included:', pause=0.4)] + [L(f"{words(x['cutoff'])} on {day_say(x['date'])}.", f"{x['cutoff']} on {day(x['date'])[:-6]}.", 0.2) for x in same + [r]]})
    scenes.append({'id': 's6', 'kind': 'cards', 'title': 'What it means for you', 'items': [
        {'label': 'In this group?', 'line': 'Compare your score with its lowest score'}, {'label': 'At or above it?', 'line': 'Check your account'}, {'label': 'Not in it?', 'line': 'This cutoff is not your bar'}],
        'lines': [L(f"So, | if you qualify for the {name}, | compare your score with {words(r['cutoff'])}.", f"So, | if you qualify for the {name}, | compare your score with {r['cutoff']}."),
                  L(f"If your score was at or above {words(r['cutoff'])}, | in a round you qualify for, | check your account. | That's where an invitation would be.",
                    f"If your score was at or above {r['cutoff']}, | in a round you qualify for, | check your account. | That's where an invitation would be."),
                  L("If you don't qualify, | this number isn't your bar. | Watch for the rounds | you can be invited in.")]})
    return {'id': f"round-{r['n']}", 'title': f"Round {r['n']}: {name}"[:58], 'mood': 'calm', 'scenes': scenes,
            'ask': {'text': 'Were you above this cutoff?', 'say': 'Were you above this cutoff? | Tell us below.'}, 'follow': FOLLOW,
            'caption': f"Round {r['n']}: {name}, {day(r['date'])}.\n{r['size']:,} invited, lowest score {r['cutoff']}.\nWhat each line means, and whether it's your bar.",
            'facts': [{'claim': 'round fields and numbers', 'fact_id': 'rounds_fields'}, {'claim': 'category and program rounds', 'fact_id': 'ee_categories'}],
            'legal': {'example': v[2], 'estimate': False, 'check': False, 'source': 'IRCC, canada.ca (rounds of invitations)'}, 'family': 'round'}


def pool_bp(pool):
    """A new CRS score distribution, explained: how many are in the pool, where they sit, what moved, and what a band means."""
    a = pool['latest']; s = pool.get('series') or []
    prev = s[-2] if len(s) >= 2 else None
    v = pick(a['asof'], [('spot', 'mei', 'Mei'), ('hall', 'ravi', 'Ravi'), ('rooftop', 'noor', 'Noor')])
    top = [('501-600', a['bands']['501-600']), ('491-500', a['bands']['491-500']), ('481-490', a['bands']['481-490'])]
    lines_moved = []
    if prev and '501-600' in prev:
        d = a['bands']['501-600'] - prev['501-600']
        lines_moved = [L(f"Since the last snapshot, | the five oh one to six hundred band | {'grew' if d > 0 else 'shrank'} by {amount(abs(d))}.",
                         f"Since the last snapshot, | the 501 to 600 band | {'grew' if d > 0 else 'shrank'} by {abs(d):,}.")]
    scenes = [
        {'id': 's1', 'kind': 'hook', 'setting': v[0], 'words': [f"{a['total']:,}", 'people', 'in', 'the', 'pool.'], 'gold': [0], 'big': f"{a['total'] // 1000}k", 'prop': 'none',
         'lines': [L(f"{amount(a['total']).capitalize()} people | are in the pool.", f"About {round(a['total'] / 1000)},000 people | are in the pool.", 0.5)]},
        {'id': 's2', 'kind': 'character', 'setting': v[0], 'cast': v[1], 'name': v[2], 'face': 'calm', 'pin_mood': 'happy', 'pin_pose': 'point',
         'lines': [L(f"{v[2]} wants to know | how many sit near her score. | Here's where they all are.")]},
        {'id': 's3', 'kind': 'bars', 'title': f"CRS bands · {day(a['asof'])[:-6]}", 'items': [{'value': n, 'label': b, 'sub': f'{n:,}'} for b, n in top],
         'lines': [L(f"I R C C publishes this with each round. | The snapshot from {day_say(a['asof'])}.", f"IRCC publishes this with each round. | The snapshot from {day(a['asof'])}.", 0.4)] +
                  [L(f"{amount(n).capitalize()} | between {band_say(b)}.", f"{n:,} | between {b.replace('-', ' and ')}.", 0.2) for b, n in top[:2]]},
        {'id': 's4', 'kind': 'reset', 'words': ['Bands', 'move', 'every', 'week.'], 'gold': [1], 'tone': 'spot',
         'lines': [L("But a band isn't a queue. | New profiles join, | and invited ones leave, | every week.", pause=0.5)]},
        {'id': 's4b', 'kind': 'bars', 'title': 'Near the top', 'items': [{'value': n, 'label': b, 'sub': f'{n:,}'} for b, n in top],
         'lines': [L(f"And {amount(top[2][1])} | between {band_say(top[2][0])}.", f"And {top[2][1]:,} | between {top[2][0].replace('-', ' and ')}.", 0.3)] + lines_moved},
        {'id': 's5', 'kind': 'cards', 'title': 'Reading it for you', 'items': [
            {'label': 'Find your band', 'line': 'Your CRS score sits in one of these bands'}, {'label': 'Above you', 'line': 'Everyone in higher bands is ahead in general rounds'}],
         'lines': [L('To read it for yourself, | find the band your score is in.'), L('In a general round, | everyone in the bands above you | ranks ahead of you.')]},
    ]
    return {'id': f"pool-{a['asof']}", 'title': f"The pool on {day(a['asof'])[:-6]}"[:58], 'mood': 'calm', 'scenes': scenes,
            'ask': {'text': 'Which band are you in?', 'say': 'Which band are you in? | Tell us below.'}, 'follow': FOLLOW,
            'caption': f"{a['total']:,} people in the Express Entry pool on {day(a['asof'])}.\nWhere they sit, what moved, and how to read it for your score.",
            'facts': [{'claim': 'pool distribution', 'fact_id': 'rounds_fields'}], 'legal': {'example': v[2], 'estimate': False, 'check': False,
            'source': 'IRCC, canada.ca (CRS score distribution)'}, 'family': 'pool'}


def spoken(text):
    """IRCC's own words, said: years and counts in words, 'IRCC' and 'CRS' letter by letter (the voice refuses digits)."""
    text = re.sub(r'\b(20)(\d\d)\b', lambda m: f"twenty {words(int(m.group(2)))}", text)
    text = re.sub(r'\d[\d,]*', lambda m: count(int(m.group(0).replace(',', ''))), text.replace('%', ' percent'))
    return text.replace('IRCC', 'I R C C').replace('CRS', 'C R S')


def chunk(text, n=7):
    """A sentence broken into caption phrases of at most n words."""
    w = text.split(); return ' | '.join(' '.join(w[i:i + n]) for i in range(0, len(w), n))


def news_bp(item):
    """An IRCC announcement: its official title and date, one plain line of what it says, and who it's for. The link goes in the
    Facebook first comment. `item`: {'id', 'title', 'date', 'line' (one plain sentence from the notice), 'who' (who it affects)}."""
    v = pick(item['id'], [('office', 'amara', 'Amara'), ('kitchen', 'yusuf', 'Yusuf'), ('bedroom', 'ines', 'Ines')])
    scenes = [
        {'id': 's1', 'kind': 'hook', 'setting': v[0], 'words': ['IRCC', 'just', 'posted', 'this.'], 'gold': [0], 'prop': 'phone', 'phone_title': 'IRCC news',
         'lines': [L('I R C C posted an update. | Here it is, plainly.', 'IRCC posted an update. | Here it is, plainly.', 0.5)]},
        {'id': 's2', 'kind': 'character', 'setting': v[0], 'cast': v[1], 'name': v[2], 'face': 'calm', 'prop': 'phone', 'pin_mood': 'happy', 'pin_pose': 'point',
         'lines': [L(f"{v[2]} saw the headline, | and wants to know what it means.")]},
        {'id': 's3', 'kind': 'quote', 'quote': item['title'][:118], 'source': f"IRCC, {day(item['date'])}",
         'lines': [L(f"The official title. | Posted on {day_say(item['date'])}.", f"The official title. | Posted on {day(item['date'])}.", 0.4),
                   L(chunk(spoken(item['title'])), chunk(item['title']), 0.5)]},
        {'id': 's4', 'kind': 'reset', 'words': ['What', 'it', 'says.'], 'gold': [2], 'tone': 'spot', 'lines': [L(item.get('say_line') or chunk(spoken(item['line'])), chunk(item['line']), 0.5)]},
        {'id': 's5', 'kind': 'cards', 'title': 'Who it affects', 'items': [{'label': 'Who', 'line': (item.get('who') or 'See the notice for who it applies to')[:52]}, {'label': 'Read it in full', 'line': 'The notice is in the first comment'}],
         'lines': [L(item.get('say_who') or spoken(item.get('who') or 'The notice says who it applies to.'), item.get('who') or 'The notice says who it applies to.'), L('Read the full notice | before you act on it.')]},
    ]
    return {'id': f"news-{item['id']}", 'title': item['title'][:58], 'mood': 'calm', 'scenes': scenes,
            'ask': {'text': 'Does this change anything for you?', 'say': 'Does this change anything for you? | Tell us below.'}, 'follow': FOLLOW,
            'caption': f"IRCC update, {day(item['date'])}: {item['title']}\n{item['line']}", 'facts': [{'claim': 'the notice', 'fact_id': 'rounds_fields'}],
            'legal': {'example': v[2], 'estimate': False, 'check': True, 'source': 'IRCC, canada.ca'}, 'family': 'news'}


def validate():
    """Fill every family from the repo's real data and check each against the standard (the samples' self-test)."""
    import blueprint
    rounds = json.load(open(ROOT / 'site/data/rounds.json')); pool = json.load(open(ROOT / 'site/data/pool.json'))
    r457 = next(r for r in rounds if r['n'] == 457)
    out = {'round': round_bp({**r457, 'when': '2026-12-07T11:14:56Z', 'tie': '2026-10-09T17:41:43Z'}, rounds), 'pool': pool_bp(pool)}
    return {k: blueprint.check(v) for k, v in out.items()}, out


if __name__ == '__main__':
    bad, out = validate()
    print(json.dumps(bad, indent=1))
    for k, v in out.items(): (ROOT / f'content/episodes/test-trigger-{k}.json').write_text(json.dumps(v, indent=1, ensure_ascii=False))


def wording(family):
    """The hash Ian's approval of a family is tied to: the code that writes its words."""
    import inspect
    return hashlib.sha256(inspect.getsource(globals()[FAMILIES[family]]).encode()).hexdigest()[:16]


def approval(family):
    """Ian's recorded approval of this family's current wording, as the saved review the gates read, or None."""
    try: rec = json.loads((ROOT / 'content/approvals.json').read_text()).get('templates', {}).get(family)
    except (OSError, ValueError): return None
    if not rec or not rec.get('words') or rec.get('wording') != wording(family): return None
    return {'template': family, 'approved_by': rec.get('by'), 'words': rec['words'], 'message': rec.get('message')}


def ircc_times(n):
    """Round n's time and tie-break time from IRCC's rounds data (UTC stamps), or {} when it can't be read."""
    import urllib.request
    try:
        with urllib.request.urlopen('https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json', timeout=20) as f:
            d = next((x for x in json.load(f)['rounds'] if str(x.get('drawNumber')) == str(n)), None)
        if not d: return {}
        ts = lambda v: datetime.strptime(v.strip(), '%B %d, %Y at %H:%M:%S UTC').strftime('%Y-%m-%dT%H:%M:%SZ')
        out = {}
        for k, f in (('when', 'drawDateTime'), ('tie', 'drawCutOff')):
            try: out[k] = ts(d[f])
            except (KeyError, ValueError, AttributeError): pass
        return out
    except Exception as e:
        print('IRCC round times unreadable:', repr(e)[:120]); return {}


def upgrade(todo, rounds, pool, news, platform):
    """For Reels: each round, pool or IRCC news post whose family Ian approved becomes its template video. If the video can't be made
    or fails a gate, the existing post goes out instead. Never raises."""
    import blueprint
    out = []
    for t in todo:
        try:
            tag, fam, bp = t[0], None, None
            if (m := re.match(r'Round #(\d+)$', tag)) and (rv := approval('round')):
                r = next(x for x in rounds if x['n'] == int(m.group(1))); fam = rv
                bp = round_bp({**r, **ircc_times(r['n'])}, rounds)
            elif tag.startswith('Express Entry pool on') and (rv := approval('pool')):
                fam, bp = rv, pool_bp(pool)
            elif tag.startswith('IRCC update:') and (rv := approval('news')):
                i = next(x for x in news or [] if tag == f"IRCC update: {x['title'][:150]}")
                first = re.split(r'(?<=[.!?])\s', i['summary'].strip())[0]
                fam, bp = rv, news_bp({'id': hashlib.sha256(i['link'].encode()).hexdigest()[:10], 'title': i['title'], 'date': i['published'][:10], 'line': first})
            if bp and not blueprint.check(bp):
                bp['review'] = fam
                old = t[2]
                def make(bp=bp, old=old):
                    try: return blueprint.video(bp)
                    except Exception as e: print(f"Template video for '{bp['id']}' not used ({e}); the existing post goes out."); return old()
                t = (t[0], t[1], make, *t[3:])
        except Exception as e:
            print('Template step skipped for', t[0][:60], repr(e)[:120])
        out.append(t)
    return out
