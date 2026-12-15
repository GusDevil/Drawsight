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
    typeName: String, $: id => elements[id]
  }};
  const location = {search: '?type=PNP'};
  vm.runInNewContext(fs.readFileSync('site/assets/explore.js', 'utf8'), {window: uiWindow, URLSearchParams, location});
  await uiWindow.PAGES.explore();
  assert.equal(elements['#draw-type'].value, 'PNP');
  assert.match(elements['#draw-results'].innerHTML, /700/);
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
  console.log('Draw explorer and category guides passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
