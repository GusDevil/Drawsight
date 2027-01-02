"""Weekly email digest for the site's signup list, sent through Resend. Off until the owner sets it up (steps in
.github/workflows/email-digest.yml): it sends only with --send AND a RESEND_API_KEY secret AND a CASL mailing address
(EMAIL_MAILING_ADDRESS) AND a sender on our own domain (EMAIL_FROM). Without --send it prints a preview and never sends.

What goes out: IRCC's confirmed rounds of the last 7 days and a link to this week's forecasts, the not-advice line, the sender's
name, mailing address and contact email, and a one-click unsubscribe link (the Worker's /unsubscribe, RFC 8058).
Limits (Resend free plan, https://resend.com/docs/knowledge-base/account-quotas-and-limits, read 2026-12-29): 100 emails a day
and 3,000 a month, counting received mail too, 10 API requests a second, 100 emails per batch call. We keep headroom under both
caps; a list bigger than a day's room is finished on the next days (who already got this week's digest is kept by token).
Never prints or logs an email address (Actions logs of this public repo are public)."""
import argparse, hashlib, html, json, os, re, sys, time, urllib.error, urllib.request
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HOME = 'https://expressentrydrawsight.com/'
API = 'https://api.resend.com/emails/batch'
DAILY_CAP, MONTHLY_CAP, BATCH = 90, 2900, 100   # under Resend's free 100/day and 3,000/month: received mail counts too
TOKEN = re.compile(r'^[0-9a-f]{32}$')
FROM_OK = re.compile(r'^(?:[^<>@]*<)?[a-z0-9._%+-]+@(?:[a-z0-9-]+\.)*expressentrydrawsight\.com>?$', re.I)
IRCC_ROUNDS = 'https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/rounds-invitations.html'
NAMES = {'CEC': 'Canadian Experience Class', 'PNP': 'Provincial Nominee Program', 'French': 'French-language proficiency',
         'Healthcare': 'Healthcare and social services', 'STEM': 'STEM', 'Trades': 'Trade occupations'}


def week_of(day):
    y, w, _ = day.isocalendar()
    return f'{y}-W{w:02d}'


def digest(rounds, today):
    """(subject, html, text) with {unsubscribe} and {signed_up} left for each recipient; IRCC's published rounds only."""
    since = (today - timedelta(days=7)).isoformat()
    recent = sorted((r for r in rounds if since < r['date'] <= today.isoformat()), key=lambda r: (r['date'], r['n']))
    name = lambda r: NAMES.get(r['type'], r.get('name') or r['type'])
    lines = [f"Round #{r['n']}, {r['date']}: {name(r)}, {r['size']:,} invited, lowest score invited {r['cutoff']}" for r in recent
             if r.get('size') is not None and r.get('cutoff') is not None]
    subject = (f'Express Entry this week: {len(lines)} round{"s" if len(lines) != 1 else ""} confirmed by IRCC' if lines
               else 'Express Entry this week: no new rounds confirmed by IRCC')
    intro = 'IRCC confirmed these rounds in the last 7 days:' if lines else 'IRCC has not confirmed a new round in the last 7 days.'
    text = '\n'.join([intro, *[f'- {line}' for line in lines], '',
                      f"This week's forecasts, with ranges and chances: {HOME}forecasts", f'Official results: {IRCC_ROUNDS}', '',
                      'An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.', ''])
    body = (f'<p>{html.escape(intro)}</p>' + (f'<ul>{"".join(f"<li>{html.escape(line)}</li>" for line in lines)}</ul>' if lines else '') +
            f'<p><a href="{HOME}forecasts">This week\'s forecasts, with ranges and chances</a> · <a href="{IRCC_ROUNDS}">Official IRCC results</a></p>'
            '<p style="color:#505E70;font-size:13px">An educational forecast, not a guarantee. Not immigration advice. Not affiliated with IRCC or the Government of Canada.</p>')
    return subject, body, text


def footer(mailing_address):
    """CASL identification (CRTC FAQ, https://crtc.gc.ca/eng/com500/faq500.htm): who sends it, a mailing address valid 60 days,
    a contact, and an unsubscribe link valid 60 days (the Worker's /unsubscribe does not expire)."""
    who = f'DrawSight, {mailing_address}. Contact: contact@expressentrydrawsight.com'
    why = 'You get this because you signed up at expressentrydrawsight.com on {signed_up}.'
    return (f'<p style="color:#505E70;font-size:12px">{html.escape(why)}<br>{html.escape(who)}<br>'
            '<a href="{unsubscribe}">Unsubscribe</a></p>', f'{why}\n{who}\nUnsubscribe: {{unsubscribe}}\n')


