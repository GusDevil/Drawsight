const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

async function render(now, nextWeek, happened = [{n: 1, date: '2026-12-09', type: 'CEC', size: 2000, cutoff: 510}], thisWeek = {}) {
  class Clock extends Date {
    constructor(...args) { super(...(args.length ? args : [now])); }
  }
  const main = {innerHTML: ''};
  const week = {
    today: '2026-12-11', made_at: '2026-12-11T22:00', note: 'Forecast',
    this_week: {monday: '2026-12-07', friday: '2026-12-11', in_progress: true,
      expected: [], happened, ...thisWeek},
    next_week: nextWeek
  };
  const addDays = (d, n) => {
    const date = new Date(d + 'T00:00:00Z');
    date.setUTCDate(date.getUTCDate() + n);
    return date.toISOString().slice(0, 10);
  };
  const data = async name => ({week, forecasts: {}, rounds: [], scorecard: null, challenger_record: null})[name];
  const window = {DS: {data, store: {get: () => null}, esc: String, fmtDate: String,
    fmtRange: (a, b) => `${a}–${b}`, addDays, pct: String, n0: String, n1: String,
    typeName: String, confLabel: String, explainType: () => '', adSlot: () => '', simNote: () => '', D: d => new Date(d + 'T00:00:00Z'),
    DAYS: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'], $: selector => selector === '#main' ? main : null, $$: () => []}};
  vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'), {window, Date: Clock, Intl});
  await window.PAGES.home();
  return main.innerHTML;
}

(async () => {
  const next = {monday: '2026-12-21', friday: '2026-12-25', call_made_at: '2026-12-10',
    expected: [{type: 'CEC', p_now: 0.3, confidence: 'low'}]};
  const friday = await render('2026-12-12T04:59:00Z', next);
  assert.ok(friday.indexOf('Express Entry rounds this week') < friday.indexOf('Next expected draw week:'));
  assert.match(friday, /<h1>Express Entry draws, forecasts and your CRS score<\/h1>/);
  for (const id of ['forecast-overview', 'hero-score', 'draw-week', 'last-results', 'next-week', 'data-h']) {
    assert.match(friday, new RegExp(`href="#${id}"`));
    assert.match(friday, new RegExp(`id="${id}"`));
  }
  const saturday = await render('2026-12-12T05:01:00Z', next);
  assert.ok(saturday.indexOf('Next expected draw week:') < saturday.indexOf('Previous forecast week:'));
  assert.doesNotMatch(saturday, /Still possible this week/);
  assert.match(saturday, /chance in this expected week/);
  assert.match(saturday, /view has not yet been updated today/i);
  const unavailable = await render('2026-12-26T17:00:00Z', next);
  assert.match(unavailable, /An upcoming week forecast is not currently available/);
  assert.doesNotMatch(unavailable, /Next expected draw week: 2026-12-21/);
  assert.doesNotMatch(unavailable, /href="#next-week"/);
  const noResults = await render('2026-12-12T04:59:00Z', next, []);
  assert.doesNotMatch(noResults, /href="#last-results"/);
  const staleCurrent = await render('2026-12-21T17:00:00Z', next);
  assert.match(staleCurrent, /<h2>Expected draw week: 2026-12-21/);
  assert.match(staleCurrent, /view has not yet been updated today/i);
  const between = await render('2026-12-15T17:00:00Z', next, [], {monday: '2026-12-14', friday: '2026-12-18', grid_week: false,
    between: {since: '2025-01-06', weeks: 50, with_rounds: 3}});
  assert.match(between, /<h2>This week<\/h2>/);
  assert.match(between, /not one of the expected draw weeks, so no chances were saved for it\. Since 2025-01-06, 3 of 50 such in-between weeks/);
  assert.doesNotMatch(between, /No more rounds expected this week/);
  console.log('Home draw-week rollover passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
