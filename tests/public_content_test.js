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
  const css = fs.readFileSync('site/assets/style.css', 'utf8');
  const colour = name => {
    const match = css.match(new RegExp(`--${name}:\\s*(#[0-9a-f]{6})`, 'i'));
    assert.ok(match, `missing ${name} colour`);
    return match[1];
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
  assert.doesNotMatch(main.innerHTML, /learning loop|changelog|machine/i);
  await window.PAGES.changelog();
  assert.match(main.innerHTML, /past results/i);
  assert.doesNotMatch(main.innerHTML, /changelog|machine/i);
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
  console.log('Customer-facing explanations passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