def recipients(subscribers, already):
    """(email, entry) for consenting entries with a valid token that haven't had this week's digest, oldest signup first."""
    out = [(e, s) for e, s in subscribers.items() if isinstance(s, dict) and s.get('consent_at') and TOKEN.match(str(s.get('token', '')))
           and s['token'] not in already]
    return sorted(out, key=lambda x: x[1]['consent_at'])


def room(log, today):
    """How many emails may go out now, under our daily and monthly caps."""
    day, month = today.isoformat(), today.isoformat()[:7]
    sent_month = sum(n for d, n in log.get('days', {}).items() if d.startswith(month))
    return max(0, min(DAILY_CAP - log.get('days', {}).get(day, 0), MONTHLY_CAP - sent_month))


def messages(batch, sender, subject, body, text, mailing_address):
    foot_html, foot_text = footer(mailing_address)
    out = []
    for email, s in batch:
        link = f"{HOME}unsubscribe?token={s['token']}"
        fill = lambda t: t.replace('{unsubscribe}', link).replace('{signed_up}', s['consent_at'][:10])   # token is 32 hex, safe in HTML
        out.append({'from': sender, 'to': [email], 'subject': subject, 'html': body + fill(foot_html), 'text': text + fill(foot_text),
                    'headers': {'List-Unsubscribe': f'<{link}>', 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click'}})
    return out


def refusal(env):
    """Why sending is not allowed, or '' when everything the owner must provide is there."""
    if not env.get('RESEND_API_KEY'): return 'no RESEND_API_KEY secret'
    if len(env.get('EMAIL_MAILING_ADDRESS', '').strip()) < 10: return 'no EMAIL_MAILING_ADDRESS (CASL needs a mailing address in every email)'
    if not FROM_OK.match(env.get('EMAIL_FROM', '').strip()): return 'EMAIL_FROM is not an address on expressentrydrawsight.com'
    return ''


def post(payload, key, idem):
    req = urllib.request.Request(API, data=json.dumps(payload).encode(), method='POST', headers={
        'Authorization': f'Bearer {key}', 'Content-Type': 'application/json', 'Idempotency-Key': idem, 'User-Agent': 'DrawSight-digest'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'Resend refused the batch: HTTP {e.code}') from None   # body not printed: it can echo addresses


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--send', action='store_true'); ap.add_argument('--site', default='site')
    a = ap.parse_args()
    today = datetime.now(timezone.utc).date()
    rounds = json.load(open(os.path.join(a.site, 'data', 'rounds.json')))
    subject, body, text = digest(rounds, today)
    why_not = refusal(os.environ)
    import machine_state
    subscribers = {}
    if machine_state.available():
        try: subscribers = machine_state.state('subscribers')
        except (RuntimeError, OSError, ValueError) as e: print('Subscriber list not read:', e)
    if not why_not and not machine_state.available(): why_not = 'no private state store here (the workflow needs id-token: write)'
    if not a.send or why_not:
        print(f'Email digest: preview only ({"no --send" if not a.send else why_not}). {len(subscribers)} on the list.')
        print('Subject:', subject); print(text + footer(os.environ.get('EMAIL_MAILING_ADDRESS', '').strip() or '<mailing address not set>')[1])
        return
    week = week_of(today)
    log = machine_state.state('email-digest') or {}
    if log.get('week') != week: log = {'week': week, 'sent': [], 'days': log.get('days', {})}
    todo = recipients(subscribers, set(log['sent']))[:room(log, today)]
    print(f'Email digest {week}: {len(todo)} to send now, {len(recipients(subscribers, set(log["sent"]))) - len(todo)} left for later.')
    for i in range(0, len(todo), BATCH):
        batch = todo[i:i + BATCH]
        idem = 'digest-' + hashlib.sha256((week + ''.join(s['token'] for _, s in batch)).encode()).hexdigest()[:40]
        post(messages(batch, os.environ['EMAIL_FROM'].strip(), subject, body, text, os.environ['EMAIL_MAILING_ADDRESS'].strip()),
             os.environ['RESEND_API_KEY'], idem)
        log['sent'] += [s['token'] for _, s in batch]
        log['days'][today.isoformat()] = log['days'].get(today.isoformat(), 0) + len(batch)
        log['days'] = dict(sorted(log['days'].items())[-62:])
        machine_state.state('email-digest', log)   # saved after every batch, so a failure never re-sends a batch that went
        time.sleep(0.2)   # well under 10 requests a second
    print(f'Email digest {week}: sent {len(todo)}.')


if __name__ == '__main__':
    main()
