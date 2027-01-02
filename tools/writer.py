#!/usr/bin/env python3
"""The machine's own writer and checker. Off until the CLAUDE_CODE_OAUTH_TOKEN secret exists.

Claude runs through Claude Code in headless mode (`claude -p`), signed in with the owner's Claude Pro subscription
(token from `claude setup-token`, saved only as that secret), so there is no API bill; it shares the owner's Pro usage.
Every call is text in, text out: no tools, no files, no commands. When Claude can't be used (usage limit, sign-in, refusal,
any error) the run is recorded as skipped: nothing more is changed and template posting carries on without it.
Models (.github/claude-models.env): the lighter CLAUDE_DAILY_MODEL writes drafts; CLAUDE_REVIEW_MODEL checks them, so
the check is on a different model.

Run by .github/workflows/writer.yml. Three jobs:
1. Approvals: machine drafts wait in content/queue.json with approved=false and a `draft` issue. The owner labels the
   issue `draft-approved` (publish) or `draft-rejected` (drop). After 20 approved in a row with none rejected, new
   drafts are approved automatically and the owner is only told (label `draft-rejected` still pulls one).
2. Paused content: for each open policy-hold issue, two different models are asked whether the official change makes
   any statement in the content that relies on that source wrong or outdated. Each must quote our own words. Only if
   both say "not affected" for every piece is the hold released (issue closed with the evidence). Otherwise it stays
   open with the statements at risk, affected queued posts are pulled (approved=false), and the owner is alerted.
3. New guides when verified posts run low: written only from the text of an official page the source monitor
   watches. Every claim carries a word-for-word quote of that page, every number in the post must appear in those
   quotes, banned wording (advice, guarantees, selling) fails, the cards must fit, and a second model must find nothing
   unsupported or misleading. Any failure discards the draft. Caps: 4 drafts a week, 5 hold checks a run.
Then tools/claude_steps.py: story fills, surprise-round notes, motion Reel scripts, A/B cover lines and the weekly
machine care, each step on its own (a skip or error in one never stops the others or posting).
Usage: writer.py [--dry-run]
"""
import time, argparse, json, os, re, subprocess, sys, tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools')); sys.path.insert(0, str(ROOT))
from facebook_post import LOW_SUPPLY, QUEUE_FILE, carousel_cards, day, demand_counts, explainer_card, post_log, ready_items, topics_of  # noqa: E402
from policy_watch import HOLD, REGISTER, alert, fetch, gh, page_lines, repo  # noqa: E402
from work.model_lab.source_monitor import SOURCES  # noqa: E402

CLAUDE = os.environ.get('CLAUDE_BIN', 'claude')   # Claude Code CLI; tests point this at a fake
# Aliases, not dated IDs, so they follow current models. Defaults mirror .github/claude-models.env.
WRITER_MODEL = os.environ.get('CLAUDE_DAILY_MODEL') or 'haiku'
CHECKER_MODEL = os.environ.get('CLAUDE_REVIEW_MODEL') or 'default'   # a different model, so the check is independent
USED = {}   # model setting -> the model Claude Code actually ran, to prove the two really differ
AUTO_AFTER, DRAFTS_PER_WEEK, HOLD_CHECKS_PER_RUN = 20, 4, 5
LABELS = {"Guide", "Myth or fact", "Stay safe", "What's changed", "What's coming"}
IND = 'An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.'
BANNED = re.compile(r"\byou should\b|\bwe (recommend|advise)\b|(?<!not a )\bguarantee|\bwill (definitely |surely )?(be invited|get (an )?invit|qualify)|"
                    r"\bdefinitely\b|\bcontact us\b|\bour (service|consultant|agent|fee)|whats\s?app|\bdm (me|us)\b|\bhire\b|"
                    r"\bcomment (yes|below)\b|\bshare (this|with)\b|\btag (a|someone)\b", re.I)
