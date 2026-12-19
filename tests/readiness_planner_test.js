const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const checks = ['eligibility', 'crs'].map(name => ({
  dataset: {check: name}, checked: false, listeners: {},
  addEventListener(type, fn) { this.listeners[type] = fn; }
}));
const dates = ['profile', 'language', 'eca', 'ita'].map(name => ({
  dataset: {date: name}, value: '', listeners: {},
  addEventListener(type, fn) { this.listeners[type] = fn; }
}));
const guidance = {
  profile: 'Profile expiry guidance', language: 'Language test validity guidance',
  eca: 'ECA validity guidance', ita: 'Use your IRCC account deadline'
};
const outputs = Object.fromEntries(dates.map(input => [input.dataset.date, {textContent: guidance[input.dataset.date]}]));
const workRows = [0, 1, 2].map(() => {
  const inputs = [
    {dataset: {cecWeeks: true}, value: '', listeners: {}, addEventListener(type, fn) { this.listeners[type] = fn; }},
    {dataset: {cecHours: true}, value: '', listeners: {}, addEventListener(type, fn) { this.listeners[type] = fn; }}
  ];
  return {
    inputs,
    querySelector(selector) {
      return selector === '[data-cec-weeks]' ? inputs[0] : selector === '[data-cec-hours]' ? inputs[1] : null;
    }
  };
});
const workResult = {textContent: ''};
const fundsProgram = {value: '', listeners: {}, addEventListener(type, fn) { this.listeners[type] = fn; }};
const familySize = {value: '1', listeners: {}, addEventListener(type, fn) { this.listeners[type] = fn; }};
const fundsAuthorized = {checked: false, listeners: {}, addEventListener(type, fn) { this.listeners[type] = fn; }};
const fundsJobOffer = {checked: false, listeners: {}, addEventListener(type, fn) { this.listeners[type] = fn; }};
const fundsResult = {textContent: ''};
const form = {querySelector(selector) {
  const key = selector.match(/"([^"]+)"/)?.[1];
  return outputs[key];
}};
const progress = {textContent: ''}, status = {textContent: '', className: ''};
const clear = {listeners: {}, addEventListener(type, fn) { this.listeners[type] = fn; }};
const storage = new Map([['ds_readiness_v1', JSON.stringify({
  version: 1, checks: {eligibility: true, crs: 'not-a-boolean'},
  dates: {language: '2024-02-29', eca: 'bad-date'}
})]]);
const localStorage = {
  getItem(key) { return storage.get(key) ?? null; },
  setItem(key, value) { storage.set(key, value); },
  removeItem(key) { storage.delete(key); }
};
const window = {DS: {
  $: (selector, root) => root ? root.querySelector(selector) : ({
    '#readiness-form': form, '#readiness-progress': progress,
    '#readiness-status': status, '#readiness-clear': clear,
    '#cec-work-result': workResult, '#funds-program': fundsProgram,
    '#funds-family-size': familySize, '#funds-authorized': fundsAuthorized,
    '#funds-job-offer': fundsJobOffer, '#funds-result': fundsResult
  })[selector] || null,
  $$: (selector, root) => selector === '[data-check]' ? checks :
    selector === '[data-date]' ? dates :
    selector === '[data-cec-period]' ? workRows :
    selector === '[data-cec-weeks], [data-cec-hours]' && root ? root.inputs : []
}, localStorage};

vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'), {window, Date, Intl});

