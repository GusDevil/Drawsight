const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

(async () => {
  const main = {innerHTML: ''};
  const window = {DS: {$: () => main}};
  vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'), {window});
  await window.PAGES.how();
  assert.match(main.innerHTML, /fictional candidate profiles/i);
  assert.match(main.innerHTML, /not IRCC records/i);
  assert.match(main.innerHTML, /not guarantees/i);
  assert.match(main.innerHTML, /past-week explorer/i);
  assert.doesNotMatch(main.innerHTML, /learning loop|changelog|machine/i);
  await window.PAGES.changelog();
  assert.match(main.innerHTML, /past results/i);
  assert.doesNotMatch(main.innerHTML, /changelog|machine/i);
  assert.doesNotMatch(fs.readFileSync('site/assets/app.js', 'utf8'), /href="changelog\.html"/);
  console.log('Customer-facing explanations passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
