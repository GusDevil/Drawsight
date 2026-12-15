# Putting DrawSight online: step by step

Total cost: the domain name, a .com at Cloudflare's at-cost price (about US$11 a year; Cloudflare charges the registry's own price, which went up in 2026, so check the price at checkout). Hosting, the machine's server time and SSL are free.
Time: about 1 to 2 hours the first time. Do the steps in order; each one ends with a check.

What runs where:
- **GitHub** (free, private repository): stores the site and the machine. Its "Actions" run the machine every hour on weekdays.
- **Cloudflare Workers** (free): serves the website from `site/` and provides the `/geo` endpoint used to choose the right ad-consent experience. Git deployments publish changes automatically.
- **Your domain** (paid, yearly): the address people type, and what Google AdSense approves.

---

## 1. Put the files on GitHub (20 minutes)

Shortcut: create the empty private repository (steps 1–2), attach it to your Claude chat, and Claude pushes everything for you. Then skip to step 2.

1. Create a free account at github.com (use an email you check: the machine's alerts go there).
2. Click **New repository**. Name it e.g. `drawsight`. Choose **Private**. Don't add a README. Create it.
3. Install **GitHub Desktop** (desktop.github.com) and sign in.
4. In GitHub Desktop: **File > Clone repository**, pick `drawsight`, choose a folder on your computer.
5. Unzip `drawsight.zip` and copy **everything inside the `drawsight` folder** into the cloned folder
   (you should see `site`, `work`, `.github`, `setup_paths.sh`, `requirements.txt`, this guide).
   On a Mac the `.github` folder is hidden: press Cmd+Shift+. in Finder to see it.
6. Back in GitHub Desktop: write "First version" in the summary box, click **Commit to main**, then **Push origin**.

Check: on github.com, your repository shows the `site` and `work` folders and `.github/workflows/machine.yml`.

## 2. Publish the site with Cloudflare Workers (15 minutes)

1. Create a free account at dash.cloudflare.com.
2. Go to **Workers & Pages > Create application > Workers > Import a repository**. Authorise GitHub and pick `drawsight`.
3. Configure the repository root as the project root and use `npx wrangler deploy` as the deploy command. Leave the build command empty.
   The checked-in `wrangler.jsonc` runs the Worker first only for `/geo`, `/meta.json`, `/data/*`, and `/api/*`. This keeps the public-data allowlist and filtering in front of data files, routes payment API requests through the Worker, and allows ordinary static assets to be served directly. Do not broaden `run_worker_first` to `true` or serve data files directly. Keep the GitHub repository and preview access restricted.
4. Deploy. Subsequent commits to the connected branch publish automatically.

Check: open the Worker URL and confirm the site loads. Also open `/geo`; it should return JSON with the visitor's country and region (or `null` values), not a 404.
Confirm `/data/machine.json` returns 404 and `/data/forecasts.json` does not expose model parameters. Keep internal diagnostics in the private repository and Actions logs, not in public assets. This boundary cannot recall data already downloaded or cached by third parties.

The shared brand mark is `site/assets/brand-mark.svg`; its inline header version must stay in sync. The social card is `site/assets/social-preview.png`, with editable artwork in `social-preview.svg`. Re-export the PNG when changing the artwork and update the image version in page metadata; social platforms may cache old previews.

The optional embedded Stripe Elements form is test-mode only and stays disabled unless the Worker variable `PAYMENTS_ENABLED` is exactly `true`. Before enabling even test payments, configure the Worker's test `STRIPE_SECRET_KEY` as a secret, the test `STRIPE_PUBLISHABLE_KEY` as a variable, and a Cloudflare rate-limiting rule for `/api/create-support-intent`. Never put Stripe secret keys in GitHub files, browser code, or chat. Keep payments disabled until test checkout and the Stripe return flow have been verified; the existing Stripe-hosted contribution link remains available as a fallback.

### Isolated Stripe test Worker

The Stripe test branch includes `wrangler.stripe-test.jsonc`, a separate Worker configuration with no production routes, workers.dev endpoint, or preview URLs. With Cloudflare access and Wrangler configured, deploy it using `npx wrangler deploy --config wrangler.stripe-test.jsonc`. Do not use the normal production deploy command for testing. The initial test Worker has no public hostname.

Before attaching a test hostname, protect it with a Cloudflare Access application and configure rate limiting for that hostname and `/api/create-support-intent`. Confirm unauthorised visitors cannot access it. In the **drawsight-stripe-test** Worker only, add `STRIPE_SECRET_KEY` as a secret and `STRIPE_PUBLISHABLE_KEY` as a variable, both from the same Stripe test account. Set `PAYMENTS_ENABLED` to `true` only after the hostname is protected and rate limiting is active. The production Worker must not receive these test settings.

Test a successful and declined card payment, amount selection, errors and the redirect return flow using Stripe test cards. The hosted-checkout fallback points to the **live** Payment Link; do not complete a real payment during test runs. Check Cloudflare deployment settings before redeploying so the test bindings are not accidentally removed. Do not merge this test-only checkout into production or enable live payments until separately reviewed.

## 3. Turn on the machine (10 minutes)

1. On github.com, open your repository > **Settings > Actions > General**.
   - Actions permissions: **Allow all actions**.
   - Workflow permissions: **Read and write permissions**. Save.
2. Open the **Actions** tab. If asked, click **I understand my workflows, go ahead and enable them**.
3. Click **machine** on the left > **Run workflow** > mode **refresh** > Run.
4. Wait about 2 minutes. The run should be green.

Check: the repository has a new commit named "Machine run …", and a minute later the site's status bar shows the new update time.
From now on it runs by itself: every hour from 8:07 to 22:07 Toronto time on weekdays it checks IRCC, and every night at 23:41 it refreshes.
When IRCC publishes a round, the next hourly run scores our forecast, learns, runs the simulation (~40 minutes) and republishes.

If anything goes wrong (IRCC data doesn't add up, a simulation fails, misses grow beyond the stated ranges), the machine opens an
**issue** in your repository titled "Machine needs a look". GitHub emails you. The site keeps showing the last good forecasts and
marks them "under review". Bring the issue to Claude and fix it together.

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
or whether Google is serving ads. Content pages load the script after the first paint, at browser idle
or the first interaction, and release paused ad requests only after the location check;
empty manual slot IDs do not disable account-configured Auto ads.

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
   actual placements too; code for manual slots alone cannot guarantee placement.
5. Submit the site for review if needed and check its status in AdSense. Approval is Google's decision.
   After approval, configure Auto ads or manual slot IDs in `adSlots`; verify the live result.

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
