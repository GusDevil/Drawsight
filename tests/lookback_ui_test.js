const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

async function render(week) {
  const elements = Object.fromEntries(['#main', '#wk', '#prev', '#next', '#wk-body', '#log']
    .map(id => [id, {addEventListener() {}}]));
  const window = {DS: {
    data: async () => ({weeks: [week], logged: []}), esc: String, fmtDate: String,
    fmtRange: (a, b) => `${a}–${b}`, addDays: d => d, pct: p => `${Math.round(p * 100)}%`,
    n0: String, n1: String, typeName: String, adSlot: () => '', simNote: () => '',
    D: d => new Date(d), $: id => elements[id], $$: () => []
  }};
  vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'),
    {window, URLSearchParams, location: {search: ''}, history: {replaceState() {}}});
  await window.PAGES.lookback();
  return elements['#wk-body'].innerHTML;
}

(async () => {
  const empty = await render({monday: '2026-12-14', rounds: [],
    week_call: {made_at: '2026-12-13T21:00', probs: {CEC: 0.4}}});
  assert.match(empty, /40%/);
  assert.match(empty, /No round recorded/);
  assert.match(empty, /No confirmed round is recorded/);
  const round = await render({monday: '2026-12-07', week_call: null, rounds: [{
    n: 1, type: 'CEC', date: '2026-12-09', size: 2000, cutoff: 510,
    models: [{family: 'Headline', made_at: '2026-12-08T10:00', size_used: '2000',
      forecast: 512, margin: 4, error: 2}], matched: []
  }]});
  assert.match(round, /All 1 saved forecasts/);
  assert.match(round, /±4/);
  assert.match(round, /\+2/);
  console.log('Completed-week archive rendering passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
