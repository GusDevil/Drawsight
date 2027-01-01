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

function sightlineTest() {
  const window = {};
  vm.runInNewContext(fs.readFileSync('site/assets/sightline.js', 'utf8'), {window});
  const S = window.Sightline;
  const forecasts = {types: {
    PNP: {confidence: 'medium', next: {date: '2027-01-04', rows: [{size: 500, cutoff: 690, low: 600, high: 780, p_size: 0.1}, {size: 700, cutoff: 688, low: 593, high: 783, p_size: 0.2}]}},
    CEC: {confidence: 'medium', next: {date: '2027-01-05', rows: [{size: 2000, cutoff: 557, low: 550, high: 568, p_size: 0.1}]}},
    Trades: {confidence: 'low', next: {date: null, rows: [{size: 300, cutoff: 470, low: 440, high: 500, p_size: 0.3}]}},
    FSW: {confidence: 'none', next: {rows: [{size: 1, cutoff: 500, low: 490, high: 510}]}},
    General: {confidence: 'none', next: null}
  }};
  const bands = ['601-1200', '501-600', '401-500', '0-400'];
  const pool = {latest: {asof: '2026-12-13', total: 100, bands: {'601-1200': 10, '501-600': 40, '401-500': 30, '0-400': 20}}, bands};
  const model = S.build({forecasts, pool, typeName: t => t});
  assert.deepEqual(Array.from(model.streams, s => s.type), ['CEC', 'PNP', 'Trades']);
  assert.deepEqual(Array.from(model.streams, s => s.main), [true, true, false]);
  assert.equal(model.streams[1].cutoff, 688, 'the most likely size drives the range');
  assert.deepEqual(Array.from(model.bands, b => b.label), ['0-400', '401-500', '501-600', '601-1200']);
  const cec = S.view(model, 'CEC', 509);
  assert.equal(cec.relation.kind, 'below');
  assert.equal(cec.relation.n, 41);
  // 509 lies 9/100 into 501-600 (third of four bars); 550–568 lies 50–68% into the same bar
  assert.ok(Math.abs(cec.needle - (2 + 8 / 100) / 4) < 1e-9);
  assert.ok(cec.left > cec.needle && cec.left + cec.width < 0.75);
  assert.equal(S.scoreAt(model, cec.needle), 509);
  const top = S.view(model, 'PNP', 1200);
  assert.ok(Math.abs(top.needle - (1 - 1 / 600 / 4)) < 1e-9);
  assert.equal(S.view(model, 'PNP', 0).needle, null);
  const L = {none: 'none', inside: 'in {score}', aboveOne: 'a1 {score}', aboveMany: 'a {score} {n}', belowOne: 'b1', belowMany: 'b {score} {n}'};
  assert.equal(S.sentence(L, S.view(model, 'CEC', 573).relation, 573), 'a 573 5');
  assert.equal(S.sentence(L, S.view(model, 'CEC', 569).relation, 569), 'a1 569');
  assert.equal(S.sentence(L, S.view(model, 'CEC', 509).relation, 509), 'b 509 41');
  // keyboard: arrows move 1, Page keys 10
  const listeners = {}, attrs = {};
  const el = {style: {}, dataset: {}, setAttribute: (k, v) => { attrs[k] = v; }, removeAttribute() {}, addEventListener: (k, f) => { listeners[k] = f; },
    hidden: false, value: '', textContent: '', getBoundingClientRect: () => ({left: 0, width: 400})};
  const seen = [];
  const section = {querySelector: () => el, querySelectorAll: () => []};
  S.mount({querySelector: () => section}, model, {type: 'CEC', score: 500}, Object.assign({}, L, {range: '', rangeDated: '', date: d => d}), {n0: String}, v => seen.push(v));
  const press = key => listeners.keydown({key, preventDefault() {}});
  press('ArrowRight'); press('PageUp'); press('ArrowLeft'); press('PageDown');
  assert.deepEqual(Array.from(seen), [501, 511, 510, 500]);
  assert.match(fs.readFileSync('site/index.html', 'utf8'), /<section class="sightline" id="sightline"[\s\S]*?<section class="hero/);
}

(async () => {
  sightlineTest();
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
