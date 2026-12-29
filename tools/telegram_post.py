#!/usr/bin/env python3
"""Draw alerts for the DrawSight Telegram channel: each new IRCC round and the Monday outlook, as the same cards.

A bot cannot read a channel's history, so what was posted is kept in the machine's private state on the site
Worker (state/telegram.json, readable only with this workflow's GitHub OIDC token). Policy holds apply as elsewhere.
Needs TELEGRAM_BOT_TOKEN (from @BotFather) and TELEGRAM_CHANNEL (e.g. @drawsight), with the bot an admin of the
channel allowed to post. Without them it posts nothing and prints what it would post.
Usage: telegram_post.py [--check] [--site site]
"""
import argparse, json, os, re, sys, urllib.error, urllib.request, uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facebook_post import QUEUE_FILE, after_post, localized, plan, track  # noqa: E402
from instagram_post import state  # noqa: E402

ALERTS = ('Round #', 'Week of', 'IRCC update', 'Draw watch', "Next week's forecast", 'Category spotlight',
          'Latest Express Entry cutoffs', 'Week in review', 'Forecast record', "What's next after round", 'Quiz: ',
          'Example: ', 'Locked in: ', 'This week so far: ')   # example stories as photo albums keep the story share on Telegram too (owner, 2026-12-29)   # quizzes as native polls; rounds, forecasts, IRCC news and the record; verified guides from the queue go too (owner, 2026-12-28: 6 a day on each platform)
KEEP = 200


def tg_caption(caption, link):
    text = re.sub(r'(are|is) in the first comment\.', rf'\1 here: {link}', caption)
    text = localized(text, 'here', link)   # French and Spanish posts
    return text if link in text else f'{text}\n{link}'


def bot(method, token, fields=None, photo=None, files=None):
    url = f'https://api.telegram.org/bot{token}/{method}'
    files = files or ({'photo': photo} if photo else None)
    if files:
        b = uuid.uuid4().hex; body = b''
        for k, v in (fields or {}).items():
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        for k, data in files.items():
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{k}.png"\r\nContent-Type: image/png\r\n\r\n'.encode() + data + b'\r\n'
        body += f'--{b}--\r\n'.encode()
        req = urllib.request.Request(url, data=body, headers={'Content-Type': f'multipart/form-data; boundary={b}'})
    else:
        req = urllib.request.Request(url, data=json.dumps(fields or {}).encode(), headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)['result']
    except urllib.error.HTTPError as e:  # Telegram's reason, never the bot token
        raise RuntimeError(f"Telegram refused {method}: HTTP {e.code} {json.loads(e.read() or b'{}').get('description', '')}") from None


def ids(result):
    """Message ids from a send result (one message, or an album's list), kept so remove_post can delete them later."""
    return [m['message_id'] for m in (result if isinstance(result, list) else [result]) if isinstance(m, dict) and 'message_id' in m]


def send(token, channel, cards, text):
    """Every card (an album when there are several) and the whole text: captions over Telegram's 1,024 characters go in
    a message right after the pictures, never cut short. Returns the message ids."""
    short = text if len(text) <= 1024 else text.split('\n')[0]
    if len(cards) == 1:
        sent = ids(bot('sendPhoto', token, {'chat_id': channel, 'caption': short}, photo=cards[0]))
    else:
        media = [{'type': 'photo', 'media': f'attach://p{i}', **({'caption': short} if i == 0 else {})} for i in range(len(cards[:10]))]
        sent = ids(bot('sendMediaGroup', token, {'chat_id': channel, 'media': json.dumps(media)}, files={f'p{i}': c for i, c in enumerate(cards[:10])}))
    if short != text: sent += ids(bot('sendMessage', token, {'chat_id': channel, 'text': text[:4096], 'link_preview_options': {'is_disabled': True}}))
    return sent


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--site', default='site'); ap.add_argument('--check', action='store_true'); ap.add_argument('--launch', action='store_true')
    a = ap.parse_args()
    token, channel = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip(), os.environ.get('TELEGRAM_CHANNEL', '').strip()
    if a.check:
        if not (token and channel): raise SystemExit('TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL are not set.')
        me, chat = bot('getMe', token), bot('getChat', token, {'chat_id': channel})
        member = bot('getChatMember', token, {'chat_id': channel, 'user_id': me['id']})
        print(f"Bot @{me['username']} in {chat.get('title')}: {member['status']}, can post: {member.get('can_post_messages')}")
        print('Machine state:', 'ok' if isinstance(state('telegram'), dict) else 'unreadable', '(nothing was posted)')
        return 0
    ready = bool(token and channel)
    done = (state('telegram') if ready else {}).get('posted', [])
    queued = {q['tag'] for q in json.load(open(QUEUE_FILE))} if os.path.exists(QUEUE_FILE) else set()   # verified guides keep the daily floor (owner, 2026-12-28)
    todo = [t for t in plan(a.site, '\n'.join(d['tag'] for d in done), done, datetime.now(), text='tag', when='at', platform='telegram', launch=a.launch)
            if t[0].startswith(ALERTS) or t[0] in queued]
    if not todo: print('Nothing new to post on Telegram.')
    failed = 0
    for tag, caption, card, link in todo:
        if not ready:
            print(f'Telegram not set up; would post {tag}:\n{tg_caption(caption, link)}\n'); continue
        try:
            quiz = next((q for q in json.load(open(QUEUE_FILE)) if q['tag'] == tag and q.get('options')), None) if tag.startswith('Quiz: ') else None
            if quiz:   # Telegram's own quiz poll: people answer in the channel and see the explanation
                sent = ids(bot('sendPoll', token, {'chat_id': channel, 'question': quiz['title'][:300], 'options': [{'text': o[:100]} for o in quiz['options']],
                                                   'type': 'quiz', 'correct_option_id': quiz['answer'], 'explanation': quiz['explanation'][:200], 'is_anonymous': True}))
            else:
                cards = card()
                sent = send(token, channel, cards if isinstance(cards, list) else [cards], tg_caption(caption, track(link, 'tg', tag, datetime.now())))
            done = (done + [{'tag': tag, 'at': datetime.now().astimezone().isoformat(), 'ids': sent}])[-KEEP:]
            state('telegram', {'posted': done})
            print('Posted to Telegram:', tag); after_post(tag, 'telegram')
        except (RuntimeError, ValueError) as e:   # one bad post never stops the others
            print(e); failed += 1
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
