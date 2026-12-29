const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const window = {DS: {}};
vm.runInNewContext(fs.readFileSync('site/assets/explore.js', 'utf8'), {window});
const summarize = window.PAGES.summarizeDraws;
const rounds = [
  {n: 1, date: '2025-01-02', type: 'CEC', cutoff: 500, size: 100},
  {n: 2, date: '2026-03-01', type: 'CEC', cutoff: 520, size: 200},
  {n: 3, date: '2026-03-01', type: 'CEC', cutoff: 530, size: 300},
  {n: 4, date: '2026-03-02', type: 'PNP', cutoff: 700, size: 50}
];
const filtered = summarize(rounds, 'CEC', '2026');
assert.equal(filtered.rounds.length, 2);
assert.equal(filtered.average, 525);
assert.equal(filtered.invitations, 500);
assert.equal(filtered.latest.n, 3);
assert.equal(summarize(rounds, 'CEC', '').rounds.length, 3);
assert.equal(summarize(rounds, 'PNP', '2025').average, null);
assert.equal(summarize([{n: 5, date: '2026-01-01', type: 'CEC', cutoff: null, size: null}], 'CEC', '').invitations, null);
assert.equal(rounds[0].n, 1);

(async () => {
  const elements = Object.fromEntries(['#main', '#draw-type', '#compare-type', '#draw-year', '#draw-count', '#draw-results']
    .map(id => [id, {innerHTML: '', textContent: '', value: '', addEventListener() {}}]));
  const uiWindow = {DS: {
    data: async () => rounds, esc: String, fmtDate: String, n0: String, n1: String,
    typeName: String, $: id => elements[id],
    lineChart: series => `LINE:${series.map(x => x.points.length).join(',')}`, barsChart: items => `BARS:${items.map(i => i.text).join('|')}`
  }};
  const location = {search: '?type=PNP'};
  vm.runInNewContext(fs.readFileSync('site/assets/explore.js', 'utf8'), {window: uiWindow, URLSearchParams, location});
  await uiWindow.PAGES.explore();
  assert.equal(elements['#draw-type'].value, 'PNP');
  assert.match(elements['#draw-results'].innerHTML, /700/);
  // monthly invitations: every month kept, empty months say so; the chart only appears with 2+ scored rounds
  const monthly = uiWindow.PAGES.monthlyInvitations;
  const months = monthly(rounds, 'CEC', '');
  assert.equal(months.length, 12);
  assert.equal(months[11].month, '2026-03');
  assert.deepEqual({...months[11]}, {month: '2026-03', rounds: 2, invitations: 500});
  assert.deepEqual({...months[0]}, {month: '2025-04', rounds: 0, invitations: 0});
  assert.equal(monthly(rounds, 'CEC', '2025').length, 12);
  assert.equal(monthly(rounds, 'CEC', '2026').length, 3);
  assert.equal(monthly([{n: 1, date: '2026-01-05', type: 'CEC', size: null, cutoff: null}], 'CEC', '')[11].invitations, null);
  assert.match(elements['#draw-results'].innerHTML, /BARS:[^<]*50/);
  assert.match(elements['#draw-results'].innerHTML, /No round/);
  location.search = '?type=invalid';
  await uiWindow.PAGES.explore();
  assert.equal(elements['#draw-type'].value, 'CEC');

  const container = {innerHTML: ''};
  const recentRounds = [
    ...Array.from({length: 6}, (_, i) => ({n: i + 1, date: `2026-01-0${i + 1}`, type: 'CEC', size: 100, cutoff: 500, privateField: 'SECRET'})),
    {n: 7, date: '2026-02-01', type: 'PNP', size: 200, cutoff: 700},
    {n: 8, date: '2026-01-06', type: 'CEC', size: null, cutoff: null},
    {n: 9, date: '2026-02-02', type: 'STEM', size: 300, cutoff: 510},
    {n: 10, date: '2026-02-03', type: 'Trades', size: 400, cutoff: 520}
  ];
  let response = recentRounds;
  const categoryWindow = {DS: {
    data: async () => response, esc: String, fmtDate: String, n0: String, $: () => container
  }};
  const document = {body: {dataset: {category: 'CEC'}}};
  vm.runInNewContext(fs.readFileSync('site/assets/category.js', 'utf8'), {window: categoryWindow, document});
  await categoryWindow.PAGES.category();
  assert.match(container.innerHTML, /#6/);
  assert.ok(container.innerHTML.indexOf('#8') < container.innerHTML.indexOf('#6'));
  assert.ok(container.innerHTML.indexOf('#6') < container.innerHTML.indexOf('#5'));
  assert.match(container.innerHTML, /—/);
  assert.doesNotMatch(container.innerHTML, /#1<\/td>|#7<\/td>|SECRET/);
  for (const [type, number] of [['STEM', 9], ['Trades', 10]]) {
    document.body.dataset.category = type;
    await categoryWindow.PAGES.category();
    assert.match(container.innerHTML, new RegExp(`#${number}<\\/td>`));
  }
  document.body.dataset.category = 'French';
  await categoryWindow.PAGES.category();
  assert.match(container.innerHTML, /No confirmed draws/);
  document.body.dataset.category = 'invalid';
  await assert.rejects(categoryWindow.PAGES.category(), /Unknown draw category/);
  document.body.dataset.category = 'CEC';
  response = {};
  await assert.rejects(categoryWindow.PAGES.category(), /Invalid rounds data/);
  categoryWindow.DS.data = async () => { throw new Error('offline'); };
  const failingWindow = {DS: categoryWindow.DS};
  vm.runInNewContext(fs.readFileSync('site/assets/category.js', 'utf8'), {window: failingWindow, document});
  await assert.rejects(failingWindow.PAGES.category(), /offline/);
  // live calls on the record page: misses shown as they happened, other-size calls marked not comparable
  const pw = {DS: {esc: x => String(x), n0: v => String(Math.round(v)), n1: v => (+v).toFixed(1), fmtDate: String, typeName: String}};
  vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'), {window: pw});
  const live = [
    {round: 1, date: '2026-11-01', type: 'CEC', size: 1000, actual: 520, forecast: 510, low: 500, high: 515, size_used: '1000'},
    {round: 2, date: '2026-11-02', type: 'PNP', size: 800, actual: 700, forecast: 705, low: 690, high: 720, size_used: '800'},
    {round: 3, date: '2026-11-03', type: 'French', size: 6000, actual: 401, forecast: 410, low: 398, high: 421, size_used: '5000'},
    {round: 4, date: '2026-11-04', type: 'PNP', size: 900, actual: 690, forecast: null}
  ];
  const callsHtml = pw.PAGES.liveCallsChart(live, r => Number(r.size_used) === r.size);
  assert.match(callsHtml, /outside our range by 5\.0/);
  assert.match(callsHtml, /#2 PNP[\s\S]*inside our range/);
  assert.match(callsHtml, /#3 French[\s\S]*not comparable/);
  assert.doesNotMatch(callsHtml, /#4 /);
  assert.equal((callsHtml.match(/role="img"/g) || []).length, 3);
  assert.equal(pw.PAGES.liveCallsChart([], () => true), '');
  console.log('Draw explorer and category guides passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