SITE = {  # official source -> (our page that explains it, where the traffic goes; demand topic)
    'ircc_language_tests': ('how-to-calculate-crs.html', 'crs'), 'ircc_ee_documents': ('express-entry-documents.html', 'documents'),
    'ircc_pnp_express_entry': ('pnp-draws.html', 'pnp'), 'ircc_pnp_overview': ('pnp-draws.html', 'pnp'),
    'ircc_cec_requirements': ('express-entry-programs.html#cec', 'cec'), 'ircc_fsw_requirements': ('express-entry-programs.html#fsw', 'eligibility'),
    'ircc_fst_requirements': ('express-entry-programs.html#fst', 'trades'), 'ircc_crs_criteria': ('how-to-calculate-crs.html', 'crs'),
    'ircc_high_wage': ('how-to-calculate-crs.html#labour-market-integration', 'crs'), 'ircc_proof_of_funds': ('proof-of-funds.html', 'funds'),
    'ircc_category_selection': ('whats-changed.html', 'changes'), 'ircc_representative_penalties': ('immigration-scams.html', 'scams'),
    'ircc_express_entry_changes': ('whats-changed.html', 'changes')}


# ---------- model calls ----------

class Skip(Exception):
    """Claude can't be used this run (usage limit, sign-in, refusal, crash): stop Claude work, change nothing more."""


def api_cap():
    """The owner's monthly cap for paid API calls, in US dollars (repository variable CLAUDE_API_CAP_USD); 0 or unset means off."""
    try: return max(0.0, float(os.environ.get('CLAUDE_API_CAP_USD') or 0))
    except ValueError: return 0.0


def api_spend(add=0.0):
    """This month's paid API spend so far (private machine state 'api_spend', by month); adds `add` first. None when unreadable."""
    import machine_state
    if not machine_state.available(): return None
    month = time.strftime('%Y-%m')
    try:
        d = machine_state.state('api_spend') or {}
        if add: d[month] = round(d.get(month, 0.0) + add, 4); machine_state.state('api_spend', d)
        return d.get(month, 0.0)
    except Exception as e:
        print('API spend unreadable:', redact(str(e))); return None


def with_key():
    """Whether a paid API call is allowed now: the key exists, the owner set a cap, and this month's spend is under it."""
    cap = api_cap()
    if not (cap and os.environ.get('ANTHROPIC_API_KEY')): return False
    spent = api_spend()
    return spent is not None and spent < cap


def ask(model, system, user):
    """One text-only answer from Claude Code headless: the owner's Pro sign-in first (CLAUDE_CODE_OAUTH_TOKEN, no charge); when that
    can't answer (usage limit, no token), the Anthropic API key, only under the owner's monthly cap. Raises Skip on any failure."""
    try:
        if not os.environ.get('CLAUDE_CODE_OAUTH_TOKEN'): raise Skip('no CLAUDE_CODE_OAUTH_TOKEN secret')
        return _ask(model, system, user, key=False)
    except Skip as e:
        if not with_key(): raise
        print(f'Pro sign-in unavailable ({str(e)[:120]}); using the API key under the monthly cap of ${api_cap():g}.')
        return _ask(model, system, user, key=True)


