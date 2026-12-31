# DrawSight handoff (Dec 31, 2026)

This is for whoever picks the work up next: Claude, GitHub Copilot or a person. Read the rules first. They come from the owner, Ian, and they hold for every change.

## Rules that never change
1. **Ian approves every new script.** No new script or video posts until Ian has seen it and approved it in his own words. His approvals are recorded word for word in `content/approvals.json`, and only then is a row in `content/schedule.json` set to `"approved": true`.
   - A pass from any reviewer, a bot or Claude doesn't count.
   - The tests fail if an approved row has no recorded approval inside its window.
2. **Paid API calls stay off until Ian confirms the cap.** The `ANTHROPIC_API_KEY` secret is used only when the Pro sign-in can't answer, and only under the repository variable `CLAUDE_API_CAP_USD` (US dollars a month).
   - Unset or 0 means off. Nobody but Ian sets that variable.
3. **Every IRCC fact is checked on canada.ca, with its page and date**, in `content/facts.json`. Every number comes from IRCC's own data or from `site/data/week.json`. Forecasts are always labelled as DrawSight estimates, never guarantees.
4. **No half-baked posts.** An empty slot is better than a weak post (`content/rulebook.md`).
   - Each video stays inside its slot's duration zone: 9 AM 35 s, 12 PM 45 s, 1 PM 35 s, 6 PM 35 s, 8 PM 45 s, 9 PM 60 s. It may run at most 15% over.
   - A topic too big for its zone becomes numbered parts.
   - Not every post is a story. Data, forecast and how-to posts (`"format"` in a blueprint) don't force one.
5. **Never merge or approve a PR.** Merging is Ian's step. Don't change the repo's visibility, and don't delete posts.

## State on Dec 31, 2026 (Toronto time)
- **PR #165, fix-posting:** waiting for Ian's merge. Nothing posts until it's merged.
  - Pins Python 3.13 in `social.yml` and `buffer.yml`. On Dec 30 the voice (kokoro-onnx 0.4.9) failed to install on the runner's newer Python, so nothing posted.
  - Fixes the Facebook comment-reply crash on feed entries with no id.
  - Adds the Dec 31 schedule, the capped API-key fallback and the 3D Sight Anchor composition (not used yet).
- **Dec 31 schedule:** all six slots approved by Ian on Dec 30 at 9:15 PM and 9:17 PM. The blueprints are in `content/scheduled/dec31-*.json`, and the 9 PM is the `countdown` episode in `tools/episodes.py`.
  - Local test renders are in the owner's project folder, under drawsight-preview-dec31.

## Unfinished, in order
1. **The content bank after Dec 31.** This is a diverse collection of data explainers, forecasts, how-tos and stories where they fit, each inside its zone.
   - Write each as a blueprint in `content/scheduled/<date>-<hhmm>.json`. `python3 tools/blueprint.py check <file>` must print "passes", and `tests/blueprint_test.py` must pass.
   - Add the schedule rows with `"approved": false`, then send the scripts to Ian a day at a time. Only his own recorded words turn a row on.
2. **Jan 1 slots:** none are written yet, so Jan 1 has no scheduled posts until they're written and approved. Round, pool and IRCC news videos still post on their own: Ian approved those templates on Dec 30.
3. **The pool template's empty frame:** Noor's rooftop scene has an empty frame at 8 s, in the Skyline setting in `video/src/Blueprint.tsx`. When a video fails its render checks, the old card posts instead.
   - Fix it visually only. Changing a template's words lapses Ian's approval, and `tests/blueprint_test.py` checks that.
4. **The 3D Sight Anchor end card** (`video/src/SightAnchor.tsx`, from Ian's shoot plan, shot 3): it's built, but not yet added to any video. Ian sees frames before it's used.
5. **The category-change and forecast-update triggered templates:** not built. Each needs Ian's approval of its wording.

## How to check before Ian merges
- **Tests:** `python3 -m pytest -q tests/blueprint_test.py tests/content_queue_test.py tests/writer_test.py tests/claude_steps_test.py tests/playbook_test.py tests/facebook_post_test.py`
- **Blueprints:** `python3 tools/blueprint.py check content/scheduled/<file>.json` must print "passes".
- **Renders:** `python3 tools/blueprint.py render <file> out.mp4` must finish with loudness within 1 LU of -14, a peak at or below -1 dBTP, no clipping and no empty frames.

## Still open on Dec 31, 03:25 UTC (for Copilot)

1. **Forecast posts between draw weeks (Ian: "as agreed earlier").** `.github/workflows/social.yml` has `POSTING: urgent_only`, so
   `next_week_forecast`, `locked_in`, `week_so_far`, `after_round` and `forecast_desk` in `tools/facebook_post.py` `plan()` never
   run. Also, on scheduled days `rest = []`, so they'd be dropped anyway. Fix: in the `urgent_only` branch, let `next_week_forecast`
   (7 PM, outside draw weeks and Fri to Sun), `locked_in` (once per lock) and `week_so_far`/`after_round` (draw weeks) through as
   extra posts, and keep the old cards off. Ian rejected card-like videos, so make them a forecast template video in
   `tools/triggered.py` (like `round_bp`, built from `site/data/week.json`, labelled as DrawSight's estimate with ranges). It posts
   only after Ian approves the template once in his own words, recorded under `approvals.json` `templates.forecast`.
2. **Sight Anchor end card.** It's built, with frames in `drawsight-preview-dec31/sight-anchor-v2-*.png`. Wire it into videos only after
   Ian has seen the frames and said yes.
3. **Jan 4+ bank.** Same rule as before: each day's six scripts go to Ian, and a slot turns on only after his own yes after he sees
   them. Facts not yet used: `ita_start_form`, `ee_categories` (used Jan 3), `fsw_points_funds` (used Jan 3).
4. **Dec 31 still checks.** The machine renders at post time from main, so the Dec 31 posts get every fix. The preview files in
   `drawsight-preview-dec31/` were made before the progress bar and need a re-render to match. Not done: save one still
   from each.
5. **Ian's steps:** merge #167 (website plan) and #168 (before 1 PM Jan 1), and add the repo variable `CLAUDE_API_CAP_USD=10`.
   The content side of the draw cycle is in `content/DRAW-CYCLE-CONTENT.md` (not built).
