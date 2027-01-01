const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {renderHomepage} = require('../tools/prerender_home.js');

// Model visibility follows HTML's closed-details and hidden semantics, including visible summaries.
function parse(html) {
  const root = {tag: 'root', attrs: {}, children: []}, stack = [root];
  const voids = new Set(['area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'wbr']);
  for (const token of html.match(/<!--[\s\S]*?-->|<[^>]*>|[^<]+/g) || []) {
    if (token.startsWith('<!--')) continue;
    if (!token.startsWith('<')) { stack.at(-1).children.push(token); continue; }
    const close = token.match(/^<\/([\w-]+)/);
    if (close) {
      const i = stack.findLastIndex(n => n.tag === close[1].toLowerCase());
      if (i > 0) stack.length = i;
      continue;
    }
    const start = token.match(/^<([\w-]+)/);
    if (!start) continue;
    const attrs = {};
    for (const m of token.slice(start[0].length).matchAll(/([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s/>]+)))?/g)) {
      attrs[m[1].toLowerCase()] = m[2] ?? m[3] ?? m[4] ?? '';
    }
    const node = {tag: start[1].toLowerCase(), attrs, children: []};
    stack.at(-1).children.push(node);
    if (!voids.has(node.tag) && !token.endsWith('/>')) stack.push(node);
  }
  return root;
}

function elements(node, predicate) {
  if (typeof node === 'string') return [];
  return [...(predicate(node) ? [node] : []), ...node.children.flatMap(n => elements(n, predicate))];
}
function visible(node) {
  if (typeof node === 'string') return node.replace(/&#(\d+);|&(#x[0-9a-f]+|amp|lt|gt|quot|apos);/gi, (whole, dec, named) => {
    if (dec) return String.fromCodePoint(Number(dec));
    if (named[0] === '#') return String.fromCodePoint(parseInt(named.slice(2), 16));
    return {amp: '&', lt: '<', gt: '>', quot: '"', apos: "'"}[named.toLowerCase()];
  });
  if ('hidden' in node.attrs) return '';
  const children = node.tag === 'details' && !('open' in node.attrs)
    ? node.children.filter(n => typeof n !== 'string' && n.tag === 'summary').slice(0, 1)
    : node.children;
  return children.map(visible).join(' ');
}
const hasClass = (node, name) => (node.attrs.class || '').split(/\s+/).includes(name);
const findClass = (node, name) => elements(node, n => hasClass(n, name));
const text = node => visible(node).replace(/\s+/g, ' ').trim();
const jargon = /challenger|equation model|[×x]\s*1\.6/i;

const row = {size: 2000, cutoff: 510, low: 500, high: 520, low95: 490, high95: 530};
const next = {date: '2026-12-14', models_size: 2000, rows: [row],
  models: [{family: 'Equation model', value: 510, margin: 10, basis: '×1.6 margin'}],
  score_chance: {size: 2000, scores: [500], p: [0.5], basis: '×1.6 margin'},
  range95: {basis: '×1.6 margin'}};
const entry = {type: 'CEC', p_now: 0.3, p_before_week: 0.3, confidence: 'low', forecast: next};
const forecasts = {generated_at_utc: '2026-12-10', types: {CEC: {name: 'CEC', confidence: 'low',
  next, tests: {common_n: 3, common_mae: {size_gap_eq: 2}, by_year: {}}}}};
const challenger = {schema_version: 1, generated_at: '2026-12-10T12:00:00Z',
  site_generated_at: forecasts.generated_at_utc, categories: {CEC: [{size: 2000, cutoff: 512, low: 502, high: 522}]}};
const happened = {n: 7, date: '2026-12-08', type: 'CEC', size: 2000, cutoff: 510,
  matched: [{family: 'Equation model', value: 508, margin: 8, error: -2, margin_basis: '×1.6 margin',
    conditional_scenario: false, made_at: '2026-12-07', how: 'exact'}]};
const week = {today: '2026-12-11', made_at: '2026-12-11T12:00', note: 'Forecast',
  this_week: {monday: '2026-12-07', friday: '2026-12-11', in_progress: true, expected: [], happened: [happened]},
  next_week: {monday: '2026-12-14', friday: '2026-12-18', expected: [entry]}};

