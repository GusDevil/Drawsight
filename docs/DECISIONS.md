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
  question, so a one-time immigration-lawyer review is required before monetized video scales.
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
- Decides: `tools/facebook_post.py` `plan()` + `queue_due()`: events first (rounds immediately, Monday outlook),
  then one planned post a day (morning; Monday evening), a second slot in the evening once 10 approved posts wait,
  higher `priority` first, never the same `label` twice in a row unless outranked (penalty 1.5), holds respected.
  Still to build: scoring by demand and relevance (urgency decay, who it affects, freshness), learned format and
  timing weights from results (stage 6), quiet-period and context re-ranking (stage 3 items).
- Routes: each queue item may list `platforms` (default facebook, instagram, threads, bluesky); Telegram gets alerts
  only (rounds, outlook); Bluesky gets 300-char text + alt caption; Threads 500-char text; Instagram 4:5 card.
- Runs: `.github/workflows/social.yml` hourly at :23 and after each machine run; concurrency group `social`.
- Writes: content is written and verified in Claude sessions against IRCC (zero errors), then queued with sources.