def _ask(model, system, user, key):
    cmd = [CLAUDE, '-p', '--model', model, '--output-format', 'json', '--system-prompt', system,
           '--tools', '', '--disallowedTools', '*',               # no tools at all, MCP included: it can't edit or run anything
           '--strict-mcp-config', '--disable-slash-commands', '--permission-mode', 'dontAsk',
           '--max-turns', '1', '--no-session-persistence',        # no --bare: bare mode ignores CLAUDE_CODE_OAUTH_TOKEN
           '--settings', '{"disableAllHooks": true}']             # user-settings hooks would run too; --settings outranks user files
    drop = ('CLAUDE_CODE_OAUTH_TOKEN', 'ANTHROPIC_AUTH_TOKEN') if key else ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN')   # a key outranks the Pro token
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env['CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK'] = '1'   # fail rather than quietly swap to the checker's model
    try:
        with tempfile.TemporaryDirectory() as cwd:   # empty folder: no repo hooks, CLAUDE.md or .mcp.json get loaded
            r = subprocess.run(cmd, input=user, capture_output=True, text=True, timeout=300, cwd=cwd, env=env)
    except subprocess.TimeoutExpired:   # its message would repeat the command, system prompt included
        raise Skip(f'Claude Code ({model}) did not answer within 300 s') from None
    except OSError as e:
        raise Skip(f'Claude Code could not start: {e.strerror or type(e).__name__}') from None
    try:
        out = json.loads(r.stdout)
    except ValueError:
        out = None
    if not isinstance(out, dict):   # null, a list or no JSON at all is no answer
        raise Skip(f'Claude Code ({model}) gave no readable answer (exit {r.returncode}): {redact(r.stderr)!r}')
    # usage limits and failed sign-ins come back as is_error with subtype "success"; the text is the error
    if out.get('is_error') or out.get('subtype') != 'success' or out.get('stop_reason') == 'refusal' or r.returncode:
        raise Skip(f"Claude Code ({model}, exit {r.returncode}): {out.get('subtype')} {out.get('stop_reason')} {redact(str(out.get('result', '')), 300)!r}")
    if key: api_spend(float(out.get('total_cost_usd') or 0))   # paid calls count toward the owner's monthly cap
    mu = out.get('modelUsage')
    ran = [k for k, v in mu.items() if isinstance(k, str) and k] if isinstance(mu, dict) else []
    if not ran:   # without the model that really ran, the checker's independence can't be shown
        raise Skip(f'Claude Code ({model}) did not say which model answered')
    USED[model] = max(ran, key=lambda k: (mu[k] if isinstance(mu[k], dict) else {}).get('outputTokens', 0))
    return out.get('result') or ''


def redact(text, limit=200):
    """A short, safe excerpt of an error: no tokens or keys (the owner's sign-in token, sk-ant-... keys, long secrets)."""
    text = text or ''
    for secret in (os.environ.get('CLAUDE_CODE_OAUTH_TOKEN'), os.environ.get('ANTHROPIC_API_KEY')):
        if secret: text = text.replace(secret, '[redacted]')
    return re.sub(r'sk-ant-[\w-]+|\b[A-Za-z0-9_\-]{40,}\b', '[redacted]', text).strip()[:limit]


def independent():
    """False when the writer and checker settings ran the same model (e.g. both resolved to the account default). Call it right
    after each writer/checker pair: USED holds each setting's latest call only."""
    return WRITER_MODEL != CHECKER_MODEL and not (USED.get(WRITER_MODEL) and USED.get(WRITER_MODEL) == USED.get(CHECKER_MODEL))


def parse_json(text):
    """The JSON object in a model's answer (code fences and stray words ignored)."""
    a, b = text.find('{'), text.rfind('}')
    if a < 0 or b < a: raise ValueError('no JSON in the answer')
    return json.loads(text[a:b + 1])


# ---------- deterministic checks ----------

def norm(s):
    s = s.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"').replace('\u2013', '-').replace('\u2014', '-').replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', s).strip().casefold()


def numbers(text):
    """Numbers as written (commas, $ and % dropped), so '$15,263' and '15263' match."""
    return {re.sub(r'[^\d.]', '', n).rstrip('.') for n in re.findall(r'\d[\d,]*(?:\.\d+)?', text)}


def post_text(d):
    return ' '.join([d.get('title', ''), *d.get('points', []), d.get('hook', ''), d.get('body', ''),
                     *(f"{s.get('title', '')} {' '.join(s.get('points', []))}" for s in d.get('slides', []))])


