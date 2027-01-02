#!/usr/bin/env python3
"""Tomorrow's six full-frame episodes (Dec 30 scripts, v2; the 60-day clock v3), each rendered by tools/episode.py.
Every fact is IRCC's, on canada.ca, checked Dec 29-30, 2026; numbers marked as estimates are DrawSight's own forecast (site/data/week.json).
Kokoro reads "I R C C" letter by letter; SHOW gives the caption text where it differs. A | in a line forces a caption break.
Usage: episodes.py NAME OUT.mp4   (NAME: clock, letter, refresh, elena, doors, countdown)"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import episode  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

IRCC = 'I R C C'


def show(lines):
    """Caption text: IRCC as a word, numbers as digits where the voice spells them."""
    swaps = [(IRCC, 'IRCC'), ('N C L C seven', 'NCLC 7'), ('sixty-two', '62'), ('sixty', '60'), ('fifty-nine', '59'), ('eighteen', '18'), ('ten years', '10 years'), ('Day three', 'Day 3'),
             ('three days', '3 days'), ('six months', '6 months'), ('six hundred', '600'), ('eighty-eight', '88'), ('five ninety-three', '593'), ('seven eighty-three', '783'), ('thirty days', '30 days'), ('one nineteen', '119'), ('seven nineteen', '719'),
             ('C R S', 'CRS'), ('twenty twenty-seven', '2027'), ('E C A', 'ECA'), ('twenty-five', '25'), ('One. ', '1. '), ('Two. ', '2. '), ('Three. ', '3. '), ('Four. ', '4. '), ('Five. ', '5. '), ('Six. ', '6. '), ('two years', '2 years'), ('five years', '5 years'), ('N C L C', 'NCLC'), ('Three fourteen', '314'), ('C L B seven', 'CLB 7'), ('C L B five', 'CLB 5'), ('TEER zero or one', 'TEER 0 or 1'), ('TEER two or three', 'TEER 2 or 3'), ('sixty-seven', '67'), ('ten to fifteen', '10 to 15'), ('September seventeenth, twenty twenty-five', 'Sept 17, 2025'), ('four sixty-two', '462'), ('forty-eight', '48'), ('T E F Canada', 'TEF Canada'), ('T C F Canada', 'TCF Canada'), ('four fourteen', '414'), ('sixty-two', '62'), ('four seventy-six', '476'), ('N C L C seven', 'NCLC 7'), ('Fifty-five', '55'), ('twenty-nine', '29'), ('A hundred thirty-five', '135'), ('thirty-one', '31'), ('C L B nine', 'CLB 9'), ('A hundred twenty-four', '124'), ('three fourteen', '314'), ('Four fourteen', '414'), ('five years', '5 years'), ('three or more years', '3 or more years'), ('three points', '3 points'), ('Twelve.', '12.'), ('fifty more', '50 more'), ('Fifty for', '50 for'), ('A hundred.', '100.'), ('plus a hundred', 'plus 100'), ('N C L C seven in all four', 'NCLC 7 in all 4'), ('Four seventy-six', '476'), ('NCLC seven', 'NCLC 7'), ('four abilities', '4 abilities'), ('Thirty-nine', '39'), ('A hundred', '100'), ('Seven sixty-one', '761'), ('Six thousand', '6,000'), ('December ninth', 'December 9'), ('six twenty-eight in the morning, Eastern', '6:28 AM ET'), ('Five fifty', '550'), ('November thirtieth', 'Nov 30'), ('two fifty-eight in the morning', '2:58 AM ET'), ('four fifty-seven', '457'), ('six eighty-eight', '688'), ('six hundred', '600'), ('Six seventy-three', '673'), ('six eighty-eight', '688'), ('Six eighty-eight', '688'),
             ('ninety percent', '90%'), ('January fourth to eighth', 'January 4 to 8'), ('four seventy-six', '476'), ('four fourteen', '414'),
             ('three fourteen', '314'), ('twelve months', '12 months'), ('Twelve months', '12 months'), ('three years', '3 years'), ('fifty', '50'), ('twelve', '12')]
    swaps.sort(key=lambda ab: -len(ab[0]))   # longest first: 'Seven sixty-one' before 'sixty'

    def shown(text):   # any spoken text (a whole line or one phrase group) as the caption shows it
        for a, b in swaps: text = text.replace(a, b)
        return text
    return shown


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
    ('gauge', 'That letter is a provincial nomination. | A province or territory picked her | for its nominee program.', 1.0, 0.45),
    ('gauge', f'When she accepts it in her Express Entry profile, | {IRCC} adds six hundred points | to her C R S score.', 1.0, 0.3),
    ('gauge', "Rosa's one nineteen | becomes seven nineteen.", 0.98, 0.3),
    ('gauge', "Six hundred is the most extra points you can get, | and it's only added once.", 1.0, 0.3),
    ('how', 'So how do you get one? | There are two ways in.', 1.0, 0.5),
    ('how', "One. | Check a province or territory's program, | and if you qualify, | apply to one of its Express Entry streams.", 1.0, 0.35),
    ('how', 'Two. | In your profile, | show interest in one province, | or all of them.', 1.0, 0.35),
    ('how', "If a province is interested, | it sends a notification of interest to your account. | That's not a nomination yet.", 1.0, 0.3),
    ('how', 'It tells you to contact that province or territory | to discuss your options.', 1.0, 0.25),
    ('how', 'Once a province nominates you, | you have thirty days | to accept it in your account.', 1.0, 0.3),
    ('how', "So start on your province or territory's own website. | Each one has its own streams, | rules and deadlines.", 1.0, 0.35),
    ('bars', "Now, why nominee cutoffs look so high. | Here are the last three nominee rounds.", 0.98, 0.6),
    ('bars', 'Seven sixty-one in October.', 1.0, 0.25), ('bars', 'Six seventy-three in November.', 1.0, 0.2), ('bars', 'Six eighty-eight in December.', 1.0, 0.2),
    ('bars', "Every score in a nominee round | already includes the six hundred. | Take it off, | and December's lowest score | was eighty-eight before the nomination.", 1.0, 0.45),
    ('bars', "So with a nomination, | even a modest score can clear the bar. | That's why so many people look to provinces.", 1.0, 0.3),
    ('forecast', "And what's next? | For January fourth to eighth, | we estimate a ninety percent chance | of a nominee round, | around six eighty-eight. | Anywhere from five ninety-three | to seven eighty-three.", 1.0, 0.5),
    ('forecast', "That's a nominee round. | Not the bar for everyone.", 0.97, 0.25),
    ('recap', "So, | a nomination adds six hundred points. | Nominee cutoffs already include it. | And your next step: | check your province's streams.", 1.0, 0.45),
    ('ask', 'Did you know a nomination was worth six hundred? | Yes or no, in the comments.', 1.0, 0.45),
    ('outro', "Follow for next week's forecast, | for every round.", 1.0, 0.35),
]


def letter_cues(sc, lines):
    s = lambda k: sc[k]['start']
    c = [(0.0, 'whoosh'), (0.5, 'stamp'), (0.55, 'boom'), (s('meet') + 0.8, 'flip'), (s('gauge') - 0.1, 'whoosh')]
    g = sc['gauge']; c += [(g['start'] + (g['end'] - g['start']) * 0.42, 'riser'), (g['start'] + (g['end'] - g['start']) * 0.55, 'pop')]
    c += [(s('how') - 0.1, 'whoosh'), (s('how') + 0.6, 'ding')] + [(x - 0.15, 'tap') for x in starts(lines, 'how')[1:]] + [(s('bars'), 'scratch')]
    c += [(x - 0.2, 'pop') for x in starts(lines, 'bars')[1:]]
    c += [(starts(lines, 'bars')[4] + 0.4, 'stamp'), (s('forecast') - 0.1, 'whoosh'), (s('recap') - 0.1, 'whoosh'), (s('ask') + 0.1, 'ding'), (s('outro') - 0.1, 'whoosh')]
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
    lab = lambda d: date.fromisoformat(d).strftime('%b %-d, %Y')
    w = json.load(open(site / 'week.json'))['next_week']
    sys.path.insert(0, str(Path(__file__).resolve().parent)); from facebook_post import week_items
    pnp = next(i for i in week_items(w, 'p_before_week') if i['type'] == 'PNP')
    return {'data': {'rounds': [{'cutoff': r['cutoff'], 'label': lab(r['date']), 'size': f"{r['size']:,} invited"} for r in rs],
                     'forecast': {'pct': round(pnp['chance'] * 100), 'cutoff': pnp['cutoff'], 'low': pnp['low'], 'high': pnp['high'], 'week': 'Jan 4 to 8'}}}


# ---------------------------------------------------------------- 12 PM: Refresh (Luc)
# IRCC's round 458, as its rounds data lists it (ee_rounds_123_en.json, read Dec 30, 2026); round 457 is chapter 2's contrast
R458 = {'round': 'Round 458 · Canadian Experience Class', 'fields': [
    {'label': 'Date and time', 'value': 'Dec 9, 2026, 6:28 AM ET', 'means': 'When the round happened'},   # 11:28:27 UTC; Toronto is UTC-5
    {'label': 'Invitations', 'value': '6,000', 'means': 'How many people were invited'},
    {'label': 'Lowest score invited', 'value': 'CRS 550', 'means': 'The score of the last person invited'},
    {'label': 'Rank needed', 'value': 'Your place in the pool', 'means': 'Useful when scores are tied or bunched'},
    {'label': 'Tie-breaking rule', 'value': 'Nov 30, 2026, 2:58 AM ET', 'means': 'At 550, profiles submitted before this'},   # 07:58:29 UTC, UTC-5
]}
REFRESH = [
    ('hook', 'Refresh. | Refresh. | Okay, one more.', 1.0, 0.4),
    ('luc', 'One in the morning. | Same page as last time. | Nothing new.', 0.97, 0.45),
    ('wall', "Then a round lands, | and it's a wall of numbers. | Let's read one together.", 1.0, 0.5),
    ('fields', 'Date and time. | When the round happened. | This one, a Canadian Experience Class round, | December ninth, | six twenty-eight in the morning, Eastern.', 1.0, 0.5),
    ('fields', 'Invitations. | How many people were invited. | Six thousand.', 1.0, 0.3),
    ('fields', "Lowest score invited. | The C R S score of the last person invited. | Five fifty. | That's the number you'd compare with your score.", 1.0, 0.3),
    ('fields', 'Rank needed. | Your place in the pool, against everyone else. | It helps when many scores are tied or bunched together.', 1.0, 0.3),
    ('fields', 'And the tie-breaking rule. | If more than one person has the lowest score, | the cut-off is based on the date and time | they submitted their profile. | Here, before November thirtieth, | two fifty-eight in the morning.', 1.0, 0.3),
    ('compare', "Now, the line that matters for you. | Your score, against the lowest score invited, | but only in rounds you can be invited in.", 1.0, 0.55),
    ('compare', 'Two days earlier, | round four fifty-seven was a Provincial Nominee Program round. | Its lowest score was six eighty-eight, | because it includes the six hundred nomination points. | So that one only counts | if you have a nomination.', 1.0, 0.3),
    ('compare', "A category round works the same way. | It only counts | if you're in that category.", 1.0, 0.3),
    ('todo', f"So, what do you do with it? | First, find which programs and categories you qualify for. | {IRCC}'s category pages list what each one asks for.", 1.0, 0.5),
    ('todo', "If your score was at or above the lowest score, | in a round you qualify for, | check your account. | That's where an invitation would be.", 1.0, 0.3),
    ('todo', "If you're below it, | the gap is how many points you need. | We cover ways to close it in other videos.", 1.0, 0.3),
    ('recap', "So: read the lowest score. | Check it's a round you qualify for. | Then compare, | instead of refreshing.", 0.98, 0.4),
    ('ask', 'Be honest. | How many times did you refresh last round?', 1.0, 0.45),
    ('outro', 'Follow, | and put the phone down. | We post every round for you.', 1.0, 0.35),
]


def refresh_cues(sc, lines):
    s = lambda k: sc[k]['start']
    c = [(0.0, 'tap'), (0.55, 'tap'), (1.1, 'tap'), (s('luc') - 0.1, 'whoosh'), (s('luc') + 1.0, 'cricket'), (s('luc') + 2.4, 'cricket'),
         (s('wall') + 0.3, 'boom'), (s('wall') + 0.35, 'notif'), (s('fields') - 0.1, 'whoosh')]
    c += [(x - 0.25, 'check') for x in starts(lines, 'fields')]
    c += [(s('compare') - 0.05, 'whoosh'), (s('compare') + 0.8, 'pop'), (s('todo') - 0.05, 'whoosh'), (s('recap') + 0.1, 'ding'), (s('ask') + 0.1, 'ding'), (s('outro') - 0.1, 'whoosh')]
    return sorted(c)


def refresh_music(sc, lines):
    s = lambda k: sc[k]['start']
    return [(0, 0.0), (s('luc'), 0.0), (s('luc') + 0.5, 0.5), (s('wall'), 0.5), (s('wall') + 0.3, 1.2), (s('fields') + 1, 0.9), (sc['outro']['end'], 1.1)]


# ---------------------------------------------------------------- 1 PM: Elena's score
# content/stories/characters.json (elena): core 314 + transferability 100 = 414; French NCLC 7 in all 4: 3 per ability as a second
# language (12) + 50 additional points with English at CLB 5+ (CRS criteria, modified 2026-11-03) = 476
ELENA = [
    ('hook', 'Meet Elena. | Her score, | four fourteen.', 0.97, 0.5),
    ('meet', "She's a teacher. | Thirty-nine, | single, | with a master's, | strong English, | and five years of work abroad. | Here's exactly where her points come from.", 1.0, 0.4),
    ('blocks', 'First, her core points. | Fifty-five for her age. | They drop each year after twenty-nine.', 1.0, 0.45),
    ('blocks', "A hundred thirty-five for her master's degree.", 1.0, 0.25),
    ('blocks', 'And thirty-one for each of her four English abilities, | at C L B nine. | A hundred twenty-four.', 1.0, 0.25),
    ('blocks', 'Together, | three fourteen.', 1.0, 0.25),
    ('blocks', "Then, skill transferability. | Fifty for strong English with a master's. | Fifty for strong English with three or more years of work abroad. | That's the most this part can give. | A hundred.", 1.0, 0.4),
    ('blocks', 'Three fourteen, plus a hundred. | Four fourteen.', 0.98, 0.25),
    ('stand', "Is four fourteen enough? | There hasn't been an education round | since September seventeenth, twenty twenty-five. | That one's lowest score was four sixty-two. | So today, Elena sits forty-eight points below it.", 1.0, 0.45),
    ('category', f"She's also a secondary school teacher. | That job is on {IRCC}'s education list. | Education rounds ask for | twelve months of full-time work, | or the same amount part-time, | in one listed job, | in the past three years. | So her first step is to check her job is on the list.", 1.0, 0.55),
    ('whatif', "Now, the what-if. | If Elena reached N C L C seven in French, | in all four abilities, | she'd get three points per ability for a second language. | Twelve.", 1.0, 0.5),
    ('whatif', 'Plus fifty more, | for strong French and English together.', 1.0, 0.3),
    ('payoff', 'Four seventy-six.', 0.92, 0.45),
    ('payoff', "That's sixty-two more points, | from one language. | And N C L C seven in all four abilities | is also what French category rounds ask for.", 0.98, 0.35),
    ('payoff', 'Her next step: | book an approved French test, | T E F Canada or T C F Canada.', 1.0, 0.3),
    ('recap', 'So: four fourteen now. | For education rounds, check your job is on the list. | And French at N C L C seven | adds sixty-two, to four seventy-six.', 0.98, 0.45),
    ('ask', "What's your score? | Comment it. | Are you above or below four seventy-six?", 1.0, 0.5),
    ('outro', "Follow for more score breakdowns | like Elena's.", 1.0, 0.35),
]


def elena_cues(sc, lines):
    s = lambda k: sc[k]['start']
    c = [(0.05, 'chalk'), (0.4, 'chalk'), (s('meet') - 0.1, 'whoosh'), (s('blocks') + 0.2, 'chalk'), (s('blocks') + 0.5, 'chalk')]
    c += [(starts(lines, 'blocks')[1] - 0.2, 'chalk'), (sc['blocks']['end'] - 0.9, 'pop'), (s('category'), 'bell'), (s('category') + 0.3, 'whoosh')]
    c += [(s('whatif') + 0.1, 'pop')] + [(x, 'chalk') for x in (s('whatif') + 0.4, s('whatif') + 2.5, s('whatif') + 4.5)]
    c += [(s('stand') + 0.1, 'chalk'), (s('payoff') + 0.1, 'riser'), (starts(lines, 'payoff')[0], 'chime'), (s('recap') + 0.1, 'ding'), (s('ask') + 0.1, 'ding'), (s('outro') - 0.1, 'whoosh')]
    return sorted(c)


def elena_music(sc, lines):
    s = lambda k: sc[k]['start']
    return [(0, 0.0), (0.8, 0.0), (1.4, 0.9), (s('category'), 0.9), (s('category') + 0.1, 0.3), (s('category') + 1.2, 0.9),
            (s('payoff') - 0.1, 0.9), (starts(lines, 'payoff')[0] + 0.3, 1.4), (sc['outro']['end'], 1.2)]


# ---------------------------------------------------------------- 6 PM: Which round could invite you?
# IRCC's category-based selection page (modified 2026-11-18): 3 programs; general, program-specific and category rounds; 10 categories
DOORS = [   # content/scripts/6pm-which-round-deeper-script.md, approved by Ian Dec 30 (content/approvals.json)
    ('hook', "There's more than one way | to get invited. | Daniel's asking which one is his.", 1.0, 0.55),
    ('maze', "If Express Entry feels like a maze, | here's the map, | in order.", 1.0, 0.35),
    ('programs', 'First, you need to qualify | for at least one of three programs.', 1.0, 0.4),
    ('programs', 'Canadian Experience Class: | one year of skilled work in Canada, | in the last three years. | Language: | C L B seven for TEER zero or one jobs, | C L B five for TEER two or three.', 1.0, 0.3),
    ('programs', "Federal Skilled Worker: | one year of continuous skilled work, | in the last ten years, | in Canada or abroad. | Language: C L B seven. | You also need at least secondary education, | proof of funds, | and at least sixty-seven points | on I R C C's selection grid.", 1.0, 0.3),
    ('programs', 'Federal Skilled Trades: | two years in a skilled trade, | in the last five years. | You also need a job offer for at least a year, | or a Canadian certificate of qualification. | Language: | C L B five for speaking and listening, | four for reading and writing.', 1.0, 0.3),
    ('programs', 'Qualify for one, | and you can enter the pool.', 1.0, 0.3),
    ('rounds', f'Then {IRCC} invites people in rounds. | There are three kinds.', 1.0, 0.45),
    ('rounds', 'General rounds | take the highest scores in the whole pool.', 1.0, 0.25),
    ('rounds', 'Program rounds invite from one program, | like the Canadian Experience Class, | or only provincial nominees.', 1.0, 0.25),
    ('rounds', 'And category rounds | invite only people in one category.', 1.0, 0.25),
    ('five', 'Now, the ten categories, | in three groups.', 1.0, 0.5),
    ('five', 'Five need twelve months of full-time work, | or the same amount part-time, | in one listed job, | in the past three years. | It can be in Canada or abroad.', 1.0, 0.3),
    ('five', 'Healthcare and social services. | STEM. | Trades. | Education. | Transport. | Each category has its own list of jobs.', 1.0, 0.2),
    ('three', 'Three need that experience in Canada: | physicians, | senior managers, | and researchers.', 1.0, 0.45),
    ('two', 'And two have their own rules. | French: | N C L C seven in all four abilities, | with no work rule. | And skilled military recruits, | with their own criteria.', 1.0, 0.45),
    ('find', "So, here's how Daniel finds his door. | First, the program he qualifies for.", 1.0, 0.5),
    ('find', 'Second, any category | his job or his French puts him in. | Those are the rounds that can invite him.', 1.0, 0.3),
    ('find', f"Not sure where you fit? | {IRCC}'s Come to Canada tool on canada.ca | shows which programs you might fit, | in about ten to fifteen minutes.", 1.0, 0.3),
    ('recap', 'So: qualify for a program to enter the pool. | Know which rounds include you. | And check the category pages for your job.', 0.98, 0.45),
    ('ask', 'Which door is yours? | Comment your category.', 1.0, 0.45),
    ('outro', "Follow, | and we'll explain every round | the day it lands.", 1.0, 0.35),
]


def doors_cues(sc, lines):
    s = lambda k: sc[k]['start']
    c = [(0.15, 'door'), (0.2, 'whoosh'), (s('maze') - 0.1, 'whoosh'), (s('maze') + 1.6, 'flip'), (s('programs') - 0.1, 'whoosh'),
         (sc['programs']['end'] - 2.0, 'pop'), (s('rounds') - 0.1, 'whoosh'), (s('five') - 0.1, 'riser'), (s('three') - 0.1, 'whoosh'),
         (s('two') - 0.1, 'whoosh'), (s('find') - 0.1, 'whoosh'), (s('recap') + 0.1, 'ding'), (s('ask') + 0.1, 'ding'), (s('outro') - 0.1, 'whoosh')]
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
    ('list', 'One. | Your language test. | Under two years old, | when you complete your profile, | and when you apply.', 1.07, 0.35),
    ('list', 'Two. | Your E C A. | Under five years old, | only for education outside Canada.', 1.07, 0.35),
    ('list', f'Three. | Your profile. | {IRCC} says update it when your situation changes. | A new job, | a marriage, | a child.', 1.07, 0.35),
    ('list', 'Four. | Categories. | Twelve months of full-time work, | or the same part-time, | in one listed job, | in the past three years.', 1.07, 0.35),
    ('list', 'Five. | Your C R S points. | French adds twenty-five or fifty. | A nomination adds six hundred.', 1.07, 0.35),
    ('list', f"Six. | Proof of funds. | Not needed for the Canadian Experience Class, | or with a valid job offer | and permission to work in Canada. | Everyone else, | check {IRCC}'s current table.", 1.07, 0.35),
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
NOT_ADVICE = 'An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.'   # owner, Jan 2 (his pick, neutral wording): the line on every post
CHECK = 'Check your situation on canada.ca or with a licensed consultant (RCIC) or lawyer.'


def legal(source='IRCC, canada.ca', example=None, estimate=False, check=False):
    """The end lines that apply: who we are, then the facts' source with any example and forecast notes, then the check line."""
    mid = [f'Source: {source}'] + ([example if ' ' in example and example.endswith('people') else f'{example} is an example, not a real person'] if example else [])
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
    'refresh': dict(comp='RefreshTwelve', lines=REFRESH, cues=refresh_cues, mood='calm:2', music_shape=refresh_music, extra=lambda sc, lines: {'data': R458},
                    legal=legal('IRCC, canada.ca (rounds 457 and 458)', example='Luc')),
    'letter': dict(comp='LetterNine', lines=LETTER, cues=letter_cues, mood='upbeat:4', music_shape=letter_music, extra=letter_data,
                   legal=legal(example='Rosa', estimate=True)),
    'clock': dict(comp='ClockSixty', lines=CLOCK, cues=clock_cues, mood='building:2', music_shape=clock_music,
                  legal=legal('IRCC, canada.ca, checked Dec 30', example='Aminata', check=True)),
}


