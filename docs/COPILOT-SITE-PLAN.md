# DrawSight site plan for GitHub Copilot

Source: Ian's "DrawSight Execution Bible v6.0" (Dec 30, 2026), mapped onto the real repository. The PDF assumes a Next.js tree
(`src/components/*.tsx`, `src/pages/*.tsx`, `src/api/*`). **This repo is not that.** Build into the stack below; do not add a
framework, a bundler or a server.

Read sections 0 and 4 before any ticket. Every ticket is sized for one pull request.

---

## 0. How to work in this repo (Copilot, read first)

- **Owner approval:** Ian (GusDevil) merges every PR. Never merge, approve, or push to `main` directly. One ticket = one PR, with
  the ticket id in the title (e.g. `S1.3: contact page`).
- **Run before every push:** `python -m unittest discover -s tests -p '*_test.py'` and the node tests listed in
  `.github/workflows/tests.yml` (`node tests/crs_test.js`, `node tests/home_week_ui_test.js`, `node tests/public_content_test.js`,
  `node tests/public_data_boundary_test.js`, `node tests/public_data_artifact_test.js`, and the others there). All must pass.
- **Never skip, disable or loosen a test** to get green. If a test encodes a rule you think is wrong, stop and ask Ian.
- **Facts:** every immigration fact shown on the site or in content comes from `content/facts.json` (IRCC / canada.ca, with page
  and date checked). If a fact you need isn't there, add it only after reading the canada.ca page yourself, with `page`,
  `modified`, `checked` and `sources` filled; otherwise leave the feature out.
- **Forecast models are off limits** (`work/`, `tools/*forecast*`, `site/data/forecasts.json` producers, `scorecard.json`).
  Display changes only. A model change needs a backtest in `work/model_lab/` and Ian's yes.
- **Posting machine and approvals are off limits:** `tools/facebook_post.py`, `tools/episodes.py`, `tools/blueprint.py`,
  `content/schedule.json`, `content/approvals.json`, `.github/workflows/social.yml`, `buffer.yml`, `machine.yml`. The only
  exception is ticket C1 (section 5), which adds a *read-only* phase input to the content picker behind a flag.
- **Paid API:** the Anthropic key only runs through `tools/writer.py`, capped by repo variable `CLAUDE_API_CAP_USD` (Ian set
  US$10/month). Add no other paid API, SaaS, or service that bills.
- **Trade secrets:** the repo is public. Model internals, weights, private pool reconstructions and anything under
  `work/pipeline/private_*` never go into `site/` or a public file. `tests/public_data_boundary_test.js` enforces part of this;
  keep it passing and extend it when you add a public data file.

---

## 1. Current state (what exists vs. the PDF)

### 1.1 Real stack

| Layer | What it is | Where |
|---|---|---|
| Hosting | Cloudflare Workers with static assets (`site/` served as-is), custom domain expressentrydrawsight.com | `wrangler.jsonc` |
| Server code | One Worker: `/geo`, `/data/*`, `/cards/*` (R2), `/state/*`, `/go/*`, `/hit`, `/subscribe`, `/unsubscribe`, a 5-minute cron that watches IRCC's feed and dispatches the quick round job | `worker/index.js` |
| Pages | Hand-written and generated static HTML, plain CSS, vanilla JS (no build step) | `site/*.html`, `site/assets/*.js`, `site/assets/style.css` |
| Generated pages | Category pages, home prerender, translations (fr, hi, zh) | `tools/generate_category_pages.py`, `tools/prerender_home.js`, `tools/build_languages.py` |
| Public data | JSON the pages read | `site/data/{rounds,forecasts,week,pool,scorecard,meta,challenger*,categories_2026,noc_2021,highwage_2026,wayback}.json` |
| Data pipeline | GitHub Actions rebuild data and pages on a schedule and after each round | `.github/workflows/machine.yml`, `round-quick.yml`, `research-cycle.yml` |
| CRS engine | Full IRCC CRS grid as in force from Nov 3, 2026, **including the real age table** (`AGE_S`/`AGE_M`), tested on worked profiles | `site/assets/crs.js`, `tests/crs_test.js` |
| Social machine | Blueprint Reels, schedule, approvals, posting to FB/IG/Threads/Telegram/Bluesky/YouTube | `tools/`, `content/` (off limits) |
| Draw-cycle logic (content) | Moments: `round_live`, `surprise`, `round_aftermath`, `policy_change`, `build_up`, `quiet`; draw-cycle posts | `content/playbook.json` (`moments`, `moment_windows`, `worry_words`), `tools/draw_cycle.py`, `tools/playbook.py` |
| Brand | Light "paper" theme, Atkinson Hyperlegible, ink `#0F2347`; brand mark SVG; PWA icons | `site/assets/style.css`, `site/assets/brand-mark.svg`, `site/manifest.webmanifest` |

