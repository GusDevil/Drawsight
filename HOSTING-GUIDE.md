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
   The checked-in `wrangler.jsonc` configures the Worker, serves static files from `./site`, and routes `/geo` through the Worker.
4. Deploy. Subsequent commits to the connected branch publish automatically.

Check: open the Worker URL and confirm the site loads. Also open `/geo`; it should return JSON with the visitor's country and region (or `null` values), not a 404.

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

Apply once the site has been live for a few days with the domain, and the About, Privacy and Terms pages are reachable (they are).
1. adsense.google.com > Get started > your domain, your details (payee name must match your bank account; Canada, CAD).
2. AdSense gives you a publisher ID like `pub-1234567890123456` and a code snippet.
   - In `site/ads.txt`: replace the example line with `google.com, pub-1234567890123456, DIRECT, f08c47fec0942fa0` and delete the `#`.
   - In `site/assets/app.js`: set `adsenseClient: 'ca-pub-1234567890123456'`.
   - Commit and push. AdSense needs to see its code on the site to review it.
3. In AdSense > **Privacy & messaging**: create the European regulations (GDPR) message so visitors from Europe get Google's
   certified consent screen. Visitors from Canada and elsewhere get the site's own simple consent banner.
4. Verify the current Google publisher policies and the consent message and choices in the actual AdSense account,
   including for visitors in regulated regions. Repository code alone cannot establish consent compliance or approval.
   Have privacy and legal requirements reviewed for the jurisdictions served.
5. Wait for approval (email). Then in AdSense > **Ads > By site**: turn on Auto ads if you want more ad spots, or create
   ad units and paste their slot IDs into `adSlots` in `app.js`. Ads never appear inside the forecast tables.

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
