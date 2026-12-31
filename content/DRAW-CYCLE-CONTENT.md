# Draw-cycle content layer (for the posting machine)

Moved here from the website plan (Ian, Dec 30: the Copilot plan is for the website only). This is how the machine reads the
draw cycle when it picks, writes and schedules content. It extends `content/playbook.json` (`moments`, `moment_windows`,
`worry_words`) and `tools/draw_cycle.py`. Nothing here is built yet; each part is its own PR for Ian to merge, behind
`DRAW_PHASE=on` (off by default). The phase signals come from `site/data/phase.json`, which the site plan's section 5.1 builds.

**Rule over everything here:** serve the feeling honestly. No fake urgency, no fear bait, no false hope, every number sourced.
The machine only picks scripts and templates Ian approved; it never writes or posts a new script on its own.

## 1. Phases and what to post


| Phase | Detected when | What people feel | What they need | Content (topics, format, tone) |
|---|---|---|---|---|
| **Quiet** | No round in 48 h, chance this week < 50%, no news | Waiting, doubt, "is anything happening?" | Something useful to do; reasons to trust the process | How-tos and evergreen explainers (dates that expire, police certificates, scam checks, raising a score); stories that model preparation. Calm, practical. |
| **Long gap (per stream)** | `gap_state` = `long` or `dormant` for a stream | Worry, "did they forget us?", rumour-chasing | Facts about the gap, alternatives, reassurance without promises | Data explainer on that stream's history ("Teachers: 15 months without a round"), alternatives (French, PNP, other categories they may fit), "what you can control". Never "a round is coming". |
| **Pre-window** | Chance this week ≥ 50% (`week.json`), or Thursday onward with next week ≥ 50% | Anticipation, nervous checking | "Am I in range?", what to prepare if invited | Forecast (labelled estimate, with range and track record), "am I in range" how-to, the 60-day preview. Hooks are questions ("A round next week?"), not alarms. |
| **Round today** | IRCC round dated today (`round_live`) | Spike of attention; anxiety then relief or disappointment | The result fast, what the cutoff means | Triggered round template (already approved), then a "read this round" explainer. Result first, speed over polish. |
| **After: invited** | 0–2 days after a round | Relief, then overwhelm | Next steps, documents, the 60 days | Story of someone's 60 days, documents, medical, fees, reference letters. |
| **After: missed** | 0–2 days after a round | Disappointment, comparison | Where they stand now, what could change, the next estimate | "Missed this one?" (exists in `draw_cycle.py`), improvement paths, other streams. No playful posts (existing aftermath rule). |
| **Surprise** | Cutoff outside the saved range (`surprise`) | Confusion, distrust | Honest explanation of the miss | The existing surprise post: forecast vs actual, the miss in points, what changed if known. |
| **Policy news** | IRCC news in 48 h or new pool snapshot | Uncertainty | What changed and where to check | "What changed" explainer; facts.json updated first. |

People are in different phases at once (a CEC candidate after a CEC round, an education worker in a long gap). The site shows the
global phase plus per-stream states for the streams a visitor picked (stored in `localStorage`).

## 2. How the content picker uses it (ticket C1, behind a flag)

- **C1: phase input for the planner.** Files: `tools/draw_phase.py` (new), a read-only call from `tools/playbook.py`'s moment
  detection, a new section `phase_mix` in `content/playbook.json`. Behind `DRAW_PHASE=on` (repo variable, default off). Ian merges.
