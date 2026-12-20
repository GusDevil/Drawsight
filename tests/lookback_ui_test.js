const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

async function render(week, challenger = []) {
  const elements = Object.fromEntries(['#main', '#wk', '#prev', '#next', '#wk-body',
    '#history-type', '#history-model', '#history-year', '#history-results']
    .map(id => [id, {innerHTML: '', value: '', listeners: {}, addEventListener(name, fn) { this.listeners[name] = fn; }}]));
  const window = {DS: {
    data: async name => name === 'challenger_record' ? {rounds: challenger} : {weeks: [week], logged: []}, esc: String, fmtDate: String,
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
  assert.doesNotMatch(empty['#main'].innerHTML, /full log|id="log"/i);
  assert.match(empty['#wk-body'].innerHTML, /40%/);
  assert.match(empty['#wk-body'].innerHTML, /No round recorded/);
  assert.match(empty['#wk-body'].innerHTML, /No confirmed round is recorded/);
  assert.match(empty['#history-results'].innerHTML, /No comparable saved forecasts/);
  const round = await render({monday: '2026-12-07', week_call: null, rounds: [{
    n: 1, type: 'CEC', date: '2026-12-09', size: 2000, cutoff: 510,
    models: [
      {family: 'Headline', source: 'first', made_at: '2026-12-08T10:00', size_used: '2000', conditional_scenario: false,
        forecast: 512, margin: 4, error: 2, in_range: true},
      {family: 'Other saved model', source: 'second', made_at: '2026-12-08T10:00', size_used: '1000', conditional_scenario: false,
        forecast: 530, error: 20, in_range: false}
    ], matched: []
  }]});
  assert.match(round['#wk-body'].innerHTML, /All 2 saved forecasts/);
  assert.match(round['#wk-body'].innerHTML, /±4/);
  assert.match(round['#wk-body'].innerHTML, /\+2/);
  assert.match(round['#history-results'].innerHTML, /2 saved forecasts; 1 comparable at the actual size/);
  assert.match(round['#history-results'].innerHTML, /Not comparable/);
  assert.match(round['#history-results'].innerHTML, /Average absolute miss<\/b><div class="num">2 points/);
  assert.match(round['#history-results'].innerHTML, /1 of 1/);
  round['#history-model'].value = 'second';
  round['#history-model'].listeners.change();
  assert.match(round['#history-results'].innerHTML, /1 saved forecast; 0 comparable at the actual size/);
  assert.match(round['#history-results'].innerHTML, /No comparable saved forecasts/);
  const mismatchedHeadline = await render({monday: '2026-12-07', week_call: null, rounds: [{
    n: 1, type: 'CEC', date: '2026-12-09', size: 2000, cutoff: 510, models: [], matched: [],
    ours: {forecast: 500, error: -10, size_used: '1000', conditional_scenario: false, made_at: '2026-12-08'}
  }]});
  assert.match(mismatchedHeadline['#wk-body'].innerHTML, /Not comparable/);
  assert.match(mismatchedHeadline['#wk-body'].innerHTML, /forecast for 1000 invited/);
  const conditional = await render({monday: '2026-12-07', week_call: null, rounds: [{
    n: 1, type: 'CEC', date: '2026-12-09', size: 2000, cutoff: 510, matched: [], models: [
      {family: 'Model', source: 'conditional', made_at: '2026-12-08', size_used: '2000',
        conditional_scenario: true, forecast: 510, error: 0, in_range: true}
    ]
  }]});
  assert.match(conditional['#history-results'].innerHTML, /scenario selected using later events/);
  assert.match(conditional['#history-results'].innerHTML, /No comparable saved forecasts/);
  const legacy = await render({monday: '2026-12-07', week_call: null, rounds: [{
    n: 1, type: 'CEC', date: '2026-12-09', size: 2000, cutoff: 510,
    matched: [{family: 'Headline', value: 510, made_at: '2026-12-08'}],
    models: [{family: 'Headline', source: 'old', made_at: '2026-12-08',
      size_used: '2000', forecast: 510, error: 0}]
  }]});
  assert.match(legacy['#history-results'].innerHTML, /scenario status unknown/);
  assert.match(legacy['#history-results'].innerHTML, /No comparable saved forecasts/);
  assert.doesNotMatch(legacy['#wk-body'].innerHTML, /Models from pre-round forecasts/);
  const reconstructed = await render({monday: '2026-12-07', week_call: null, rounds: [{
    n: 1, type: 'CEC', date: '2026-12-09', size: 2000, cutoff: 510, models: [],
    matched: [
      {family: 'Pool simulation', value: 512, error: 2, how: 'extended',
        conditional_scenario: false, made_at: '2026-12-08'},
      {family: 'Two-model average', value: 511, error: 1, how: 'exact',
        conditional_scenario: false, made_at: '2026-12-08'}
    ]
  }]});
  assert.match(reconstructed['#wk-body'].innerHTML, /extended to this size/);
  assert.match(reconstructed['#wk-body'].innerHTML, /inputs saved by 2026-12-08; average may be calculated after the round/);
  assert.match(reconstructed['#wk-body'].innerHTML, /not proof of prospective accuracy/);
  const legacyAverage = await render({monday: '2026-12-07', week_call: null, rounds: [{
    n: 1, type: 'CEC', date: '2026-12-09', size: 2000, cutoff: 510, models: [],
    matched: [{family: 'Two-model average', value: 511, error: 1, how: 'from the two above',
      conditional_scenario: false, made_at: '2026-12-08'}]
  }]});
  assert.match(legacyAverage['#wk-body'].innerHTML, /average of two models/);
  assert.doesNotMatch(legacyAverage['#wk-body'].innerHTML, /from the two above/);
  const scored = await render({monday: '2026-12-07', week_call: null, rounds: [{
    n: 1, type: 'CEC', date: '2026-12-09', size: 2000, cutoff: 510, models: [], matched: []
  }]}, [{round: '1', type: 'CEC', date: '2026-12-09', size: 2000, actual: 510, status: 'scored',
    challenger: 508, challenger_error: -2, challenger_low: 500, challenger_high: 515, challenger_in_range: true}]);
  assert.match(scored['#wk-body'].innerHTML, /Experimental challenger:<\/b> 508, miss -2/);
  assert.match(scored['#history-results'].innerHTML, /Experimental challenger \(research\)/);
  const interpolated = await render({monday: '2026-12-07', week_call: null, rounds: [{
    n: 1, type: 'CEC', date: '2026-12-09', size: 2000, cutoff: 510, models: [], matched: []
  }]}, [{round: '1', type: 'CEC', date: '2026-12-09', size: 2000, actual: 510, status: 'scored',
    challenger: 508, challenger_error: -2, size_basis: 'interpolated'}]);
  assert.match(interpolated['#wk-body'].innerHTML, /estimated between saved sizes/);
  assert.match(interpolated['#history-results'].innerHTML, /2000 \(interpolated\)/);
  const stale = await render({monday: '2026-12-07', week_call: null, rounds: [{
    n: 1, type: 'CEC', date: '2026-12-09', size: 2000, cutoff: 511, models: [], matched: []
  }]}, [{round: '1', type: 'CEC', date: '2026-12-09', size: 2000, actual: 510, status: 'scored',
    challenger: 508, challenger_error: -2}]);
  assert.doesNotMatch(stale['#wk-body'].innerHTML, /Experimental challenger:<\/b>/);
  assert.match(stale['#history-results'].innerHTML, /No comparable saved forecasts/);
  console.log('Completed-week archive rendering passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
