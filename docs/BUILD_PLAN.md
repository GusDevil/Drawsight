# DrawSight social and content build plan

Living plan for the social media, content and accuracy build agreed with the owner on 2026-12-25.
Every decision, fact and source behind it is in `docs/DECISIONS.md`: read both before working.
Whoever continues this work (a new Claude session or GitHub Copilot) starts here, works top to bottom,
and ticks boxes in this file in the same commit as the work. Read `.github/copilot-instructions.md` first.

Status key: `[x]` done and live, `[~]` built but waiting on an owner step, `[ ]` not started.

## Non-negotiable rules

1. Zero errors. Every factual sentence links to an official source (IRCC / Government of Canada first) and
   carries the date it was checked. Numbers are read from the source, never typed by hand.
2. Never biased toward the outcome anyone would like. Forecast claims show their real uncertainty.
3. A model, timing or format change is adopted only if it beats the current rule on data it was not
   fitted to (held-out weeks). Policy news never changes forecasts or model weights automatically.
4. Legal line (owner is not an RCIC; this is not legal advice, see the 2026-12-25 discussion):
   - general information for everyone only; never advice about one person's case;
   - never charge, accept tips, sell "premium" help or take referral fees for helping individuals;
   - never help anyone put false information on a profile;
   - "DrawSight is independent: not IRCC, not the Government of Canada, and not immigration advice." on posts;
   - no Government of Canada symbols (Canada wordmark, Arms, flag symbol); recreate screens as our own
     mock-ups instead of filming canada.ca or a real IRCC account;
   - label AI-made media where a platform requires it; disclose that replies are automated;
   - general information only, never advice about one person's case, and nobody pays us for anything (IRPA s.91 key
     words: "a person", "for consideration"); a lawyer review is optional, not required (owner has none).
5. Platform rules: no engagement bait, no bought engagement, no duplicate Pages or fake accounts, no
   reposting others' content, no auto-posting in Facebook Groups, no mass-produced pages (Google
   "scaled content abuse").
6. Repo is public: no secrets, no private IRCC data (RTS xlsx, NOC-level counts), no owner personal details.
7. Do not push while a `machine` workflow run is in progress. Do not force-push or rewrite history.
8. No access workaround for IRCC (relays, headless browsers) and no circumventing robots.txt, logins or
   paywalls. The Wayback Machine is off limits.
9. Ship only finished, tested pieces to `main`, so a stop mid-build never breaks the live machine.

## What already exists (do not rebuild)

| Piece | Where | Notes |
|---|---|---|
| Draw detection, forecasts, site build | `.github/workflows/machine.yml`, `work/pipeline/` | every 30 min weekdays; full rebuild ~70 min when identity inputs change |
| Official source monitor (31 sources, sha256 change detection) | `work/model_lab/source_monitor.py` | runs daily inside `research-cycle.yml`; approved hosts only |
| Posting machine (all platforms) | `.github/workflows/social.yml` (hourly, every day, and after each machine run) | runs every poster; each waits for its secrets |
| Facebook posting (round cards, Monday outlook, planned posts) | `tools/facebook_post.py` (`plan`, `queue_due`) | Pillow 1080x1080 cards, link in first comment |
| Facebook comment replies and scam hiding | `tools/facebook_post.py` (`classify`, `answer_comments`) | max 10 actions per run |
| Facebook connection check | `.github/workflows/facebook-check.yml` | manual |
| Site guides | `site/*.html` (calculator, crs-cutoff-guide, express-entry-process, readiness, 6 category pages) | |