# ---------- French (owner, Dec 29: Facebook's French caption file and a native French first comment on Instagram) ----------
FR = {
    'clock': ["Ce courriel vous donne 60 jours. Voici comment ne pas les perdre.", "Aminata a attendu des mois. Laissez-lui ce moment.",
              "Une invitation à présenter une demande signifie qu'IRCC veut votre demande complète de résidence permanente.",
              "Pas un profil cette fois. La vraie demande, avec les preuves.",
              "Jour 59. IRCC conseille de commencer le formulaire tout de suite. Ensuite, vous obtenez une liste de documents faite pour vous.",
              "Votre passeport, le même que dans votre profil.", "Une preuve d'expérience de travail, comme des lettres de référence.",
              "Une preuve de fonds, pour la plupart des candidats.", "Un examen médical, fait par un médecin désigné par IRCC.",
              "Et des traductions certifiées pour tout document qui n'est ni en anglais ni en français.",
              "Et puis, il y a celui qui fait trébucher bien des gens.",
              "Les certificats de police. Un pour chaque pays où vous avez séjourné six mois de suite ou plus, au cours des dix dernières années, à partir de 18 ans.",
              "IRCC précise qu'ils peuvent être longs à obtenir.",
              "Mais Aminata a demandé les siens il y a des mois, quand elle était encore dans le bassin.", "C'est le conseil d'IRCC lui-même.",
              "Si un certificat est encore en retard, IRCC demande une lettre d'explication et une preuve de vos démarches. Un agent décide.",
              "Frais payés. Demande soumise. Avec trois jours d'avance.",
              "Si vous dépassez le 60e jour, l'invitation expire et votre profil est retiré du bassin.",
              "Vous n'y arriverez pas? Vous pouvez la refuser et retourner dans le bassin. Mais IRCC précise qu'une nouvelle invitation n'est pas garantie.",
              "Quel document vous a pris le plus de temps? Dites-le-nous en commentaire.",
              "Enregistrez cette vidéo pour votre jour 60. Et suivez-nous pour être prêt avant qu'il arrive."],
    'letter': ["Une lettre vient d'ajouter 600 points à sa note.", "Voici Rosa. Cuisinière. Longue journée. Et puis, ceci.",
               "Cette lettre est une nomination provinciale. Une province ou un territoire l'a choisie pour son programme des candidats.",
               "Quand elle l'accepte dans son profil Entrée express, IRCC ajoute 600 points à sa note SCG.", "Les 119 points de Rosa deviennent 719.",
               "600, c'est le maximum de points supplémentaires, et ils ne sont ajoutés qu'une seule fois.",
               "Alors, comment en obtenir une? Il y a deux façons.",
               "Un. Consultez le programme d'une province ou d'un territoire, et si vous êtes admissible, présentez une demande à l'un de ses volets Entrée express.",
               "Deux. Dans votre profil, indiquez votre intérêt pour une province, ou pour toutes.",
               "Si une province est intéressée, elle envoie une notification d'intérêt à votre compte. Ce n'est pas encore une nomination.",
               "Elle vous invite à communiquer avec cette province ou ce territoire pour discuter de vos options.",
               "Une fois qu'une province vous nomme, vous avez 30 jours pour l'accepter dans votre compte.",
               "Commencez donc par le site Web de votre province ou territoire. Chacun a ses propres volets, règles et délais.",
               "Maintenant, pourquoi les notes limites des rondes des candidats des provinces semblent si élevées. Voici les trois dernières.",
               "761 en octobre.", "673 en novembre.", "688 en décembre.",
               "Chaque note dans une ronde des candidats des provinces inclut déjà les 600 points. Enlevez-les, et la note la plus basse de décembre était de 88 avant la nomination.",
               "Donc, avec une nomination, même une note modeste peut dépasser la barre. Voilà pourquoi tant de gens se tournent vers les provinces.",
               "Et ensuite? Du 4 au 8 janvier, nous estimons une probabilité de 90 % d'une ronde des candidats des provinces, autour de 688. N'importe où entre 593 et 783.",
               "C'est une ronde des candidats des provinces. Ce n'est pas la barre pour tout le monde.",
               "Donc, une nomination ajoute 600 points. Les notes limites des rondes des candidats l'incluent déjà. Et votre prochaine étape : consultez les volets de votre province.",
               "Saviez-vous qu'une nomination valait 600 points? Oui ou non, en commentaire.",
               "Suivez-nous pour les prévisions de la semaine prochaine, pour chaque ronde."],
    'refresh': ["Actualiser. Actualiser. Allez, encore une fois.", "Une heure du matin. La même page que la dernière fois. Rien de nouveau.",
                "Puis une ronde arrive, et c'est un mur de chiffres. Lisons-en une ensemble.",
                "Date et heure. Quand la ronde a eu lieu. Celle-ci, une ronde de la catégorie de l'expérience canadienne : le 9 décembre, à 6 h 28, heure de l'Est.",
                "Invitations. Combien de personnes ont été invitées. 6 000.",
                "Note la plus basse invitée. La note SCG de la dernière personne invitée. 550. C'est le chiffre à comparer avec votre note.",
                "Rang requis. Votre place dans le bassin, par rapport à tous les autres. Utile quand beaucoup de notes sont égales ou très proches.",
                "Et la règle de départage. Si plus d'une personne a la note la plus basse, la limite dépend de la date et de l'heure de soumission de leur profil. Ici, avant le 30 novembre, 2 h 58.",
                "Maintenant, la ligne qui compte pour vous. Votre note, comparée à la note la plus basse invitée, mais seulement dans les rondes où vous pouvez être invité.",
                "Deux jours plus tôt, la ronde 457 visait le Programme des candidats des provinces. Sa note la plus basse était de 688, parce qu'elle inclut les 600 points de la nomination. Elle ne compte donc que si vous avez une nomination.",
                "Une ronde par catégorie fonctionne de la même façon. Elle ne compte que si vous faites partie de cette catégorie.",
                "Alors, qu'en faire? D'abord, trouvez les programmes et les catégories auxquels vous êtes admissible. Les pages des catégories d'IRCC indiquent ce que chacune demande.",
                "Si votre note était égale ou supérieure à la note la plus basse, dans une ronde où vous êtes admissible, vérifiez votre compte. C'est là qu'une invitation apparaîtrait.",
                "Si vous êtes en dessous, l'écart vous indique combien de points il vous faut. Nous expliquons comment le combler dans d'autres vidéos.",
                "Donc : lisez la note la plus basse. Vérifiez que c'est une ronde où vous êtes admissible. Puis comparez, au lieu d'actualiser.",
                "Soyez honnête. Combien de fois avez-vous actualisé à la dernière ronde?",
                "Suivez-nous, et posez le téléphone. Nous publions chaque ronde pour vous."],
    'elena': ["Voici Elena. Sa note : 414.",
              "Elle est enseignante. 39 ans, célibataire, une maîtrise, un très bon anglais et cinq ans d'expérience à l'étranger. Voici exactement d'où viennent ses points.",
              "D'abord, ses points de base. 55 pour son âge. Ils diminuent chaque année après 29 ans.",
              "135 pour sa maîtrise.", "Et 31 pour chacune de ses quatre compétences en anglais, au niveau CLB 9. 124.", "Ensemble, 314.",
              "Ensuite, la transférabilité des compétences. 50 pour un très bon anglais avec une maîtrise. 50 pour un très bon anglais avec trois ans ou plus d'expérience à l'étranger. C'est le maximum pour cette partie. 100.",
              "314, plus 100. 414.",
              "414, est-ce suffisant? Il n'y a pas eu de ronde en éducation depuis le 17 septembre 2025. La note la plus basse était alors de 462. Aujourd'hui, Elena est donc 48 points en dessous.",
              "Elle est aussi enseignante au secondaire. Ce métier figure sur la liste des professions de l'éducation d'IRCC. Les rondes en éducation demandent 12 mois de travail à temps plein, ou l'équivalent à temps partiel, dans une même profession admissible, au cours des trois dernières années. Sa première étape est donc de vérifier que son métier est sur la liste.",
              "Maintenant, et si? Si Elena atteignait le NCLC 7 en français dans les quatre compétences, elle obtiendrait 3 points par compétence pour une deuxième langue. 12.",
              "Plus 50 autres, pour un bon français et un bon anglais ensemble.", "476.",
              "C'est 62 points de plus, grâce à une seule langue. Et le NCLC 7 dans les quatre compétences, c'est aussi ce que demandent les rondes de la catégorie du français.",
              "Sa prochaine étape : réserver un test de français approuvé, le TEF Canada ou le TCF Canada.",
              "Donc : 414 aujourd'hui. Pour les rondes en éducation, vérifiez que votre métier est sur la liste. Et le français au NCLC 7 ajoute 62 points, pour 476.",
              "Quelle est votre note? Écrivez-la en commentaire. Êtes-vous au-dessus ou au-dessous de 476?",
              "Suivez-nous pour d'autres analyses de notes comme celle d'Elena."],
    'doors': ["Il y a plus d'une façon d'être invité. Daniel se demande laquelle est la sienne.",
              "Si Entrée express ressemble à un labyrinthe, voici la carte, dans l'ordre.",
              "D'abord, vous devez être admissible à au moins un des trois programmes.",
              "Catégorie de l'expérience canadienne : un an d'expérience de travail qualifié au Canada, au cours des trois dernières années. Langue : NCLC 7 pour les emplois FEER 0 ou 1, NCLC 5 pour les emplois FEER 2 ou 3.",
              "Programme des travailleurs qualifiés (fédéral) : un an d'expérience de travail qualifié continu, au cours des dix dernières années, au Canada ou à l'étranger. Langue : NCLC 7. Il faut aussi au moins des études secondaires, une preuve de fonds et au moins 67 points sur la grille de sélection d'IRCC.",
              "Programme des travailleurs de métiers spécialisés (fédéral) : deux ans dans un métier spécialisé, au cours des cinq dernières années. Il faut aussi une offre d'emploi d'au moins un an, ou un certificat de compétence canadien. Langue : NCLC 5 pour l'expression orale et la compréhension de l'oral, 4 pour la lecture et l'écriture.",
              "Si vous êtes admissible à l'un d'eux, vous pouvez entrer dans le bassin.",
              "Ensuite, IRCC invite des gens lors de rondes. Il y en a trois types.",
              "Les rondes générales retiennent les meilleures notes de tout le bassin.",
              "Les rondes par programme invitent dans un seul programme, comme la catégorie de l'expérience canadienne, ou seulement les candidats des provinces.",
              "Et les rondes par catégorie n'invitent que les personnes d'une catégorie.",
              "Maintenant, les dix catégories, en trois groupes.",
              "Cinq demandent 12 mois de travail à temps plein, ou l'équivalent à temps partiel, dans une même profession admissible, au cours des trois dernières années, au Canada ou à l'étranger.",
              "Santé et services sociaux. STIM. Métiers. Éducation. Transport. Chaque catégorie a sa propre liste de professions.",
              "Trois demandent cette expérience au Canada : les médecins, les cadres supérieurs et les chercheurs.",
              "Et deux ont leurs propres règles. Le français : NCLC 7 dans les quatre compétences, sans exigence de travail. Et les recrues militaires qualifiées, selon leurs propres critères.",
              "Voici comment Daniel trouve sa porte. D'abord, le programme auquel il est admissible.",
              "Ensuite, toute catégorie où son métier ou son français le place. Ce sont les rondes qui peuvent l'inviter.",
              "Vous ne savez pas où vous situer? L'outil Venir au Canada d'IRCC, sur canada.ca, indique les programmes qui pourraient vous convenir, en 10 à 15 minutes environ.",
              "Donc : soyez admissible à un programme pour entrer dans le bassin. Sachez quelles rondes vous incluent. Et vérifiez votre métier sur les pages des catégories.",
              "Quelle porte est la vôtre? Indiquez votre catégorie en commentaire.",
              "Suivez-nous, et nous expliquerons chaque ronde le jour même."],
    'countdown': ["Avant la première ronde d'IRCC en 2027, vérifiez ces six choses.", "Oui, même à la fête.",
                  "Un. Votre test de langue. Moins de deux ans, quand vous remplissez votre profil et quand vous présentez votre demande.",
                  "Deux. Votre évaluation des diplômes d'études (EDE). Moins de cinq ans, seulement pour les études faites à l'étranger.",
                  "Trois. Votre profil. IRCC précise qu'il faut le mettre à jour quand votre situation change. Un nouvel emploi, un mariage, un enfant.",
                  "Quatre. Les catégories. 12 mois de travail à temps plein, ou l'équivalent à temps partiel, dans une même profession admissible, au cours des trois dernières années.",
                  "Cinq. Vos points SCG. Le français ajoute 25 ou 50 points. Une nomination en ajoute 600.",
                  "Six. La preuve de fonds. Pas nécessaire pour la catégorie de l'expérience canadienne, ni avec une offre d'emploi valide et l'autorisation de travailler au Canada. Pour tous les autres, consultez le tableau à jour d'IRCC.",
                  "Trois, deux, un. Bonne année 2027!", "Laquelle allez-vous régler en premier? Écrivez le numéro en commentaire.",
                  "Suivez-nous, et commencez 2027 avec chaque ronde dès sa publication."],
}