def check_draft(d, page):
    """Problems with a draft against the official page text; empty means it passed every automatic check."""
    problems = []
    for f in ('tag', 'label', 'title', 'points', 'body', 'claims'):
        if not d.get(f): problems.append(f'missing {f}')
    if problems: return problems
    if d['label'] not in LABELS: problems.append(f"label {d['label']!r} not allowed")
    if not 1 <= len(d['points']) <= 4: problems.append('summary needs 1-4 points')
    if len(d.get('slides', [])) > 8 or any(not 1 <= len(s.get('points', [])) <= 4 for s in d.get('slides', [])): problems.append('slides: at most 8, each 1-4 points')
    if len(d['tag']) > 100 or len(d['body']) > 1500: problems.append('tag or body too long')
    text, page_n = post_text(d), norm(page)
    quoted = ''
    for c in d['claims']:
        q = c.get('quote', '')
        if not q or norm(q) not in page_n: problems.append(f"quote not found word for word on the page: {q[:120]!r}")
        else: quoted += ' ' + q
    missing = numbers(text) - numbers(quoted)
    if missing: problems.append(f"numbers not backed by a quote: {', '.join(sorted(missing))}")
    if BANNED.search(text): problems.append(f"banned wording: {BANNED.search(text).group(0)!r}")
    try:
        item = {'label': d['label'], 'title': d['title'], 'points': d['points'], 'checked': 'today', 'hook': d.get('hook', ''), 'slides': d.get('slides', [])}
        explainer_card(item)
        if item['slides']: carousel_cards(item)
    except ValueError as e:
        problems.append(str(e))
    return problems


# ---------- 1. approvals ----------

def apply_approvals(queue, issues, st, notes=None):
    """Labels on draft issues decide: approved drafts publish, rejected ones are dropped. Returns issues to close.
    `notes` (content/surprise_notes.json, by round) are surprise-round notes drafted by tools/claude_steps.py: same labels."""
    done, notes = [], notes if notes is not None else {}
    for i in issues:
        labels = {l['name'] for l in i.get('labels', [])}
        n = i['number']
        if 'draft-rejected' in labels and n not in st.setdefault('rejected', []):   # works even after approval
            queue[:] = [it for it in queue if it.get('draft_issue') != n]; st['streak'] = 0
            for v in notes.values():   # kept as rejected, so the same round isn't drafted again
                if v.get('draft_issue') == n: v.update(approved=False, rejected=True)
            st['rejected'].append(n); done.append(n)
        elif 'draft-approved' in labels and 'draft-rejected' not in labels and n not in st.setdefault('applied', []):
            for it in [*queue, *notes.values()]:
                if it.get('draft_issue') == n and not it.get('rejected'): it['approved'] = True
            if not labels & {'draft-auto', 'surprise-note'}: st['streak'] = st.get('streak', 0) + 1   # notes never count toward automatic guides
            st['applied'].append(n); done.append(n)
    return done


# ---------- 2. paused content ----------

IMPACT = ("You check whether a change on an official Government of Canada page makes published content wrong or outdated. "
          "Be strict: if a statement in the content is contradicted, made incomplete in a misleading way, or depends on text that was "
          "removed or changed, it is affected. Answer only with JSON: {\"affected\": true|false, \"statements\": [exact sentences copied "
          "from the content that are affected], \"why\": \"one or two sentences\"}.")


def impact(model, change, official, content):
    """(affected, statements, why) from one model; unverifiable answers count as affected."""
    try:
        a = parse_json(ask(model, IMPACT, f"CHANGE (from the issue):\n{change[:6000]}\n\nOFFICIAL PAGE NOW:\n{official[:30000]}\n\nOUR CONTENT:\n{content[:12000]}"))
    except ValueError as e:   # an unreadable answer counts as affected; Skip (Claude unavailable) goes up and changes nothing
        return True, [], f'check failed: {e}'
    stmts = [s for s in a.get('statements', []) if isinstance(s, str)]
    if any(norm(s) not in norm(content) for s in stmts): return True, stmts, 'quoted words not found in our content'
    return bool(a.get('affected', True)) or bool(stmts), stmts, str(a.get('why', ''))[:400]


