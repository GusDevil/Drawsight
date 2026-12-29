# Decisions and facts behind the build plan (discussion of 2026-12-25)

Companion to `docs/BUILD_PLAN.md`. Everything here was agreed with the owner or checked against the source linked.
Facts change: re-check any platform rule or price before building on it, and update this file with the date.

## Working agreements with the owner

- When the owner asks a question or says "brainstorm" / "question not build", answer only; build only on a clear go.
  The owner gave a standing OK on 2026-12-25 for the items that needed approval (share card, faster draw polling
  in forecast windows, new card designs after samples are shown).
- "When we build, we build to perfection": recommend the best option, not the quickest. Verify against IRCC / GC.
- Long work sessions: progress update every 10 minutes with real Toronto time (`TZ=America/Toronto date`).
- Prices in CAD where possible; say so when a price is USD.
- Never present an estimate as fact; never bias toward the owner's preferred outcome.

## Legal line (owner is not an RCIC; this is information, not legal advice)

- IRPA s.91(1): "no person shall knowingly, directly or indirectly, represent or advise a person for consideration
  — or offer to do so — in connection with the submission of an expression of interest ... or a proceeding or
  application". Key words: *a person* and *for consideration*. https://laws-lois.justice.gc.ca/eng/acts/i-2.5/section-91.html
- IRCC: unpaid representatives (family, friends, third parties who do not charge) may give the same services;
  people may help someone "use this website to find information" without being a representative.
  https://www.canada.ca/en/immigration-refugees-citizenship/services/immigration-citizenship-representative/learn-about-representatives.html
- Since 2026-10-28: $5,000 base penalty for paid advice/representation without authorization, $15,000 for knowingly
  helping false or misleading information, up to $1.5 million combined; rules apply to "anyone who gives advice or
  representation for payment". IRCC does not define "consideration": ad revenue for general content is an open
  question. Owner has no access to a lawyer (2026-12-26): not a blocker. We stay clear of both key words (never advice
  to a person; nobody pays us for anything), and an optional written question to IRCC can be drafted on request.
  Owner 2026-12-26: videos and everything else go ahead now; nothing earns money yet. The "consideration" question is
  revisited only when monetization is switched on (site ads or platform payouts).
  https://www.canada.ca/en/immigration-refugees-citizenship/corporate/partners-service-providers/break-rules-advice-representation.html
- Canada.ca content: non-commercial reproduction allowed with conditions; commercial use needs permission. The
  Canada wordmark, Arms of Canada and flag symbol may not be reproduced without written authorization. Therefore:
  own mock-ups, no filmed canada.ca pages, no real IRCC accounts on camera. https://www.canada.ca/en/transparency/terms.html
- Meta lists immigration as a social-issue ad topic in Canada: authorization and "Paid for by" before boosting.
- CASL consent rules to be checked before any email list.
- Privacy page (`site/privacy.html`) must gain sections for social media comments, Meta, YouTube, Telegram before
  those features expand.

## Platform facts (checked 2026-12-25)

| Platform | Route | Limits / approvals | Owner provides |
|---|---|---|---|
| Facebook Page | Graph API v26.0, live | app must be Live for public visibility | app Live, Page setup |
| Instagram | container + publish; image from our host; JPEG | 100 API posts / 24 h; captions have no links | professional account linked to Page; token with instagram_basic, instagram_content_publish |
| Threads | same Meta app, Threads use case | 250 posts and 1,000 replies / 24 h; 500 chars; >5 links fail; before App Review only own account/testers | account; token |
| Telegram channel | Bot API, bot as admin | no review, no fee | channel + bot token |
| Bluesky | AT Protocol, app password | free, no key; ~5,000 write points/h, 35,000/day (third-party figures); replies opt-in only | account + app password |
| LinkedIn Page | Community Management API | review: verified website/domain, privacy policy, screen recording; may be refused | Page; apply |
| X | API pay-per-use (no free tier) | USD $0.015 per post, $0.20 with a link (reply with link billed the same) | budget cap; account |
| YouTube Shorts | Data API videos.insert | unverified projects: uploads locked private, no appeal; audit via "YouTube API Services - Audit and Quota Extension Form" (owner identity, client links, monetization model, privacy policy, terms agreement, Cloud project number; include a screencast); Google OAuth "In production" (homepage on verified domain, privacy policy same domain and linked, scope justification, demo video) or refresh tokens expire after 7 days in Testing | channel, Cloud project, domain proof, forms, demo recording |
| TikTok | Content Posting API | unaudited: SELF_ONLY on private accounts, 5 users/24 h; guidelines reject "a utility tool to help upload contents to the account(s) you or your team manages" | use an audited scheduler or post the ready pack by hand |
| WhatsApp Channel | none official | Meta Cloud API does not expose Channels; third-party gateways are unofficial | post the ready pack by hand |
| Reddit, Facebook Groups | human only | automation punished | owner participates |

Copilot coding agent: needs a paid Copilot plan; internet limited by a firewall (allowlist canada.ca to verify IRCC).

## What platforms reward (basis for the growth rules)

- Instagram: watch time, likes per reach and sends per reach are the top signals; likes weigh more for followers,
  sends more for non-followers; original content favoured, aggregators demoted (statements by Adam Mosseri, reported
  by Buffer and others). Max 5 hashtags per post.
- Facebook: original content prioritized in Feed and Reels; engagement bait and inauthentic sharing (many Pages or
  fake accounts pushing the same content) get reduced distribution. https://transparency.meta.com/features/approach-to-ranking/types-of-content-we-demote/
- Google: helpful, people-first content; mass-produced pages without value violate "scaled content abuse".
  https://developers.google.com/search/docs/fundamentals/creating-helpful-content
- Our natural edge: original data (forecasts, forecast-vs-actual, track record) and speed on draw day.

## Posting frequency and timing (starting points only; our own data decides)

- Facebook median 35 posts/month (1-2/day) (Buffer). Instagram 3-5 feed posts/week sweet spot; 6-9/week ~18% and 10+
  ~24% more reach per post, diminishing returns (Buffer, 2M posts). Another Buffer benchmark: median views per post
  roughly flat with frequency, so more posts is not automatically more traction. TikTok 2-5/week, X 3-4/day,
  YouTube Shorts 1-3/week. Consistency beats volume.
