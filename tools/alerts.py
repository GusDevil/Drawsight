#!/usr/bin/env python3
"""Failure alerts to Ian's phone through the DrawSight Telegram bot (GitHub issues stay as the record).
  alerts.py link   after Ian sends /start to the bot in a private chat: that chat becomes the alert chat (kept in the
                   machine's private state, state/alerts.json, never printed) and the bot confirms there.
  alerts.py send   tells the alert chat that a run failed (RUN_NAME, RUN_URL, RUN_EVENT, RUN_AT from the workflow_run event), at
                   most once every 6 hours per workflow so a broken hourly job does not flood the phone.
Needs TELEGRAM_BOT_TOKEN and the workflow's OIDC token (id-token: write). Without them, or before a chat is linked, it sends nothing."""
import os, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from machine_state import available, state  # noqa: E402

QUIET = timedelta(hours=6)
LINK_WITHIN = timedelta(minutes=30)


def bot(method, token, fields=None):
    from telegram_post import bot as call
    return call(method, token, fields)


def newest_start(updates, now):
    """The private chat that most recently sent /start, if within the last 30 minutes."""
    best = None
    for u in updates:
        m = u.get('message') or {}
        if (m.get('chat') or {}).get('type') == 'private' and (m.get('text') or '').strip().split(' ')[0] == '/start':
            at = datetime.fromtimestamp(m.get('date', 0), timezone.utc)
            if now - at <= LINK_WITHIN and (best is None or at > best[1]): best = (m['chat']['id'], at)
    return best and best[0]


def link(token, now, store=state, call=bot):
    # channel_post stays allowed: remove_post.py reads the bot's channel posts through the same update queue
    chat = newest_start(call('getUpdates', token, {'allowed_updates': ['channel_post', 'message']}), now)
    if not chat:
        print('No /start from a private chat in the last 30 minutes. Send /start to the DrawSight bot in Telegram, then run this again.')
        return False
    saved = store('alerts')
    store('alerts', {**(saved if isinstance(saved, dict) else {}), 'chat': chat, 'linked_at': now.isoformat()})
    call('sendMessage', token, {'chat_id': chat, 'text': 'DrawSight alerts are linked to this chat. You will hear here when a machine or posting run fails.'})
    print('Alert chat linked.')
    return True


def message(name, url, event, at):
    when = at.astimezone(ZoneInfo('America/Toronto')).strftime('%b %-d, %-I:%M %p') if at else 'just now'
    return f'DrawSight: the {name} run failed ({event}, {when} Toronto time).\n{url}\nThe site keeps the last good data. Details are on GitHub.'


def send(token, name, url, event, at, now, store=state, call=bot):
    saved = store('alerts')
    saved = saved if isinstance(saved, dict) else {}
    chat = os.environ.get('TELEGRAM_ALERT_CHAT_ID', '').strip() or saved.get('chat')
    if not chat:
        print('No alert chat linked yet: nothing sent.'); return False
    last = (saved.get('sent') or {}).get(name)
    if last and now - datetime.fromisoformat(last) < QUIET:
        print(f'An alert for {name} went out within 6 hours: nothing sent.'); return False
    call('sendMessage', token, {'chat_id': chat, 'text': message(name, url, event, at), 'disable_web_page_preview': True})
    store('alerts', {**saved, 'sent': {**(saved.get('sent') or {}), name: now.isoformat()}})
    print('Alert sent.')
    return True


def main():
    token = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
    if not token or not available():
        print('TELEGRAM_BOT_TOKEN or the OIDC token is missing: nothing sent.'); return
    now = datetime.now(timezone.utc)
    if sys.argv[1:2] == ['link']:
        if not link(token, now): sys.exit(1)
        return
    at = os.environ.get('RUN_AT', '')
    send(token, os.environ.get('RUN_NAME', 'machine'), os.environ.get('RUN_URL', ''), os.environ.get('RUN_EVENT', ''),
         datetime.fromisoformat(at.replace('Z', '+00:00')) if at else None, now)


if __name__ == '__main__':
    main()
