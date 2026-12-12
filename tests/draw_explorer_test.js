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
console.log('Draw explorer summaries passed');
