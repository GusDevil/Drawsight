const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const source = fs.readFileSync('site/assets/pages.js', 'utf8');
const time = '2026-12-12T23:00:30+00:00';
const forecast = {
  generated_at_utc: time,
  types: {CEC: {name: 'CEC', confidence: 'low', method: 'Test',
    next: {rows: [{size: 2000, cutoff: 510, low: 500, high: 520}]}}}
};
const challenger = {
  schema_version: 1, generated_at: '2026-12-12T23:01:00+00:00', site_generated_at: time,
  categories: {CEC: [{size: 2000, cutoff: 512, low: 502, high: 522}]}
};

async function render(shadow) {
  const elements = {'#main': {}, '#forecast-tabs': {}, '#fc-body': {}};
  const DS = {
    data: async name => {
      if (name === 'forecasts') return forecast;
      if (shadow === null) throw new Error('unavailable');
      return shadow;
    },
    store: {get: () => null}, esc: String, fmtDate: String, n0: String, n1: String,
    ruler: () => '', adSlot: () => '', typeName: String, confLabel: String,
    $: selector => elements[selector], $$: () => [],
    wireTabs: (tabs, attr, initial, draw) => draw(initial)
  };
  const window = {DS};
  vm.runInNewContext(source, {
    window, URLSearchParams, location: {search: '?type=CEC'}, history: {replaceState() {}}
  });
  await window.PAGES.forecasts();
  return elements['#fc-body'].innerHTML;
}

(async () => {
  assert.match(await render(challenger), /experimental alternative is <b>512<\/b>/);
  assert.match(await render({...challenger, site_generated_at: 'old'}), /No matching current challenger/);
  assert.match(await render({...challenger, categories: {CEC: [{...challenger.categories.CEC[0], size: 1000}]}}),
    /No matching current challenger/);
  assert.match(await render(null), /No matching current challenger/);
  console.log('Experimental challenger matching passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