- **Topic mix by phase** (share of the day's six slots; a guide, filled only with approved scripts):
  - Quiet: 3 how-to, 1 data explainer, 1 story, 1 forecast/track-record.
  - Long gap (stream X): swap one how-to for a stream-X data explainer and one for an "other paths" explainer.
  - Pre-window: 2 forecast/"am I in range", 2 how-to (readiness, 60 days), 1 story, 1 data.
  - Round day: the triggered round post first; the rest of the day keeps its approved scripts, minus anything playful.
  - Aftermath (48 h): invited/missed pair, one "read this round" explainer; no light or promotional posts.
- **Hooks and tone:** picked from the phase's row in 5.2. The existing `worry_words` regex stays as a hard block on every caption
  and script line (hurry, act now, last chance, guaranteed...). Add to it: "deadline is coming", "don't wait", "before it's gone".
- **Slot timing:** the six Toronto slots stay (`volume.slots`). On round day the triggered post goes when the round job runs, and
  the 45-minute draw-week gap (`draw_week_gap_minutes`) applies. In pre-window weeks, the forecast goes in the 12 PM slot (highest
  noon attention); "while you wait" how-tos lead the 9 AM slot in quiet weeks.
- **Learning:** after 4 weeks, compare saves/shares/watch time per phase × format from `tools/social_report.py`; shift the mix
  within the guide above only if a format beats the others by a clear margin across at least 3 weeks. Never optimise for comments
  driven by fear (exclude posts flagged by `worry_words` from the learning set).
- **Approvals unchanged:** the picker only chooses among scripts Ian has approved (or approved templates). It never writes or
  posts a new script on its own.

## 3. What people want to see, by outcome and expectation

Two kinds of signal decide what to show:

- **Round-level signals (the machine and the site both have them):** which stream was drawn, whether a round happened when
  DrawSight's weekly chance said it was likely (`week.json` chance ≥ 50%) or not, whether the cutoff rose or fell against that
  stream's previous round (`rounds.json`), whether it landed inside DrawSight's saved range (`scorecard.json`), round size vs the
  stream's recent median.
- **Person-level signals (the site only, from `localStorage`, never sent anywhere):** the visitor's stream(s) and score, and so
  their distance to the latest cutoff and to DrawSight's next range: **close** (within 10 points either side), **far below**
  (more than 10 under), **above** (at or over the cutoff). Social posts can't know a person, so posts branch on round-level
  signals and speak to every group in one post ("If you were above 550...", "If you were within 10 points...").

Expectation is read from DrawSight's own saved estimate, never guessed: **expected** = the round came in a week DrawSight called
≥ 50% likely, or the visitor's score was inside or above the saved range; **surprised** = no round in a ≥ 50% week, a round in a
< 50% week, or a cutoff outside the saved range.

| Segment | Moment | What they want to see | Machine posts | Picked by |
|---|---|---|---|---|
| Invited (score ≥ cutoff, their stream) | 0–48 h after their round | Confirmation, then the 60-day path | "Invited? Your 60 days" story; documents, medical, fees how-tos | Their stream drawn, score ≥ cutoff |
| Expected an invite, missed narrowly (within 10 under) | 0–48 h after their round | Why, how close, what's next, no blame | "Missed by a few points?" explainer: tie-break rule, how cutoffs move, the next estimate | Stream drawn, score 1–10 under, they were inside the saved range |
| Far below (more than 10 under) | After any round in their stream | A realistic path, not false hope | "Five ways to raise your score", French points, nomination explainers | Score > 10 under |
| Surprised: cutoff jumped up | After a round with cutoff above the previous one and above the saved range | What happened, honestly | The existing surprise post; size and pool explainer | Cutoff > previous and > range high |
| Surprised: cutoff fell | After a cutoff below the range | Excitement checked against reality | Data explainer on the drop and round size, without promising repeats | Cutoff < range low |
| Their stream not drawn, another stream was | Day of / after another stream's round | "What does this mean for me?" | "Read this round" explainer that names who it was for and who it wasn't | Round stream ≠ visitor stream |
| No round in a week DrawSight called likely | Friday of a ≥ 50% week with no round | Frustration, rumours | Honest "no round this week" post with the track record of such weeks; scam-safety reminder (rumour weeks bring scams) | `week.json` chance ≥ 50%, no round by Friday |
| Long gap in their stream | Any day, stream `long`/`dormant` | Reassurance, alternatives | Stream history data explainer, "other paths" how-to | `gap_state` |
| Close to the next range (pre-window) | Pre-window | "Am I in range?" | Forecast post, "am I in range" how-to | Score within 10 of the next range, pre-window phase |
| New to the pool / just exploring | Any | Orientation | Which-program, read-a-round, what-a-cutoff-means how-tos | No stored profile |

Rules for this matrix:

- Wording never claims to know whether someone was invited, never predicts a date, and never promises the next cutoff.
- "Close" and "far" use IRCC's actual cutoff and DrawSight's labelled range only.
- One post can serve several segments; it leads with the largest group (by IRCC's pool bands in `pool.json`) and keeps each
  segment's line one sentence long.
- Tests: add each row as a fixture in `tests/draw_phase_test.py` (segment and moment in, expected panel id and post type out).

## 4. Using it to plan the schedule (ticket C2, behind the same flag)

The matrix only helps if it shapes what gets written and when. C2 adds a planning step that turns the signals into a week's brief
and a same-day override. **It plans; it never approves or posts.** Scripts still go to Ian a day at a time, and only approved
scripts and approved templates post.

**C2.1 Weekly plan (Sunday 6 PM Toronto)**
- New `tools/week_plan.py`, run by a new scheduled job in a PR Ian approves. Reads `phase.json`, `week.json`, `rounds.json`,
  `pool.json`, `scorecard.json`, the last 4 weeks of `tools/social_report.py` results, and `content/facts.json`.
- Writes `content/plans/<monday>.json` and a readable `content/plans/<monday>.md`:
  - **Expected phase per day** (Mon–Sun) from `week.json`'s daily chances and closed days: quiet, pre-window, likely-round days.
  - **Per day, six slots** (9, 12, 1, 6, 8, 9 PM): format (how-to, data, forecast, story), topic, the segment it serves first
    (from 5.5), hook style, info depth (see below), the facts it will use (fact ids), and the zone length.
  - **Streams to watch** this week (`gap_state` long or dormant, or chance ≥ 50%) and the explainer each one gets.
  - **Gaps in facts**: topics the plan wants but `facts.json` can't support yet (these become research tasks, never guesses).
- The plan is the brief the script writer (Claude, or Copilot drafting for Ian) works from for the daily batch.

**Info depth by segment** (what each slot goes into, within its zone):
- *New / exploring:* one idea, defined terms, no jargon, ends with where to check.
- *Close to cutoff:* numbers first (range, tie-break, last cutoffs with dates), what moves a few points.
- *Far below:* the biggest levers in order of points for typical profiles, honest about time needed.
- *Invited:* steps and documents in order, IRCC's own words for deadlines.
- *Long-gap stream:* the history with dates, what IRCC has and hasn't said, alternatives.

**Hook rules:** the hook names the segment's real question ("Missed by a few points?", "No teacher round in 15 months: why?"),
uses a sourced number when one exists, and passes `worry_words`. No hook promises an outcome.

**C2.2 Daily check (8 AM Toronto, and before each slot)**
- Re-reads `phase.json`. If the day's phase matches the plan, nothing changes.
- If not, it picks from the **bank of approved scripts** the best fit for the new phase (by format and segment tags in each
  blueprint), and moves the planned script to the bank for a later day. It never edits an approved script's words.
- Blueprints get two new optional fields for this: `"segments": ["close", "invited", ...]` and `"phases": ["quiet", ...]`.
  `tools/blueprint.py check()` accepts them; nothing else about the blueprint changes.

**C2.3 Same-day override (a round or IRCC news lands)**
- Trigger: the existing round watch (worker cron → `round-quick.yml`) or `policy_watch.py`.
- Order: (1) the approved triggered template (round, pool, news) posts at once, as today; (2) the next slot that day becomes the
  "read this round" explainer if an approved one fits that stream, otherwise it stays as planned; (3) light or playful scripts
  later that day are swapped for bank how-tos (the existing aftermath rule); (4) the next day's plan is rebuilt for the aftermath
  phase (invited / missed pair, receipt-based explainer, and a surprise post if the cutoff fell outside the saved range).
- Site: the banner and receipt update from the same round job; the calendar feed gets the round event.
- If no approved script fits the new phase, the slot stays as planned or empty (rulebook: an empty slot beats a weak post), and
  the plan logs which script type is missing so it's written for the next batch.

**C2.4 Learning loop (monthly)**
- Compare saves, shares, completion and follows per phase × format × segment. Adjust the next month's mix within ±1 slot a day
  per format, only on a difference that holds for at least 3 weeks. Report the change in the plan's `.md` so Ian sees why.

**Sample week A: a draw week** (week.json: Tue 30%, Wed 60%, Thu 40%; CEC long gap; round lands Wed 11 AM, CEC, cutoff 4 above
the saved range)

| Day | 9 AM | 12 PM | 1 PM | 6 PM | 8 PM | 9 PM |
|---|---|---|---|---|---|---|
| Sun (plan built) | how-to: dates that expire | forecast: next week's chances (estimate) | data: CEC's gap with dates | how-to: 60-day preview | story: preparing early | data: last 4 cutoffs |
| Mon pre-window | how-to: read a round | forecast: "am I in range?" (CEC, French) | data: pool bands | how-to: documents to start now | story: Ravi's police certificates | how-to: scam check |
| Tue pre-window | how-to: tie-break rule | forecast update (if numbers changed) | data: round sizes | how-to: proof of funds | story: 60 days | data: French points |
| Wed round day | how-to (as planned) | **round template at 11 AM**, then "read this round" at noon | data: what the cutoff means vs last | **invited / missed pair** | story swapped for "missed by a few points?" | surprise post: forecast vs actual |
| Thu aftermath | how-to: invited, your documents | data: receipt and next range | how-to: raise your score | story: Mei's 60 days | data: other streams' gaps | how-to: medical and fees |
| Fri | how-to | forecast: next week (estimate) | data | how-to | story | data |

**Sample week B: a quiet week** (week.json: all days < 30%; Education dormant; new pool snapshot Tuesday)

| Day | 9 AM | 12 PM | 1 PM | 6 PM | 8 PM | 9 PM |
|---|---|---|---|---|---|---|
| Mon quiet | how-to: three dates | story: preparing while you wait | data: track record | how-to: scam check | how-to: five ways to raise a score | story: police certificates |
| Tue pool snapshot | **pool template** | data: what changed in the pool (dated) | how-to: where you sit in the bands | how-to: proof of funds | story: Luc and trades | data: CEC history |
| Wed quiet | data: Education's 15 months, alternatives | how-to: which program fits | how-to: French points | story: Yusuf and the province | data: nominee scores explained | how-to: decline vs expire |
| Thu quiet | how-to: reference letters | forecast: next week (if ≥ 50% on Thursday, the plan switches Fri to pre-window) | data | how-to | story | data |
| Fri quiet | how-to | data | how-to | story | how-to | data |

Tests for C2: `tests/week_plan_test.py` (both sample weeks as fixtures produce the tables above; a Wednesday round triggers the
override order; no plan ever schedules an unapproved script; every planned topic lists fact ids that exist in `facts.json`).

## 5. Honesty tests for content

- Every hook, caption and script line is checked against `worry_words`.
- No post predicts a round date, promises a cutoff, or claims to know who was invited.
- Every forecast is labelled as DrawSight's estimate, with its range and track record.