# what each episode posts with: the title (its tag), the caption (no links: Instagram; Facebook's link goes in the first comment)
POST = {
    'letter': ('The 600-point letter', "One letter, plus 600 points.\nWhat a provincial nomination is, the 2 ways to get one, why nominee cutoffs look so high, and our estimate for Jan 4 to 8.\nDid you know a nomination was worth 600? Yes or no below.", 'forecasts.html'),
    'refresh': ('Refresh. Refresh. Refresh.', "Refreshing the rounds page again?\nWhat each line of a round means, and the one that matters for you.\nBe honest: how many times did you refresh last round?", 'explore.html'),
    'elena': ('Meet Elena. CRS 414.', "Meet Elena, a teacher with a CRS of 414.\nWhere her points come from, and the French what-if that takes her to 476, worked out from IRCC's tables.\nWhat's your score? Above or below 476?", 'calculator.html'),
    'doors': ('Which round could invite you?', "There's more than one way to get invited.\nIRCC's 3 programs, 3 kinds of rounds and 10 categories, door by door.\nWhich door is yours? Comment your category.", 'express-entry-programs.html'),
    'clock': ('The 60-day clock', "Your invitation to apply is valid for 60 days.\nWhat you submit, the document that catches people out, and what happens if you miss it. Save this.\nWhich document took you longest?", 'express-entry-documents.html'),
    'countdown': ('Countdown to 2027', "6 things to check before IRCC's first round of 2027.\nWhich one are you fixing first? Comment the number.", 'readiness.html'),
}
SCHEDULE = ROOT / 'content/schedule.json'   # not in content/episodes, which is the blueprint bank