def dependents(sources, queue):
    """(name, text, queue item or None) for everything that relies on these sources."""
    out = [(f"post: {it['tag']}", '\n'.join([it['caption'], *(f"{s['title']}: {'; '.join(s['points'])}" for s in it.get('slides', []))]), it)
           for it in queue if it.get('approved') and set(it.get('sources', [])) & sources]
    for cid, srcs in json.loads(REGISTER.read_text()).items():
        if cid.startswith('_') or not set(srcs) & sources: continue
        if cid.startswith('site_'):
            f = ROOT / 'site' / (cid[5:].replace('_', '-') + '.html')
            if f.exists(): out.append((f'site page: {f.name}', '\n'.join(page_lines(f.read_bytes())), None))
        elif cid == 'facebook_week_ahead':
            out.append(('forecast posts', 'DrawSight forecast posts give, for each kind of Express Entry round: the chance of a round in a '
                        'week, the expected cutoff score with a likely range, and the round size, estimated from the timing and results of '
                        "IRCC's past rounds and IRCC's published pool data. They assume rounds and CRS scoring keep working the way IRCC's pages describe.", None))
    return out


def check_holds(queue, st, dry):
    """Re-check open holds once each; affected queued posts are pulled in `queue`."""
    issues = gh('GET', f'/repos/{repo()}/issues?labels={HOLD}&state=open&per_page=50') or []
    for i in [i for i in issues if i['number'] not in st.setdefault('holds_checked', [])][:HOLD_CHECKS_PER_RUN]:
        m = re.search(r'sources=(\S*)', i.get('body') or '')
        sources = set(filter(None, (m.group(1) if m else '').split(',')))
        url = re.search(r'(?:Source|Link): (https://www\.canada\.ca\S+)', i.get('body') or '')
        try:
            official = '\n'.join(page_lines(fetch(url.group(1)))) if url else ''
        except OSError as e:   # try again next run
            print(f"Writer: could not read the page for #{i['number']}: {e}"); continue
        verdicts = []
        for name, text, it in dependents(sources, queue):
            a, b = impact(WRITER_MODEL, i['body'], official, text), impact(CHECKER_MODEL, i['body'], official, text)
            if not independent(): raise Skip(f'writer and checker both ran {USED.get(WRITER_MODEL)}: set CLAUDE_DAILY_MODEL and CLAUDE_REVIEW_MODEL apart')
            verdicts.append((name, it, a[0] or b[0], a[1] + [s for s in b[1] if s not in a[1]], a[2] or b[2]))
        hit = [v for v in verdicts if v[2]]
        stuck = [v for v in hit if v[1] is None]   # site pages and forecast posts can't be pulled automatically
        lines = [f"- {'AFFECTED' if v[2] else 'not affected'}: {v[0]}" + (f" — {v[4]}" if v[2] else '') +
                 ''.join(f"\n  > {s[:300]}" for s in v[3]) for v in verdicts] or ['- nothing relies on this source']
        body = (f"Automatic re-check by the writer ({USED.get(WRITER_MODEL, WRITER_MODEL)} and {USED.get(CHECKER_MODEL, CHECKER_MODEL)}, independently):\n\n" + '\n'.join(lines) +
                ("\n\nBoth checks found nothing affected, so the hold is released." if not hit else
                 "\n\nAffected queued posts are pulled (approved=false) until rewritten and re-verified." +
                 (" Site pages or forecast posts are affected, so the hold stays until they are updated." if stuck else " The hold is released for everything else.")))
        if dry: print(f"Would comment on #{i['number']}:\n{body}\n"); continue
        gh('POST', f"/repos/{repo()}/issues/{i['number']}/comments", {'body': body})
        for v in hit:
            if v[1] is not None: v[1]['approved'] = False
        if not stuck: gh('PATCH', f"/repos/{repo()}/issues/{i['number']}", {'state': 'closed'})
        if hit: alert(f"hold-{i['number']}", f"Content affected by an official change (#{i['number']})", body)
        st['holds_checked'].append(i['number'])


