# Putting DrawSight online: step by step

Total cost: the domain name, a .com at Cloudflare's at-cost price (about US$11 a year; Cloudflare charges the registry's own price, which went up in 2026, so check the price at checkout). Hosting, the machine's server time and SSL are free.
Time: about 1 to 2 hours the first time. Do the steps in order; each one ends with a check.

What runs where:
- **GitHub**: stores the site and the machine. Its "Actions" check IRCC every 30 minutes on weekdays. Repository visibility is separate from site visibility: in a public repository every tracked file and prior commit is readable without authentication. Never commit credentials or private personal data to a public repository.
- **Cloudflare Workers** (free): serves the website from `site/` and provides the `/geo` endpoint used to choose the right ad-consent experience. Git deployments publish changes automatically.
- **Your domain** (paid, yearly): the address people type, and what Google AdSense approves.

---

## 1. Put the files on GitHub (20 minutes)

Shortcut: create the repository (steps 1–2), attach it to your Claude chat, and Claude pushes everything for you. Then skip to step 2. Choose repository visibility deliberately: a private repository requires granting Cloudflare's GitHub app access before deployment; a public repository exposes every tracked file and prior commit.

1. Create a free account at github.com (use an email you check: the machine's alerts go there).
2. Click **New repository**. Name it e.g. `drawsight`. Choose **Private** if you do not want source and machine-state files publicly readable; choose **Public** only if you intend every tracked file and prior commit to be public. Don't add a README. Create it.
3. Install **GitHub Desktop** (desktop.github.com) and sign in.
4. In GitHub Desktop: **File > Clone repository**, pick `drawsight`, choose a folder on your computer.
5. Unzip `drawsight.zip` and copy **everything inside the `drawsight` folder** into the cloned folder
   (you should see `site`, `work`, `.github`, `setup_paths.sh`, `requirements.txt`, this guide).
   On a Mac the `.github` folder is hidden: press Cmd+Shift+. in Finder to see it.
6. Back in GitHub Desktop: write "First version" in the summary box, click **Commit to main**, then **Push origin**.

Check: on github.com, your repository shows the `site` and `work` folders and `.github/workflows/machine.yml`, and its visibility matches your intent.

## 2. Publish the site with Cloudflare Workers (15 minutes)

1. Create a free account at dash.cloudflare.com.
2. Go to **Workers & Pages > Create application > Workers > Import a repository**. Authorise GitHub and pick `drawsight`.
3. Configure the repository root as the project root and use `npx wrangler deploy` as the deploy command. Leave the build command empty.
   The checked-in `wrangler.jsonc` runs the Worker first only for `/geo`, `/meta.json`, and `/data/*`. This keeps the public-data allowlist and filtering in front of data files while allowing ordinary static assets to be served directly. Do not broaden `run_worker_first` to `true` or serve data files directly. The machine also applies those data filters before committing the public JSON copies and removes `site/data/machine.json`; Worker filtering alone cannot protect raw GitHub URLs.
4. Deploy. Subsequent commits to the connected branch publish automatically.

Check: open the Worker URL and confirm the site loads. Also open `/geo`; it should return JSON with the visitor's country and region (or `null` values), not a 404.
Confirm `/data/machine.json` returns 404 and `/data/forecasts.json` does not expose model parameters. Previously published commits and copies cannot be recalled by this filter; treat their contents as already public. The website is public regardless of repository visibility. If the repository is public, files outside the filtered site-data outputs remain publicly readable; filtering the website does not make repository files private.

The shared brand mark is `site/assets/brand-mark.svg`; its inline header version must stay in sync. The social card is `site/assets/social-preview.png`, with editable artwork in `social-preview.svg`. Re-export the PNG when changing the artwork and update the image version in page metadata; social platforms may cache old previews.

The confirmed-rounds RSS feed is `site/draws.xml`. The machine regenerates it from `site/data/rounds.json` when publishing; run `python3 tools/generate_draw_feed.py` after manually changing the published rounds. Visitors need an RSS reader, and update timing depends on that reader. This feed is not an email or push notification service.

The calendar feeds `/cal/all.ics` and `/cal/<stream>.ics` (for example `/cal/cec.ics`) are built by the Worker from `site/data/rounds.json` and `week.json` (no generator step): every confirmed IRCC round in the published data as all-day events, plus a weekly "DrawSight forecast updated" note in `all.ics`. There are no predicted draw days. They are served with `Cache-Control: max-age=900`.

Round receipts in `site/rounds/` are generated with `python3 tools/generate_receipts.py` from the published rounds, live scorecard and current forecasts. Regenerate them when those inputs change. Only ranges with a valid saved date before the round date are scored as prospective; missing, invalid, same-day or later timestamps do not establish that timing. The round-quick workflow is not yet hooked up; adding that hook requires a separate approved PR. Historical pages show the current next-round estimates, not a reconstruction of forecasts after those rounds. Round times and tie-breaks are not present in the published rounds data and are shown as unavailable.

The homepage links to `site/manifest.webmanifest` for installation on supported browsers. Installation controls vary by browser; there is no offline cache or push service. The PNG app icons are rendered from `site/assets/brand-mark.svg`.

## 3. Turn on the machine (10 minutes)

1. On github.com, open your repository > **Settings > Actions > General**.
   - Actions permissions: **Allow all actions**.
   - Workflow permissions: **Read and write permissions**. Save.
2. Open the **Actions** tab. If asked, click **I understand my workflows, go ahead and enable them**.
3. Click **machine** on the left > **Run workflow** > mode **refresh** > Run.
4. Wait about 2 minutes. The run should be green.

Check: the repository has a new commit named "Machine run …", and a minute later the site's status bar shows the new update time.
From now on it runs by itself: every 30 minutes from 8:00 to 18:30 and 19:00 to 22:30 Toronto standard time on weekdays it checks IRCC (one hour later during daylight time), and it refreshes nightly at 23:41 Toronto standard time / 00:41 daylight time. GitHub may delay scheduled starts. A watcher-file push requests a check; if the machine is busy, GitHub serializes and may coalesce pending checks. Each available run reads the latest official feed and watcher file, so it can incorporate all new rounds without processing every trigger separately.
When IRCC publishes a round, the next successful check validates it and starts learning and reforecasting. Public outputs update after that run finishes (typically about 40 minutes); if a rebuild fails, the last good forecast is retained.

If anything goes wrong (IRCC data doesn't add up, a simulation fails, misses grow beyond the stated ranges), the machine opens an
**issue** in your repository titled "Machine needs a look". GitHub emails you. The site keeps showing the last good forecasts and
marks them "under review". Bring the issue to Claude and fix it together.

An unrecognized IRCC round type is retained as an `Other:` result and keeps the machine under review until it is classified and reviewed. It is not automatically given a forecast. A known category with no recorded rounds also cannot be validated from its own history.

GitHub's free plan includes 2,000 minutes a month for private repositories; this machine uses roughly 800 to 1,200.
Check usage at github.com > Settings (your account) > Billing.

## 4. Get the domain and the contact email (20 minutes)

The site is already set up for **expressentrydrawsight.com** and **contact@expressentrydrawsight.com**.

1. Cloudflare > **Domain Registration > Register Domains** > search `expressentrydrawsight.com` > buy it (sold at cost, no markup).
   Turn on auto-renew.
   - Why .com and not .ca: a .ca needs Canadian presence (Canadian citizen, permanent resident or a Canadian organization), and CIRA
     can cancel a .ca without refund if the owner doesn't qualify. If you meet CIRA's Canadian presence rules, you can also buy
     `expressentrydrawsight.ca` (Cloudflare sells .ca too) and redirect it to the .com: Cloudflare > Rules > Redirect Rules.
   - If the .com is taken, pick another name and run `python3 tools/set_domain.py <your-domain> contact@<your-domain>` in the
     repository folder, then commit and push. It updates every page, the sitemap, robots.txt and the contact email.
2. Cloudflare: **Workers & Pages > drawsight > Custom domains > Set up a domain** > `expressentrydrawsight.com` > confirm.
   Add `www.expressentrydrawsight.com` the same way (AdSense checks that both work).
3. Contact email, free: Cloudflare > your domain > **Email > Email Routing** > enable > create the address `contact` and forward it to your
   personal inbox. Confirm the verification email Cloudflare sends you.

Check: `https://expressentrydrawsight.com` opens the site with a padlock, and an email to contact@expressentrydrawsight.com arrives in your inbox.

### Follow links and the email list

- **Follow links** (Telegram, Facebook, Instagram) show in the footer of every page, on the home and forecasts pages and on
  `alerts.html`. They live in one place, `social:` in `site/assets/app.js`. Set them, then commit and push:
  `python3 tools/set_social.py --telegram https://t.me/<channel> --facebook https://www.facebook.com/<page> --instagram https://www.instagram.com/<account>/`
  A platform you leave out keeps its address; `--facebook ""` removes one. An empty address shows no link at all.
- **Email signups** go through `/subscribe` (worker/index.js) into the private `state/subscribers.json` in the `drawsight-cards`
  R2 bucket (no new service or setting). Each entry keeps the email, when consent was given, the consent wording version, the page
  and an unsubscribe token; no IP address. Only this repository's GitHub Actions can read it, through `/state/subscribers.json`.
  The list is capped at 5,000 addresses. Nothing sends email yet: when sending starts, every email needs DrawSight's name, a mailing
  address and contact details, and the link `https://expressentrydrawsight.com/unsubscribe?token=<the entry's token>`
  (also usable as the one-click `List-Unsubscribe` address). Act on any unsubscribe by email within 10 business days (CASL).
- **Changing the consent wording**: add a new version to `CONSENT` in worker/index.js (never edit an old one: it is the record of
  what people agreed to), then use that version and text in `site/assets/app.js` and `site/alerts.html`. The tests check all three match.

## 5. Tell Google the site exists (10 minutes)

1. search.google.com/search-console > **Add property > Domain** > your domain. Verify with the DNS record it shows
   (Cloudflare > DNS > Add record, paste it). Verification can take a few minutes.
2. **Sitemaps** > enter `sitemap.xml` > Submit.

Check: Search Console says "Success" for the sitemap. Submission does not guarantee indexing or traffic.
Use its aggregate search queries and landing pages to identify visitor needs and monitor changes; do not
assume a page design or a search ranking will increase traffic.

## 6. Apply for Google AdSense (20 minutes now, then days to weeks of waiting)

The checked-in publisher ID is `pub-5928139543583447`; it appears in `site/ads.txt`, the content-page
account metadata and `SITE.adsenseClient`. These files do not establish account ownership, site approval,
or whether Google is serving ads. Reserved manual slots do not require slot IDs. The AdSense loader is
disabled by default (`SITE.manualAdsReady`); empty slot IDs alone do not disable account-configured Auto ads.
When enabled, eligible pages load the script after the first paint and location check.

1. In AdSense, verify that this publisher ID belongs to the intended account, the domain is added, and its
   site and ads.txt statuses are accepted. If the ID must change, update all three locations consistently.
   `ads.txt` is recommended by Google, not a guarantee of authorization or approval.
2. Before serving ads, configure and publish an appropriate Google-certified, TCF-integrated consent
   message for the EEA, UK and Switzerland in **Privacy & messaging** (or integrate another certified CMP).
   The site currently relies on the account-side CMP: its presence, certification, consent signals and
   revocation behavior are **not verified by the code**. Non-personalised ads alone do not establish
   that all required consent has been obtained. Verify actual behavior for consent, refusal and withdrawal,
   including unknown locations and regional requirements, before enabling ad serving.
3. Check the actual account's third-party ad-serving settings and identify its advertising providers in
   the privacy policy as required by Google. Verify the privacy disclosures against actual services and
   applicable law; the repository cannot establish the account's provider list or legal compliance.
4. Review Google's [publisher policies](https://support.google.com/publisherpolicies/answer/10502938),
   [AdSense program policies](https://support.google.com/adsense/answer/48182),
   [privacy disclosures](https://support.google.com/adsense/answer/1348695),
   [CMP requirements](https://support.google.com/adsense/answer/13554116) and
   [ad placement policies](https://support.google.com/adsense/answer/1346295). Avoid invalid or
   incentivised traffic and deceptive placement. Auto ads are configured in the account, so check their
   actual placements too; code for manual slots alone cannot guarantee placement. Disable Auto ads,
   including anchor ads, in the account and verify the setting and live placements before setting
   `SITE.manualAdsReady` to `true`. Keep it false if those settings cannot be verified.
5. Submit the site for review if needed and check its status in AdSense. Approval is Google's decision.
   After approval, configure actual manual slot IDs in `adSlots`; verify the live result on desktop and mobile.

### After approval: block bad immigration ads
Immigration ads attract unlicensed "consultants". In AdSense > **Brand safety > Content > Blocking controls**:
- **Advertiser URLs**: block any advertiser that turns out to offer immigration services without a licence. Check names against the
  College of Immigration and Citizenship Consultants' public register.
- **Ad review center**: review ads shown on the site every week or two at first, and block misleading ones ("guaranteed PR", "jump the queue").
- Never accept or place paid links from consultants. The College's Code bans licensees from paying for referrals, and
  promises of success are not allowed.

## 7. Money and taxes (Canada)

- Ad income is self-employment income: report it on your tax return (form T2125). Keep AdSense's monthly reports.
- GST/HST registration is only required once revenue passes $30,000 within four consecutive calendar quarters.
- CPP contributions apply to net self-employment income above $3,500 a year.
- AdSense pays monthly once your balance reaches the payment threshold.
- Later, with more traffic: Journey by Mediavine (from about 1,000 sessions a month), Raptive (25,000 pageviews a month),
  Mediavine (from $5,000 a year in ad revenue).

## 8. Keeping it reliable

The homepage header and first-screen draw summary are prerendered by
`node tools/prerender_home.js site`. This uses the same Worker-filtered public JSON as browsers;
never embed the unfiltered model files into HTML. The machine regenerates this summary and the
category tables before publishing, and refuses to publish if either generator fails.
After changing the homepage renderer, regenerate `site/index.html` and run `node tests/performance_test.js`.
The browser preserves the first screen when its date/data revision matches, then loads interactive
sections below it. A saved score or newer data still updates the summary.

Atkinson Hyperlegible's Latin font files and OFL license are in `site/assets/fonts/`; they are not
loaded from an external CSS service. Rename the font files and update CSS/preloads when replacing
them, because fonts have a 30-day cache lifetime.
Configured manual ad slots reserve space before filling (280px desktop / 320px small screens).
Account-configured Auto ads control their own placements: these reservations cannot guarantee their
layout stability, and a Lighthouse target is not a guarantee of field Core Web Vitals.
An absent optional `/data/challenger.json` returns HTTP 204; other asset/server errors are not hidden.

- **Weekly, 2 minutes**: open the site, the Actions tab (green ticks), and the Issues tab (nothing open).
- **When IRCC changes rules or category lists**: the forecasts for affected types become less reliable until re-tested.
  Bring the change to Claude: the models and the calculator's rules need updating by hand (by design, the machine doesn't rewrite code).
- **Every year**: renew the domain (turn on auto-renew).
- **Backups**: GitHub keeps every version. To undo a bad change: GitHub Desktop > History > right-click > Revert.

## Files

- `site/`: the website (HTML, CSS, JS) and `site/data/*.json`, which the machine rewrites.
- `work/`: the models and the machine. `work/pipeline/run_pipeline.py` is the machine's entry point.
- `.github/workflows/machine.yml`: the schedule.
- `setup_paths.sh`, `requirements.txt`: setup for GitHub's servers.
