# Draw-cycle snapshot

Run `python tools/draw_phase.py` to generate `site/data/phase.json` from the
published files. This is a snapshot, not a live service: consumers must check
`made_at`, and must treat an older snapshot as stale. Times without offsets in
the machine's inputs are Toronto local time; output has an explicit offset.
No round date is predicted. Chances are DrawSight estimates, not IRCC dates.

`rounds.json` supplies round dates and stream history; `meta.json` supplies the
last successful feed check and failure status. A negative round signal requires
a successful check on the snapshot's Toronto date; known positive rounds can
still be shown when the check is stale. Dates without times cannot prove whether
a round two calendar days ago was within 48 hours. `week.json` supplies the
current week's `p_now`, next week's `p_before_week`, and the current week's
closed dates. Its timestamp and calendar week must match the snapshot date.
Empty, incomplete or stale chance lists are unknown, not zero.

Typical gaps are the median of the seven intervals between the last eight
rounds (or the available intervals). `days_since_last` is calendar time. For
classification only, published closed dates after the round through today are
excluded. Since `week.json` does not publish a complete historical holiday
calendar, gap state is unknown when the last round predates its current-week
calendar; absence of an old holiday cannot be assumed. The 180-day dormant
threshold uses these same adjusted days. With fewer than two rounds, a median
and median-based state are unknown.

`scorecard.json` supplies a surprise only when every latest-round saved range
can be matched to a round and was saved before its date. A known miss takes
precedence over unmatched rounds; otherwise incomplete evidence is unknown.
The public pool file has a snapshot date, not the date when it was newly
published, and the policy watcher does not publish a persistent feed/check
record. Therefore `pool_snapshot_new` and `ircc_news_48h` are null, not false;
quiet and policy-news phases cannot currently be established. Null means
unknown, never no. The global phase precedence is round today, surprise,
after round, pre-window, quiet, then unknown. Person-specific outcomes and UI
states are not part of this engine.

The site phase names correspond to the existing `content/playbook.json` moments:
`round_today` to `round_live`, `after_round` to `round_aftermath`, `pre_window`
to `build_up`, and `surprise` and `quiet` to their namesakes. The content
playbook remains unchanged; its own decision rules are not replaced.

The current change intentionally does not hook the generator into the machine.
Running it on every data rebuild requires a **separate owner-approved PR**.
