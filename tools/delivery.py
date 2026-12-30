"""How each line of a Reel is said (owner, 2026-12-29: "more human like with pauses where needed... it should talk based on
what it's saying"). Every line gets an intent from what it is (hook, joke, number, fact, warning, reassurance, call to action,
source), and the intent sets the pace, the pause before it and the voice's colour. Long lines are said in phrases with short
breaths between them; a joke gets a beat before its punchline. Scripts are also made easier on the ear (contractions).
The words and numbers never change: only how they are said."""
import re

# intent: (speed, pause before in s, voice blend {Kokoro voice: weight})
STYLE = {
    'hook':     (1.02, 0.00, {'af_bella': 0.85, 'af_heart': 0.15}),    # bright, a little lift
    'joke':     (1.00, 0.30, {'af_bella': 0.80, 'af_heart': 0.20}),    # playful; the punchline gets its own beat
    'number':   (0.93, 0.25, {'af_bella': 1.0}),                       # slower, so the figure lands
    'fact':     (0.95, 0.40, {'af_bella': 1.0}),                       # steady: IRCC's words
    'warning':  (0.92, 0.40, {'af_bella': 0.80, 'af_sarah': 0.20}),    # calm and serious, never alarmed
    'reassure': (0.96, 0.30, {'af_bella': 0.80, 'af_nicole': 0.20}),   # soft and warm
    'cta':      (1.00, 0.45, {'af_bella': 0.85, 'af_heart': 0.15}),    # friendly sign-off
    'source':   (1.06, 0.35, {'af_bella': 1.0}),                       # light and quick, like small print read aloud
    'plain':    (0.98, 0.20, {'af_bella': 1.0}),
}
BREATH, SENTENCE, BEAT = 0.16, 0.30, 0.55   # pause between phrases of a sentence; between sentences; before a punchline
WARN = re.compile(r'\b(scam|fraud|gift card|never (ask|pay)|bank details|personal (bank )?account|password|fake|penalt)', re.I)
CALM = re.compile(r"\b(normal|common|okay|part of|not alone|that's fine|nothing wrong|you're not behind|take (a|your) time)\b", re.I)
CTA = re.compile(r'expressentrydrawsight\.com|Follow DrawSight', re.I)
SOURCE = re.compile(r'^(Source|Narration)|not immigration advice', re.I)

CONTRACT = [(r'\b([Ii])t is (?=\w)', r"\1t's "), (r'\b([Yy])ou are\b', r"\1ou're"), (r'\b([Dd])o not\b', r"\1on't"),
            (r'\b([Dd])oes not\b', r"\1oesn't"), (r'\b([Ii])s not\b', r"\1sn't"), (r'\b([Aa])re not\b', r"\1ren't"),
            (r'\b([Cc])annot\b', r"\1an't"), (r'\b([Ww])ill not\b', r"\1on't"), (r'\b([Yy])ou will\b', r"\1ou'll"),
            (r'\b([Ww])e are\b', r"\1e're"), (r'\b([Tt])hat is (?=\w)', r"\1hat's "), (r'\b([Tt])here is (?=\w)', r"\1here's "),
            (r'\b([Hh])as not\b', r"\1asn't"), (r'\b([Hh])ave not\b', r"\1aven't"), (r'\b([Dd])id not\b', r"\1idn't"),
            (r'\b([Ww])as not\b', r"\1asn't"), (r'\b([Yy])ou have (?=(a|an|the|to|been|until)\b)', r"\1ou've ")]


def for_the_ear(text):
    """Contractions, as people say them. Words and numbers otherwise untouched (tests check the numbers stay the same)."""
    for a, b in CONTRACT: text = re.sub(a, b, text)
    return text


def intent(s, warning_reel=False):
    """What a line is doing, from its place in the script and its words."""
    t = s['show']
    if s.get('joke'): return 'joke'
    if s['scene'] == 'end': return 'cta' if CTA.search(t) else 'source'
    if warning_reel or WARN.search(t): return 'warning'
    if s.get('fact') or s.get('answer'): return 'number' if re.search(r'\d', t) else 'fact'
    if s['scene'] == 'hook': return 'hook'
    if re.search(r'\d', t): return 'number'
    if CALM.search(t): return 'reassure'
    return 'plain'