# ---------- 3. new guides ----------

WRITE = ("You write short, accurate social posts for DrawSight, an independent Express Entry information site (not IRCC, not "
         "immigration advice). Use ONLY the official page text given. Plain words, no hype, no advice to any person, no guarantees, "
         "no calls to share or comment. Every factual claim must be backed by a quote copied word for word from the page. Every "
         "number you write must appear in one of your quotes. Pick one specific, useful angle that the existing posts listed do not "
         "already cover. Answer only with JSON: {\"tag\": \"first line of the post, under 90 characters\", \"label\": \"Guide\" or "
         "\"Myth or fact\" or \"Stay safe\", \"title\": \"card title under 60 characters\", \"points\": [up to 4 short points for the "
         "card], \"hook\": \"one line for the cover\", \"slides\": [optional, up to 4 of {\"title\", \"points\": [up to 4]}], "
         "\"body\": \"the post text after the first line, 2 short paragraphs\", \"claims\": [{\"text\": \"claim\", \"quote\": "
         "\"exact words from the page\"}]}")
CHECK = ("You are an independent fact checker. Compare the post with the official page text only. List every statement that is not "
         "supported by the page, is misleading, overstated, out of date given the page, or reads as advice to a person. Answer only "
         "with JSON: {\"verdict\": \"pass\" or \"fail\", \"problems\": [...]}. Pass only if there are no problems at all.")


def pick_source(queue, demand=None):
    """The watched source our queue covers least (ties: what people asked about most)."""
    use = {s: sum(s in it.get('sources', []) for it in queue) for s in SITE}
    return min(SITE, key=lambda s: (use[s], -(demand or {}).get(SITE[s][1], 0), s))


def draft_guide(queue, st, dry):
    week_ago = (date.today() - timedelta(days=7)).isoformat()
    st['drafts'] = [d for d in st.get('drafts', []) if d >= week_ago]
    if len(st['drafts']) >= DRAFTS_PER_WEEK: print('Writer: weekly draft cap reached.'); return None
    src = pick_source(queue, demand_counts(datetime.now()))
    source = next(s for s in SOURCES if s['id'] == src)
    page = '\n'.join(page_lines(fetch(source['url'])))
    existing = '\n'.join(f"- {it['tag']}" for it in queue if src in it.get('sources', [])) or '- none'
    d = parse_json(ask(WRITER_MODEL, WRITE, f"OFFICIAL PAGE ({source['url']}):\n{page[:40000]}\n\nEXISTING POSTS ON THIS PAGE:\n{existing}"))
    problems = check_draft(d, page) + ([f"tag already used: {d['tag']!r}"] if any(it['tag'] == d.get('tag') for it in queue) else [])
    if not problems:
        c = parse_json(ask(CHECKER_MODEL, CHECK, f"OFFICIAL PAGE:\n{page[:40000]}\n\nPOST:\n{post_text(d)}"))
        if c.get('verdict') != 'pass' or c.get('problems'): problems = [f"checker: {p}" for p in c.get('problems', [])] or ['checker did not pass it']
        elif not independent(): problems = [f'checker ran the same model as the writer ({USED.get(WRITER_MODEL)})']
    if problems:
        print(f"Writer: draft on {src} discarded:\n- " + '\n- '.join(problems)); st['drafts'].append(date.today().isoformat()); return None
    auto = st.get('streak', 0) >= AUTO_AFTER
    item = {'tag': d['tag'], 'label': d['label'], 'title': d['title'], 'points': d['points'],
            'caption': f"{d['tag']}\n{d['body'].strip()}\nSource: IRCC, {source['topic']} page. Details are in the first comment.\n{IND}",
            'link': SITE[src][0], 'sources': [src], 'after': (date.today() + timedelta(days=1)).isoformat(), 'checked': day(date.today().isoformat()),
            'approved': auto, 'priority': 3, 'topics': sorted({t for t in topics_of(d['title'] + ' ' + d['body']) if t != 'general'} | {SITE[src][1]}),
            'drafted_by': 'machine'}
    if d.get('slides'): item.update(slides=d['slides'], hook=d.get('hook') or d['title'])
    claims = '\n'.join(f"- {c['text']}\n  > {c['quote']}" for c in d['claims'])
    body = (f"{'Published automatically (20 approved in a row). Label `draft-rejected` to pull it.' if auto else 'Label this issue `draft-approved` to publish or `draft-rejected` to drop it.'}\n\n"
            f"**{item['tag']}**\n\n{item['caption']}\n\nCard points:\n" + '\n'.join(f'- {p}' for p in item['points']) +
            f"\n\nClaims and the official words behind them ({source['url']}):\n{claims}\n\nPassed: word-for-word quotes, numbers, wording, card fit, and an independent check by {USED.get(CHECKER_MODEL, CHECKER_MODEL)}.")
    if dry: print(f'Would queue and open an issue:\n{body}'); return None
    issue = gh('POST', f'/repos/{repo()}/issues', {'title': f"Draft guide: {item['title']}", 'body': body, 'labels': ['draft'] + (['draft-auto', 'draft-approved'] if auto else [])})
    item['draft_issue'] = issue['number']
    st['drafts'].append(date.today().isoformat())
    if auto:
        st.setdefault('applied', []).append(issue['number'])
        gh('PATCH', f"/repos/{repo()}/issues/{issue['number']}", {'state': 'closed'})   # a notice; labelling it rejected still pulls it
    queue.append(item)
    return item