def srt_fr(name, lines):
    """Facebook's French caption track: one cue per spoken line, at the English line's time."""
    import motion_reel as mr
    return mr.srt([{'start': l['start'], 'end': l['end'], 'text': fr} for l, fr in zip(lines, FR[name])])


def key(name):
    """The render's cache key: the episode's lines and data, and every file the render reads."""
    import hashlib
    e = EPISODES[name]
    data = e['extra']({}, []) if e.get('extra') else {}
    files = ['tools/episode.py', 'tools/episodes.py', 'tools/music.py', 'video/src/kit.tsx', 'video/src/parts.tsx', 'video/src/HeroSixty.tsx',
             f"video/src/{e['comp']}.tsx", 'video/src/LetterNine.tsx']
    h = hashlib.sha256(json.dumps([e['lines'], data, e['legal']], sort_keys=True, default=str).encode())
    for f in files: h.update((ROOT / f).read_bytes())
    return h.hexdigest()[:16]


def video(name):
    """The scheduled episode's Reel for the poster ({'video', 'ai_voice'}), from the motion cache (the buffer renders it ahead).
    Also sets the English and French caption tracks and the Instagram French comment. ValueError when it can't be made."""
    import time
    import motion_reel as mr
    out = mr.CACHE / f'ep-{name}-{key(name)}.mp4'
    if not out.is_file():
        left = min(mr.BUDGET * 4, mr.RUN_BUDGET - mr.spent())
        if left < 300: raise ValueError(f'{name}: not rendered ahead, and not enough render time left in this run')
        mr.CACHE.mkdir(parents=True, exist_ok=True)
        start = time.monotonic()
        try:
            props = main(name, out.with_suffix('.part.mp4'))
            out.with_suffix('.props.json').write_text(json.dumps({'scenes': props['scenes'], 'qa': props.get('qa')}))
            out.with_suffix('.srt').write_text(mr.srt(props['captions']))
            out.with_suffix('.fr.srt').write_text(srt_fr(name, props['lines']))
            out.with_suffix('.fr.txt').write_text('En français : ' + ' '.join(FR[name]))
            out.with_suffix('.part.mp4').rename(out)
        except Exception as e:
            raise ValueError(f'{name}: not made ({type(e).__name__}: {str(e)[:200]})') from None
        finally:
            mr.spent(time.monotonic() - start)
    if not approved_row(name):   # self-approval (owner, Dec 30): the gates decide, unless a person approved this version in the schedule
        import gates; gates.gate(f'ep-{name}-{key(name)}', out, None, POST[name][0], spec=spec(name))
    mr.LAST_SRT, mr.LAST_SRT_FR, mr.LAST_FR = ((out.with_suffix(x).read_text() if out.with_suffix(x).is_file() else None) for x in ('.srt', '.fr.srt', '.fr.txt'))
    return {'video': out.read_bytes(), 'ai_voice': True}


