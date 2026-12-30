#!/usr/bin/env python3
"""Tomorrow's six full-frame episodes (Dec 30 scripts, v2; the 60-day clock v3), each rendered by tools/episode.py.
Every fact is IRCC's, on canada.ca, checked Dec 29-30, 2026; numbers marked as estimates are DrawSight's own forecast (site/data/week.json).
Kokoro reads "I R C C" letter by letter; SHOW gives the caption text where it differs. A | in a line forces a caption break.
Usage: episodes.py NAME OUT.mp4   (NAME: clock, letter, refresh, elena, doors, countdown)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import episode  # noqa: E402

IRCC = 'I R C C'


def show(lines):
    """Caption text: IRCC as a word, numbers as digits where the voice spells them."""
    swaps = [(IRCC, 'IRCC'), ('sixty', '60'), ('fifty-nine', '59'), ('eighteen', '18'), ('ten years', '10 years'), ('Day three', 'Day 3'),
             ('three days', '3 days'), ('six months', '6 months'), ('six hundred', '600'), ('one nineteen', '119'), ('seven nineteen', '719'),
             ('C R S', 'CRS'), ('twenty twenty-seven', '2027'), ('E C A', 'ECA'), ('twenty-five', '25'), ('One. ', '1. '), ('Two. ', '2. '), ('Three. ', '3. '), ('Four. ', '4. '), ('Five. ', '5. '), ('Six. ', '6. '), ('two years', '2 years'), ('five years', '5 years'), ('N C L C', 'NCLC'), ('Three fourteen', '314'), ('Four seventy-six', '476'), ('NCLC seven', 'NCLC 7'), ('four abilities', '4 abilities'), ('Thirty-nine', '39'), ('A hundred', '100'), ('Seven sixty-one', '761'), ('Six seventy-three', '673'), ('six eighty-eight', '688'), ('Six eighty-eight', '688'),
             ('ninety percent', '90%'), ('January fourth to eighth', 'January 4 to 8'), ('four seventy-six', '476'), ('four fourteen', '414'),
             ('three fourteen', '314'), ('twelve months', '12 months'), ('three years', '3 years'), ('fifty', '50'), ('twelve', '12')]
    out = {}
    for _, text, *_ in lines:
        s = text
        for a, b in swaps: s = s.replace(a, b)
        if s != text: out[text] = s
    return out


def starts(lines, scene):
    return [l['start'] for l in lines if l['scene'] == scene]


# ---------------------------------------------------------------- 8 PM: the 60-day clock (v3)
CLOCK = [
    ('hook', "This email gives you sixty days. | Here's how not to lose it.", 1.0, 0.7),
    ('joy', 'Aminata waited months for this. | Let her have the moment.', 1.02, 0.3),
    ('what', f'An invitation to apply means {IRCC} wants | your full permanent residence application.', 1.02, 0.35),
    ('what', 'Not a profile this time. | The real thing, with proof.', 1.0, 0.2),
    ('form', f'Day fifty-nine. {IRCC} says, | start the form right away. | Then you get a checklist made for you.', 1.02, 0.35),
    ('papers', 'Your passport, | the same one as in your profile.', 1.04, 0.3),
    ('papers', 'Proof of work experience, | like reference letters.', 1.04, 0.15),
    ('papers', 'Proof of funds, | for most applicants.', 1.04, 0.15),
    ('papers', f'A medical exam, | from an {IRCC} panel physician.', 1.04, 0.15),
    ('papers', 'And certified translations | for anything not in English or French.', 1.04, 0.15),
    ('crisis', "And then, | there's the one that sinks people.", 0.95, 0.6),
    ('map', 'Police certificates. | One from every country you stayed in | for six months in a row or more, | in the last ten years, | from age eighteen.', 1.02, 0.4),
    ('map', f'{IRCC} says | they can take a long time to get.', 0.98, 0.2),
    ('twist', 'But Aminata asked for hers months ago, | while she was still in the pool.', 1.0, 0.5),
    ('twist', f"That's {IRCC}'s own tip.", 0.98, 0.15),
    ('late', f'If one is still late, | {IRCC} asks for a letter of explanation | and proof you tried. | An officer decides.', 1.02, 0.35),
    ('submit', 'Fees paid. | Submitted. | With three days to spare.', 1.0, 0.4),
    ('fork', 'Miss day sixty, | and the invitation expires. | Your profile is removed from the pool.', 1.0, 0.5),
    ('fork', f"Can't make it? | Decline, and you go back into the pool. | But {IRCC} says | there's no guarantee of another invitation.", 1.02, 0.25),
    ('ask', 'Which document took you longest? | Tell us below.', 1.0, 0.45),
    ('outro', "Save this for your day sixty. | And follow, | so you're ready before it comes.", 1.0, 0.35),
]


def clock_cues(sc, lines):
    s = lambda k: sc[k]['start']
    c = [(0.05, 'heart'), (0.1, 'notif'), (0.5, 'boom'), (s('joy') - 0.15, 'whoosh'), (s('joy') + 0.4, 'pop'),
         (s('what'), 'slam'), (s('what') + 1.0, 'tick'), (s('what') + 2.0, 'tick'), (s('form') - 0.1, 'whoosh'), (s('form') + 0.25, 'flip')]
    c += [(x - 0.25, 'flip') for x in starts(lines, 'papers')]
    c += [(s('crisis'), 'scratch'), (s('crisis') + 0.5, 'heart'), (s('crisis') + 1.3, 'heart'), (s('map') - 0.1, 'whoosh')]
    tw = sc['twist']; c += [(tw['start'], 'riser'), (tw['start'] + (tw['end'] - tw['start']) * 0.55, 'chime')]
    c += [(s('late') + 0.05, 'flip'), (s('late') + 1.25, 'flip'), (s('late') + 2.6, 'stamp')]
    c += [(s('submit') + 0.95, 'tap'), (s('submit') + 1.15, 'pop'), (s('fork') - 0.1, 'whoosh')]
    c += [(x - 0.2, 'door') for x in starts(lines, 'fork')[1:]]
    c += [(s('ask') + 0.1, 'ding'), (s('outro') - 0.1, 'whoosh')]
    return sorted(c)


def clock_music(sc, lines):
    s = lambda k: sc[k]['start']
    return [(0, 0.0), (s('joy') - 0.1, 0.0), (s('joy'), 1.3), (s('what'), 0.0), (s('form') - 0.2, 0.0), (s('form') + 0.6, 0.9),
            (s('crisis') - 0.05, 0.9), (s('crisis'), 0.0), (s('twist') + 0.3, 0.0), (s('twist') + 1.5, 1.0), (s('submit') + 1.0, 1.0),
            (s('submit') + 1.3, 1.5), (s('fork'), 0.8), (sc['outro']['end'], 1.2)]


# ---------------------------------------------------------------- 9 AM: the 600-point letter (Rosa)
LETTER = [
    ('hook', 'One letter just added six hundred points | to her score.', 1.0, 0.6),
    ('meet', 'Meet Rosa. | A cook. | Long shift. | And then, this.', 0.97, 0.4),
    ('gauge', 'A provincial nomination adds six hundred points | to your C R S score.', 1.0, 0.45),
    ('gauge', "Rosa's one nineteen | becomes seven nineteen.", 0.98, 0.25),
    ('province', f'Provinces and territories run their own nominee programs. | {IRCC} suggests asking them to consider you | while you wait in the pool.', 1.02, 0.45),
    ('bars', "That's why nominee cutoffs look so high.", 0.98, 0.6),
    ('bars', 'Seven sixty-one in October.', 1.0, 0.25), ('bars', 'Six seventy-three in November.', 1.0, 0.2), ('bars', 'Six eighty-eight in December.', 1.0, 0.2),
    ('forecast', 'For January fourth to eighth, | we estimate a ninety percent chance | of a nominee round, | around six eighty-eight.', 1.0, 0.5),
    ('forecast', "That's a nominee round. | Not the bar for everyone.", 0.97, 0.25),
    ('ask', 'Did you know a nomination was worth six hundred? | Yes or no, in the comments.', 1.0, 0.45),
    ('outro', "Follow for next week's forecast, | for every round.", 1.0, 0.35),
]


def letter_cues(sc, lines):
    s = lambda k: sc[k]['start']
    c = [(0.0, 'whoosh'), (0.5, 'stamp'), (0.55, 'boom'), (s('meet') + 0.8, 'flip'), (s('gauge') - 0.1, 'whoosh')]
    g = sc['gauge']; c += [(g['start'] + (g['end'] - g['start']) * 0.42, 'riser'), (g['start'] + (g['end'] - g['start']) * 0.55, 'pop')]
    c += [(s('province') - 0.1, 'whoosh'), (s('province') + 0.6, 'ding'), (s('bars'), 'scratch')]
    c += [(x - 0.2, 'pop') for x in starts(lines, 'bars')[1:]]
    c += [(s('forecast') - 0.1, 'whoosh'), (s('ask') + 0.1, 'ding'), (s('outro') - 0.1, 'whoosh')]
    return sorted(c)


def letter_music(sc, lines):
    s = lambda k: sc[k]['start']
    return [(0, 0.0), (s('meet') - 0.2, 0.0), (s('meet') + 0.4, 0.8), (s('gauge') + 2.0, 1.3), (s('bars') - 0.05, 1.0), (s('bars'), 0.0),
            (s('bars') + 1.5, 0.0), (s('bars') + 2.5, 0.8), (s('ask'), 1.0), (sc['outro']['end'], 1.2)]


def letter_data(sc, lines):
    import json
    site = Path(__file__).resolve().parent.parent / 'site/data'
    rs = [r for r in json.load(open(site / 'rounds.json')) if r['type'] == 'PNP'][-3:]
    from datetime import date
    lab = lambda d: date.fromisoformat(d).strftime('%b %-d')
    w = json.load(open(site / 'week.json'))['next_week']
    sys.path.insert(0, str(Path(__file__).resolve().parent)); from facebook_post import week_items
    pnp = next(i for i in week_items(w, 'p_before_week') if i['type'] == 'PNP')
    return {'data': {'rounds': [{'cutoff': r['cutoff'], 'label': lab(r['date']), 'size': f"{r['size']:,} invited"} for r in rs],
                     'forecast': {'pct': round(pnp['chance'] * 100), 'cutoff': pnp['cutoff'], 'low': pnp['low'], 'high': pnp['high'], 'week': 'Jan 4 to 8'}}}


# ---------------------------------------------------------------- 12 PM: Refresh (Luc)
# IRCC's round 457, as its rounds data lists it (ee_rounds_123_en.json, read Dec 29, 2026)
R457 = {'round': 'Round 457 · Provincial Nominee Program', 'fields': [
    {'label': 'Date and time', 'value': 'Dec 7, 2026 at 11:14:56 UTC', 'means': 'When the round happened'},
    {'label': 'Invitations', 'value': '717', 'means': 'How many people were invited'},
    {'label': 'Lowest score invited', 'value': 'CRS 688', 'means': 'The score of the last person invited'},
    {'label': 'Tie-breaking rule', 'value': 'Oct 9, 2026 at 17:41:43 UTC', 'means': 'At 688, profiles submitted before this'},
]}
REFRESH = [
    ('hook', 'Refresh. | Refresh. | Okay, one more.', 1.0, 0.4),
    ('luc', 'One in the morning. | Same page as last time. | Nothing new.', 0.97, 0.45),
    ('wall', "Then a round lands, | and it's a wall of numbers.", 1.0, 0.5),
    ('fields', 'Date and time. | When the round happened.', 1.02, 0.5),
    ('fields', 'Invitations. | How many people were invited.', 1.02, 0.25),
    ('fields', 'Lowest score invited. | The C R S score of the last person invited.', 1.02, 0.25),
    ('fields', 'And the tie-breaking rule. | If scores tie at the cutoff, | the earlier profiles got the invitations.', 1.02, 0.25),
    ('compare', 'And the line that matters for you? | Your score, against the lowest score invited, | in rounds you can be invited in.', 1.0, 0.55),
    ('compare', "A category round only counts | if you're in that category.", 1.0, 0.25),
    ('ask', 'Be honest. | How many times did you refresh last round?', 1.0, 0.45),
    ('outro', 'Follow, | and put the phone down. | We post every round for you.', 1.0, 0.35),
]


def refresh_cues(sc, lines):
    s = lambda k: sc[k]['start']
    c = [(0.0, 'tap'), (0.55, 'tap'), (1.1, 'tap'), (s('luc') - 0.1, 'whoosh'), (s('luc') + 1.0, 'cricket'), (s('luc') + 2.4, 'cricket'),
         (s('wall') + 0.3, 'boom'), (s('wall') + 0.35, 'notif'), (s('fields') - 0.1, 'whoosh')]
    c += [(x - 0.25, 'check') for x in starts(lines, 'fields')]
    c += [(s('compare') - 0.05, 'whoosh'), (s('compare') + 0.8, 'pop'), (s('ask') + 0.1, 'ding'), (s('outro') - 0.1, 'whoosh')]
    return sorted(c)


def refresh_music(sc, lines):
    s = lambda k: sc[k]['start']
    return [(0, 0.0), (s('luc'), 0.0), (s('luc') + 0.5, 0.5), (s('wall'), 0.5), (s('wall') + 0.3, 1.2), (s('fields') + 1, 0.9), (sc['outro']['end'], 1.1)]


# ---------------------------------------------------------------- 1 PM: Elena's score
# content/stories/characters.json (elena): core 314 + transferability 100 = 414; French NCLC 7 in all 4: 3 per ability as a second
# language (12) + 50 additional points with English at CLB 5+ (CRS criteria, modified 2026-11-03) = 476
ELENA = [
    ('hook', 'Meet Elena. | Her score, | four fourteen.', 0.97, 0.5),
    ('meet', "She's a teacher. | Thirty-nine, | with a master's | and strong English. | Here's where her points come from.", 1.0, 0.4),
    ('blocks', 'Three fourteen | from her age, education and language.', 1.0, 0.45),
    ('blocks', 'A hundred more | from how her education, language and work abroad combine.', 1.02, 0.25),
    ('category', f"Teachers are on {IRCC}'s education list. | Education rounds ask for | twelve months of full-time work | in a listed job, | in the past three years.", 1.02, 0.55),
    ('whatif', 'Now, the what-if. | If Elena reached N C L C seven in French, | in all four abilities, | she\'d get twelve points for a second language, | plus fifty | for strong French and English together.', 1.0, 0.5),
    ('whatif', 'Four seventy-six.', 0.92, 0.3),
    ('ask', "What's your score? | Comment it. | Are you above or below four seventy-six?", 1.0, 0.5),
    ('outro', "Follow for more score breakdowns | like Elena's.", 1.0, 0.35),
]


def elena_cues(sc, lines):
    s = lambda k: sc[k]['start']
    c = [(0.05, 'chalk'), (0.4, 'chalk'), (s('meet') - 0.1, 'whoosh'), (s('blocks') + 0.2, 'chalk'), (s('blocks') + 0.5, 'chalk')]
    c += [(starts(lines, 'blocks')[1] - 0.2, 'chalk'), (sc['blocks']['end'] - 0.9, 'pop'), (s('category'), 'bell'), (s('category') + 0.3, 'whoosh')]
    c += [(s('whatif') + 0.1, 'pop')] + [(x, 'chalk') for x in (s('whatif') + 0.4, s('whatif') + 2.5, s('whatif') + 4.5)]
    c += [(starts(lines, 'whatif')[1], 'chime'), (s('ask') + 0.1, 'ding'), (s('outro') - 0.1, 'whoosh')]
    return sorted(c)


def elena_music(sc, lines):
    s = lambda k: sc[k]['start']
    return [(0, 0.0), (0.8, 0.0), (1.4, 0.9), (s('category'), 0.9), (s('category') + 0.1, 0.3), (s('category') + 1.2, 0.9),
            (starts(lines, 'whatif')[1] - 0.1, 0.9), (starts(lines, 'whatif')[1] + 0.3, 1.4), (sc['outro']['end'], 1.2)]


# ---------------------------------------------------------------- 6 PM: Which round could invite you?
# IRCC's category-based selection page (modified 2026-11-18): 3 programs; general, program-specific and category rounds; 10 categories
DOORS = [
    ('hook', "There's more than one way | to get invited.", 1.0, 0.55),
    ('maze', 'If Express Entry feels like a maze, | here\'s the map.', 1.0, 0.35),
    ('programs', 'First, you qualify for at least one of three programs. | Federal Skilled Worker. | Federal Skilled Trades. | Canadian Experience Class.', 1.02, 0.45),
    ('programs', 'That gets you into the pool.', 1.0, 0.2),
    ('rounds', f'Then {IRCC} invites people in rounds. | General rounds, | for anyone in the pool. | Program rounds, | for one program, | or only provincial nominees. | And category rounds.', 1.02, 0.45),
    ('five', 'Now, the ten categories. | Five need twelve months of full-time work | in one listed job, | in the past three years, | in Canada or abroad.', 1.02, 0.5),
    ('five', 'Healthcare and social services. | STEM. | Trades. | Education. | Transport.', 1.0, 0.2),
    ('three', 'Three need that experience in Canada. | Physicians. | Senior managers. | Researchers.', 1.0, 0.45),
    ('two', 'And two have their own rules. | French, | N C L C seven in all four abilities. | And skilled military recruits.', 1.0, 0.45),
    ('ask', 'Which door is yours? | Comment your category.', 1.0, 0.45),
    ('outro', 'Follow. | Every Sunday, | we forecast all of them.', 1.0, 0.35),
]


def doors_cues(sc, lines):
    s = lambda k: sc[k]['start']
    c = [(0.15, 'door'), (0.2, 'whoosh'), (s('maze') - 0.1, 'whoosh'), (s('maze') + 1.6, 'flip'), (s('programs') - 0.1, 'whoosh'),
         (sc['programs']['end'] - 2.0, 'pop'), (s('rounds') - 0.1, 'whoosh'), (s('five') - 0.1, 'riser'), (s('three') - 0.1, 'whoosh'),
         (s('two') - 0.1, 'whoosh'), (s('ask') + 0.1, 'ding'), (s('outro') - 0.1, 'whoosh')]
    return sorted(c)


def doors_music(sc, lines):
    s = lambda k: sc[k]['start']
    return [(0, 0.0), (0.3, 1.2), (s('maze'), 0.9), (s('five') - 0.2, 0.9), (s('five') + 0.5, 1.3), (s('three'), 1.0), (sc['outro']['end'], 1.2)]


# ---------------------------------------------------------------- 9 PM: Countdown to 2027
# queue item "New Year Express Entry checklist" (checked Dec 29, 2026: language test, ECA, submit a profile, category, CRS criteria
# and proof of funds pages)
COUNTDOWN = [
    ('hook', f"Before {IRCC}'s first round of twenty twenty-seven, | check these six things.", 1.0, 0.5),
    ('party', 'Yes, | even at the party.', 0.98, 0.35),
    ('list', 'One. | Your language test. | Under two years old, | when you complete your profile, | and when you apply.', 1.02, 1.0),
    ('list', 'Two. | Your E C A. | Under five years old, | only for education outside Canada.', 1.02, 1.0),
    ('list', f'Three. | Your profile. | {IRCC} says update it when your situation changes. | A new job, | a marriage, | a child.', 1.02, 1.0),
    ('list', 'Four. | Categories. | Twelve months in one listed job, | in the past three years.', 1.02, 1.0),
    ('list', 'Five. | Your C R S points. | French adds twenty-five or fifty. | A nomination adds six hundred.', 1.02, 1.0),
    ('list', f"Six. | Proof of funds. | Not needed for the Canadian Experience Class. | Most others, | check {IRCC}'s current table.", 1.02, 1.0),
    ('midnight', 'Three, two, one. | Happy twenty twenty-seven.', 1.0, 0.6),
    ('ask', 'Which one are you fixing first? | Comment the number.', 1.0, 0.45),
    ('outro', "Follow, | and start twenty twenty-seven | with every round, | as soon as it's posted.", 1.0, 0.35),
]


def countdown_cues(sc, lines):
    s = lambda k: sc[k]['start']
    c = [(0.0, 'riser'), (s('party') - 0.1, 'whoosh')]
    for x in starts(lines, 'list'): c += [(x - 0.8, 'whoosh'), (x - 0.35, 'firework')]
    c += [(s('midnight') + 1.6, 'firework'), (s('midnight') + 1.9, 'firework'), (s('midnight') + 2.3, 'chime'), (s('ask') + 0.1, 'ding'), (s('outro') - 0.1, 'whoosh')]
    return sorted(c)


def countdown_music(sc, lines):
    s = lambda k: sc[k]['start']
    return [(0, 0.5), (s('party'), 1.0), (s('midnight'), 0.4), (s('midnight') + 1.6, 1.5), (s('ask'), 1.0), (sc['outro']['end'], 1.2)]


# the legal end lines (owner, Dec 30: protect us at the end of every video, only the lines that apply to it). On screen: at most three
# short lines, readable in the last seconds; legal_caption() gives the full set for the caption footer.
NOT_ADVICE = 'Not immigration advice. Not affiliated with IRCC or the Government of Canada.'
CHECK = 'Check your situation on canada.ca or with a licensed consultant (RCIC) or lawyer.'


def legal(source='IRCC, canada.ca', example=None, estimate=False, check=False):
    """The end lines that apply: who we are, then the facts' source with any example and forecast notes, then the check line."""
    mid = [f'Source: {source}'] + ([example if ' ' in example and example.endswith('people') else f'{example} is an example, not a real person'] if example else []) + (['Forecasts are estimates, not guarantees'] if estimate else [])
    return [NOT_ADVICE, ' · '.join(mid) + ' · AI narration'] + ([CHECK] if check else [])