async function render(page, lang = 'en', data = {}, now = '2026-12-11', type = 'CEC', score = null) {
  const nodes = {'#main': {innerHTML: '', querySelector: () => null}, '#fc-body': {innerHTML: ''}, '#forecast-tabs': {}};
  const document = {addEventListener() {}, querySelector: s => nodes[s] || null, querySelectorAll: () => []};
  const window = {};
  const location = {search: `?type=${type}`, pathname: lang === 'en' ? '/forecasts.html' : `/${lang}/forecasts.html`};
  class Clock extends Date { constructor(...args) { super(...(args.length ? args : [`${now}T17:00:00Z`])); } }
  const context = vm.createContext({window, document, location, Date: Clock, Intl, URLSearchParams, history: {replaceState() {}}});
  if (lang !== 'en') vm.runInContext(fs.readFileSync(`site/assets/i18n/${lang}.js`, 'utf8'), context);
  vm.runInContext(fs.readFileSync('site/assets/app.js', 'utf8'), context);
  Object.assign(window.DS, {
    data: async name => ({week, forecasts, challenger, challenger_record: null, scorecard: null, rounds: [], ...data})[name],
    store: {get: key => key === 'score' && score != null ? {total: score} : null}, $: s => nodes[s] || null, $$: () => [],
    wireTabs: (tabs, attr, initial, draw) => draw(initial)
  });
  vm.runInContext(fs.readFileSync('site/assets/odds.js', 'utf8'), context);
  vm.runInContext(fs.readFileSync('site/assets/sightline.js', 'utf8'), context);
  vm.runInContext(fs.readFileSync('site/assets/pages.js', 'utf8'), context);
  await window.PAGES[page]();
  return {tree: parse(nodes[page === 'home' ? '#main' : '#fc-body'].innerHTML), window};
}

function assertClosedDrawers(node, lang = 'en') {
  const drawers = findClass(node, 'inspect-math');
  assert.ok(drawers.length, 'expected a model drawer');
  for (const drawer of drawers) {
    assert.equal(drawer.tag, 'details');
    assert.ok(!('open' in drawer.attrs), 'drawers must start closed');
    const summary = drawer.children.find(n => typeof n !== 'string' && n.tag === 'summary');
    assert.ok(summary && text(summary), 'drawer summary must be visible');
    assert.doesNotMatch(text(summary), jargon);
    const links = elements(drawer, n => n.tag === 'a' && /(?:^|\/)how\.html$/.test(n.attrs.href || ''));
    assert.ok(links.length, 'each model drawer must link to the explanation');
    for (const link of links) assert.ok(fs.existsSync(path.resolve('site', lang === 'en' ? '' : lang, link.attrs.href)));
  }
}

function assertSightlineDisclaimer(node, lang = 'en') {
  const strip = findClass(node, 'sightline')[0];
  assert.ok(strip, `${lang} score strip must be visible`);
  const translate = key => lang === 'en' ? key : JSON.parse(fs.readFileSync(`i18n/${lang}/strings.json`, 'utf8'))[key];
  const legend = "Green bars: IRCC's pool bands, with IRCC's own edges. The shaded block is DrawSight's range; the line is its most likely cutoff.";
  const note = 'Estimates, not IRCC results or immigration advice. DrawSight is independent of IRCC.';
  const link = 'Read the full explanation';
  const legends = findClass(strip, 'sl-legend'), notes = findClass(strip, 'sl-note');
  assert.equal(legends.length, 1);
  assert.equal(notes.length, 1);
  assert.ok(translate(legend) && translate(note) && translate(link));
  assert.equal(text(legends[0]), translate(legend));
  assert.equal(text(notes[0]), `${translate(note)} ${translate(link)}`);
  assert.equal(elements(notes[0], n => n.tag === 'a' && n.attrs.href === '#home-guide').length, 1);
  const ranges = findClass(strip, 'sl-range');
  assert.equal(ranges.length, 1);
  assert.equal(ranges[0].tag, 'p');
  assert.ok('data-sl-range-text' in ranges[0].attrs && text(ranges[0]));
}

