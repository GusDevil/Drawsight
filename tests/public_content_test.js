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
  console.log('Customer-facing explanations passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
