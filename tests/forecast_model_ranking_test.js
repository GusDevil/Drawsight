const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const window = {DS: {n0: String, n1: n => Number(n).toFixed(1), esc: String}};
vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'), {window});
const rank = window.PAGES.rankedForecastModels;
const models = [
  {family: 'Model A', source: 'a', value: 500, margin: 8},
  {family: 'Model B', source: 'b', value: 502, margin: 6},
  {family: 'Experimental equal-weight blend', source: 'blend', value: 501, margin: null}
];
const forecast = {date: '2027-01-01', models_size: 2000, rows: [{size: 2000, cutoff: 500}], models};
const scorecard = {live: [], models_by_round: {}};
for (let n = 1; n <= 3; n++) {
  const date = `2026-12-0${n + 1}`;
  scorecard.live.push({round: n, type: 'CEC', date, size: 2000, actual: 500});
  scorecard.models_by_round[n] = [
    {source: 'a', made_at: '2026-12-01', size_used: '2000', error: n + 4, conditional_scenario: false},
    {source: 'b', made_at: '2026-12-01', size_used: 'any', error: n, conditional_scenario: false}
  ];
}
let ranked = rank(forecast, 'CEC', {scorecard});
assert.deepEqual(Array.from(ranked, m => m.family), ['Model B', 'Model A', 'Experimental equal-weight blend']);
assert.equal(ranked[0].live_n, 3);
assert.equal(ranked[0].live_mae, 2);
assert.equal(ranked[2].live_mae, undefined);
assert.equal(models[0].live_mae, undefined);

for (const invalid of [
  {made_at: '2026-12-04T10:00'},
  {size_used: '1000'},
  {baseline: true},
  {conditional_scenario: true},
  {conditional_scenario: null}
]) {
  const altered = structuredClone(scorecard);
  Object.assign(altered.models_by_round[3][1], invalid);
  ranked = rank(forecast, 'CEC', {scorecard: altered});
  assert.ok(ranked.every(m => m.live_mae == null));
}

const fc = {generated_at_utc: '2026-12-13T10:00:00Z', types: {CEC: {next: forecast}}};
const challenger = {schema_version: 1, site_generated_at: fc.generated_at_utc,
  categories: {CEC: [{size: 2000, cutoff: 503, low: 490, high: 516}]}};
ranked = rank(forecast, 'CEC', {scorecard, forecasts: fc, challenger});
assert.equal(ranked.at(-1).family, 'Experimental challenger');
assert.equal(ranked.at(-1).live_mae, undefined);
const challengerRecord = {rounds: scorecard.live.map(r => ({...r, status: 'scored',
  generated_at: '2026-12-01T10:00:00Z', challenger_error: 0.5}))};
ranked = rank(forecast, 'CEC', {scorecard, forecasts: fc, challenger, challengerRecord});
assert.equal(ranked[0].family, 'Experimental challenger');
assert.equal(ranked[0].live_n, 3);
challengerRecord.rounds[0].size = 1000;
ranked = rank(forecast, 'CEC', {scorecard, forecasts: fc, challenger, challengerRecord});
assert.equal(ranked.at(-1).family, 'Experimental challenger');
assert.doesNotMatch(window.PAGES.modelTable(forecast, 'CEC', {scorecard, forecasts: fc, challenger}), /undefined/);
assert.match(window.PAGES.modelTable(forecast, 'CEC', {scorecard, forecasts: fc, challenger}), /not available/);
assert.equal(rank(forecast, 'CEC', {forecasts: fc, challenger: {...challenger, site_generated_at: 'old'}}).length, 3);
assert.equal(rank({...forecast, date: '2027-01-08'}, 'CEC', {forecasts: fc, challenger}).length, 3);
const otherSize = {...challenger, categories: {CEC: [null, {size: 3000, cutoff: 499}]}};
assert.match(window.PAGES.modelTable(forecast, 'CEC', {forecasts: fc, challenger: otherSize}), /Not available at this invitation size/);
assert.doesNotMatch(window.PAGES.modelTable(forecast, 'CEC', {forecasts: fc, challenger: otherSize}), /Experimental challenger.*>0\.0</);
assert.doesNotThrow(() => rank(forecast, 'CEC', {scorecard: {live: [null, scorecard.live[0]], models_by_round: {1: {}}}}));
assert.equal(rank({models: {}}, 'CEC', {}).length, 0);
console.log('Live model ranking and challenger matching passed');

// S1.7: model jargon lives only inside a closed "Inspect the math" drawer that links how.html
{
  const html = window.PAGES.modelTable(forecast, 'CEC', {scorecard, forecasts: fc, challenger});
  assert.match(html, /^<details class="inspect-math"><summary>Inspect the math<\/summary>/);
  assert.doesNotMatch(html.slice(0, html.indexOf('>') + 1), /\bopen\b/);
  assert.match(html, /href="how\.html"/);
  assert.ok(html.endsWith('</details>'));
  const outside = html.replace(/<details[\s\S]*<\/details>/, '');
  assert.doesNotMatch(outside, /challenger|equation model|×1\.6|margin/i);
}

require('./forecast_drawer_test.js');