def legal_caption(lines):
    return '\n'.join(l.replace(' · AI narration', '. Narration is AI-generated.').replace(' · ', '. ') for l in lines)

EPISODES = {
    'countdown': dict(comp='CountdownNine', lines=COUNTDOWN, cues=countdown_cues, mood='upbeat:1', music_shape=countdown_music,
                      legal=legal(example='The people shown are examples, not real people', check=True)),
    'doors': dict(comp='DoorsSix', lines=DOORS, cues=doors_cues, mood='upbeat:5', music_shape=doors_music,
                  legal=legal('IRCC, canada.ca (category-based selection)', example='Daniel', check=True)),
    'elena': dict(comp='ElenaOne', lines=ELENA, cues=elena_cues, mood='calm:4', music_shape=elena_music,
                  legal=legal(example='Elena')),
    'refresh': dict(comp='RefreshTwelve', lines=REFRESH, cues=refresh_cues, mood='calm:2', music_shape=refresh_music, extra=lambda sc, lines: {'data': R457},
                    legal=legal('IRCC, canada.ca (round 457)', example='Luc')),
    'letter': dict(comp='LetterNine', lines=LETTER, cues=letter_cues, mood='upbeat:4', music_shape=letter_music, extra=letter_data,
                   legal=legal(example='Rosa', estimate=True)),
    'clock': dict(comp='ClockSixty', lines=CLOCK, cues=clock_cues, mood='building:2', music_shape=clock_music,
                  legal=legal('IRCC, canada.ca, checked Dec 30', example='Aminata', check=True)),
}


def main(name, out):
    e = EPISODES[name]
    extra = lambda sc, lines: {'legal': e['legal'], **(e['extra'](sc, lines) if e.get('extra') else {})}
    return episode.run(e['comp'], e['lines'], show(e['lines']), e['cues'], out, mood=e['mood'], source=e['legal'][1] if len(e['legal']) > 1 else '',
                       music_shape=e.get('music_shape'), extra=extra)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