def spec(name):
    """The episode as the script review reads it: its spoken lines in order, by scene, with the caption and legal lines."""
    e = EPISODES[name]
    return {'title': POST[name][0], 'scenes': [{'scene': sc, 'say': text.replace(' | ', ' ')} for sc, text, *_ in e['lines']],
            'caption': POST[name][1], 'legal': e['legal'], 'ask': next((t for sc, t, *_ in e['lines'] if sc == 'ask'), ''),
            'follow': next((t for sc, t, *_ in e['lines'] if sc == 'outro'), '')}


def approved_row(name):
    try: return any(r.get('episode') == name and r.get('approved') for r in json.loads(SCHEDULE.read_text()))
    except (OSError, ValueError): return False


def scheduled(now):
    """Today's scheduled episodes, [(hour, name)], from content/schedule.json."""
    try: rows = json.loads(SCHEDULE.read_text())
    except (OSError, ValueError): return []
    # only rows marked approved post (each version passes review first); an unapproved slot stays empty, and still counts as the day's slot
    # a row posts once a person approved it here, or once the machine's gates approve its render (tools/gates.py); otherwise the slot stays empty
    # a row may name a blueprint instead (content/episodes/*.json, rendered by tools/blueprint.py); it posts only once approved
    return sorted((r['hour'], r['episode'] if r.get('episode') in EPISODES else 'bp:' + r['blueprint']) for r in rows if r.get('date') == now.date().isoformat()
                  and (r.get('episode') in EPISODES or (r.get('blueprint') and r.get('approved'))) and not r.get('done'))