### 1.2 PDF item → what already exists

| PDF item | Status in repo | Action |
|---|---|---|
| Home hero, latest round, forecasts | `site/index.html` + `site/assets/app.js` (`#home-live`, `#home-intro`) | Re-order (S1.4) |
| CRS calculator (Nov 2026 grid) | `site/calculator.html`, `site/assets/calc.js`, `crs.js` | Reuse; boosters read from it (S2.2) |
| Draw Explorer | `site/explore.html`, `explore.js`, `tests/draw_explorer_test.js` | Keep |
| Look Back | `site/lookback.html`, `tests/lookback_ui_test.js` | Keep |
| Track Record | `site/record.html`, `site/data/scorecard.json` | Keep; feeds receipts (S3.2) |
| How it works / methodology | `site/how.html` | Keep; becomes the "Inspect the math" target |
| About, Privacy, Terms | `site/about.html`, `privacy.html` (already names Google AdSense, consent, local storage), `terms.html` | Light edits only |
| ads.txt | `site/ads.txt` **already has the real publisher line** (`pub-5928139543583447`) and the AdSense meta tag is on pages | Do **not** replace with a placeholder |
| robots.txt, sitemap | `site/robots.txt`, `site/sitemap.xml` | Check Mediapartners-Google allowed (S1.5) |
| Contact page | **Missing** (address `contact@expressentrydrawsight.com` is in privacy.html) | Add (S1.3) |
| RSS | `site/draws.xml` (`tools/generate_draw_feed.py`) | Keep RSS; add .ics beside it (S2.4) |
| Share | `site/assets/share.js` (link share), R2 `/cards/*` | Extend to PNG cards (S2.3) |
| Email alerts | `site/alerts.html`, `/subscribe` (CASL consent, not sending yet) | Keep as is; PDF's "zero-email" does not mean removing it |
| Stream hubs | `cec-draws.html`, `french-draws.html`, `pnp-draws.html`, `healthcare-draws.html`, `stem-draws.html` (generated) | Extend via the generator, not hand pages |
| Readiness, pool, guides | `readiness.html`, `pool.html`, `express-entry-*.html`, `proof-of-funds.html`, `immigration-scams.html`, `how-to-calculate-crs.html`, `crs-cutoff-guide.html` | Count toward editorial depth |
| Model confidence | Each type in `forecasts.json` has `confidence` (`medium`/`low`/`none`) and `margin` (`p80`, `mae`, `n`) | Use for the odds gate (S2.1) |
| "Sightline histogram" | `site/data/pool.json` (IRCC's pool distribution by band) | Use IRCC's bands only (S1.4) |
| Monetization flags | None | Add as JSON, not TS (S1.6) |
| Cross-pathway Sankey, spillover index, telemetry check-ins, War Room | None | Deferred, gated on data (section 3) |

---

## 2. Phases and tickets

Order matters. Phase 1 is the PDF's days 1–14, corrected. Each ticket: **Goal / Files / Acceptance / Tests / Do not**.

### Phase 1: Brand, hero, AdSense readiness (days 1–14)

**S1.1 Design tokens**
- Goal: one token set the whole site uses, so the PDF palette can be adopted without rewriting pages.
- Files: `site/assets/style.css` (add a `:root` token block at the top; map existing `--ink`, `--paper`, `--surface`, `--forecast`
  onto it), new `site/assets/theme-dark.css` (the PDF's obsidian/gold palette as an opt-in theme).
- Acceptance: the light theme looks unchanged by default. Adding `data-theme="dark"` on `<html>` switches to `#060D1A` / `#E5A93C`
  / emerald `#10B981` / slate `#64748B`. All text meets WCAG 2.1 AA contrast (4.5:1 body, 3:1 large) in both themes; write the
  ratios in the PR description. No red for status ("calm authority").
- Tests: extend `tests/design_qa_test.py` with a contrast check over the token pairs.
- Do not: switch the default theme. Ian chooses the default after seeing both on a preview deploy.

**S1.2 Logo assets**
- Goal: the four variants from the PDF, each used only where the PDF says.
- Files: `site/assets/brand/` (new): `emblem.svg` (reticle "D"-eye, navy `#060D1A`), `wordmark.svg` (nav, 36–42 px tall),
  `stamp-mono.svg` (single-tone, for share cards and reports), `emblem-light.svg` (on `#F8FAFC`), `favicon.svg` (simplified,
  no thin ticks). Regenerate `site/favicon.ico`, `apple-touch-icon.png` (180), `assets/app-icon-192.png`, `app-icon-512.png`.
  Update `site/manifest.webmanifest` `theme_color`.
- Acceptance: nav uses the wordmark; favicon readable at 16 and 32 px; 15% clear space around the emblem; no text inside the ring.
- Source art: Ian supplies the approved emblem file. **If it isn't in the repo, stop and ask for it**; do not redraw it.
- Do not: put the emblem on video templates (`video/`); the Reels use the separate Sight Anchor end card.

**S1.3 Contact page**
- Files: new `site/contact.html` (same header/footer as `about.html`), footer link on every page template, `site/sitemap.xml`.
- Content: purpose of the site, `contact@expressentrydrawsight.com`, response expectation ("we read every message; we can't give
  immigration advice"), independence statement (not IRCC, not the Government of Canada), link to IRCC's own contact page.
- Acceptance: returns 200; linked from the footer on all pages including fr/hi/zh (run `tools/build_languages.py`).
- Tests: add to `tests/public_content_test.js` that every page's footer links `/contact.html`.
- Do not: add a form that stores messages (no new storage, no new consent flow).

**S1.4 Hero inversion (score first)**
- Goal: a visitor checks their score against the forecast in under 3 seconds, before any prose.
- Files: `site/index.html` (re-order: score check above the fold, latest round under it, disclaimers to a one-line footer note
  plus the existing full text further down), new `site/assets/sightline.js` (the strip), `site/assets/app.js` (wire it),
  `site/assets/style.css`.
- The strip: one horizontal bar for the chosen stream showing (a) DrawSight's forecast **range** for the next round (from
  `forecasts.json`), (b) the user's score as a needle, (c) behind it, IRCC's pool distribution bands from `pool.json` drawn as
  bars, labelled with IRCC's band edges and the snapshot date. Score input: a number field plus a slider (`role="slider"`,
  arrow keys move 1 point, PageUp/PageDown 10, `aria-valuetext` reads "Your score 509, 5 points above the top of the range").
- Streams shown as pills: CEC, French, Healthcare, STEM, PNP, then "More streams" for the rest. Hide streams with
  `confidence: "none"` (General, FSW, FST, Agriculture are not current IRCC categories).
- Copy rules: say "DrawSight's estimate" next to every range; never "you will be invited".
- Acceptance: Lighthouse mobile: LCP < 2.5 s, CLS < 0.05 on the home page (state the measured numbers); keyboard-only use works;
  the strip renders from the prerendered HTML before JS (update `tools/prerender_home.js`).
- Tests: extend `tests/home_week_ui_test.js` (strip present, range and needle placement for 3 fixture scores).
- Do not: invent finer bins than IRCC publishes (the PDF's "470–540 in 2-pt bins" doesn't exist in IRCC's data); do not show a
  per-bracket "candidate count" that IRCC didn't publish.

**S1.5 AdSense groundwork**
- Files: `site/robots.txt` (allow `Mediapartners-Google` and `Googlebot`, keep the sitemap line), `site/assets/style.css`
  (`.ad-slot` reserved boxes: 100 px min-height on mobile and 90 px on desktop for the mid slot, 250 px for the in-article slot),
  `site/index.html` and the guide pages (place at most 2 slots per page, each labelled "Advertisement", at least 24 px from any
  input or button), `site/privacy.html` (only if wording is missing; it already names AdSense).
- Acceptance: CLS unchanged with slots empty; no slot above the score strip; no Auto Ads anchor that could cover the mobile sticky
  bar (S2.3). `site/ads.txt` unchanged.
- Editorial depth: the home page gets a below-the-fold section (target 750+ words) built from facts.json and the methodology:
  (a) what the latest rounds show, (b) how DrawSight's estimates are made and how accurate they've been (link `record.html`),
  (c) how streams interact, in plain words only (no invented "relief points"), (d) a 6-question FAQ with `FAQPage` JSON-LD. Each
  FAQ answer cites a fact id in an HTML comment so the fact checker can find it.
- Tests: `tests/category_seo_test.py` style check that the FAQ JSON-LD parses and every answer maps to a fact id.
- Do not: add ad code to the calculator inputs area, readiness checklist, or scam page. Do not submit for review; Ian does.

**S1.6 Monetization flags (dormant)**
- Files: new `site/data/flags.json`: `{"adsense": true, "partner_cards": false, "licensed_consultant_bridge": false,
  "pro_portal": false, "supporter_pass": false}`; `site/assets/app.js` reads it; a `data-flag="partner_cards"` slot renders
  nothing while false.
- Acceptance: with flags false, the DOM has no partner markup and no affiliate links.
- Do not: build partner cards, a consultant bridge, a pro portal or a supporter pass now. See 3.7 for the consultant rule.

**S1.7 Model details drawer**
- Goal: the main card shows one range and one plain sentence; sub-models move into a closed `<details>` "Inspect the math".
- Files: `site/assets/app.js`, `site/index.html`, stream pages via `tools/generate_category_pages.py`.
- Acceptance: jargon ("challenger", "equation model", "×1.6 margin") appears only inside the drawer, which links `how.html`.
- Tests: `tests/forecast_model_ranking_test.js` still passes; add a check that the closed card has no jargon terms.

### Phase 2: Personal tools and retention (days 15–45)

**S2.1 Odds gate (shared helper)**
- Files: new `site/assets/odds.js`; used by `sightline.js`, the score pages and share cards.
- Rule: a percentage ("about 70% chance") is shown **only** for streams that pass a data gate computed from
  `site/data/scorecard.json` live rounds: at least 8 scored live rounds and at least 70% of actual cutoffs inside the saved range.
  Today that's expected to be CEC and French; the code must compute it, not hard-code names. Every other stream shows a band
  only: "Above DrawSight's range / Inside / Below", with the range.
- Percent math, when allowed: logistic on (score − forecast midpoint) / (p80 margin / 1.28), clipped to 5–95%, rounded to the
  nearest 5. Label: "DrawSight's estimate, not a guarantee". No "1–2 draws" timing badges.
- Tests: new `tests/odds_test.js` with fixture scorecards (gate passes, fails at 7 rounds, fails at 69%).

**S2.2 What-if boosters (per profile)**
- Goal: show what a realistic change would add **to this person's score**, computed by `crs.js`, never fixed numbers.
- Files: new `site/assets/boosters.js`, `site/calculator.html` (a "What could change my score" panel after a result), the home
  strip (a link "See what could raise your score", opening the calculator with the score prefilled is not possible without a
  profile, so link to the calculator).
- Scenarios (each recomputes the full CRS with one input changed and shows the difference): French at NCLC 7 in all four
  (the bonus is 50 only with English CLB 5+ in all four, 25 otherwise; plus second-language points, capped 24/22), first-language
  test one CLB band higher in the weakest skill, one more year of Canadian skilled work, one more year of foreign work,
  a provincial nomination (+600, "given once"), spouse's language (if applicable). Show "+0" honestly when a change adds nothing.
- Age: use `agePoints` from `crs.js` (the IRCC table). Add a "your score on your next birthday" line using the real table
  (e.g. 39→40 loses 5 without a spouse, 40→41 loses 11). Never a flat 5-a-year rule.
- Acceptance: for 10 worked profiles in `tests/crs_test.js` fixtures, each booster equals the CRS difference computed by hand.
- Tests: new `tests/boosters_test.js`.
- Do not: store the profile anywhere but `localStorage` (`drawsight_profile_v1`); no server calls with score data.

**S2.3 Share cards (PNG, client-side)**
- Files: new `site/assets/sharecard.js` (Canvas, 1080×1350 and 1200×630), `site/assets/share.js` (add "Share my Sightline"),
  mobile sticky bar in `style.css` (64 px, share 70% / calendar 30%), uses `assets/brand/stamp-mono.svg` at 85% opacity.
- Card content: stream, DrawSight's range, the person's score (hidden by default; a "show my score" toggle), date, "DrawSight
  estimate, not IRCC". Round receipts card: forecast range vs IRCC's cutoff for a past round, from `scorecard.json`.
- Acceptance: renders offline; no upload; text sizes readable on a phone at 1080 wide.
- Do not: put odds on a card for a stream that fails the odds gate.

**S2.4 Calendar feed (.ics)**
- Files: `worker/index.js` (add `/cal/<stream>.ics` and `/cal/all.ics` to `run_worker_first` in `wrangler.jsonc`), built from
  `site/data/rounds.json` and `week.json`.
- Events: each confirmed IRCC round (title "IRCC round 461: Researchers, cutoff 512", all-day, with the IRCC rounds page URL in
  the description) and the weekly "DrawSight forecast updated" note. **No predicted draw-day events** (IRCC doesn't publish
  dates; see 3.6). `Cache-Control: max-age=900`. Valid RFC 5545 (`UID`, `DTSTAMP`, CRLF line ends, 75-octet folding).
- Acceptance: subscribes cleanly in Apple Calendar, Google Calendar and Outlook (paste the test notes in the PR).
- Tests: new `tests/ics_test.js` (fold, escape, UID stability across rebuilds).
- Keep RSS (`draws.xml`) alongside; replace the home link text with "Add rounds to your calendar" plus a smaller RSS link.

**S2.5 Score pages (about 10, strong)**
- Files: new `tools/generate_score_pages.py` (pattern: `generate_category_pages.py`), output `site/crs/<score>.html` for about 10
  scores chosen from where recent cutoffs actually landed (e.g. 400, 425, 450, 475, 500, 510, 520, 530, 540, 550), plus a hub
  `site/crs/index.html`. Add to `machine.yml`'s page step **only in a separate PR Ian approves**, since that workflow is off limits
  otherwise.
- Each page: the score against every current stream's recent cutoffs (from `rounds.json`, dated), DrawSight's current range per
  stream (with the odds gate), what most often moves a score of that size (from facts.json: language, French, work, nomination),
  links to the calculator and boosters, FAQ JSON-LD. Unique written analysis per page; if two pages would say the same thing,
  drop one.
- Acceptance: each page has at least 600 words that differ from every other score page by more than half (add a similarity check);
  sitemap updated; canonical tags.
- Do not: generate 141 pages. Add more only when Search Console shows impressions for nearby queries.

**S2.6 Round receipts**
- Files: new `tools/generate_receipts.py`, output `site/rounds/<n>.html` plus `site/rounds/index.html`; hook into
  `round-quick.yml` in a separate PR for Ian.
- Each page: IRCC's numbers (date and time, size, lowest score, tie-break, from `rounds.json`), DrawSight's saved range before the
  round (from `scorecard.json`; "no forecast saved" if none), hit or miss in points, the next range. Plain and honest when it
  missed.
- Acceptance: built for every round in `scorecard.json` `live`; past rounds before live tracking say so instead of back-filling a
  forecast.
- Do not: publish within 60 seconds by polling IRCC every 2 minutes; the existing 5-minute watch and quick job are the trigger.

### Phase 3: Later, only when data allows (days 46–90)

Each item below has a **gate**. Don't start the item until the gate is met and Ian says go.

- **3.1 Parallel lanes (multi-stream view):** show each stream the person qualifies for side by side (bands, odds where the gate
  passes). Gate: S2.1 and S2.2 merged. Eligibility per category from `categories_2026.json` and `noc_2021.json`.
- **3.2 Pathway flow (Sankey):** a diagram of which rounds invited how many, by stream, from `rounds.json`. Counts only. Gate:
  none beyond Phase 2; it's descriptive.
- **3.3 Spillover / "relief points":** **not built.** No public data links a PNP or category round to a CEC cutoff change by a
  number of points. Gate: a walk-forward backtest in `work/model_lab/` showing the effect beats a no-effect baseline, reviewed by
  Ian. Until then, words only ("large category rounds can invite people who'd also be in CEC").
- **3.4 Pool check-ins / telemetry:** **not built.** Anonymous self-reports are easy to fake and would be shown as if they were
  data. Gate: Ian's explicit decision, plus a design that never mixes them with IRCC's figures.
- **3.5 Embeddable widgets:** iframe of the strip for other sites. Gate: Phase 2 done, CSP reviewed in `site/_headers`.
- **3.6 Draw window / "War Room":** a banner state, driven by the phase engine (section 5), never by assumed weekdays.
- **3.7 Licensed consultant bridge:** flag stays false. If ever built: only consultants verified on the CICC public register
  (RCIC) or lawyers in good standing, clearly labelled as paid and independent of DrawSight, shown only on request. Gate: Ian's
  decision and a written check of the current IRCC/CICC rules on paid advice.

---

## 3. Corrections to the PDF (built into the tickets above)

1. **Age points:** the PDF's flat "−5 a year after 29" is wrong. IRCC's table (already in `crs.js`) drops 6 at 30→31 (single),
   then 5–6 a year to 40, then 11 a year from 40 to 44, and 0 from 45. Use `agePoints`.
2. **Boosters:** "+50 French", "+15 CELPIP", "+12 one year of work" are not universal. French is 50 only with English CLB 5+ in
   all four skills (25 otherwise); language and work gains depend on current bands, spouse, and caps. Compute per profile (S2.2).
3. **Odds 0–99%:** only for streams passing the data gate (S2.1); bands for the rest. No "Est. 1–2 draws" badges.
4. **141 score pages:** about 10 strong ones (S2.5). Mass near-duplicates risk Google spam handling and AdSense thin-content
  rejection.
5. **Spillover and telemetry figures:** none without backtested data (3.3, 3.4).
6. **Fixed draw days (Tue–Thu):** IRCC rounds happen on other weekdays too; nothing hard-codes days. The worker's 5-minute watch
  stays.
7. **Consultant bridge:** licensed only, labelled, off (3.7).
8. **ads.txt:** already live with the real publisher id; keep it. No placeholder.
9. **Histogram bins:** IRCC's own pool bands only, dated.
10. **"Zero email":** the existing CASL-compliant alerts signup stays; the calendar feed is added, not swapped.

---

## 4. Guardrails (apply to every PR)

- IRCC-sourced facts only, via `content/facts.json`. Dated numbers ("as of Dec 13, 2026"). DrawSight estimates labelled as such
  every time. The independence line on every page.
- Never change forecast models, scorecards or margins without a backtest and Ian's yes.
- No paid API calls beyond the US$10/month Anthropic cap; no new billed services.
- No trade secrets in `site/` or other public files; extend `tests/public_data_boundary_test.js` for each new public JSON.
- Don't touch the posting machine, schedule or approvals (exception: C1 below, read-only, flagged).
- Accessibility: WCAG 2.1 AA, keyboard paths, `prefers-reduced-motion` respected, 44 px targets.
- Performance budget: no new third-party scripts except AdSense; home LCP < 2.5 s mobile, CLS < 0.05.
- Translations: after any page change, run `tools/build_languages.py`; new strings go through `site/assets/i18n/`.
- Privacy: score and profile stay in `localStorage`; nothing personal is sent to the Worker. Update `privacy.html` if a new
  storage key is added.

---

## 5. Draw-cycle layer: feelings, needs and signals (site and content)

Ian's ask: capture the anticipation, anxiety, attention and shifting needs people have as draw weeks and quiet weeks unfold, and
let that drive both the site and how the machine picks, makes and schedules content. **Rule over everything here: serve the feeling
honestly.** No fake urgency, no fear bait, no false hope, every number sourced. The aim is that people leave calmer and better
prepared. That keeps trust, and Meta's ranking rewards it (watch time, saves, shares) more than bait does.

### 5.1 One shared phase engine

- New `tools/draw_phase.py` → writes `site/data/phase.json` on every data rebuild (in the same workflow step that writes
  `week.json`, added in a PR Ian approves). It extends the existing `content/playbook.json` `moments`; it doesn't replace them.
- Output shape:

```json
{
  "made_at": "2027-01-05T14:00",
  "phase": "pre_window",
  "streams": {
    "CEC": {"days_since_last": 21, "typical_gap_days": 14, "gap_state": "long", "chance_this_week": 0.6, "last_round": 458},
    "Education": {"days_since_last": 474, "typical_gap_days": null, "gap_state": "dormant"}
  },
  "signals": {"round_today": false, "round_in_last_48h": false, "surprise_last_round": false,
              "ircc_news_48h": false, "pool_snapshot_new": false, "holiday_closed_days": []},
  "sources": ["site/data/rounds.json", "site/data/week.json", "site/data/pool.json", "IRCC news feed"]
}
```

- Every field comes from data already in the repo: `rounds.json` (dates, streams), `week.json` (DrawSight's weekly chance and
  closed days), `pool.json` (snapshot date), the policy watch (`tools/policy_watch.py`) for IRCC news. `typical_gap_days` is the
  median gap of that stream's last 8 rounds; `gap_state` is `normal` (≤ 1.25× typical), `long` (> 1.25×), `dormant` (> 3× or
  no round in 180 days).

### 5.2 Phases: what people feel, what they need, what we give

| Phase | Detected when | What people feel | What they need | Site state | Content (topics, format, tone) |
|---|---|---|---|---|---|
| **Quiet** | No round in 48 h, chance this week < 50%, no news | Waiting, doubt, "is anything happening?" | Something useful to do; reasons to trust the process | "While you wait" checklist on home (documents, test dates, scam safety), score boosters, track record | How-tos and evergreen explainers (dates that expire, police certificates, scam checks, raising a score); stories that model preparation. Calm, practical. |
| **Long gap (per stream)** | `gap_state` = `long` or `dormant` for a stream | Worry, "did they forget us?", rumour-chasing | Facts about the gap, alternatives, reassurance without promises | Stream banner: "No [stream] round since [date] ([n] days). Here's what IRCC has said and what else you might qualify for." Links to Parallel lanes (3.1) | Data explainer on that stream's history ("Teachers: 15 months without a round"), alternatives (French, PNP, other categories they may fit), "what you can control". Never "a round is coming". |
| **Pre-window** | Chance this week ≥ 50% (`week.json`), or Thursday onward with next week ≥ 50% | Anticipation, nervous checking | "Am I in range?", what to prepare if invited | Score strip highlighted; "Ready if invited" list (60-day steps); the calendar feed offer | Forecast (labelled estimate, with range and track record), "am I in range" how-to, the 60-day preview. Hooks are questions ("A round next week?"), not alarms. |
| **Round today** | IRCC round dated today (`round_live`) | Spike of attention; anxiety then relief or disappointment | The result fast, what the cutoff means | Banner with IRCC's numbers the moment the round job runs; receipt page (S2.6) | Triggered round template (already approved), then a "read this round" explainer. Result first, speed over polish. |
| **After: invited** | 0–2 days after a round | Relief, then overwhelm | Next steps, documents, the 60 days | "Invited? Your 60 days" panel | Story of someone's 60 days, documents, medical, fees, reference letters. |
| **After: missed** | 0–2 days after a round | Disappointment, comparison | Where they stand now, what could change, the next estimate | "Missed this one?" panel: their band for the next round, boosters, other streams | "Missed this one?" (exists in `draw_cycle.py`), improvement paths, other streams. No playful posts (existing aftermath rule). |
| **Surprise** | Cutoff outside the saved range (`surprise`) | Confusion, distrust | Honest explanation of the miss | Receipt page shows the miss plainly | The existing surprise post: forecast vs actual, the miss in points, what changed if known. |
| **Policy news** | IRCC news in 48 h or new pool snapshot | Uncertainty | What changed and where to check | News card linking canada.ca | "What changed" explainer; facts.json updated first. |

People are in different phases at once (a CEC candidate after a CEC round, an education worker in a long gap). The site shows the
global phase plus per-stream states for the streams a visitor picked (stored in `localStorage`).

### 5.3 How the content picker uses it (ticket C1, behind a flag)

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

### 5.5 What people want to see, by outcome and expectation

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

| Segment | Moment | What they want to see | Site shows | Machine posts | Picked by |
|---|---|---|---|---|---|
| Invited (score ≥ cutoff, their stream) | 0–48 h after their round | Confirmation, then the 60-day path | "You were above this round's cutoff" (never "you were invited": we can't know), 60-day checklist, documents, receipts | "Invited? Your 60 days" story; documents, medical, fees how-tos | Their stream drawn, score ≥ cutoff |
| Expected an invite, missed narrowly (within 10 under) | 0–48 h after their round | Why, how close, what's next, no blame | Their gap in points, next range (with odds only if the gate passes), boosters that cover the gap | "Missed by a few points?" explainer: tie-break rule, how cutoffs move, the next estimate | Stream drawn, score 1–10 under, they were inside the saved range |
| Far below (more than 10 under) | After any round in their stream | A realistic path, not false hope | Boosters ranked by points for their profile, other streams they may fit (Parallel lanes), track record | "Five ways to raise your score", French points, nomination explainers | Score > 10 under |
| Surprised: cutoff jumped up | After a round with cutoff above the previous one and above the saved range | What happened, honestly | Receipt with the miss stated, round size, what changed if known | The existing surprise post; size and pool explainer | Cutoff > previous and > range high |
| Surprised: cutoff fell | After a cutoff below the range | Excitement checked against reality | Receipt; "Lower cutoffs can follow larger rounds; the next one may not match" | Data explainer on the drop and round size, without promising repeats | Cutoff < range low |
| Their stream not drawn, another stream was | Day of / after another stream's round | "What does this mean for me?" | Banner: "Today's round was [stream]. Your stream's last round was [date]." Their stream's gap state | "Read this round" explainer that names who it was for and who it wasn't | Round stream ≠ visitor stream |
| No round in a week DrawSight called likely | Friday of a ≥ 50% week with no round | Frustration, rumours | "No round this week. Our estimate said it was likely; here's our record when that happens." Next week's chance | Honest "no round this week" post with the track record of such weeks; scam-safety reminder (rumour weeks bring scams) | `week.json` chance ≥ 50%, no round by Friday |
| Long gap in their stream | Any day, stream `long`/`dormant` | Reassurance, alternatives | Stream banner with days since last round, alternatives | Stream history data explainer, "other paths" how-to | `gap_state` |
| Close to the next range (pre-window) | Pre-window | "Am I in range?" | Strip highlights their needle vs the range; readiness list | Forecast post, "am I in range" how-to | Score within 10 of the next range, pre-window phase |
| New to the pool / just exploring | Any | Orientation | Score check first, program finder, "how rounds work" | Which-program, read-a-round, what-a-cutoff-means how-tos | No stored profile |

Rules for this matrix:

- Wording never claims to know whether someone was invited, never predicts a date, and never promises the next cutoff.
- "Close" and "far" use IRCC's actual cutoff and DrawSight's labelled range only.
- One post can serve several segments; it leads with the largest group (by IRCC's pool bands in `pool.json`) and keeps each
  segment's line one sentence long.
- Tests: add each row as a fixture in `tests/draw_phase_test.py` (segment and moment in, expected panel id and post type out).

### 5.6 Using it to plan the schedule (ticket C2, behind the same flag)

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

### 5.4 Honesty tests (add with C1 and the site states)

- `tests/draw_phase_test.py`: phase detection on fixture data for each row of 5.2; per-stream gap states; holidays from `week.json`
  closed days are not counted as "gap".
- Every banner/state string is checked against `worry_words` in `tests/public_content_test.js`.
- No state may show a predicted date for a round. No state may show odds for a stream failing the S2.1 gate.
- Every number in a banner carries its source date.

---

## 6. Suggested PR order

1. S1.3 contact page · 2. S1.5 AdSense groundwork + editorial depth · 3. S1.1 tokens · 4. S1.2 logo assets (needs Ian's file) ·
5. S1.7 model drawer · 6. S1.4 hero strip · 7. S1.6 flags · 8. S2.1 odds gate · 9. S2.2 boosters · 10. S2.4 calendar feed ·
11. S2.6 receipts · 12. S2.3 share cards · 13. S2.5 score pages · 14. `draw_phase.py` + site states (5.1, 5.2) · 15. C1 (flagged) · 16. C2 weekly plan and same-day override (flagged).

Ian reviews each PR on the Cloudflare preview build before merging. Ask him before starting Phase 3 items.