# ---------- run ----------

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    if not os.environ.get('CLAUDE_CODE_OAUTH_TOKEN'):
        print('Writer is off: no CLAUDE_CODE_OAUTH_TOKEN secret. Template posts and verified posts keep running.'); return 0
    import machine_state
    st = machine_state.state('writer') if machine_state.available() else {}
    queue = json.loads(QUEUE_FILE.read_text())
    import claude_steps
    notes = claude_steps.load_notes()
    before_q, before_n = json.dumps(queue), json.dumps(notes)
    for n in apply_approvals(queue, gh('GET', f'/repos/{repo()}/issues?labels=draft&state=all&per_page=50') or [], st, notes):
        if not a.dry_run: gh('PATCH', f'/repos/{repo()}/issues/{n}', {'state': 'closed'})
    try:
        check_holds(queue, st, a.dry_run)
        log = post_log('facebook') or {}
        batch = int(os.environ.get('REFILL_BATCH') or 0)   # the content buffer asked for a batch (tools/buffer.py: bank under a week)
        if batch or len(ready_items(queue, '', datetime.now(), 'facebook', log)) < LOW_SUPPLY:
            for _ in range(max(1, min(batch, 12))):
                try:
                    draft_guide(queue, st, a.dry_run)
                except (ValueError, RuntimeError, KeyError, OSError) as e:
                    print('Writer: no draft this run:', e); break
    except Skip as e:   # not a failure: what finished before it is kept, the step it stopped changed nothing
        print(f'::notice::Writer skipped the rest of this run: {e}')
        st['last_skip'] = f"{datetime.now().isoformat(timespec='minutes')} {str(e)[:300]}"
    claude_steps.run_all(queue, notes, st, a.dry_run)   # each step on its own: a skip or error in one never stops the others
    if json.dumps(queue) != before_q and not a.dry_run:
        QUEUE_FILE.write_text(json.dumps(queue, indent=2, ensure_ascii=False) + '\n'); print('Queue updated.')
    if json.dumps(notes) != before_n and not a.dry_run:
        claude_steps.save_notes(notes); print('Surprise notes updated.')
    if machine_state.available() and not a.dry_run:
        for k in ('holds_checked', 'applied', 'rejected', 'steps'): st[k] = st.get(k, [])[-200:]
        machine_state.state('writer', st)
    return 0


if __name__ == '__main__':
    sys.exit(main())