(async () => {
  const home = (await render('home')).tree;
  assert.doesNotMatch(text(home), jargon, 'closed home contains visible model jargon');
  const hero = findClass(home, 'hero-next')[0], overview = findClass(home, 'g-item')[0];
  for (const card of [hero, overview]) {
    assert.ok(card);
    assert.equal((text(card).match(/500–520/g) || []).length, 1);
    assert.match(text(card), /This is an estimate, not a guarantee\./);
    assert.doesNotMatch(text(card), /490–530|Equation model|challenger|×1\.6/i);
    assertClosedDrawers(card);
    const drawer = findClass(card, 'inspect-math')[0];
    drawer.attrs.open = '';
    assert.match(text(drawer), /Equation model/);
    assert.match(text(drawer), /Experimental challenger/);
  }
  const confirmed = findClass(home, 'ticket').find(n => hasClass(n, 'confirmed'));
  assert.ok(confirmed);
  assert.doesNotMatch(text(confirmed), jargon);
  assertClosedDrawers(confirmed);

  const pool = {latest: {asof: '2026-12-10', total: 100, bands: {'501-600': 60, '0-500': 40}},
    bands: ['501-600', '0-500']};
  const integratedHome = (await render('home', 'en', {pool})).tree;
  assert.equal(findClass(integratedHome, 'sightline').length, 1, 'score strip must remain visible');
  assertSightlineDisclaimer(integratedHome);
  const integratedHero = findClass(integratedHome, 'hero-next')[0];
  assert.match(text(integratedHero), /500–520/);
  assertClosedDrawers(integratedHero);
  assert.doesNotMatch(text(integratedHome), jargon);
  const integratedDrawer = findClass(integratedHero, 'inspect-math')[0];
  integratedDrawer.attrs.open = '';
  assert.match(text(integratedDrawer), /Experimental challenger/);

  const scoredForecasts = structuredClone(forecasts);
  scoredForecasts.types.CEC.margin = {p80: 10};
  const scorecard = n => ({live: Array.from({length: n}, (_, i) =>
    ({round: i + 1, date: '2026-10-01', type: 'CEC', actual: 510, in_range: i < 6}))});
  for (const [n, expected] of [[8, /About 50% chance.*DrawSight's estimate, not a guarantee/],
    [7, /Inside DrawSight's range, 500–520/]]) {
    const gated = (await render('home', 'en', {pool, forecasts: scoredForecasts, scorecard: scorecard(n)},
      '2026-12-11', 'CEC', 510)).tree;
    const strip = findClass(gated, 'sightline')[0];
    const odds = elements(strip, node => 'data-sl-odds' in node.attrs)[0];
    assert.ok(odds, 'score strip must show the odds result');
    assert.match(text(odds), expected);
    if (n === 7) assert.doesNotMatch(text(odds), /%/);
    const hero = findClass(gated, 'hero-next')[0];
    assertClosedDrawers(hero);
    assert.doesNotMatch(text(hero), jargon);
  }

  for (const lang of ['en', 'fr', 'hi', 'zh']) {
    const localizedHome = (await render('home', lang)).tree;
    assertSightlineDisclaimer((await render('home', lang, {pool})).tree, lang);
    const localizedHero = findClass(localizedHome, 'hero-next')[0];
    assertClosedDrawers(localizedHero, lang);
    const localizedDrawer = findClass(localizedHero, 'inspect-math')[0];
    localizedDrawer.attrs.open = '';
    assert.ok(text(localizedDrawer).includes(lang === 'en' ? 'Equation model'
      : JSON.parse(fs.readFileSync(`i18n/${lang}/strings.json`, 'utf8'))['Equation model']));
    const stream = (await render('forecasts', lang)).tree;
    assertClosedDrawers(stream, lang);
    if (lang === 'en') {
      assert.doesNotMatch(text(stream), jargon, 'closed stream contains visible model jargon');
      const cards = findClass(stream, 'panel').filter(n => findClass(n, 'score-big').length);
      assert.equal(cards.length, 1);
      assert.equal((text(cards[0]).match(/500–520/g) || []).length, 1);
      assert.match(text(cards[0]), /This is an estimate, not a guarantee\./);
      assert.doesNotMatch(text(cards[0]), /490–530/);
      const drawer = findClass(cards[0], 'inspect-math')[0];
      drawer.attrs.open = '';
      assert.match(text(drawer), /Equation model/);
      assert.match(text(drawer), /490–530/);
    }
  }

  const noModels = structuredClone(next);
  noModels.models = [];
  const noModelForecasts = {generated_at_utc: 'old', types: {CEC: {name: 'CEC', confidence: 'low', next: noModels}}};
  const noModelStream = (await render('forecasts', 'en', {forecasts: noModelForecasts, challenger: null})).tree;
  const noModelCard = findClass(noModelStream, 'panel').find(n => findClass(n, 'score-big').length);
  const extraDrawer = findClass(noModelCard, 'inspect-math')[0];
  assert.ok(extraDrawer, 'planning range must remain available without model rows');
  extraDrawer.attrs.open = '';
  assert.match(text(extraDrawer), /490–530/);

  const site = path.resolve('site');
  const file = fs.readFileSync('site/index.html', 'utf8');
  const snapshotDate = file.match(/id="home-intro"[^>]*data-today="([^"]+)"/)?.[1];
  assert.ok(snapshotDate, 'published homepage must record its snapshot date');
  const {intro} = await renderHomepage(site, new Date(`${snapshotDate}T17:00:00Z`));
  assert.ok(file.includes(intro), 'published homepage must contain the current prerender');
  const prerendered = parse(intro);
  assert.equal(findClass(prerendered, 'sightline').length, 1, 'published first paint must retain the score strip');
  assertSightlineDisclaimer(prerendered);
  const prerenderedHero = findClass(prerendered, 'hero-next')[0];
  assert.match(text(prerenderedHero), /This is an estimate, not a guarantee\./);
  assert.doesNotMatch(text(prerenderedHero), jargon);

  const source = fs.readFileSync('worker/index.js');
  const {default: worker} = await import('data:text/javascript;base64,' + source.toString('base64'));
  const assets = {async fetch(request) {
    try { return new Response(fs.readFileSync(path.join(site, new URL(request.url).pathname))); }
    catch (error) { if (error.code === 'ENOENT') return new Response('Not found', {status: 404}); throw error; }
  }};
  for (const lang of ['en', 'fr', 'hi', 'zh']) {
    const page = lang === 'en' ? 'site/index.html' : `site/${lang}/index.html`;
    const html = parse(fs.readFileSync(page, 'utf8'));
    if (lang !== 'en') {
      const translations = JSON.parse(fs.readFileSync(`i18n/${lang}/strings.json`, 'utf8'));
      const notice = translations['This page was updated in English after it was translated. The English page has the latest information.'];
      assert.ok(notice && !text(html).includes(notice), `${lang} homepage translation must be current`);
    }
    const links = elements(html, node => node.tag === 'a' && /(?:^|\/)cal\/all\.ics$/.test(node.attrs.href || ''));
    assert.equal(links.length, 1, `${lang} homepage must link to the calendar`);
    const url = new URL(links[0].attrs.href, `https://test.invalid/${lang === 'en' ? '' : lang + '/'}index.html`);
    assert.equal(url.pathname, '/cal/all.ics');
    const response = await worker.fetch(new Request(url), {ASSETS: assets});
    assert.equal(response.status, 200);
    assert.match(response.headers.get('content-type'), /^text\/calendar/);
  }
  for (const lang of ['en', 'fr', 'hi', 'zh']) {
    const page = lang === 'en' ? 'site/record.html' : `site/${lang}/record.html`;
    const html = parse(fs.readFileSync(page, 'utf8'));
    const links = elements(html, node => node.tag === 'a' && /(?:^|\/)rounds\/index\.html$/.test(node.attrs.href || ''));
    assert.equal(links.length, 1, `${lang} track record must link to the receipts`);
    if (lang !== 'en') {
      assert.match(text(links[0]), /English/);
      const translations = JSON.parse(fs.readFileSync(`i18n/${lang}/strings.json`, 'utf8'));
      const notice = translations['This page was updated in English after it was translated. The English page has the latest information.'];
      assert.ok(notice && !text(html).includes(notice), `${lang} track record translation must be current`);
    }
    const url = new URL(links[0].attrs.href, `https://test.invalid/${lang === 'en' ? '' : lang + '/'}record.html`);
    assert.equal(url.pathname, '/rounds/index.html');
    const response = await worker.fetch(new Request(url), {ASSETS: assets});
    assert.equal(response.status, 200);
    const index = parse(await response.text());
    assert.match(text(index), /Round receipts/);
    const receipt = elements(index, node => node.tag === 'a' && /^\/rounds\/\d+\.html$/.test(node.attrs.href || ''))[0];
    assert.ok(receipt, 'receipt index must contain a round');
    const detail = await worker.fetch(new Request(new URL(receipt.attrs.href, url)), {ASSETS: assets});
    assert.equal(detail.status, 200);
    assert.match(await detail.text(), /IRCC result/);
  }
  const publicData = {};
  for (const name of ['week', 'forecasts', 'challenger', 'challenger_record', 'scorecard', 'rounds', 'pool']) {
    const response = await worker.fetch(new Request(`https://test.invalid/data/${name}.json`), {ASSETS: assets});
    publicData[name] = response.ok && response.status !== 204 ? await response.json() : null;
  }
  const actualHome = (await render('home', 'en', publicData, snapshotDate)).tree;
  assert.doesNotMatch(text(actualHome), jargon, 'published data exposes model jargon on home');
  for (const type of ['CEC', 'French', 'PNP', 'Healthcare', 'STEM', 'Trades']) {
    assert.ok(publicData.forecasts.types[type], `${type} forecast is missing`);
    const stream = (await render('forecasts', 'en', publicData, snapshotDate, type)).tree;
    assert.doesNotMatch(text(stream), jargon, `${type} exposes model jargon`);
    assertClosedDrawers(stream);
  }
  for (const slug of ['cec', 'french', 'pnp', 'healthcare', 'stem', 'trade']) {
    const category = parse(fs.readFileSync(`site/${slug}-draws.html`, 'utf8'));
    const main = elements(category, n => n.tag === 'main')[0];
    assert.ok(main, `${slug} guide must have a main element`);
    assert.doesNotMatch(text(main), jargon, `${slug} guide exposes model jargon`);
  }
  console.log('Forecast drawer visible-output tests passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
