"""The last-minute check (owner, 2026-12-29: what goes out must be "verified current as of the time it's posted"). Just before
a post that relies on IRCC pages goes out, each of those pages is read again. If its visible text changed since the machine
last saw it in a way that matters, the same policy-watch hold the daily check would open is opened now, so the post waits and
another verified post takes its slot. Cosmetic edits (dates, page furniture) never hold anything. A page that can't be read
just now doesn't block the post: the daily check and its holds still apply."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_SEEN, _RUN = {}, {}   # page text the machine last saw (kept in private state between runs); results within this run


def sources():
    sys.path.insert(0, str(ROOT))
    from work.model_lab.source_monitor import SOURCES, fetch
    return {s['id']: s for s in SOURCES if s.get('format', 'html') == 'html'}, fetch


def seen():
    if not _SEEN:
        _SEEN['pages'] = {}
        try:
            import machine_state
            if machine_state.available(): _SEEN['pages'] = (machine_state.state('source_seen') or {}).get('pages', {})
        except Exception as e:
            print('Last-minute check: saved pages unavailable:', e)
    return _SEEN['pages']


def save():
    try:
        import machine_state
        if machine_state.available(): machine_state.state('source_seen', {'pages': _SEEN['pages']})
    except Exception as e:
        print('Last-minute check: pages not saved:', e)


def check(ids, fetch=None, known=None, open_issue=None):
    """'' when every page is as last seen (or can't be read just now), else why the post waits."""
    import policy_watch as pw
    known = known or sources()[0]
    fetch = fetch or sources()[1]
    open_issue = open_issue or (lambda issue: pw.open_new([issue]))
    pages, why, changed = seen(), [], False
    for sid in ids:
        src = known.get(sid)
        if not src: continue
        if sid not in _RUN:
            try:
                raw = fetch(src['url'])
            except Exception as e:   # IRCC down or slow: the daily check covers it
                print(f'Last-minute check: {sid} unreadable just now ({type(e).__name__}); posting on the daily check.'); _RUN[sid] = ''; continue
            lines = pw.page_lines(raw)
            digest = hashlib.sha256('\n'.join(lines).encode()).hexdigest()
            old = pages.get(sid)
            _RUN[sid] = ''
            if old and old['sha'] != digest:
                added, removed = pw.text_diff('\n'.join(f'<p>{l}</p>' for l in old['lines']), '\n'.join(f'<p>{l}</p>' for l in lines))
                if added or removed:
                    issue = pw.change_issue(src, hashlib.sha256(raw).hexdigest(), added, removed)
                    if pw.HOLD in issue['labels']:
                        open_issue(issue); _RUN[sid] = f"{src['topic']} changed just now"
            if not old or old['sha'] != digest:
                pages[sid] = {'sha': digest, 'lines': lines}; changed = True
        if _RUN[sid]: why.append(_RUN[sid])
    if changed: save()
    return '; '.join(why)
