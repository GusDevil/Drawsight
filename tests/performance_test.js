const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');
const {renderHomepage, updateHomepage, replaceSection} = require('../tools/prerender_home.js');

const root = path.resolve(__dirname, '..');

test('font faces use bundled WOFF2 assets instead of render-blocking remote imports', async () => {
  const css = await fs.readFile(path.join(root, 'site/assets/style.css'), 'utf8');
  assert.doesNotMatch(css, /@import|cdn\.jsdelivr\.net/);
  const faces = [...css.matchAll(/@font-face\s*\{([^}]+)\}/g)];
  assert.equal(faces.length, 2);
  for (const [, face] of faces) {
    assert.match(face, /font-display:\s*swap/);
    const relative = face.match(/src:\s*url\('([^']+)'\)/)?.[1];
    assert.ok(relative?.startsWith('fonts/'));
    const font = await fs.readFile(path.join(root, 'site/assets', relative));
    assert.equal(font.subarray(0, 4).toString(), 'wOF2');
  }
});

test('prerender contains real first-screen content and uses the public Worker filter', async () => {
  const site = await fs.mkdtemp(path.join(os.tmpdir(), 'drawsight-prerender-test-'));
  try {
    await fs.cp(path.join(root, 'site/data'), path.join(site, 'data'), {recursive: true});
    await fs.copyFile(path.join(root, 'site/index.html'), path.join(site, 'index.html'));
    await fs.copyFile(path.join(root, 'site/forecasts.html'), path.join(site, 'forecasts.html'));
    const metaPath = path.join(site, 'data/meta.json');
    const meta = JSON.parse(await fs.readFile(metaPath, 'utf8'));
    meta.review = ['PRIVATE_REVIEW_SENTINEL'];
    await fs.writeFile(metaPath, JSON.stringify(meta));
    const now = new Date(meta.today + 'T17:00:00Z');
    const {intro, header} = await renderHomepage(site, now);
    assert.match(intro, /<h1>Express Entry draws, forecasts and your CRS score<\/h1>/);
    assert.match(intro, /class="hero/);
    assert.match(intro, /Next likely draw · forecast/);
    assert.match(intro, /class="hero-next hero-last"/);
    assert.match(header, new RegExp(`#${meta.last_round.n}`));
    assert.match(header, /Some forecasts are under review/);
    assert.match(header, /Independent Express Entry insights/);
    const brandMark = await fs.readFile(path.join(root, 'site/assets/brand-mark.svg'), 'utf8');
    const lashes = brandMark.match(/<path d="M76 56[^>]+\/>/)?.[0];
    assert.ok(lashes, 'brand eye must include eyelashes');
    const socialArtwork = await fs.readFile(path.join(root, 'site/assets/social-preview.svg'), 'utf8');
    assert.ok(socialArtwork.includes(lashes), 'social artwork must use the same eyelashes');
    assert.match(header, /<a class="brand" href="index\.html"><img src="assets\/brand\/wordmark\.png\?v=20270101" width="892" height="210" alt="DrawSight"><span class="sr-only"> — Independent Express Entry insights<\/span><\/a>/);
    const wordmark = await fs.readFile(path.join(root, 'site/assets/brand/wordmark.png'));
    assert.equal(wordmark.subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
    assert.equal(wordmark.readUInt32BE(16), 892);
    assert.equal(wordmark.readUInt32BE(20), 210);
    assert.doesNotMatch(header + intro, /PRIVATE_REVIEW_SENTINEL|method_id|level_model|kappa|<script/);
    await updateHomepage(site, now);
    assert.equal(await updateHomepage(site, now), false);
    const html = await fs.readFile(path.join(site, 'index.html'), 'utf8');
    const forecastPage = await fs.readFile(path.join(site, 'forecasts.html'), 'utf8');
    assert.equal((html.match(/id="site-header"/g) || []).length, 1);
    assert.equal((html.match(/id="home-intro"/g) || []).length, 1);
    assert.match(html, /id="home-live"/);
    assert.equal((forecastPage.match(/id="site-header"/g) || []).length, 1);
    assert.match(forecastPage, /href="forecasts.html" aria-current="page"/);
    assert.match(forecastPage, /Independent\. Not IRCC or the Government of Canada/);
    assert.doesNotMatch(forecastPage, /PRIVATE_REVIEW_SENTINEL/);
    assert.throws(() => replaceSection('no markers', 'HOME_INTRO', intro), /marker pair/);
  } finally {
    await fs.rm(site, {recursive: true});
  }
});

test('shared navigation is prerendered consistently on every content page', async () => {
  const site = path.join(root, 'site');
  const {headerForPage} = await renderHomepage(site);
  for (const name of await fs.readdir(site)) {
    if (!name.endsWith('.html') || name === 'index.html' || name === '404.html') continue;
    const html = await fs.readFile(path.join(site, name), 'utf8');
    assert.ok(html.includes(headerForPage(name)), `stale shared header in ${name}`);
    assert.equal((html.match(/id="site-header"/g) || []).length, 1, name);
  }
});

test('translated navigation uses the approved wordmark and a local home link', async () => {
  const source = await fs.readFile(path.join(root, 'site/assets/app.js'), 'utf8');
  for (const [lang, locale] of [['fr', 'fr-CA'], ['hi', 'hi-IN'], ['zh', 'zh-CN']]) {
    const window = {DS_I18N: {lang, locale, pages: ['index']}};
    vm.runInNewContext(source, {window, document: {addEventListener() {}}, Intl});
    const header = window.DS.headerHtml('index.html');
    assert.match(header, /<a class="brand" href="index\.html"><img src="\.\.\/assets\/brand\/wordmark\.png\?v=20270101" width="892" height="210" alt="DrawSight">/);
  }
});

async function adsHarness({country = 'CA', region = 'ON', choice = null, idle = true} = {}) {
  const scripts = [], frames = [], listeners = new Map(), pending = [];
  const window = {
    adsbygoogle: Object.assign([], {pauseAdRequests: 1}),
    addEventListener: (name, fn) => listeners.set(name, fn),
    removeEventListener: name => listeners.delete(name),
    requestAnimationFrame: fn => frames.push(fn),
    setTimeout: fn => { pending.push(fn); return pending.length; },
    clearTimeout() {},
    ...(idle ? {
      requestIdleCallback: fn => { pending.push(fn); return pending.length; },
      cancelIdleCallback() {}
    } : {})
  };
  const document = {
    readyState: 'loading', addEventListener() {},
    querySelector: () => null, querySelectorAll: () => [],
    createElement: () => ({addEventListener() {}, setAttribute() {}, remove() {}}),
    head: {appendChild: script => scripts.push(script)},
    body: {append() {}}
  };
  const source = (await fs.readFile(path.join(root, 'site/assets/app.js'), 'utf8'))
    .replace(/\}\)\(\);\s*$/, 'window.testAds = {startAds};})();');
  vm.runInNewContext(source, {
    window, document, console, AbortController, setTimeout, clearTimeout,
    localStorage: {
      getItem: key => key === 'ds_adchoice' && choice ? JSON.stringify(choice) : null,
      setItem() {}
    },
    fetch: async () => new Response(JSON.stringify({country, region}))
  });
  await window.testAds.startAds();
  return {window, scripts, frames, listeners, pending};
}

for (const options of [
  {country: 'CA', region: 'ON', expected: 0},
  {country: 'CA', region: 'QC', expected: 1},
  {country: null, region: null, expected: 1},
  {country: 'CA', choice: 'npa', expected: 1},
  {country: 'CA', region: 'QC', choice: 'personalised', expected: 0},
  {country: 'FR', choice: 'personalised', expected: undefined}
]) {
  test(`advertising waits for paint, runs once and preserves regional choice: ${JSON.stringify(options)}`, async () => {
    const h = await adsHarness(options);
    assert.equal(h.scripts.length, 0);
    assert.equal(h.window.adsbygoogle.pauseAdRequests, 1);
    h.listeners.get('load')();
    assert.equal(h.scripts.length, 0);
    h.frames.shift()();
    assert.equal(h.scripts.length, 0);
    h.frames.shift()();
    assert.equal(h.scripts.length, 0);
    h.listeners.get('pointerdown')();
    h.pending[0]();
    assert.equal(h.scripts.length, 1);
    assert.equal(h.window.adsbygoogle.pauseAdRequests, 0);
    assert.equal(h.window.adsbygoogle.requestNonPersonalizedAds, options.expected);
    assert.match(h.scripts[0].src, /^https:\/\/pagead2\.googlesyndication\.com\/pagead\/js\/adsbygoogle\.js\?client=ca-pub-/);
  });
}

test('timer fallback loads advertising and unconfigured slots reserve space', async () => {
  const h = await adsHarness({idle: false});
  h.listeners.get('load')();
  h.frames.shift()();
  h.frames.shift()();
  h.pending[0]();
  assert.equal(h.scripts.length, 1);
  assert.match(h.window.DS.adSlot('home', 'mid'), /class="ad ad-mid".*class="ad-box"/);
  h.window.SITE.adSlots.home = '123';
  assert.match(h.window.DS.adSlot('home'), /class="ad"/);
  assert.doesNotMatch(h.window.DS.adSlot('home'), /wait/);
});

test('optional absent challenger is handled without JSON parsing but server failures still reject', async () => {
  const window = {};
  const document = {addEventListener() {}};
  let status = 204;
  const context = {
    window, document,
    fetch: async () => new Response(null, {status})
  };
  const source = await fs.readFile(path.join(root, 'site/assets/app.js'), 'utf8');
  vm.runInNewContext(source, context);
  assert.equal(await window.DS.data('challenger'), null);
  status = 503;
  vm.runInNewContext(source, context);
  await assert.rejects(window.DS.data('challenger'), /503/);
});
