const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

(async () => {
  for (const file of fs.readdirSync('site').filter(name => name.endsWith('.html'))) {
    const html = fs.readFileSync(`site/${file}`, 'utf8');
    for (const [, asset, query] of html.matchAll(/(?:src|href)="(\/?assets\/[^"?]+\.(?:js|css))([^"]*)"/g)) {
      assert.match(query, /^\?v=[0-9]+$/, `${file} must request a versioned ${asset}`);
    }
  }
  const sitemap = fs.readFileSync('site/sitemap.xml', 'utf8');
  const homepage = fs.readFileSync('site/index.html', 'utf8');
  const cutoffGuide = fs.readFileSync('site/crs-cutoff-guide.html', 'utf8');
  assert.ok(homepage.includes('href="crs-cutoff-guide.html"'), 'missing crawlable cutoff guide link');
  assert.match(cutoffGuide, /tie-breaking/i);
  assert.match(cutoffGuide, /canada\.ca\/en\/immigration-refugees-citizenship/);
  assert.match(cutoffGuide, /not IRCC announcements/i);
  assert.match(cutoffGuide, /Official CRS and draw-information links on this guide last checked <time datetime="2026-12-19">December 19, 2026<\/time>/);
  const calculatorPage = fs.readFileSync('site/calculator.html', 'utf8');
  assert.match(calculatorPage, /IRCC criteria link last checked <time datetime="2026-12-19">December 19, 2026<\/time>/);
  const rounds = JSON.parse(fs.readFileSync('site/data/rounds.json', 'utf8'));
  const comparison = cutoffGuide.match(/<table id="round-comparison-example">([\s\S]*?)<\/table>/)?.[1];
  assert.ok(comparison, 'missing worked comparison');
  for (const number of [441, 443]) {
    const round = rounds.find(item => item.n === number);
    assert.ok(round, `missing example round #${number}`);
    const row = comparison.match(new RegExp(`<tr data-round="${number}">([\\s\\S]*?)</tr>`))?.[1];
    assert.ok(row, `missing example row #${number}`);
    assert.ok(row.includes(`datetime="${round.date}"`));
    assert.ok(row.includes(`>${round.size.toLocaleString('en-CA')}</td>`));
    assert.ok(row.includes(`>${round.cutoff.toLocaleString('en-CA')}</td>`));
  }
  assert.equal(rounds.find(item => item.n === 443).cutoff - rounds.find(item => item.n === 441).cutoff, 44);
  const about = fs.readFileSync('site/about.html', 'utf8');
  assert.match(about, /round results and pool information/i);
  assert.match(about, /snapshot's as-of date/i);
  assert.match(about, /Do not send identity documents, account credentials/i);
  assert.doesNotMatch(about, /every program and every 2026 category/i);
  assert.match(about, /aggregate values are rounded or suppressed/i);
  assert.match(about, /not individual profiles or today's live pool/i);
  assert.match(about, /open\.canada\.ca\/data\/en\/dataset/);
  const appWindow = {};
  vm.runInNewContext(fs.readFileSync('site/assets/app.js', 'utf8'),
    {window: appWindow, document: {addEventListener() {}}});
  const explanation = appWindow.DS.explainType({}, null);
  assert.match(explanation, /Where a comparable forecast was saved before a round/i);
  assert.match(explanation, /retrospective backtests are labelled separately/i);
  const recordPage = fs.readFileSync('site/record.html', 'utf8');
  assert.doesNotMatch(recordPage, /Every forecast scored|walk-forward backtests/i);
  const processGuide = fs.readFileSync('site/express-entry-process.html', 'utf8');
  assert.ok(homepage.includes('href="express-entry-process.html"'), 'missing crawlable process guide link');
  assert.match(processGuide, /deadline shown there/i);
  assert.match(processGuide, /cannot confirm whether you were invited/i);
  assert.match(processGuide, /submit-profile\.html/);
  assert.match(processGuide, /apply-permanent-residence\.html/);
  assert.match(processGuide, /promising an invitation/i);
  assert.match(processGuide, /College of Immigration and Citizenship Consultants public register/);
  assert.match(processGuide, /settle-canada\.html/);
  assert.match(processGuide, /newcomers\.html/);
  assert.match(processGuide, /id="profile-changes"/);
  assert.match(processGuide, /qnum=1002/);
  assert.match(processGuide, /If you receive an invitation before you report a change/);
  assert.match(processGuide, /update-your-application\.html/);
  assert.match(processGuide, /Official links on this guide were last checked <time datetime="2026-12-19">December 19, 2026<\/time>/);
  assert.ok(homepage.includes('href="readiness.html"'), 'missing crawlable readiness planner link');
  assert.ok(processGuide.includes('href="readiness.html"'), 'process guide should link to the readiness planner');
  const readiness = fs.readFileSync('site/readiness.html', 'utf8');
  assert.match(readiness, /not sent to DrawSight/i);
  assert.match(readiness, /Do not enter names, application numbers/i);
  assert.match(readiness, /this planner does not calculate it/i);
  assert.match(readiness, /IRCC proof of funds/);
  assert.match(readiness, /work-hours estimator/i);
  assert.match(readiness, /proof-of-funds applicability checker/i);
  assert.match(readiness, /current official table and exceptions/);
  assert.match(readiness, /15,263/);
  assert.match(readiness, /40,392/);
  assert.match(readiness, /register\.college-ic\.ca/);
  assert.match(readiness, /noc\.esdc\.gc\.ca\/Search\/AdvancedSearch/);
  assert.match(readiness, /express-entry-process\.html#profile-changes/);
  assert.match(readiness, /Official links on this page were last checked <time datetime="2026-12-19">December 19, 2026<\/time>/);
  assert.ok(sitemap.includes('<loc>https://expressentrydrawsight.com/readiness</loc>'));
  assert.match(processGuide, /check-processing-times\.html/);
  assert.match(fs.readFileSync('site/privacy.html', 'utf8'), /work-hours and proof-of-funds calculators/);
  const readinessWindow = {DS: {}};
  vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'), {window: readinessWindow});
  assert.equal(readinessWindow.PAGES.readinessDateAfterYears('2024-02-29', 1), '2025-02-28');
  assert.equal(readinessWindow.PAGES.readinessDateAfterYears('2026-02-29', 2), '');
  assert.equal(readinessWindow.PAGES.readinessDaysUntil('2027-01-01', '2026-12-31'), 1);
  assert.equal(readinessWindow.PAGES.readinessDaysUntil('not-a-date', '2026-12-31'), null);
  const titles = new Set(), descriptions = new Set();
  for (const [file, type] of [
    ['cec-draws.html', 'CEC'], ['french-draws.html', 'French'],
    ['pnp-draws.html', 'PNP'], ['healthcare-draws.html', 'Healthcare'],
    ['stem-draws.html', 'STEM'], ['trade-draws.html', 'Trades']
  ]) {
    const html = fs.readFileSync(`site/${file}`, 'utf8');
    const canonical = `https://expressentrydrawsight.com/${file.replace(/\.html$/, '')}`;
    assert.ok(homepage.includes(`href="${file}"`), `${file}: missing crawlable homepage link`);
    assert.ok(sitemap.includes(`<loc>${canonical}</loc>`), `${file}: missing sitemap entry`);
    assert.ok(html.includes(`rel="canonical" href="${canonical}"`), `${file}: incorrect canonical`);
    assert.ok(html.includes(`data-category="${type}"`));
    assert.ok(html.includes(`href="explore.html?type=${type}"`));
    assert.ok(html.includes(`href="forecasts.html?type=${type}"`));
    assert.match(html, /id="category-results"/);
    assert.match(html, /<tbody><tr><td>#\d+<\/td>/, `${file}: draw results should be crawlable in HTML`);
    assert.match(html, /canada\.ca\/en\/immigration-refugees-citizenship/);
    assert.match(html, /last checked <time datetime="2026-12-19">December 19, 2026<\/time>/,
      `${file}: missing the official-source link-review date`);
    const schema = html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)?.[1];
    assert.ok(schema, `${file}: missing structured data`);
    const graph = JSON.parse(schema);
    assert.ok(graph['@graph'].some(item => item['@type'] === 'WebPage'));
    assert.ok(graph['@graph'].some(item => item['@type'] === 'BreadcrumbList'));
    assert.match(html, /<nav aria-label="Breadcrumb"><a href="\/">Home<\/a>/);
    titles.add(html.match(/<title>([^<]+)<\/title>/)[1]);
    descriptions.add(html.match(/<meta name="description" content="([^"]+)">/)[1]);
  }
  assert.equal(titles.size, 6);
  assert.equal(descriptions.size, 6);
  const homeGraph = JSON.parse(homepage.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1])['@graph'];
  assert.ok(homeGraph.some(item => item['@type'] === 'WebSite'));
  const org = homeGraph.find(item => item['@type'] === 'Organization');
  assert.match(org.description, /Not IRCC or the Government of Canada/);  // the independence line travels with the schema
  const css = fs.readFileSync('site/assets/style.css', 'utf8');
  const rootTokens = Object.fromEntries(
    [...css.match(/:root\s*\{([^}]+)\}/)[1].matchAll(/(--[\w-]+):\s*([^;]+);/g)]
      .map(([, name, value]) => [name, value.trim()])
  );
  const colour = (name, seen = new Set()) => {
    const token = `--${name}`;
    assert.ok(rootTokens[token], `missing ${name} colour`);
    assert.ok(!seen.has(token), `cyclic ${name} colour token`);
    const reference = rootTokens[token].match(/^var\((--[\w-]+)\)$/);
    if (reference) {
      seen.add(token);
      return colour(reference[1].slice(2), seen);
    }
    assert.match(rootTokens[token], /^#[0-9a-f]{6}$/i, `${name} must resolve to a six-digit colour`);
    return rootTokens[token];
  };
  const luminance = hex => {
    const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
      .map(c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  for (const [foreground, background] of [
    ['ink', 'paper'], ['muted', 'surface'], ['you', 'surface'],
    ['surface', 'you'], ['surface', 'confirmed'], ['forecast', 'forecast-bg']
  ]) {
    const values = [luminance(colour(foreground)), luminance(colour(background))].sort((a, b) => a - b);
    assert.ok((values[1] + 0.05) / (values[0] + 0.05) >= 4.5, `${foreground} on ${background} needs readable contrast`);
  }
  const main = {innerHTML: ''};
  const window = {DS: {$: () => main}};
  vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'), {window});
  await window.PAGES.how();
  assert.match(main.innerHTML, /fictional candidate profiles/i);
  assert.match(main.innerHTML, /not IRCC records/i);
  assert.match(main.innerHTML, /not guarantees/i);
  assert.match(main.innerHTML, /past-week explorer/i);
  assert.match(main.innerHTML, /actual invitation size/i);
  assert.match(main.innerHTML, /informed by later data/i);
  assert.match(main.innerHTML, /previous standing simulation results/i);
  assert.doesNotMatch(main.innerHTML, /learning loop|changelog|machine/i);
  const howPage = fs.readFileSync('site/how.html', 'utf8');
  const staticHow = howPage.match(/<main id="main">([\s\S]*?)<\/main>/)?.[1];
  assert.ok(staticHow, 'missing crawlable methodology content');
  const normalizeHtml = html => html.replace(/>\s+</g, '><').trim();
  assert.equal(normalizeHtml(main.innerHTML), normalizeHtml(staticHow),
    'JavaScript must preserve the crawlable methodology content');
  await window.PAGES.changelog();
  assert.match(main.innerHTML, /past results/i);
  assert.doesNotMatch(main.innerHTML, /changelog|machine/i);
  const alltests = {innerHTML: ''};
  const recordWindow = {DS: {
    $: selector => selector === '#main' ? main : selector === '#alltests' ? alltests : {innerHTML: ''},
    data: async name => name === 'scorecard'
      ? {backtest_summary: {}, live: [], backtest: [], notes: []}
      : {types: {}, pooled_small: {}},
    esc: String, n0: String, n1: String, pct: String, typeName: String, fmtDate: String, lineChart: () => ''
  }};
  vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'), {window: recordWindow});
  await recordWindow.PAGES.record();
  assert.match(main.innerHTML, /input vintages have not been independently verified/i);
  assert.match(alltests.innerHTML, /excluding rounds with too few simulated eligible candidates can bias results/i);
  assert.doesNotMatch(main.innerHTML, /using only the data available then/i);
  const live = [
    {round: 1, type: 'CEC', size: 2000, size_used: '1000', scenario: null, forecast: 500, actual: 500, low: 490, high: 510, error: 0, in_range: true, made_at: '2026-12-01'},
    {round: 2, type: 'CEC', size: 2000, size_used: '2000.0', scenario: '', forecast: 500, actual: 501, low: 490, high: 510, error: -1, in_range: true, made_at: '2026-12-01'},
    {round: 3, type: 'PNP', size: 2000, size_used: 'any', scenario: null, forecast: 600, actual: 601, low: null, high: null, error: -1, in_range: null, made_at: '2026-12-01'},
    {round: 4, type: 'CEC', size: 2000, size_used: '2000', scenario: 'cec_first', forecast: 500, actual: 500, low: 490, high: 510, error: 0, in_range: true, made_at: '2026-12-01'},
    {round: 5, type: 'CEC', size: 2000, size_used: '2000', forecast: 500, actual: 500, low: 490, high: 510, error: 0, in_range: true, made_at: '2026-12-01'}
  ];
  recordWindow.DS.data = async name => name === 'scorecard'
    ? {backtest_summary: {'2026': {CEC: {n: 2, mae: 3, within5: 1}, STEM: {n: 1, mae: 5, within5: 1}}}, live, backtest: [], notes: []}
    : {types: {CEC: {tests: null}, STEM: {tests: {n_rounds: 1}}, Researchers: {tests: null}}};
  // The renderer captured the original helper, so load it again with the new fixtures.
  vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'), {window: recordWindow});
  await recordWindow.PAGES.record();
  const row = n => main.innerHTML.match(new RegExp(`<tr><td>#${n}</td>[\\s\\S]*?</tr>`))[0];
  assert.match(row(1), /at size 1000/);
  assert.equal((row(1).match(/Not comparable/g) || []).length, 2);
  assert.match(row(2), /-1/);
  assert.match(main.innerHTML, /#1 CEC[\s\S]*?not comparable/);  // a call for another size is drawn but never scored as a hit
  assert.match(row(2), />Yes</);
  assert.doesNotMatch(row(2), /at size/);
  assert.match(row(3), /Not saved/);
  assert.match(row(3), /Not available/);
  assert.match(row(4), /Not comparable/);
  assert.match(row(5), /Not comparable/);
  assert.match(main.innerHTML, /<td>STEM<\/td>/);
  assert.match(main.innerHTML, /<td>Researchers<\/td>/);
  assert.match(alltests.innerHTML, /<td>Researchers<\/td><td class="r num">0<\/td>/);
  assert.doesNotMatch(fs.readFileSync('site/assets/app.js', 'utf8'), /href="changelog\.html"/);
  const pool = {latest: {total: 120, asof: '2026-12-06', round: null, bands: {'0-300': 120}},
    bands: ['0-300'], series: []};
  const poolWindow = {DS: {
    $: () => main, data: async () => pool, store: {get: () => null}, esc: String,
    fmtDate: String, n0: String, barsChart: () => '', lineChart: () => '',
  }};
  vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'), {window: poolWindow});
  await poolWindow.PAGES.pool();
  assert.match(main.innerHTML, /120<\/b> candidates as of/);
  assert.doesNotMatch(main.innerHTML, /round #null|published with round/i);
  pool.bands = ['0-300', '301-350', '351-400'];
  pool.latest.bands = {'0-300': 120, '301-350': 40, '351-400': 20};
  pool.latest.total = 180;
  for (const [score, expected] of [
    [325, /Between <b>20 and 60<\/b> candidates/],
    [350, /<b>20<\/b> candidates/],
    [200, /Between <b>60 and 180<\/b> candidates/],
    [401, /<b>0<\/b> candidates/],
  ]) {
    poolWindow.DS.store.get = key => key === 'quick_score' ? score : null;
    await poolWindow.PAGES.pool();
    assert.match(main.innerHTML, expected);
    assert.match(main.innerHTML, /not the distribution within each band/);
    assert.doesNotMatch(main.innerHTML, /spread evenly|much better/);
  }

  const control = {addEventListener() {}};
  const calcWindow = {
    CRS: {TESTS: {}, EDU: [], ABIL: ['Listening', 'Reading', 'Writing', 'Speaking']},
    DS: {
      $: selector => selector === '#main' ? main : control,
      data: async name => ({highwage_2026: {nocs: []}, categories_2026: {categories: []},
        forecasts: {}, noc_2021: {nocs: []}})[name],
      store: {get: () => null}, esc: String, adSlot: () => '', wireTabs: () => {}
    }
  };
  vm.runInNewContext(fs.readFileSync('site/assets/calc.js', 'utf8'),
    {window: calcWindow, URLSearchParams, location: {search: ''}});
  await calcWindow.PAGES.calculator();
  assert.match(main.innerHTML, /href="#calculator-results"/);
  assert.match(main.innerHTML, /id="calculator-results"/);
  assert.match(main.innerHTML, /href="#calc"/);
  assert.match(main.innerHTML, /id="calc"/);
  // follow links and email signup: in the footer of every page (built by app.js), empty addresses never become links
  for (const file of fs.readdirSync('site').filter(name => name.endsWith('.html') && name !== '404.html')) {
    assert.match(fs.readFileSync(`site/${file}`, 'utf8'), /<script src="assets\/app\.js\?v=\d+" defer><\/script>/, `${file}: no footer without app.js`);
  }
  const appSource = fs.readFileSync('site/assets/app.js', 'utf8');
  assert.match(appSource, /<div class="footer-follow">\$\{followHtml\(\)/, 'footer must carry the follow links');
  assert.match(appSource, /signupHtml\('ft'\)/, 'footer must carry the signup form');
  assert.match(appSource, /<a href="alerts\.html">Email alerts<\/a><a href="contact\.html">Contact<\/a><\/nav>/);
  assert.match(appSource, /\['contact\.html', 'Contact'\]/, 'translated pages link the English contact page too');
  assert.ok(fs.existsSync('site/contact.html'), 'contact page exists');
  assert.ok(sitemap.includes('<loc>https://expressentrydrawsight.com/contact</loc>'));
  const contactPage = fs.readFileSync('site/contact.html', 'utf8');
  assert.match(contactPage, /contact@expressentrydrawsight\.com/);
  assert.match(contactPage, /not IRCC, not the Government of Canada/);
  assert.ok(sitemap.includes('<loc>https://expressentrydrawsight.com/alerts</loc>'));
  const followWindow = {};
  vm.runInNewContext(appSource, {window: followWindow, location: {pathname: '/forecasts.html', search: ''},
    document: {addEventListener() {}, querySelector: () => null, querySelectorAll: () => []}});
  const {followHtml, signupHtml, SITE} = followWindow.DS;
  const liveFollow = followHtml();   // the addresses set with tools/set_social.py render as three links, in the footer of every page
  for (const href of ['https://t.me/DrawSight', 'https://www.facebook.com/share/1AF4ibUtsg/', 'https://www.instagram.com/drawsight']) assert.ok(liveFollow.includes(`<a href="${href}" rel="me noopener">`), href);
  assert.equal((liveFollow.match(/<a /g) || []).length, 3);
  Object.assign(SITE.social, {telegram: '', facebook: '', instagram: ''});
  assert.equal(followHtml(), '', 'empty addresses render nothing');
  SITE.social.telegram = 'https://t.me/example'; SITE.social.facebook = 'javascript:alert(1)';
  const links = followHtml();
  assert.equal((links.match(/<a /g) || []).length, 1);
  assert.match(links, /<a href="https:\/\/t\.me\/example" rel="me noopener"><svg[^>]*aria-hidden="true"[\s\S]*<span>Telegram<\/span><\/a>/);
  const signupForm = signupHtml('t');
  assert.match(signupForm, /<form class="signup" method="post" action="\/subscribe"/, 'works without JavaScript');
  assert.match(signupForm, /<input type="checkbox" name="consent" value="yes" required>/);
  assert.doesNotMatch(signupForm, /checked/, 'consent box starts unticked');
  assert.ok(signupForm.includes(SITE.consent.text) && /unsubscribe at any time/.test(SITE.consent.text) && /contact@/.test(SITE.consent.text));
  assert.match(signupForm, /name="page" value="\/forecasts\.html"/);
  assert.match(signupForm, /<label for="t-email">/);
  assert.doesNotMatch(signupForm + fs.readFileSync('site/alerts.html', 'utf8'), /guarantee|don't miss|hurry|last chance/i, 'no promised outcomes or false urgency');
  console.log('Customer-facing explanations passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
