# Draw-cycle snapshot

**Incomplete:** this engine cannot yet establish quiet in production or every
historical stream gap. It is not a complete implementation of plan 5.1.
Run `python tools/draw_phase.py` to generate `site/data/phase.json` from the
published files and the optional official news feed. This is a snapshot, not a live service: consumers must check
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

Typical gaps are the median of the seven calendar intervals between the last
eight rounds (or available intervals). `days_since_last` is calendar time.
Ratio-based classifications exclude published closed days after the round.
For older days with no published calendar, the engine bounds the adjusted gap:
every unknown day may be closed or open. It reports a ratio-based state only
when every possible value gives the same state. The separate "no round in 180
days" dormant rule uses calendar inactivity, not a holiday-adjusted gap. With
fewer than two rounds, the median and median-based state are unknown.

The repo has `work/pipeline/ircc_calendar.py`, but it is a forecasting
calendar with recurring rules and an assumed holiday break, not a published
historical record of actual closures. It is not used as historical evidence.
Consequently, some long/dormant ratios remain unknown even with fresh rounds.

`scorecard.json` supplies a surprise only when every latest-round saved range
can be matched to a round and was saved before its date. A known miss takes
precedence over unmatched rounds; otherwise incomplete evidence is unknown.
The public pool file has an as-of date, not a publication/first-observed time.
A snapshot dated today or yesterday is known to be less than 48 hours old;
an older date cannot prove whether it was just published, so the pool signal
otherwise remains null, never false. This prevents a production `quiet`
classification until a trustworthy observation history is published.

`tools/policy_watch.py` fetches the [official Atom feed](https://api.io.canada.ca/io-server/gc/news/en/v2?dept=departmentofcitizenshipandimmigration&sort=publishedDate&orderBy=desc&publishedDate%3E=2021-07-23&pick=50&format=atom)
but persists only GitHub
issues, not a complete feed/check record. The engine may fetch that same
official feed: a recent relevant item proves news; no recent news is established
only if every entry has a valid timestamp/link and the ordered feed covers the
full 48 hours. An unavailable, malformed or insufficient feed is unknown.
The feed could not be reached in this environment (DNS failure on 2027-01-01);
the checked-in snapshot therefore has an unknown news signal. `--no-news`
disables the optional fetch. Missing or invalid required rounds, week, metadata
or pool inputs stop generation with an error; a missing/invalid optional
scorecard or unavailable news feed emits a warning.

Null means unknown, never no. The global phase precedence is round today,
surprise, after round, policy news, pre-window, quiet, then unknown.
Person-specific outcomes and UI states are not part of this engine.

The site phase names correspond to the existing `content/playbook.json` moments:
`round_today` to `round_live`, `after_round` to `round_aftermath`, `pre_window`
to `build_up`, `policy_news` to `policy_change`, and `surprise` and `quiet` to their namesakes. The content
playbook remains unchanged; its own decision rules are not replaced.

The current change intentionally does not hook the generator into the machine.
Running it on every data rebuild requires a **separate owner-approved PR**.