Secrets in use (names only): `FB_PAGE_ID`, `FB_PAGE_TOKEN`, `SOURCE_ARCHIVE_*`. Waiting (owner adds when he chooses):
`THREADS_TOKEN`, `BLUESKY_HANDLE`, `BLUESKY_APP_PASSWORD`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHANNEL`.

## Owner steps (no code)

- [x] Set the Meta app "EXPRESS ENTRY DRAW SIGHT" to Live (done 2026-12-25). Until then Page posts are visible only to app
      roles. First automatic post: Monday 2027-01-04 outlook.
- [ ] Rename the Page to "DrawSight - Canada Express Entry Draw Forecasts"; picture, cover, About text
      with the independence line, "Learn more" button, pinned post.
- [ ] Test contact@expressentrydrawsight.com forwarding.
- [x] Instagram: professional account @drawsight, linked to the Page; never-expiring Page token with Facebook
      and Instagram permissions saved 2026-12-25 (facebook-check and instagram-check pass). Meta asks to re-confirm
      data access around 2027-03-26; a refused token opens a `machine-alert` issue.
- [ ] Instagram bio link: set it to https://expressentrydrawsight.com/go/ig/bio/ (counts visits from the bio).
- [ ] Instagram account type must be Business (not Creator) for Stories by API; if Stories fail in the social.yml log
      ("Story not posted"), switch the professional account type to Business in Instagram settings.
- [ ] Google Cloud project + YouTube channel; submit the YouTube API audit early (stage 5).
- [ ] Heartbeat key (2026-12-26): GitHub drops scheduled runs under load, so the site Worker starts them every 30 minutes
      once it has a key. GitHub > Settings > Developer settings > Fine-grained tokens: repository GusDevil/Drawsight only,
      permission Actions: Read and write, no other permission. Save it in Cloudflare > Workers & Pages > drawsight >
      Settings > Variables and Secrets as a Secret named GH_DISPATCH_TOKEN. Never paste it in chat.
- [ ] Optional, not a blocker (owner has no lawyer; 2026-12-26): ask IRCC in writing whether ad-funded general
      information counts as "consideration" under IRPA s.91; Claude can draft the question. Safeguards stay in place.

### Page token (never-expiring) - used by Facebook and Instagram

The token stored on 2026-12-25 expired the same day (found by instagram-check), so it was a short-lived token.
A Page token taken from a long-lived user token does not expire:
1. developers.facebook.com/tools/explorer: app "EXPRESS ENTRY DRAW SIGHT"; Get User Access Token with
   pages_manage_posts, pages_read_engagement, pages_manage_engagement, pages_manage_metadata, pages_show_list,
   pages_read_user_content, business_management, instagram_basic, instagram_content_publish; in the dialog allow the
   DrawSight Page and its Instagram account.
2. Click the blue "i" next to the token, then "Open in Access Token Tool"; at the bottom click "Extend Access Token"
   (a 60-day user token). Copy it.
3. Back in the Explorer, paste that token in the Access Token field and run GET `me/accounts?fields=name,access_token`.
   Copy the DrawSight Page's `access_token`.
4. Check it in the Access Token Debugger: Type Page, Expires Never, scopes include the Instagram permissions.
5. GitHub: Settings > Secrets and variables > Actions > FB_PAGE_TOKEN > Update. Never paste it in chat.
6. Run facebook-check and instagram-check. A refused token opens a `machine-alert` issue (emailed to the owner).

## Stage 1 - Accuracy engine ("Policy watch")

Goal: a real change on a watched official page reaches the owner the same day, and content that relies on
it is held until re-verified.

- [x] Read what changed, not just that it changed: extract the main text of changed HTML sources from the
      before/after snapshots, drop cosmetic lines ("Date modified", build numbers, whitespace), diff.
- [x] Sort each meaningful change: `crs_rules`, `category`, `program_rules`, `numbers`, `draws`, `other`.
- [x] New IRCC news releases detected from the Atom feed every machine run (30 min), filtered to
      Express Entry / permanent residence / CRS / categories / levels / PNP / representatives.
- [x] Alert: one GitHub issue per change (label `policy-watch`), stating source, link, type, added and
      removed text. GitHub notifies the owner by email. Issues double as the de-duplication state.
- [x] Hold: `content/source_register.json` maps each content item to the sources it relies on. An open
      issue labelled `policy-hold` on one of those sources pauses that content; closing the issue after
      re-verification releases it. The Monday outlook is held on CRS-rule or category changes.
- [~] Widen sources (each checked as official and allowed first). Added 2026-12-25 and verified as official
      IRCC pages: proof of funds, Express Entry documents, levels plan, 2027-2029 supplementary targets,
      representative penalties, 2027 category consultation; then Express Entry ministerial instructions and the
      processing-times page (its numbers come from a script, so only page changes are seen). Still to add:
      Canada Gazette ministerial instructions, provincial Express Entry streams beyond Ontario,
      language-test equivalency tables. Include the provincial data collection discussed 2026-12-25.
- [x] Tests for text extraction, cosmetic filter, classification, news filter, de-duplication and hold.

## Stage 2 - Guide library and "What's changed" hub (needs a Claude session: every sentence is verified)

- [x] (live 2026-12-25, `site/whats-changed.html`) "What's changed" page with three labelled sections: In effect / Confirmed coming / Proposed.
      Seed facts (verified 2026-12-25): Nov 3 2026 CRS changes (Labour Market Integration factor, job
      offer points back, no LMIA needed, LMIA adds no points, FSW/FST offers any TEER 0-3, select "positive
      LMIA" workaround); Nov 17 researchers changes; Nov 5 2027-2029 levels plan (380,000 PR/year,
      economic >64%, PNP and AIP up, francophone 9.5/10.5/12%); one-time 2027 transition for up to
      200,000 (details pending); Oct 28 penalties for unauthorized paid representatives; 2027 categories
      only proposed (consultation Aug 4 - Sep 1 2026). Confirm Federal High Skilled 2027 target in IRCC's
      supplementary table before publishing it.
- [~] Guides, each sourced and dated, owner reviews once before first publication. Done 2026-12-25: how to
      calculate CRS (`site/how-to-calculate-crs.html`) proof of funds (`site/proof-of-funds.html`), documents
      (`site/express-entry-documents.html`) scams (`site/immigration-scams.html`) and programs
      (`site/express-entry-programs.html`), all queued as posts from 2027-01-05. Still to write: eligibility per program incl. FSW 67-point grid, creating a profile, finding your
      NOC, proof of funds, education credential assessment, language scores to points, tie-break rule,
      category eligibility, after an invitation, staying safe from fake consultants, glossary.
- [x] Each guide registered in `content/source_register.json` (site_ entries are listed in policy-watch issues for re-checking).

## Stage 3 - Content engine, design system and packaging

- [ ] Design system sheet: navy/gold, Atkinson Hyperlegible, type scale with phone minimums, spacing grid,
      colour-blind-safe up/down colours, chart style matching the site, own icons, fixed date + source +
      mark on factual cards. Owner approves samples before the live look changes.
- [ ] One renderer for stills and video (Remotion `renderStill` + video), Pillow cards kept as fallback.
- [~] Interim (2026-12-25): Instagram posts every card in 4:5 (1080x1350, `to_portrait`), text inside the 3:4 grid
      area; Facebook keeps 1:1. Explainer card template (`explainer_card`) for planned posts.
- [~] Carousels (2026-12-25): queue items with `slides` post as Facebook multi-photo posts, Instagram carousels
      (max 10) and up to 4 Bluesky pictures; Threads/Telegram use the first card. CRS and proof-of-funds guides have slides.
- [~] Templates (2026-12-26: Reel 9:16 from cards in `tools/reels.py`, Story 9:16, cutoff board carousel, Draw watch and
      spotlight cards). Still: Draw Day card, Week Ahead, Policy Watch, guide carousel (cover, steps, "check yours"),
      Myth or Fact, data-story chart, Reel. Feed 4:5 1080x1350 with text inside the centred 3:4 grid
      crop; Reels/Stories 9:16 1080x1920, key text clear of ~14% top / 35% bottom / 6% sides (confirm on
      Meta's own page) and inside the 4:5 middle; captions burned into video; alt text everywhere.
- [x] Design QA BUILT 2026-12-26 (`tests/design_qa_test.py`): WCAG AA contrast for every text colour pair, cards refuse to clip
      text (machine text is shortened with an ellipsis instead), Reel/Story safe areas. No OCR read-back: card numbers are drawn
      from data, not typed. New designs live: chance bars (Draw watch, weekly and next-week cards) and a category card with the
      last 8 IRCC cutoffs.
- [ ] (rest of) Automatic design QA before posting: overflow, safe zones, minimum sizes, WCAG contrast (4.5:1 text,
      3:1 large), colour-blind simulation, phone-size check, OCR read-back of every number and date
      against source data (any mismatch blocks the post), vision review of new templates.
- [x] Daily rhythm for 3-5 posts a day (2026-12-26, DECISIONS.md "Format and algorithm rulebook"): morning forecast post,
      midday + evening explainers, afternoon only with 20+ waiting, 19:xx next week's full forecast outside draw weeks,
      20:xx recaps; events immediate; day cap 5 for planned posts; low-supply alert.
- [~] Series and timing rules: events post immediately; follow-ups ("what it means" 2-4 h later, "check
      your score" next day); weekly quotas per series; priority news > draw > follow-up > scheduled >
      evergreen; daily cap; no filler; candidate scoring (urgency, reach of impact, demand, freshness,
      learned format performance).
- [x] (superseded by the daily rhythm above) Starting Facebook week (Toronto time): Monday outlook; Tue-Thu one guide alternating ~08:00 and
      ~12:00; Friday Myth or Fact / data story; light Saturday, nothing Sunday. Start 1/day, rise to 2/day
      as the library grows. Instagram 3-5 feed posts/week to start.
- [~] Quiet-period playbook (owner request 2026-12-25). Built 2026-12-26: Category spotlight every morning, next
      week's full forecast every evening with what changed, Sunday cutoff board, Jan 3 year review, monthly record.
      Original text: when no round is expected soon (from `week.json` and the
      forecast calendar), keep the normal cadence with no filler, using what people want most at that moment:
      "when is the next round likely" (forecast, with uncertainty), recent and coming changes ("What's changed"),
      score guides (calculator), myth-busting of current rumours, staying-safe posts, data stories (pool updates,
      track record), and year-end / year-ahead pieces at the turn of the year. Rank them with the demand signals.
- [~] Context awareness BUILT 2026-12-26 (part): planned guides sharing a topic with a fresh IRCC announcement wait up to 2 days;
      forecast posts add how often IRCC held rounds over the same dates in each of the last 3 years when that's unusual.
- [ ] Context awareness: every planning run reads what is happening now and re-ranks or pauses planned posts:
      new IRCC releases and policy-watch issues, rounds just held, holiday periods (no "next round" hype when IRCC
      usually pauses; check against round history first), known calendar windows (category announcements,
      levels plan, consultations), comment questions and site visits; a planned post that a new event makes
      stale or tone-deaf is pulled. External trending topics are used only when they are about Express Entry or
      Canadian immigration and come from a reliable source; never rumours.
- [x] Planned-post queue (2026-12-25): `content/queue.json` items (tag, label, title, points, caption, link,
      sources, after, checked, approved) post as explainer cards on Facebook and Instagram, at most one a day,
      Tue-Fri 08:00-13:00 Toronto, never twice, paused by open holds on their sources; Express Entry news holds
      items that list `ircc_news` (time-sensitive claims). Tests: `tests/content_queue_test.py`. First four posts
      queued from 2026-12-29. Daily cap: 1 planned post/day now, 2/day once the guide library can fill it; news
      (rounds) never counts against the cap; max 3 posts per run.
- [x] Approval queue: every queue item carries `approved`; only approved items post. New items are written and verified in a
      Claude session, shown to the owner, then set approved. (A machine writer, if added, must set approved=false.); post log; one pause switch for everything; daily
      summary to the owner.
- [x] Machine-written explainers (built 2026-12-26, off until the API key): see Next session item 0.
- [ ] Ready-to-post packs (video/image + caption) for platforms that cannot be automated (WhatsApp
      Channel, TikTok until approved).
- [ ] Growth pieces: forecast-vs-actual on every draw post; "send to a friend" card designs; optional
      faster IRCC polling only in forecast draw windows (owner approval); optional on-device "my score vs
      latest cutoff" share card on the calculator (site change, owner approval).

## Stage 4 - Free platforms

- [x] Image host and private state (2026-12-25): R2 bucket `drawsight-cards`; cards served by the site Worker at
      https://expressentrydrawsight.com/cards/<name>.jpg. Uploads/deletes only with a GitHub OIDC token from this
      repo's main branch (verified in `worker/index.js`, tested in `tests/worker_cards_test.js`); no upload key exists.
      Private machine state at `/state/<name>.json` (read and write need the same OIDC token).
- [x] Instagram (live 2026-12-25; built, `tools/instagram_post.py`, step in `machine.yml`, manual `instagram-check.yml`;
      waits on owner setup: professional account linked to the Page, Page token with instagram_basic +
      instagram_content_publish replacing FB_PAGE_TOKEN): container + publish via Graph API, `image_url` from R2; 100 API posts / 24 h; feed 4:5.
- [~] Threads (built 2026-12-25, `tools/threads_post.py`, step in `machine.yml`, manual `threads-check.yml`): same plan;
      500-char text with link; token seeded from THREADS_TOKEN and refreshed weekly in private state (Threads tokens
      last 60 days, refreshable once 24 h old). Waits on owner: Threads use case with threads_basic and
      threads_content_publish, owner's Threads account as tester, long-lived token as THREADS_TOKEN. Limits: 250
      posts/24 h, 1,000 replies/24 h, 500 chars, max 5 links. First post confirms visibility before App Review.
- [~] Telegram channel (built 2026-12-25, `tools/telegram_post.py`, step in `machine.yml`, manual `telegram-check.yml`):
      draw alerts only (rounds and the Monday outlook); what was posted is kept in private state on the Worker
      (`/state/telegram.json`, GitHub OIDC only). Waits on owner: channel, bot via @BotFather as channel admin,
      secrets TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL.
- [~] Bluesky (built 2026-12-25, `tools/bluesky_post.py`, step in `machine.yml`, manual `bluesky-check.yml`): same plan as
      Facebook; 300-char text with title, link facet and independence line, full caption as alt text; never replies.
      Waits on owner: account + app password as secrets BLUESKY_HANDLE, BLUESKY_APP_PASSWORD.
- [~] Comment handling and scam hiding on each platform, reusing `classify`. Facebook and Instagram live
      (2026-12-25; replies end "(Automated reply.)"); Threads/Bluesky/Telegram when those are built.

## Stage 5 - Video

- [ ] Remotion templates: draw (8-20 s), outlook, accuracy, explainers; captions; mock-up screens only.
- [x] Reels on Facebook and Instagram (built 2026-12-26): each guide with `slides` returns as a Reel 3+ days after its
      carousel (`reel_items`, tag "Video: ..."); `tools/reels.py` renders 1080x1920 H.264/AAC (Meta specs checked);
      Facebook `video_reels` start/upload/finish, Instagram REELS resumable upload; social.yml installs ffmpeg if missing.
      First live Reel not yet seen: check the social.yml log the first time a "Video:" post is due.
- [x] Instagram Stories for rounds, forecasts and IRCC news (same card, 9:16 JPEG), built 2026-12-26.
- [x] YouTube Shorts uploader BUILT 2026-12-26 (`tools/youtube_post.py`, step in social.yml, manual `youtube-check.yml`), off until
      YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / YOUTUBE_REFRESH_TOKEN exist. Every guide's Reel goes as a Short (never re-uploaded);
      YOUTUBE_PRIVACY stays `private` until the owner switches it to `public`. Owner: Google Cloud project, OAuth client with
      youtube.upload + youtube.readonly scopes, OAuth app set to "In production" (Testing tokens expire in 7 days). The helper
      reported YouTube's revision history (Nov 2, 2026) says unverified projects' uploads are no longer locked private: check.
      Category 27 (Education) not confirmed with a live videoCategories call.
- [ ] (old) YouTube uploader in dry-run until the audit passes (unaudited uploads are locked private with no
      appeal); Google OAuth app "In production" so tokens do not expire every 7 days.
- [x] TikTok manual packs BUILT 2026-12-26: each Reel that posts is saved with a link-free caption as a `reel-packs-<run>`
      artifact on the social.yml run (14 days), ready to upload by hand.
- [ ] TikTok via an already-audited scheduler or the manual pack (TikTok rejects tools that only post to
      your own accounts).

## Stage 6 - Measurement and learning

- [x] Results tagged with kind, format and time slot; one record per post (60 days); website visits credited (2026-12-26).
- [~] Collect per-post results (built 2026-12-25, `tools/social_report.py`, step in `social.yml`): every evening 21:00
      Toronto, Facebook reactions/comments/shares and Instagram reach/saved/shares/views/total_interactions go to
      `state/insights.json` (90 days). Still to add: link clicks, Threads/Bluesky results, Reels watch time.
- [x] Site use BUILT 2026-12-26: `/hit` on the Worker counts anonymous page views and first calculator use per visit by source
      (`state/visits.json`; no cookies, IDs or IPs; privacy page updated); Sunday report shows views and calculator uses per
      100 views by platform.
- [x] Tag links per platform/post (2026-12-26): Worker `/go/<platform>/<kind-MMDD>/<page>` counts visits into
      `state/clicks.json` (robots excluded, own pages only) and redirects with UTM tags. Still: visit -> calculator use.
- [~] Held-out check built into the Sunday report (`held_out`: led on earlier weeks and still leads on the latest week,
      3 weeks minimum). Still: feed adopted winners back into the slot/format rules automatically.
- [ ] Bandit testing (mostly exploit, some explore) over time slots, formats and design variants within
      the design system; compare like with like, per person reached; adopt only after held-out weeks win.
- [ ] Fatigue guard: lower frequency when reach per post or follower growth falls or hides/unfollows rise.
- [~] Demand signals: repeated comment questions built 2026-12-25 (Facebook + Instagram -> `state/demand.json` -> queue
      boost). Still to add: forecasts, calendar windows, page visits.
- [x] Weekly report to the owner: Sundays, a `social-report` issue ranking the week's posts (shares and saves weigh most).

## Stage 7 - Approval and paid platforms

- [ ] YouTube Shorts once the audit passes.
- [ ] X on an owner-set monthly cap (pay-per-use: $0.015 per post, $0.20 with a link, USD, Feb 2026 pricing).
- [ ] LinkedIn Page if the Community Management API review approves; manual otherwise.
- [ ] TikTok when a route is approved.

## Other open items from earlier work

- Stage-1 readiness checks from the blueprint (awaiting owner yes).
- Owner: ATI informal request email; GitHub Support purge request for old commits.
- One unpublished test photo left on the Facebook Page by a failed check run (not public).

## Next session: start here

0. Writer and checker BUILT 2026-12-26 (`tools/writer.py`, `.github/workflows/writer.yml`, tests `tests/writer_test.py`),
   off until the owner saves the CLAUDE_CODE_OAUTH_TOKEN secret (made with `claude setup-token`; Claude Code on his Claude
   Pro subscription, no API key or bill; shares his Pro usage, and a usage limit or sign-in error skips the run cleanly).
   To keep it at C$0, the owner should check that usage credits (extra usage) are off in Claude's Settings > Usage:
   Anthropic's help page says paid plans can turn on usage credits that keep working past the plan's limits, billed "at
   standard API pricing rates", and that they "apply to both Claude conversations and Claude Code terminal usage"; it says
   they can be disabled any time in Settings > Usage (https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans,
   read 2026-12-29). With them off, a limit only skips the writer's run.
   Every 3 hours: applies `draft-approved` / `draft-rejected` labels; re-checks open policy holds with two models (the
   lighter CLAUDE_DAILY_MODEL writes, CLAUDE_REVIEW_MODEL checks; set in `.github/claude-models.env`), releases a hold only when both say nothing is
   affected, pulls affected queued posts, keeps the hold when site pages or forecast posts are affected; writes a new guide
   when fewer than 14 verified posts wait (4 a week max) from one watched official page, with word-for-word quotes,
   numbers backed by quotes, banned wording, card fit and an independent check. Drafts need approval until 20 in a row
   are approved, then publish automatically (owner can still label `draft-rejected`). First live run: check its log.
0a. Claude's steps BUILT 2026-12-29 (`tools/claude_steps.py`, tests `tests/claude_steps_test.py`; DECISIONS.md, "Claude's
   steps inside the machine"): story fills, surprise "What changed" notes (owner approves each by label), motion Reel
   scripts, A/B cover lines, and the weekly machine care (failed-run diagnosis and IRCC-change summaries as `machine-care`
   issues, a plain-words learning review on the Sunday report). All switch on with the CLAUDE_CODE_OAUTH_TOKEN secret;
   usage credits must stay off for C$0. First live run: check the writer log's "Claude step ..." lines and the Sunday
   report's "Claude steps:" line.
0b. Owner asked (2026-12-26) to be reminded on Monday Dec 28 about the email list (item 10: double opt-in, CASL
   consent/identification/unsubscribe within 10 business days, sending service account and a mailing address or PO box).
   A reminder is scheduled. Do not build it before the owner's okay.
0c. Launch 2026-12-26 ~01:45 Toronto: social.yml dispatched with launch=true (forecast, next week's forecast, a guide,
   Stories now); posts before 8:00 don't use up the day's slots, so the normal schedule continued.
1. Check the first posts went out on Facebook and Instagram (social.yml runs, the Page, @drawsight): Sat Dec 26 Category
   spotlight (morning), next week's forecast (19:xx), Sunday cutoff board (15:xx), explainers from Dec 27; Stories; the
   first "Video:" Reel (CRS guide, 3+ days after its carousel); `state/insights.json` and `state/clicks.json`.
2. Content supply: 19 verified items + Reels of the guides with slides cover about 10-12 days at 2 planned posts a day.
   Write and verify more (NOC/TEER, language test scores and CLB, after an invitation, profile validity, ECA, CRS
   additional points detail, category criteria) before the `content-supply` alert. Every fact checked on canada.ca.
3. Learning BUILT 2026-12-26 (`social_report.learn` -> `state/learned.json`, read by `queue_due`): held-out winners for guides
   change the first slot (afternoon) and give the winning format +1 priority; fatigue guard lowers the day cap to 4 (reach
   per post under 70% of the previous 14 days) or 3 (under 50%), Instagram only (Facebook reach not collected yet).
   Check the first `Adopted:` line in the evening social.yml log after ~3 weeks.
4. Reel design: progress bar added 2026-12-26; still to try: motion and a stronger opening frame, tested against the plain version.
   Then the playbook's to-do list in DECISIONS.md (trial Reels, collab posts, genuine questions, follower time zones).
5. Facebook Page Stories BUILT 2026-12-26 (photo_stories, same tags as Instagram Stories). Still: Threads/Bluesky video.
6. Sources added 2026-12-26: ECA, apply after an invitation, submit a profile, BC PNP skills, Alberta AAIP (44 sources; hosts
   approved in source_monitor.fetch). Still: other provinces/territories (check robots.txt first), provincial data collection.
   Language-test equivalency is covered by `ircc_language_tests`; Ministerial Instructions by `ircc_ee_ministerial_instructions`.
7. Threads, Bluesky, Telegram: built; switch on only when the owner says (steps in DECISIONS.md and chat).

## Log

- 2026-12-25: plan written. Facebook posting and comment handling already live.
- 2026-12-25: stage 1 policy watch built (`tools/policy_watch.py`, `tests/policy_watch_test.py`, `content/source_register.json`): page text diffs in the daily research cycle, IRCC news every machine run, issues labelled `policy-watch` / `policy-hold`, Monday outlook paused by open holds. Next: widen sources.
- 2026-12-25: posting moved to `social.yml` (hourly, daily); planned posts daily with variety, priority, second slot and
  platform routing; queue of 9 posts starts Sat Dec 26 09:00. Owner's brain brief recorded in DECISIONS.md.
- 2026-12-25: What's changed page and planned-post queue live; first explainers queued for Tue Dec 29 onward.
- 2026-12-25: six IRCC pages added to the monitor; Instagram poster built (square cards reused until the 4:5 templates of stage 3).
- 2026-12-26: daily forecast desk (Draw watch / Category spotlight with IRCC timing facts), next week's full forecast
  nightly with changes, monthly forecast record, Sunday cutoff board, Jan 3 year review; 3-5 posts a day with a day cap
  and low-supply alert; Reels (FB + IG) from guide carousels; IG Stories; click-counted links via the Worker; results
  tagged by kind/format/slot with a held-out check; 4 new verified guides (FSW 67 points, FST basics, tie-break rule,
  why cutoffs differ). Format and algorithm rulebook with sources in DECISIONS.md.
- 2026-12-26 (later): writer and checker (then planned on an API key; since moved to the Pro token, see item 0); 8 new guides, independently fact-checked
  by a separate agent against canada.ca with all corrections applied; durable post log and evergreen rotation; learning
  adoption and fatigue guard; Facebook Page Stories; Reel progress bar; what-next questions; 5 new official sources.
- 2026-12-26 (night): site use counts, new forecast card designs, design QA, Facebook reach (post_total_media_view_unique),
  stale-topic waits, same-dates history, YouTube Shorts uploader (off), TikTok packs, launch switch; whole verified library
  eligible from Dec 26; launched live on the owner's word.
- 2026-12-26 (tune-up): draw-week grid follows IRCC when two draw weeks in a row land on the other fortnight (replay since 2023:
  80 of 99 draw weeks on the grid vs 57 fixed) with an alert; in-between weeks state the fact (4 of 51 had a round since
  Jan 6 2025) since per-category chances for them scored no better than none; Researchers in the week call; Worker heartbeat
  for dropped GitHub schedules (needs GH_DISPATCH_TOKEN); bot-started machine runs start posting; Telegram message ids kept
  so remove-post can delete them; research evidence cache saved and restored from one path.
- 2027-01-01: standalone site draw-phase snapshot engine started, but is incomplete due to missing pool publication
  history and historical closure evidence; see `docs/DRAW-PHASE.md`. No posting-machine changes. Its rebuild hook
  needs a separate owner-approved PR; site and personalized states remain follow-on work.