def reserved(now):
    """True when content/schedule.json has any row for today, approved or not: that day's slots are its own, so an
    unapproved row leaves its slot empty instead of letting other content fill it (Ian's yes gates each script)."""
    try: rows = json.loads(SCHEDULE.read_text())
    except (OSError, ValueError): return False
    return any(r.get('date') == now.date().isoformat() for r in rows)


def posts(site, posted, entries, now, text='message', when='created_time', platform='facebook'):
    """The scheduled episode due now (its hour has come and it hasn't gone out on this platform), as plan()'s tuple. Never raises."""
    try:
        if platform not in ('facebook', 'instagram', 'youtube'): return []
        from facebook_post import HOME, post_log
        import gates
        log = post_log(platform) or {}   # what this platform already got (captions don't carry the tag, so `posted` alone can't tell)
        day, approvals = scheduled(now), gates.store()
        for i, (hour, name) in enumerate(day):
            if name.startswith('bp:'):   # an approved blueprint row: its own caption, rendered and checked, no gates (Ian's approval)
                import blueprint
                bp = json.loads((ROOT / name[3:]).read_text())
                nxt = day[i + 1][0] if i + 1 < len(day) else 24
                if not hour <= now.hour < min(nxt, hour + 2) or blueprint.tag(bp) in posted or log.get(blueprint.tag(bp)) == now.date().isoformat(): continue
                from policy_watch import held
                if (why := held(blueprint.sources(bp))): print(f'{blueprint.tag(bp)} paused:', why); continue   # Ian's yes never skips a source hold
                return [(blueprint.tag(bp), blueprint.caption(bp), lambda bp=bp: blueprint.video(bp, approved=True), HOME + bp.get('link', ''))]
            title, cap, link = POST[name]
            nxt = day[i + 1][0] if i + 1 < len(day) else 24
            # its own slot only (a late run within the hour after still counts); a slot missed or not ready stays empty
            if not hour <= now.hour < min(nxt, hour + 2) or f'Video: {title}' in posted or log.get(f'Video: {title}') == now.date().isoformat(): continue
            rec = approvals.get(f'ep-{name}-{key(name)}')
            if not approved_row(name) and rec and not rec.get('approved'): continue   # failed a gate: the slot stays empty
            return [(f'Video: {title}', cap + '\n\n' + legal_caption(EPISODES[name]['legal']), lambda name=name: video(name), HOME + link)]
        return []
    except Exception as e:
        print('Scheduled episodes skipped this run:', repr(e)); return []


def main(name, out):
    e = EPISODES[name]
    extra = lambda sc, lines: {'legal': e['legal'], **(e['extra'](sc, lines) if e.get('extra') else {})}
    return episode.run(e['comp'], e['lines'], show(e['lines']), e['cues'], out, mood=e['mood'], source=e['legal'][1] if len(e['legal']) > 1 else '',
                       music_shape=e.get('music_shape'), extra=extra, who=e.get('voice', 'af_bella'))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