def phrases(text, how):
    """The line in the pieces it is said in. A joke: setup, then punchline after a beat. A long line: at its commas,
    colons and semicolons, never leaving a piece under 4 words. Returns [(piece, pause before it)]."""
    if how == 'joke':
        m = ([x for x in re.finditer(r'(\?|\.\.\.|\. |,(?= but\b))\s*', text) if x.end() < len(text)] or [None])[-1]   # the punchline is the last part
        if m and len(text[m.end():].split()) >= 2:
            return [(text[:m.end()].strip(), 0.0), (text[m.end():].strip(), BEAT)]
    out = []
    for k, sent in enumerate(re.split(r'(?<=[.?!])\s+', text.strip())):
        pieces = re.split(r'(?<=[,;:])\s+', sent) if len(sent.split()) > 12 else [sent]
        for j, piece in enumerate(pieces):
            if j and (len(piece.split()) < 4 or len(out[-1][0].split()) < 4): out[-1] = (out[-1][0] + ' ' + piece, out[-1][1])
            else: out.append((piece, 0.0 if not out else BREATH if j else SENTENCE))
    return out


# ---------- how things are read aloud (owner, 2026-12-29: links, handles, short forms, numbers said as people say them) ----------

READ_ALOUD = [   # (pattern, spoken); applied in order, to the voice only: the screen and captions keep the written form
    (r'https?://', ''), (r'\bwww\.', ''),
    (r'find us on ((?:[^.]|\.(?=\w))*)', lambda m: 'find Draw Sight on ' + ' and '.join(re.findall(r'Instagram|Telegram|Facebook', m[1]))),   # handles read as the brand on each platform
    (r'\bexpressentrydrawsight\.com\b', 'Express Entry Draw Sight dot com'),
    (r'Telegram:? t\.me/DrawSight', 'Draw Sight on Telegram'), (r'\bt\.me/DrawSight\b', 'Draw Sight on Telegram'),
    (r'Instagram:? @drawsight', 'Draw Sight on Instagram'), (r'@drawsight\b', 'Draw Sight'),
    (r'Facebook: DrawSight', 'Draw Sight on Facebook'),
    (r'\bcanada\.ca\b', 'canada dot C A'), (r'\bDrawSight\b', 'Draw Sight'),
    (r'\$\s?([\d,]+(?:\.\d+)?)\s*(?:CAD)?', r'\1 dollars'), (r'\b([\d,]+)\s*CAD\b', r'\1 Canadian dollars'),
    (r'\bNOC (?:code )?(\d{4,5})\b', lambda m: 'NOC ' + ' '.join(m[1])),   # NOC codes digit by digit: 3 1 3 0 1
    (r'(\d)\s*%', r'\1 percent'), (r'\s&\s', ' and '), (r'\bQ&A\b', 'Q and A'),
    (r'\be\.g\.,?', 'for example,'), (r'\bi\.e\.,?', 'that is,'), (r'\bvs\.?\b', 'versus'), (r'\bapprox\.', 'about'),
    (r'\band/or\b', 'and or'), (r'(?<=[A-Za-z])/(?=[A-Za-z])', ' or '),
    (r'\s·\s', ', '),
]
IRCC_FULL = 'Immigration, Refugees and Citizenship Canada'


def read_aloud(text):
    for a, b in READ_ALOUD: text = re.sub(a, b, text)
    return re.sub(r'\s{2,}', ' ', text).strip()


def full_name_first(sentences):
    """Guides, explainers and safety Reels say IRCC's full name the first time (owner: 'use the I.R.C.C in full in some videos
    where appropriate'); after that, and in quick Reels, the letters. Sets 'spoken' on that one line; the captions keep IRCC."""
    for s in sentences:
        if re.search(r'\bIRCC\b', s.get('spoken', s['show'])):
            s['spoken'] = re.sub(r'\bIRCC\b', IRCC_FULL, s.get('spoken', s['show']), count=1)
            return sentences
    return sentences
