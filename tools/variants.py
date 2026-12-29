#!/usr/bin/env python3
"""Opening-card A/B tests (plan, Phase 2: "test 2 or 3 opening cards per series and keep the one that gets more saves").

A series (one kind of Reel or carousel) has 2-3 openings. Each day uses the next one in turn (the day's ordinal number,
so every platform shows the same opening that day and a weekly series still rotates). The opening used is kept with the
post in the machine's private state (state/variants.json: {first line of the post: {series, variant, date}}), so
social_report.py can compare results by series and opening. Nothing is adopted automatically: the report shows the
numbers, and the opening is kept by hand once one leads on later weeks too.
"""
from datetime import date

chosen = {}   # tag -> {'series', 'variant'}: openings picked this run, saved with the post in after_post()


def pick(tag, series, options, when, fixed=None):
    """(index, option) for this post: options rotate by day, or always option `fixed` once the owner chose one.
    Recorded for `tag` (under the option's letter) until the post is logged."""
    if not options: raise ValueError(f'No openings for {series}.')
    day = when if isinstance(when, date) and not hasattr(when, 'hour') else when.date()
    i = day.toordinal() % len(options) if fixed is None else fixed
    chosen[tag] = {'series': series, 'variant': chr(ord('A') + i)}
    return i, options[i]


def record(tag, today):
    """Keep the opening this post used (private state, inside the workflow only). Never stops a post."""
    if tag not in chosen: return
    try:
        import machine_state
        if not machine_state.available(): return
        log = machine_state.state('variants') or {}
        log[tag[:120]] = {**chosen[tag], 'date': today}
        machine_state.state('variants', dict(sorted(log.items(), key=lambda kv: kv[1]['date'])[-300:]))   # small: the state has a size cap
    except Exception as e:   # the post is out; only its A/B record is missing
        print(f'Opening variant not recorded for {tag}: {e}')


def label(rows, log):
    """Give each results row the series and opening of its post (matched on the post's first line)."""
    for r in rows:
        hit = next((v for t, v in (log or {}).items() if r.get('title', '').startswith(t[:120])), None)
        if hit: r.update(series=hit['series'], variant=hit['variant'])
    return rows