- Times: Sprout Social overall Tue-Wed 11:00-18:00 local, Facebook Tue-Wed 12:00-20:00, Sunday worst; Buffer
  Facebook Monday 05:00, Instagram 15:00 and 18:00 weekdays. Studies disagree and use local time; many candidates live
  abroad, so slots are converted to followers' time zones once Insights show them.
- Example: 08:00 Toronto = 18:30 India, 14:00 Lagos, 21:00 Manila (winter time).
- No filler: post only verified, useful content. Fatigue guard reduces frequency automatically.

## Design rules

- Brand: navy #0F2347, gold #DCA744, Atkinson Hyperlegible (already on the site and the Facebook cards).
- Feed 4:5 1080x1350 (API accepts 4:5 to 1.91:1); keep text in the centred 3:4 area (profile grid crop).
  Reels/Stories 9:16 1080x1920; keep text clear of ~14% top, 35% bottom, 6% sides (figures from guides citing Meta's
  ads guide: confirm on Meta's page) and inside the 4:5 middle (Reels shown 4:5 in feed). Captions burned in.
- One message per frame, one big number, date + "Source: IRCC" + small mark on factual cards; alt text everywhere.
- No stock clichés or AI people; AI imagery rare and labelled; no Government of Canada symbols.
- QA before posting: overflow, safe zones, minimum sizes, WCAG contrast 4.5:1 (3:1 large), colour-blind check,
  phone-size check, OCR read-back of every number/date against source data (mismatch blocks), vision review of new
  templates, independent review for guides and policy posts.

## Content that matters now (verified 2026-12-25, for the "What's changed" page)

See stage 2 of the plan. Key sources: https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/changes.html ;
https://www.canada.ca/en/immigration-refugees-citizenship/news/2026/10/canada-refocusing-express-entry-on-top-talent-that-drives-economic-growth.html ;
https://www.canada.ca/en/immigration-refugees-citizenship/news/2026/11/building-a-stronger-canada-through-a-well-managed-predictable-immigration-system.html ;
https://www.canada.ca/en/immigration-refugees-citizenship/corporate/transparency/consultations/2026-consultations-express-entry-selection.html .
Proof of funds: 1 person $15,263 CAD ("Updated July 7, 2025" on the IRCC page, checked 2026-12-25).
Categories for 2025 and 2026 were announced in February; February 2027 is a likely window, not a promise.
Some sites headline the 2027 consultation as "Canada announces 4 new categories": that is a proposal, not a decision.

## Owner's brief for the strategy brain (2026-12-25, in the owner's words, lightly punctuated)

"We post daily. We diversify our posting content so as not to be redundant, except where needed. The content is based
on what people are interested in on that day, what is expected, what is relevant to what is happening out in the
world, what is useful, what is important and all other things. We need something on GitHub that looks out for what is
happening in the world in relation to us and the government and news, and what people who are our potential users are
looking for, what is engaging for them, what is important to them, what information they want, clarification they
need, problems they face that we might help with, and everything IRCC and the Canadian government on matters related
to what we are about, while keeping us on the good side of the law strictly, as we are not an RCIC. We need a brain to
make all these decisions, plus scheduling, using research it has done about our specific interests and all that
relates to it; it finds out how best to make content based on what its research shows, how to schedule posts and
prioritize posts by what fits where, when and why, what it will answer, relevance at the time, etc. We also need to be
well equipped with all the knowledge we need, up to date, factual, verifiable and official, and the algorithms that
manage social media, strategy, engagement and everything else social media must be the best of the best. We are new
pages: we need to build a following fast, and a huge one, so we must provide well-packaged information, be consistent,
post more and more often, to create authenticity and reliability, make a name for ourselves fast and earn the public's
trust. We need to create excellent content: we can't do anything bare minimum, we are building a brand. We also need
the strategy manager to decide where all posts go, on which platform, and what goes where."

Platform order (owner, 2026-12-25): Facebook and Instagram first. Backends for Threads, Bluesky, Telegram (and later
others) are built and wait for their secrets; the owner says when to switch each on. Finish everything else first.
Posts go live as soon as the work is finished.

## Format and algorithm rulebook (researched 2026-12-26; starting rules, our own results take over)

Owner's goals (2026-12-26): 3-5 posts a day for a strong presence, never half-baked, diluted, unverified or misleading;
work with each platform's ranking to reach as many people as possible; "most importantly everything funnels traffic
to the website".

What the research says (sources checked 2026-12-26):
- Instagram ranking: watch time, likes per reach and sends per reach are the three signals Mosseri names; likes weigh a
  little more for followers, sends a little more for non-followers (Buffer and Sprout Social guides quoting Mosseri:
  https://buffer.com/resources/instagram-algorithms/ , https://sproutsocial.com/insights/instagram-algorithm/).
  Originality enforcement reported extended to photos and carousels (Apr 2026, SocialPilot; secondary source).
- Instagram formats: Reels reach 2.25x single images and 1.36x carousels; carousels get 109% more engagement per person
  reached than Reels (Buffer 2026, 45M+ posts: https://buffer.com/resources/data-best-content-format-social-media/).
  Carousels get 9x the saves of single images; Instagram re-serves carousels from a later slide (Metricool 2026 study,
  24.3M posts: https://metricool.com/press-release-instagram-study-2026/). Single images are the weakest for reach.
- Carousel length: studies disagree (10 slides best, Socialinsider via SEJ; 7-10 slides +17%, PostEverywhere; no
  effect inside the same account, Sociavault). Rule: as many slides as the content needs, never padded; slide 1 is a
  hook; every slide stands alone (it may be shown first).
- Facebook formats: Reels lead engagement rate in 2026 (Socialinsider benchmarks), but images have the highest reach
  rate and Reels underperform on reach for Pages (Socialinsider, Aug 2026); Emplifi finds link and photo posts lead
  median interactions. Link posts have the lowest engagement (0.05%). Meta is testing a limit of 2 organic link posts
  a month for some Pages without Meta Verified; links in comments are not limited (TechCrunch, Dec 2025;
  https://techcrunch.com/2025/12/17/facebook-is-testing-a-link-posting-limit-for-professional-accounts-and-pages).
- Timing studies disagree (Buffer 2026: Facebook Thursday 9 a.m., mornings strongest, Instagram 9 a.m. and 6 p.m.
  weekdays; Sprout: Tue-Wed 12-8 p.m.; Iconosquare: evenings, weekend evenings strongest). Our slots cover the
  morning, midday and evening; the held-out check decides later.
- Engagement bait (asking for shares, tags, votes) is demoted by Meta: we never ask for shares; we make posts worth
  sending (forecast numbers, reference cards, myth-busting).

How the machine decides (built):
| Content | Facebook | Instagram | Why |
|---|---|---|---|
| Round result (immediate) | single card + link in first comment | 4:5 card + Story | speed matters; Stories reach followers first |
| Daily forecast (Draw watch / Category spotlight) | single card | 4:5 card + Story | daily habit; data people send to each other |
| Next week's full forecast (evenings outside draw weeks, Fri-Sun) | single card | 4:5 card + Story | owner request; says what changed |
| IRCC news (immediate) | card + official link in comment | card + Story | trust and speed |
| Guides with depth | multi-photo post | carousel | saves and engagement per reach |
| The same guides, 3+ days later | Reel | Reel (feed + Reels tab) | Reels reach the most non-followers |
| Cutoff board (Sundays), track record (Fri, monthly), year review (Jan 3) | carousel or card | carousel or card | reference people keep; original data |
- Links: never in the Facebook post body (link limit test, lowest reach); first comment on Facebook, "link in bio" on
  Instagram (bio link should be https://expressentrydrawsight.com/go/ig/bio/), in the text on Threads/Bluesky/Telegram.
- Traffic funnel: every link to our site goes through `/go/<platform>/<kind-MMDD>/<page>` on the Worker, which counts
  the visit (robots excluded, only our own pages, anchors kept) in `state/clicks.json` and redirects with UTM tags.
  The results report credits visits to the post they came from and weighs them most (score = 4 x visits + 3 x shares
  + 2 x saves + comments + 0.5 x reactions, per 100 reached when reach is known).
- Captions name the page the reader gets ("forecasts and your score's chances are in the first comment").
- Learning: every post's results are kept with its kind, format and time slot; the Sunday report shows averages by
  kind/format and by time of day, and a held-out check: a format or time counts as better only if it led on earlier
  weeks and still leads on the latest week (needs 3 weeks). Adoption into the rules is a later step (stage 6).

Algorithm playbook (owner request 2026-12-26: work with the ranking systems so they push our posts to more people):
Built and running:
- Original work only (our forecasts, IRCC data, our cards): both Meta apps favour originals and demote reposts.
- Signals each format is built for: carousels for saves and time spent (hook on slide 1, every slide stands alone),
  Reels for watch time and reach to non-followers (each card stays long enough to read; cover frame is the hook),
  reference cards people send to each other (cutoff board, forecasts) for sends per reach. No share/tag/vote bait.
- Consistency: a forecast post every morning, explainers midday and evening, the same series on the same days.
- Speed on events: rounds and IRCC news go out the first hourly run after they appear.
- Conversation: comments answered automatically every run (general information, never case advice; scams hidden),
  which keeps threads active in the first hours.
- Followers first: Stories for each day's forecast, rounds and news (Instagram's ranking uses how often people
  interact with an account).
- Search: first caption line says the topic in the words people search ("Express Entry", "CRS", "draw", the category),
  up to 5 hashtags on Instagram, alt text on images.
- Links where they don't cost reach (first comment on Facebook, bio on Instagram), counted so traffic decides.
- Measure and adopt: results by kind/format/slot, website visits weigh most, held-out rule before any change.
To do (each checked against the platform's own documentation before building):
- Instagram trial Reels (shown to non-followers first) if the Content Publishing API offers them.
- Collab posts with reputable Canadian immigration accounts (API `collaborators`; partners chosen by the owner).
- A genuine question at the end of some explainers (Metricool 2026: questions draw 37% more comments); never
  "comment YES"-style bait, never asking people to post their own case.
- Pinned posts on the profile (owner, by hand): "How DrawSight forecasts work" and the latest cutoff board.
- Posting times per follower time zone once Insights show where followers are.
- Fatigue guard: fewer posts if reach per post or follows fall, hides or unfollows rise.
- Facebook Groups: owner takes part by hand (automation there is punished).

Monetization map (researched 2026-12-26; nothing switched on, nothing earns yet; owner decides when):
- Facebook Content Monetization pays for Reels, Stories, photos and text posts in one program (Meta, Mar 2026:
  https://about.fb.com/news/2026/03/creator-fast-track-grow-your-audience-earn-money-on-facebook/); about 60% of 2025
  payouts went to Reels (Buffer). Canada is eligible (secondary sources); thresholds on followers, watch time and original
  content apply; the dashboard shows an "earnings rate" per 1,000 qualified views. Creator Fast Track (US/Canada) is for
  creators with 100k+ followers elsewhere who have not posted a Facebook reel in six months: not for us.
- Instagram Ads on Reels pays eligible creators by monetization-eligible plays; reels with licensed music are not eligible
  (Instagram Help Center). Ours use no music.
- YouTube Shorts: Partner Program needs 1,000 subscribers + 10 million Shorts views in 90 days today; from Feb 1, 2027 new
  channels need 20 million (or 8,000 watch hours); Shorts revenue share 45% (YouTube support / blog). Needs the Google
  Cloud project and API audit first (stage 7).
- What this means for distribution: the formats that reach the most people (Reels) are also where most platform payouts
  go, so the reach-first plan already lines up. Every Reel we make (9:16, under 90 s, original, no licensed music) also
  fits YouTube Shorts and TikTok when those accounts exist. The website's own ads stay the main earner: traffic first.
- Built: followers per platform kept daily (`state/insights.json`), and a "Monetization readiness" section in the Sunday
  report (followers and weekly growth, Reels posted and viewed). Earnings per 1,000 views will join the score once a
  platform's API exposes it and monetization is on.
- Switch-on checklist (owner): revisit the IRPA s.91 "consideration" question; turn on each program in its dashboard;
  privacy page sections for ads; Meta's social-issue ad rules apply only to paid boosts.

Daily rhythm (Toronto time; hourly runs post at :23):
- Morning 8-11: Monday outlook (when the Monday opens a forecast week); every other day the forecast post (Draw watch in a draw week Tue-Thu, otherwise a Category
  spotlight of the coming week, rotating daily). Each says when IRCC last held that kind of round and how far apart
  recent ones came, and that IRCC does not announce round dates.
- Midday 12-14 and evening 17-20: planned explainers (guides, myths, safety, changes, Reels).
- Afternoon 15-16: a third planned post only when 20+ verified posts wait (never on Sunday: cutoff board).
- 19:xx: next week's full forecast outside draw weeks and Fri-Sun (not on outlook Mondays).
- 20:xx: Friday week in review (only if rounds happened); monthly forecast record (days 1-7, not Friday); Jan 3 year review.
- Immediate, any time: rounds, IRCC news, new pool data. No fixed daily cap (owner, 2026-12-26): the fatigue guard lowers
  the cap only if results show reach per post falling.
- At least 4-5 posts a day, more when the strategist has verified supply (owner, 2026-12-26): planned slots midday and
  evening, afternoon with 20+ waiting, 21:xx with 30+ waiting; no fixed cap.
  Daily floor (owner, 2026-12-28, in his words: "No minimum posts are 6 per day", "In each platform"; replaces the
  plan's 6-9 Instagram feed posts a week): at least 6 posts a day on every platform the machine posts to (Facebook,
  Instagram, Telegram; Threads, Bluesky and YouTube once switched on). Pictures, carousels, Reels and alerts count; a
  Story that goes with a feed post doesn't count separately. On top of the slots, while a platform has fewer posts
  today than the floor's even share of the day so far (10:00-21:00 Toronto) and its last post is 75+ minutes old,
  the next verified queue post goes out (`behind()`; `content/playbook.json` volume), never the same label twice in a
  row when another waits. Telegram now takes the feed's verified guides too (not Reels). Only approved, sourced queue
  items fill the floor; if they run out, it posts fewer and the content-supply alert asks for more.
- More Reels and Stories (owner, 2026-12-26: they reach the most people and carry most payouts): every guide (cards too)
  returns as a Reel 1 day after its post; a forecast Reel every afternoon (15:xx: the week's chances, every category);
  a Reel of each round an hour after its picture; a Reel of the Sunday cutoff board (16:xx); every feed post is also a
  Story on Facebook and Instagram. Reels go to Facebook, Instagram and YouTube (when on); TikTok packs by hand.
- Interactive posts (owner, 2026-12-26): quizzes from verified facts (label Quiz; question card, swipe for the answer with
  the official source; a Reel version pauses before the answer); evening to start, at most one a day, the slot that wins in
  results takes over (`learned.quiz_slot`); on Telegram they are native quiz polls. Story polls and stickers can't be
  published through Meta's API (owner can add one by hand). The writer can draft quizzes from Jan 1 under the same checks.
- Around a round (the brain's own sequence, from the owner's example, improved): the result goes out at once with our
  forecast beside it (round card); a Reel of it follows an hour later; once the machine has re-forecast with the new round
  (week.json made_at on or after the round date, so numbers are never stale) it posts "What's next after round #N": every
  kind of round's updated chance for the rest of the week (or next week), and the most likely next. Before a draw week, the
  daily spotlight features the most likely round first, then the others in turn (never the same one two days running).
- Complete forecasts only (owner rule, 2026-12-26): the Monday outlook, Draw watch and next week's forecast list every kind of
  round with its chance and expected cutoff (4 per card, as a carousel); Telegram gets every card and the whole text.
- Superseded or duplicate posts are taken down with `.github/workflows/remove-post.yml` (exact first line; Facebook,
  Instagram, recent Telegram).
- Supply: fewer posts, never weaker ones; an alert (`content-supply`) opens at 21:00 if fewer than 14 verified posts wait.
- Durable post log (`state/posted.json`, per platform, planned posts only): platforms only show ~25 recent posts, so
  without it a guide would repeat after a week. If the log can't be read, planned posts wait that run.
- Content playbook (owner's plan, Dec 28, 2026, Phase 2; `content/playbook.json`, `tools/playbook.py`): every post type
  tagged with the moments it fits, who it's for, what it's for (reach, saves, trust, visits, follows), formats per
  platform, starting score parts and per-platform volume, with entries ready for the planned types (Likely this week,
  Invited? Your 60 days, Missed this one?, surprise-cutoff explainer, example characters, round stories, weekly journey).
  Moments, read from the site data each run: round live (a round dated today), surprise (a round in the last 2 days
  outside the range saved before it), round aftermath (1-2 days after a round: quizzes and myth posts wait), policy
  change (IRCC news or a pool snapshot under 2 days old), build-up (a round 50%+ likely in the rest of this week, or
  next week from Thursday), quiet. Score: useful now 30%, trust 25%, audience pull 20% (sends + saves per reach of that
  type, learned nightly into `learned.pull` once a type has 3 posts; neutral until then), fresh 15% (same type not on the
  feed in the last 7 days), platform fit 10%. Queue items with urgency words in the caption never post: the score never
  rewards worry.
  Each post's type and moment is kept 30 days (`state/playbook.json`, Facebook and Instagram) and joins its results, so
  the Sunday report shows results by playbook type.
- Instagram's weekly feed gate (6-9 feed posts a week, Dec 28 plan) was removed the same day by the owner's daily floor
  above, before it took effect; Instagram plans like Facebook again. Its media list is read 50 deep (with
  media_product_type) so nothing already posted is offered again; comment handling reads the latest 25.
- Evergreen rotation: items marked `evergreen` (timeless guides; not news or year-named titles) may run again 8 weeks
  after their last run on that platform, only while their sources are unchanged (policy holds apply).
- Learn what works (owner, 2026-12-29: shift post types and posting times, day by day, toward what gets the most views
  and follows). Collected nightly beside reach, shares, saves and visits: Instagram `views` on every post, `follows` and
  `profile_visits` on feed posts only, and Facebook `post_media_view` (Meta's IG Media Insights reference, v26.0: follows
  and profile visits are FEED/STORY only, not REELS; Page insights reference: no per-post follows metric on Facebook,
  `page_follows` is page-level and isn't credited to posts; `post_impressions*` reach metrics are deprecated, replaced by
  `post_total_media_view_unique` / `post_media_view`). Where Meta gives no per-post follows (Reels, Facebook) there is no
  honest stand-in: website visits from our counted links are the nearest action, and they already weigh as much as follows.
  Score (`social_report.per_reach`, weights in `content/playbook.json` learning): follows 4, visits 4, sends 3, saves 2,
  views 1, each per person reached and as a multiple of the average for the same format on that platform (Reels against
  Reels); a metric Meta doesn't give for a post is left out of its score, not counted as zero. Post types are ranked by
  that score, pulled toward the platform average by 5 imaginary average posts (small samples can't claim a lead). The
  planner leans on the ranking only once `held_out` confirms the leader (led on earlier weeks and still leads on the
  latest week, 3+ posts each, 3+ weeks of results, and now at least one rival on both sides). Then a queue post gains up
  to 1 priority point for a better type and loses up to 1 for a worse one (types with 3+ posts); about 1 run in 5 gives
  the points to the least-tested types instead, so new types still get tried. The time of day is learned the same way from
  the queue's own posts (round results and news go out when IRCC acts, so their hour teaches nothing) and moves the first
  planned slot (morning, midday or afternoon; evening is always a slot). Once adopted, the ranking also replaces
  sends + saves as the playbook score's audience pull. Never changed by learning: how many posts go out (the daily floor
  and slots decide that), owner-dated posts, holds, and quizzes and myths never gain points in a moment they wait in
  (after rounds); the moment is read before the queue pick, and with it unknown they gain none. The Sunday report shows
  the ranking against the average, whether it is adopted, and every change since the last report in plain words.

## Motion Reels: voice, music, animation (Phase 5; owner's stack, approved 2026-12-28)

Ian's words: "Animation: Remotion is free for you as a team of 3 or fewer. Rendering: on GitHub. It's free if the code
is in a public repository. Voice: Kokoro or Piper, run inside the machine with no outside AI. Each voice has its own
licence, so the machine should use only voices whose licence allows commercial use. Music: machine."

- What: `tools/motion_reel.py` makes the week's forecast as a ~30-35 s Reel (first template; the afternoon "Express
  Entry chances" Reel, which on an outlook Monday is the week outlook). Hook on screen from frame 0 (likeliest round
  and its chance), then every kind of round with its chance, expected cutoff and size (4 per page; numbers count up,
  bars fill, rows slide in), then the DrawSight end card. Voice reads a script made from the same numbers (template
  now; `script()` holds the slot where Claude will write it, and `check()` refuses any number not in the forecast and
  any script without IRCC as the source and "not immigration advice"). Captions on screen follow the voice: each
  sentence is voiced on its own, so its start and end are exact; within a sentence, words are timed by letters.
- Layout: `video/src/layout.json` (shared by the Remotion composition and the tests): all text between y 290 and
  1240 of 1920 (Reels safe area: clear of the top 14% and bottom 35%), captions clear of the right-hand buttons
  (x <= 900). Brand: INK #0F2347, GOLD #DCA744, PAPER #F7F5F0, Atkinson Hyperlegible from `site/assets/fonts`.
- Output meets the same Meta specs as `tools/reels.py` (final ffmpeg encode: H.264 high 4:2:0, 30 fps, GOP 2 s,
  AAC stereo 48 kHz 128 kbps, moov first). Audio: music ~14 LU under the voice and ducked further while it speaks
  (sidechain), whole mix -14 LUFS, true peak under -1.5 dBTP.
- Switch: GitHub repository variable `MOTION_REELS` = `on`. Off by default: Ian watches the first Reel before any
  posts. `MOTION_MUSIC` (calm, upbeat, building, off) overrides the mood while Ian chooses; by default calm for
  guides and next week, upbeat for round results, building for "likely this week" (`tools/music.py` MOOD_FOR).
- Never stops posting: any failure (voice model missing, render error, the 6-minute budget `MOTION_BUDGET`) and the
  silent card Reel goes out instead. One render per run serves Facebook, Instagram and YouTube (cache in /tmp).
  The tools are set up in `social.yml` whenever the switch is on (every run since 2026-12-29: see More templates); node_modules (with Remotion's browser) and the voice model are cached. Measured on a 4-core machine:
  ~1.5-2 min a Reel (voice ~20 s, music ~20 s, frames ~60 s, encode ~10 s).
- AI label: Instagram's Help Center (help.instagram.com/761121959519495, read 2026-12-28): "Meta requires you to
  label content you share that has photorealistic video or realistic-sounding audio" made or altered with AI;
  labelled posts show "Made with AI"/"AI info". No Graph API field to set that label was found in the IG media
  reference or the Instagram Platform changelog (2026-12-28), so the label is on screen (the "AI VOICE" badge, and on
  the end card one line, worded the same everywhere: "Narration in this video is AI-generated.") and in the caption
  (that same line, only on a Reel that has the voice; `motion_reel.AI_LINE` is the one copy). YouTube
  uploads with an AI voice set `containsSyntheticMedia` (we label when unsure). To check by hand after the first
  post: whether Meta asks for its own label in the app.
- Owner chose opening B on Dec 28, 2026: after watching the two Monday-forecast samples, Ian picked B, the hook
  ("Next round?" on screen, "Which Express Entry round is most likely next week?" spoken first). The week Reel now
  always opens with B (`motion_reel.WEEK_OPENING`; `variants.pick(..., fixed=1)` still records it as variant B, so the
  weekly report stays comparable with earlier weeks). A and C stay in `hooks()` only for `--variant` samples.
- Opening A/B (Phase 2): `tools/variants.py`. The week Reel was tested with 3 openings (A chance, B "Next round?", C cutoff); a
  carousel item may carry `hooks` (2 more cover lines, written and verified with it). Openings rotate by day, so every
  platform shows the same one that day; the one used is saved with the post (`state/variants.json`) and the weekly
  social report compares openings within a series. Nothing is adopted automatically.
- Instagram trial reels: Meta's changelog (2025-12-03, all versions): "Introducing Trial Reels Support in Instagram API
  with Facebook Login ... trial_params is optional and part of the create media endpoint" (graduation_strategy MANUAL or
  SS_PERFORMANCE). Instagram's Help Center sets a follower minimum for trial reels (200 for professional accounts, as
  reported 2026-12-28); our account's eligibility is not confirmed, so trial reels are not used yet.

- More templates (2026-12-29), same voice, captions, music, A/B openings, cache, switch and fallback:
  - RoundResult (`video/src/RoundResult.tsx`; the "Video: Round #N" Reel an hour after a round's picture): the cutoff
    as the big number from frame 0 (3 openings: statement, question, "Round #N is in"; all speak the size), then IRCC's
    cutoff beside our forecast, a number line with our likely range, our forecast and the cutoff sliding in, and the miss
    named plainly in green (inside our range) or red (outside), the same numbers as the round post; a round with no saved
    forecast says "DrawSight made no forecast for this round". Then "What's next" (updated chances for every kind of
    round follow, with no numbers, so never a partial list), the end card. Mood: upbeat.
  - GuideExplainer (`video/src/GuideExplainer.tsx`; every guide Reel from the queue: carousels, single-card guides,
    quizzes): the cover, then slide by slide, each
    point sliding in as the voice reaches it; text size fitted to the slide. The voice reads the item's own verified
    text (forecast numbers already filled by `with_forecast`); `guide_check()` refuses any number not in the item and
    any script without IRCC and "not immigration advice". Quizzes: question and options, a 3-second countdown with no
    voice, then the answer lights up and the explanation follows. Mood: calm. The longest carousel (the 5-point
    checklist) runs ~89 s, just inside the 90 s Page reel limit; anything longer falls back to the card Reel. Claude's
    script slot (`guide_script`, `round_script`) will tighten long ones.
  - Openings, in the spirit of Ian's pick (a question or a number big on screen from frame 0 and spoken first), still
    rotating by day as an A/B test, recorded with the post: round result A "424 / lowest score invited", B "424 / What
    score did round #N take?", C "424 / Round #N is in" (the cutoff is the big number in all three). Guides: A question
    first (the title as a question built only from its own words: "Myth: X" -> "Myth or fact? X", "What/Why/How ..." ->
    "Do you know what/why/how ...?", a title that already asks or has a number stays as written; the item's opening line
    under it, one opening per written `hooks` line), B number first where the opening line has a number (that line big,
    the title under it). Quizzes: A the question, B "Quick quiz: " and the question. Titles with neither a question form
    nor a number stay as written until a verified opening line is added to the item.
  - The week's chances Reel ("likely this week" in a draw week, next week otherwise) stays the WeekForecast template;
    its mood is building in a draw week, calm for next week (MOOD_FOR).
- Captions: the line "Narration in this video is AI-generated." is added by each poster (`voiced()`) only when the
  Reel actually has the voice, so a card Reel that went out as the fallback never claims an AI voice.
- Time: the tools are set up every run once the switch is on (a round's or a guide's Reel can be due at any hour);
  a Reel renders only when one is due, once per run for every platform. Each render has `MOTION_BUDGET` (360 s) and all
  renders in a run share `MOTION_RUN_BUDGET` (600 s), inside the job's 20 minutes; past either, the card Reel goes out.
  Remotion's frames are an intermediate (x264 veryfast; the final encode makes the posted file). Measured on a 4-core
  machine (2026-12-29): round 30 s Reel in 62 s, quiz 31 s in 65 s, guide 57 s in 110 s, week 34 s in 72 s, the 89 s
  checklist in 205 s (voice ~25%, music and mix ~15%, frames ~55%, encode ~10%).

Licences (checked 2026-12-28):
- Remotion 4.0.552 (`video/package.json`, pinned): remotion.dev licence (github.com/remotion-dev/remotion/blob/main/LICENSE.md):
  free for individuals, for-profit organizations with up to 3 employees, and non-profits, "non-commercially or
  commercially for the purpose of creating videos and images". A company licence is needed past 3 people.
- Kokoro-82M v1.0 (huggingface.co/hexgrad/Kokoro-82M): Apache-2.0; "trained exclusively on permissive/non-copyrighted
  audio data". Voice `af_heart` (grade A, the best in VOICES.md; the voices ship with the Apache-2.0 model). Run as ONNX
  with kokoro-onnx 0.4.9 (MIT, github.com/thewh1teagle/kokoro-onnx; model files from its release model-files-v1.0,
  SHA-256 checked before use).
- Piper (not used): each voice has its own MODEL_CARD; e.g. en_US-lessac's dataset licence is the Blizzard 2013 Lessac
  licence (not cleared for commercial use), en_US-ljspeech's dataset is public domain. Kokoro sounds more natural.
- Music: made in code by `tools/music.py` (numpy synthesis; no samples), so no rights to clear.

## How the brain works today (and what is still to build)

- Listens: IRCC news feed (hourly, every day), 39 official pages (daily text diffs), comments on our own posts.
  Demand signals (built): topics of questions answered on Facebook and Instagram (`topics_of`, 13 topics) go to the
  private log `state/demand.json`; the brain boosts queue items whose `topics` were asked about in the last 14 days
  (+0.4 per question, capped at +2). Still to build: site-visit signals; a calendar of known windows; other lawful
  listening (official sources, platform APIs within their terms; never scraping or rumours).
- Immediate (owner, 2026-12-25: IRCC updates go out as soon as they are available): new rounds with the forecast
  comparison (posted right after the machine run that detects them); IRCC's own Express Entry announcements from the
  news feed (`news_posts`: title, IRCC's summary, official link, no interpretation; all feed platforms + Telegram).
  New IRCC pool data (`pool_post`: totals from IRCC's score bands and the change since the previous snapshot,
  posted while the snapshot is under 10 days old).
- Automatic recurring posts from our own data: Monday outlook (forecasts), Friday-evening week in review (`week_review`:
  the week's rounds with the forecast saved before each; only when rounds happened).
  Changes found on official pages are verified first (zero-error rule), then explained in a queued post.
- Decides: `tools/facebook_post.py` `plan()` + `queue_due()`: events first, then the daily rhythm in the rulebook above
  (midday + evening explainers, afternoon only with a deep queue, day cap 5), higher `priority` (+ demand) first,
  never the same `label` twice in a row unless outranked (penalty 1.5), holds respected; guides with slides come back
  as Reels after 3 days (`reel_items`).
  Still to build: scoring by demand and relevance (urgency decay, who it affects, freshness), learned format and
  timing weights from results (stage 6), quiet-period and context re-ranking (stage 3 items).
- Routes: each queue item may list `platforms` (default facebook, instagram, threads, bluesky); Reels go to Facebook and
  Instagram only; Telegram gets alerts only (rounds, outlook, Draw watch, next week's forecast, IRCC news); Bluesky gets
  300-char text + alt caption; Threads 500-char text; Instagram 4:5 card (+ Story for forecasts, rounds, news).
- Runs: `.github/workflows/social.yml` hourly at :23 and after each machine run; concurrency group `social`.
- Writes: content is written and verified in Claude sessions against IRCC (zero errors), then queued with sources.
  Once the owner saves the CLAUDE_CODE_OAUTH_TOKEN secret (Claude Code signed in with his Claude Pro subscription, no API
  bill), the machine's writer (`tools/writer.py`) also drafts from official page text with automatic quote, number,
  wording and fit checks plus an independent model check, and re-checks paused content. Models: `.github/claude-models.env`
  (lighter CLAUDE_DAILY_MODEL writes, CLAUDE_REVIEW_MODEL checks). A usage limit or sign-in error skips the run cleanly.
  C$0 holds only while usage credits (extra usage) stay off in Claude's Settings > Usage: when on, Claude Code use past
  the plan's limits bills at standard API rates (Anthropic help centre, read 2026-12-29). The call runs with no tools,
  in an empty folder, with hooks off (`--settings '{"disableAllHooks": true}'`, which outranks user settings: Claude Code
  hooks and settings docs, read 2026-12-29); an answer that doesn't name the model that ran, isn't a JSON object or
  comes from the same model as its pair's other half skips the run.

## Draw-cycle posts and Meta's Page-assistant suggestions (owner's plan, Phase 3; Dec 29, 2026)

- Draw cycle (`tools/draw_cycle.py`, one guarded call in `plan()`; a failure is logged and the plan goes on):
  Sunday from 10:00 "Likely this week: week of ..." when a round next week is 50%+ likely (the playbook's build-up
  chance), with four things IRCC says to keep current; "Invited? Your 60 days after round #N" once a round's result is
  out (what IRCC lists for the 60 days; links the 60-day guide's page); "Missed this one? After round #N" the day after,
  from 10:00, once the forecast includes the round (the next likely round and where CRS points come from; links the
  calculator); "Why the cutoff surprised us: round #N" the day after, from 12:00, when the cutoff fell outside the range
  saved before the round: forecast, range, IRCC's cutoff and size, the miss in points, and the size we assumed if it
  differed. Its "What changed" slot is filled only by an approved, sourced note in `content/surprise_notes.json`
  (written and checked later, e.g. by the in-machine writer); without one the post stands on the facts. Every round
  gets its own tags. Facebook, Instagram, Threads and Bluesky; not Telegram. Until PR #114 removes Instagram's weekly
  feed gate, these compete in that gate's daily pick on Instagram like any other feed post.
- Calm after rounds: in the playbook's `round_aftermath` and `surprise` moments, queue posts whose type is
  `paused_in` that moment (quizzes, myths, the waiting game) wait; owner-dated posts (`extra`/`at`) still go.
- Meta's Page assistant (owner's screenshots, Dec 28, 2026; Meta AI's opinions, not facts). Applied: myth-busting
  posts ("Myth: ..." first line, "Fact: ..." from canada.ca), long saveable checklists (incl. a New Year checklist that
  names no round date: Meta's "January 4th draw" is unconfirmed), light waiting-game posts (new type `waiting_game`),
  genuine question lines, `canada.ca` named in every queue caption, Instagram hashtags `#ExpressEntry
  #CanadaImmigration #CRS #CanadaPR` (never `#cdnpoli`). Skipped: political debate and partisan figures, alarming
  unrelated hooks, off-topic money news, document checks and personal advice (the owner is not an RCIC).
- Questions: "What's your CRS?" was not used. The repo rule (`queued()`) keeps questions off anyone's own case; the
  questions ask what to explain next or what people notice. Owner's call if he wants it.
- Keyword call to action ("Comment CRS and we'll reply with the calculator link"): `content/playbook.json`
  `keyword_cta`, off on Facebook and Instagram. Facebook: Meta's Content Distribution Guidelines, engagement bait
  (https://transparency.meta.com/features/approach-to-ranking/content-distribution-guidelines/engagement-bait/, read
  Dec 29, 2026) demote posts that explicitly ask for comments outside the listed calls to action (missing people,
  fundraising, petitions). Instagram: its @Creators account named "comment a specific word" as engagement bait that
  can limit recommendations (June 2024, reported by Social Media Today), then said comment/DM lead generation isn't the
  target; how it tells them apart isn't public. The reply itself is on everywhere comments are handled: a one-word
  "CRS" or "calculator" comment gets the calculator link and the not-advice line (`classify()`, within MAX_REPLIES).
- Craft rules (hooks, carousels, captions, A/B tests) live in `content/playbook.json` `craft` as data for the writer.
- Facts checked on canada.ca on Dec 29, 2026 (page, date modified): apply for permanent residence (2026-11-18), submit
  a profile (2026-11-18), CRS criteria (2026-11-03), language test (2026-10-16), education assessment (2026-10-16),
  proof of funds (2026-11-18), rounds of invitations (2026-12-21), category-based selection (2026-11-18), Canadian
  Experience Class (2026-11-18), Federal Skilled Worker (2026-11-18), Express Entry changes (2026-11-18), paid-advice
  penalties (2026-10-28).

## Story posts (owner's plan, Phase 4; built 2026-12-29)

- What: `tools/stories.py`, text in `content/stories/templates.json`, example people in `content/stories/characters.json`.
  Four formats, each a carousel made with the existing card makers, every one ending on "Where would you land?" with the
  CRS calculator as the link (first comment on Facebook, link in bio on Instagram):
  example-candidate carousels (two angles: "the score", "what could change"), round stories with a reveal, the weekly
  journey series (Saturdays from 2027-01-02, each example's 4 beats in turn, each ending "Next week: ..."), and
  forecast vs reality (1-3 days after a scored round; a miss is called a miss).
- Example people: Amara (registered nurse, healthcare), Luc (French speaker abroad), Mei (former international student,
  CEC), Daniel (civil engineer abroad, STEM, saving for funds), Jo (welder retaking a test, trades). Every card label and
  caption says "Example: not a real person"; no pronouns, in templates or in Claude's fills. Real people's stories only with
  written consent (none used).
- CRS points come from `site/assets/crs.js` (scored 2026-12-29 with fixed ages and years, so they don't drift);
  `tests/stories_test.py` re-runs the calculator and fails if any number differs.
- IRCC facts the stories use, checked 2026-12-29 (WebFetch, canada.ca copies retrieved 2026-12-28):
  CRS criteria (page modified 2026-11-03; grid matches crs.js), category-based selection (2026-11-18: 10 categories,
  12 months in 3 years, French NCLC 7 in all 4, must also be eligible for FSW, FST or CEC; no category for students),
  Canadian Experience Class (2026-11-18: 1 year or 1,560 hours in Canada in 3 years; full-time study, co-op and
  self-employment don't count), language tests (2026-10-16: results under 2 years old at profile and at application),
  apply for PR (2026-11-18: an invitation is valid 60 days; not used or declined, it expires and the profile leaves the
  pool), proof of funds (2026-11-18: FSW and FST only; $15,263 for 1 person; CEC and authorized workers with a valid
  job offer exempt). Stories list their sources; an open policy hold on any of them pauses the story
  (`content/source_register.json` "story_posts").
- Mix (`content/playbook.json` "stories"): about 60% stories between rounds, about 40% fast data on round days. Between
  rounds an example carousel goes out at 10:00 and 16:00 (one a run; Saturdays also the journey); on round days and the
  2 days after, examples and the journey wait, the round's data leads, one round story goes out in the evening (or next
  morning) and forecast vs reality follows. Results can move the example hours per platform (learned.json "story_hours").
  They count toward each platform's 6-a-day floor like any other post (#114 removed Instagram's feed gate); they wait in
  the same moments as the draw-cycle calm (`round_aftermath`, `surprise`), and on round days too (`round_live`).
- Round story: the example nearest IRCC's cutoff among those who could be in that kind of round, within 40 points and
  never level (IRCC's tie-breaking would decide). Above: "In this example: an invitation" plus the 60-day rule. Below:
  what to check next, with one change scored by the calculator.
- Claude slots: `[[slot]]` pieces (cover hook, caption story line, the round-day wait) can be written by Claude through
  `writer.ask` (`stories.ask_fills`), saved as machine state "story_fills" {tag: {slot: text}}. A fill posts only if it
  fits the slot's length, has no banned, worry or urgency words, no pronoun, no link or hashtag, every number is in the
  post's facts, and the cards still fit; otherwise the template text posts. Wired by `tools/claude_steps.py` (next section).

## Claude's steps inside the machine (owner's plan, Phase 6; Dec 29, 2026)

`tools/claude_steps.py`, run by the writer (`.github/workflows/writer.yml`, every 3 hours) after its own jobs. All of it
switches on when the owner saves the CLAUDE_CODE_OAUTH_TOKEN secret; until then the writer workflow stops at its gate, and
`run_all()` itself logs every step as skipped without reading or fetching anything. Template text posts throughout.
- Each step is on its own: no token, the usage limit, a refusal, an unreadable answer or any error makes that step a
  logged skip and the next step still runs. Nothing here posts: the posting runs read what is saved and check it again.
- Models (`.github/claude-models.env`): the lighter CLAUDE_DAILY_MODEL writes the daily pieces; CLAUDE_REVIEW_MODEL checks
  them in one batched call per step (`verified()`), and a check that ran on the writer's own model keeps nothing. The
  weekly machine care runs on CLAUDE_REVIEW_MODEL.
- 1 story fills: the `[[slot]]` text of the next 2 days' stories (3 a run), `stories.ask_fills` + card fit + the second
  model, saved in machine state `story_fills` where `stories.posts()` reads it (and `render()` checks it again). A story
  whose fills fail keeps its template text and isn't asked again for 7 days.
- 2 surprise notes: after a round whose cutoff fell outside our saved range, a "What changed" note written only from IRCC's
  own words that the source monitor's sources give (the round's entry in IRCC's rounds JSON, the rounds page, the Express
  Entry Ministerial Instructions page, category-based selection, IRCC news of the last 14 days). Every claim carries a
  word-for-word quote, every number must be in a quote, banned/worry wording and the card fit are checked, then the
  writer's CHECK on the second model. If IRCC's texts don't explain the round, no note: the post stands on the facts.
  Saved in `content/surprise_notes.json` with approved=false and a `draft` + `surprise-note` issue; `draw_cycle.surprise()`
  adds it only once the owner labels that issue `draft-approved` (never automatic, never counted toward the writer's
  20-in-a-row). `draft-rejected` drops it for good. A note approved after the round's surprise post went out is not
  posted later.
- 3 Reel scripts: the spoken page lines of the motion Reels (week forecast, round result, guide), same count and scenes,
  each no more than 40 characters longer than the template's; the opening (owner's pick, B) and the end lines (IRCC source,
  not immigration advice) and a quiz's answer line stay as written. `motion_reel.splice()` + the Reel's own number guard
  (`check`, `round_check`, `guide_check`) + the second model, saved in machine state `reel_scripts` by `script_key()`
  (the composition and the template's page lines, so a saved script only replaces the same template text).
  `motion_reel.scripted()` runs the guard again at render time and falls back to the template lines on any failure.
- 4 hook variants: 2 more cover lines (the A/B openings, queue `hooks`, rotated by `facebook_post.cover_hook` and scored
  by `variants`) for approved English carousels that have none, following the playbook's `craft.hook` rules; numbers only
  from the item, card fit, the second model. The verified title, hook, slides and caption are never changed.
- 5 weekly machine care (first writer run after 22:00 Toronto on Sunday, caught up later if skipped): (a) failed runs on
  main in the last 7 days, read from their logs, into one `machine-care` issue (likely cause, suggested fix; it never edits
  code); (b) what the policy watch found on official pages and IRCC news that week, with what relies on each source (from
  the source register and the queue) and whether it is held: holds stay the policy watch's own and are released only as
  before; (c) the week's learning results in plain words, added as a comment on the Sunday social report.
- 6 caps (`content/playbook.json` "claude"): 10 Claude calls a run across these steps, items per step, 7-day retry gaps.
  The Sunday report ends with one line from `status_line()`: "Claude steps: off (no token)" or "on, N steps ran, M
  skipped"; `social.yml` passes only whether the secret exists (`CLAUDE_ON`).
- C$0: these calls share the owner's Claude Pro usage. Usage credits (extra usage) must stay off in Claude's Settings >
  Usage, or use past the plan's limits bills at standard API rates (Anthropic help centre, read 2026-12-29, as above).