(async () => {
  assert.equal(window.PAGES.readinessDateAfterYears('2024-02-29', 1), '2025-02-28');
  assert.equal(window.PAGES.readinessDateAfterYears('2026-02-29', 2), '');
  assert.equal(window.PAGES.readinessDaysUntil('2027-01-01', '2026-12-31'), 1);
  assert.equal(window.PAGES.readinessDaysUntil('not-a-date', '2026-12-31'), null);
  assert.equal(window.PAGES.cecQualifyingHours([{weeks: 52, hoursPerWeek: 40}]), 1560);
  assert.equal(window.PAGES.cecQualifyingHours([{weeks: 104, hoursPerWeek: 15}]), 1560);
  assert.equal(window.PAGES.cecQualifyingHours([{weeks: 52, hoursPerWeek: 168}]), 1560);
  assert.equal(window.PAGES.cecQualifyingHours([{weeks: 157, hoursPerWeek: 30}]), null);
  assert.equal(window.PAGES.proofFundsAmount(1), 15263);
  assert.equal(window.PAGES.proofFundsAmount(7), 40392);
  assert.equal(window.PAGES.proofFundsAmount(8), 44504);
  assert.equal(window.PAGES.proofFundsAmount(0), null);
  assert.equal(window.PAGES.proofFundsRequirement('CEC', false, false), 'not-required');
  assert.equal(window.PAGES.proofFundsRequirement('FSW', true, true), 'exception-may-apply');
  assert.equal(window.PAGES.proofFundsRequirement('FST', true, false), 'required');
  assert.equal(window.PAGES.proofFundsRequirement('', false, false), 'unknown');

  await window.PAGES.readiness();
  assert.equal(checks[0].checked, true);
  assert.equal(checks[1].checked, false);
  assert.equal(dates[1].value, '2024-02-29');
  assert.equal(dates[2].value, '');
  assert.match(outputs.language.textContent, /two-year language-result reminder/);
  assert.match(progress.textContent, /1 of 2 checklist items/);
  assert.match(workResult.textContent, /Enter one or more periods/);
  assert.match(fundsResult.textContent, /Select your Express Entry program/);

  workRows[0].inputs[0].value = '52';
  workRows[0].inputs[1].value = '40';
  workRows[0].inputs[1].listeners.input();
  assert.match(workResult.textContent, /1,560 of 1,560/);
  workRows[0].inputs[1].value = '';
  workRows[0].inputs[1].listeners.input();
  assert.match(workResult.textContent, /Enter both weeks and combined hours/);

  fundsProgram.value = 'FSW';
  familySize.value = '8';
  fundsProgram.listeners.input();
  assert.match(fundsResult.textContent, /44,504 CAD/);
  fundsAuthorized.checked = true;
  fundsJobOffer.checked = true;
  fundsJobOffer.listeners.change();
  assert.match(fundsResult.textContent, /exception may apply/i);
  fundsProgram.value = 'CEC';
  fundsProgram.listeners.change();
  assert.match(fundsResult.textContent, /do not need to show proof of funds/);
  assert.doesNotMatch(storage.get('ds_readiness_v1'), /familySize|authorized|jobOffer/);

  checks[1].checked = true;
  checks[1].listeners.change();
  const saved = JSON.parse(storage.get('ds_readiness_v1'));
  assert.equal(saved.checks.crs, true);
  assert.equal(saved.dates.language, '2024-02-29');
  assert.doesNotMatch(JSON.stringify(saved), /name|passport|application number/i);

  dates[1].value = '';
  dates[1].listeners.change();
  assert.equal(outputs.language.textContent, guidance.language);
  assert.equal(JSON.parse(storage.get('ds_readiness_v1')).dates.language, '');

  dates[2].value = '2024-01-01';
  dates[2].listeners.change();
  assert.match(outputs.eca.textContent, /five-year ECA reminder/);
  clear.listeners.click();
  assert.equal(storage.has('ds_readiness_v1'), false);
  assert.equal(checks.some(input => input.checked), false);
  assert.equal(dates.some(input => input.value), false);
  assert.equal(outputs.eca.textContent, guidance.eca);
  assert.equal(outputs.language.textContent, guidance.language);
  assert.match(status.textContent, /cleared from this browser/i);

  localStorage.setItem = () => { throw new Error('storage is full'); };
  checks[0].checked = true;
  checks[0].listeners.change();
  assert.match(status.textContent, /could not save this checklist/i);
  assert.match(status.textContent, /storage is full/);
  assert.equal(status.className, 'small alert');
  console.log('Readiness planner date and privacy behavior passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
