const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

async function render(week) {
  const elements = Object.fromEntries(['#main', '#wk', '#prev', '#next', '#wk-body', '#log',
    '#history-type', '#history-model', '#history-year', '#history-results']
    .map(id => [id, {innerHTML: '', value: '', listeners: {}, addEventListener(name, fn) { this.listeners[name] = fn; }}]));
  const window = {DS: {
    data: async () => ({weeks: [week], logged: []}), esc: String, fmtDate: String,
    fmtRange: (a, b) => `${a}–${b}`, addDays: d => d, pct: p => `${Math.round(p * 100)}%`,
    n0: String, n1: String, typeName: String, adSlot: () => '', simNote: () => '',
    D: d => new Date(d), $: id => elements[id], $$: () => []
  }};
  vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'),
    {window, URLSearchParams, location: {search: ''}, history: {replaceState() {}}});
  await window.PAGES.lookback();
  return elements;
}

(async () => {
  const empty = await render({monday: '2026-12-14', rounds: [],
    week_call: {made_at: '2026-12-13T21:00', probs: {CEC: 0.4}}});
  assert.match(empty['#wk-body'].innerHTML, /40%/);
  assert.match(empty['#wk-body'].innerHTML, /No round recorded/);
  assert.match(empty['#wk-body'].innerHTML, /No confirmed round is recorded/);
  assert.match(empty['#history-results'].innerHTML, /No comparable saved forecasts/);
  const round = await render({monday: '2026-12-07', week_call: null, rounds: [{
    n: 1, type: 'CEC', date: '2026-12-09', size: 2000, cutoff: 510,
    models: [
      {family: 'Headline', source: 'first', made_at: '2026-12-08T10:00', size_used: '2000',
        forecast: 512, margin: 4, error: 2, in_range: true},
      {family: 'Other saved model', source: 'second', made_at: '2026-12-08T10:00', size_used: '1000',
        forecast: 530, error: 20, in_range: false}
    ], matched: []
  }]});
  assert.match(round['#wk-body'].innerHTML, /All 2 saved forecasts/);
  assert.match(round['#wk-body'].innerHTML, /±4/);
  assert.match(round['#wk-body'].innerHTML, /\+2/);
  assert.match(round['#history-results'].innerHTML, /2 saved forecasts; 1 at the actual size/);
  assert.match(round['#history-results'].innerHTML, /Average absolute miss<\/b><div class="num">2 points/);
  assert.match(round['#history-results'].innerHTML, /1 of 1/);
  round['#history-model'].value = 'second';
  round['#history-model'].listeners.change();
  assert.match(round['#history-results'].innerHTML, /1 saved forecast; 0 at the actual size/);
  assert.match(round['#history-results'].innerHTML, /No comparable saved forecasts/);
  console.log('Completed-week archive rendering passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
