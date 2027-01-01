const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const C = require('../site/assets/crs.js');
const B = require('../site/assets/boosters.js');
const on = '2026-12-09';
const english = clb => ({lang: 'en', clb: [clb, clb, clb, clb]});
const french = clb => ({lang: 'fr', clb: [clb, clb, clb, clb]});
const single = {spouse: 'none', age: 29, edu: 'bach', lang1: english(9)};
// The first ten worked CRS cases, with hand-calculated differences. In order:
// French, weakest skill, Canadian year, foreign year, nomination, spouse language.
const cases = [
  ['A', {spouse: 'none', dob: '1998-06-01', edu: 'bach', lang1: english(9), cdnWork: {start: '2025-02-15'}, frnYears: 3}, [62, 3, 25, 0, 600]],
  ['masters', {...single, edu: 'mast', frnYears: 3}, [62, 3, 40, 0, 600]],
  ['married', {...single, spouse: 'accompanying', age: 30, lang1: english(8), cdnWork: {years: 1}, sp: {edu: 'bach', lang: english(7)}}, [62, 7, 23, 26, 600, 8]],
  ['work route', {...single, cdnWork: {years: 1}, highWage: 70, offerLevel: 70}, [62, 3, 25, 38, 600]],
  ['offer route', {...single, frnYears: 3, highWage: 70, offerLevel: 70}, [62, 3, 23, 0, 600]],
  ['married LMI cap', {...single, spouse: 'accompanying', cdnWork: {years: 5}, highWage: 70, sp: {edu: 'sec'}}, [62, 3, 0, 50, 600, 20]],
  ['French second', {...single, lang2: french(7)}, [0, 3, 53, 25, 550]],
  ['French first', {...single, lang1: french(7)}, [0, 6, 53, 13, 575]],
  ['single second-language cap', {...single, lang2: french(10)}, [0, 3, 53, 25, 550]],
  ['married second-language cap', {...single, spouse: 'accompanying', lang2: french(10), sp: {}}, [0, 3, 48, 25, 550, 20]]
];
for (const [name, profile, gains] of cases) {
  const original = JSON.stringify(profile);
  const result = B.evaluate(profile, on);
  assert.deepEqual(result.scenarios.map(x => x.gain), gains, name);
  for (const row of result.scenarios) assert.equal(row.total, C.score(profile, on).total + row.gain, name + ' ' + row.id);
  assert.equal(JSON.stringify(profile), original, name + ' does not mutate profile');
}
const gain = (p, id) => B.evaluate(p, on).scenarios.find(x => x.id === id).gain;
assert.equal(gain({...single, lang1: english(4)}, 'french'), 37, '25 bonus plus 12 second-language points');
assert.equal(gain({...single, lang1: english(5)}, 'french'), 62, 'English CLB 5 unlocks 50 bonus');
assert.equal(gain({...single, lang1: {lang: 'en', clb: [5, 5, 4, 5]}}, 'french'), 37, 'all English abilities must reach CLB 5');
assert.equal(gain({...single, lang2: {lang: 'fr', clb: [10, 6, 10, 10]}}, 'french'), 52, 'preserve stronger French abilities: +2 second-language and +50 bonus');
assert.equal(gain({...single, spouse: 'accompanying', lang2: {lang: 'fr', clb: [10, 8, 10, 10]}}, 'french'), 0, 'do not lower existing French; spouse second-language cap');
assert.equal(gain({...single, lang1: english(10)}, 'language'), 0, 'CLB 10 to 11 earns no more');
assert.equal(gain({...single, lang1: english(12)}, 'language'), 0, 'maximum test band');
assert.equal(gain({...single, lang1: {lang: 'en', clb: [9, 9, 8, 9]}, frnYears: 3}, 'language'), 45, '8 language + 12 education + 25 foreign transferability');
assert.match(B.evaluate({...single, lang1: {lang: 'en', clb: [9, 9, 8, 9]}}, on).scenarios[1].label, /Writing/);
assert.equal(gain({...single, cdnWork: {years: 5}, frnYears: 3, coq: true, highWage: 70}, 'canadian'), 0, 'work and transferability caps');
assert.equal(gain({...single, cdnWork: {years: 2}, frnYears: 2}, 'foreign'), 0, 'foreign transferability already capped');
assert.equal(gain({...single, frnYears: 2}, 'foreign'), 25, 'third foreign year changes band');
assert.equal(gain({...single, frnYears: 3}, 'foreign'), 0, 'fourth foreign year does not change band');
assert.equal(gain({...single, pnp: true, sibling: true, lang2: french(7)}, 'nomination'), 0, 'nomination given once');
assert.equal(gain({...single, sibling: true, cdnEdu: '3yr', lang2: french(7)}, 'nomination'), 505, 'additional points capped at 600');
assert.equal(gain({...single, spouse: 'accompanying', sp: {lang: english(10)}}, 'spouse'), 0, 'spouse language cap');
assert.ok(!B.evaluate({...single, spouse: 'not-accompanying'}, on).scenarios.some(x => x.id === 'spouse'));
assert.ok(!B.evaluate({edu: 'bach'}, on).scenarios.some(x => x.id === 'language'), 'no test to retake in incomplete profile');
assert.equal(B.evaluate({edu: 'bach'}, on).birthday, null);

for (const [age, next, without, withSp] of [[17, 18, 99, 90], [18, 19, 6, 5], [19, 20, 5, 5], [28, 29, 0, 0], [29, 30, -5, -5], [39, 40, -5, -5], [40, 41, -11, -10], [44, 45, -6, -5], [45, 46, 0, 0]]) {
  for (const [spouse, delta] of [['none', without], ['accompanying', withSp]]) {
    const p = {...single, age, spouse};
    const b = B.evaluate(p, on).birthday;
    assert.equal(b.age, next);
    assert.equal(b.gain, delta, `${age}→${next}, ${spouse}`);
    assert.equal(b.total, C.score({...p, age: next}, on).total);
  }
}
const dobProfile = {...single, dob: '1986-12-09', cdnWork: {start: '2025-12-10'}};
assert.equal(B.evaluate(dobProfile, on).birthday.date, '2027-12-09', 'today is birthday: show next year');
assert.equal(B.evaluate(dobProfile, '2026-12-08').birthday.date, '2026-12-09', 'tomorrow is birthday');
assert.equal(B.evaluate(dobProfile, on).birthday.gain, -11, 'birthday does not accumulate another Canadian year');
const leap = {...single, dob: '1988-02-29'};
assert.equal(B.evaluate(leap, '2026-02-28').birthday.date, '2026-03-01', 'leap birthday follows CRS calendar rollover');
assert.equal(B.evaluate(leap, '2026-03-01').birthday.date, '2027-03-01');
assert.equal(B.evaluate({...single, dob: '2028-01-01'}, on).birthday, null, 'future birth date');
assert.equal(B.evaluate({...single, asOf: on}).base, B.evaluate(single, on).base);

const html = B.render({...single, asOf: on, pnp: true, lang1: english(10)}, {esc: s => String(s), fmtDate: s => s});
assert.match(html, /What could change my score/);
assert.match(html, /<b>\+0<\/b>/);
assert.match(html, /Your score on your next birthday/);
assert.match(html, /tabindex="0"/);
assert.match(html, /aria-labelledby="boosters-heading"/);
const browser = {CRS: C, DS_T: (s, v) => 'translated:' + (v ? s.replace(/\{(\w+)\}/g, (_, k) => v[k]) : s)};
vm.runInNewContext(fs.readFileSync('site/assets/boosters.js', 'utf8'), {window: browser});
assert.match(browser.BOOSTERS.render(single, {esc: s => s, fmtDate: s => s}), /translated:What could change my score/);
const calculator = fs.readFileSync('site/calculator.html', 'utf8');
assert.ok(calculator.indexOf('assets/crs.js') < calculator.indexOf('assets/boosters.js'));
assert.ok(calculator.indexOf('assets/boosters.js') < calculator.indexOf('assets/calc.js'));
assert.match(fs.readFileSync('site/index.html', 'utf8'), /href="calculator.html">See what could raise your score/);
assert.match(fs.readFileSync('site/privacy.html', 'utf8'), /drawsight_profile_v1/);
assert.doesNotMatch(fs.readFileSync('site/assets/boosters.js', 'utf8'), /\b(?:fetch|XMLHttpRequest|sendBeacon)\s*\(/);
function storageContext(values, failWrites = false) {
  const ctx = {document: {addEventListener() {}}, localStorage: {
    getItem: key => values[key] ?? null,
    setItem: (key, value) => { if (failWrites) throw new Error('storage full'); values[key] = value; },
    removeItem: key => { delete values[key]; }
  }};
  ctx.window = ctx;
  vm.runInNewContext(fs.readFileSync('site/assets/app.js', 'utf8'), ctx);
  return ctx.DS.store;
}
const saved = {ds_profile: JSON.stringify(single)};
const store = storageContext(saved);
assert.equal(JSON.stringify(store.get('profile', null)), JSON.stringify(single), 'legacy profile loaded');
assert.equal(saved.drawsight_profile_v1, JSON.stringify(single), 'legacy profile migrated');
assert.ok(!('ds_profile' in saved));
store.set('profile', {...single, pnp: true});
assert.equal(JSON.parse(saved.drawsight_profile_v1).pnp, true);
assert.ok(!('ds_profile' in saved), 'profile not duplicated under legacy key');
store.set('score', {total: 469});
assert.equal(JSON.parse(saved.ds_score).total, 469, 'shared score key unchanged');
const full = {ds_profile: JSON.stringify(single)};
assert.equal(JSON.stringify(storageContext(full, true).get('profile', null)), JSON.stringify(single), 'quota failure retains readable legacy profile');
assert.ok('ds_profile' in full, 'failed migration does not delete old profile');
assert.equal(storageContext({drawsight_profile_v1: 'broken'}).get('profile', null), null, 'invalid saved JSON does not crash');

async function calculatorFirstYear() {
  const values = {asof: on, dob: '1997-01-01', spouse: 'none', edu: 'bach', noc: '11111',
    cdnStart: '2026-06-01', hours: '30', moCdn: '6', 'l1-test': 'clb',
    'l1-0': '9', 'l1-1': '9', 'l1-2': '9', 'l1-3': '9'};
  const elements = {};
  const element = id => elements[id] || (elements[id] = {
    value: values[id] || '', addEventListener() {}, innerHTML: '', textContent: ''
  });
  let profile, redraw;
  const data = {
    highwage_2026: {nocs: [{code: '11111', name: 'Example', level: 70}], levels: {'70': 'high'}},
    categories_2026: {categories: []}, forecasts: {}, noc_2021: {nocs: []}
  };
  const win = {CRS: C, BOOSTERS: {render: p => { profile = p; return ''; }}, DS: {
    $: selector => element(selector.slice(1)), data: async name => data[name],
    store: {get: () => null, set() {}}, esc: String, fmtDate: s => s,
    D: s => new Date(s), adSlot: () => '', wireTabs: (el, attr, tab, draw) => { redraw = draw; draw(tab); }
  }};
  vm.runInNewContext(fs.readFileSync('site/assets/calc.js', 'utf8'),
    {window: win, document: {getElementById: element}, URLSearchParams, location: {search: ''}});
  await win.PAGES.calculator();
  assert.equal(profile.highWage, 70, 'calculator preserves the occupation level before the first year');
  assert.equal(C.score(profile, on).sections[0].lines[4].detail.highWage, 0, 'current score excludes high-wage points');
  assert.equal(gain(profile, 'canadian'), 123, 'first Canadian year includes 70 high-wage points');
  element('noc').value = '22222';
  redraw('score');
  assert.equal(profile.highWage, 0, 'unlisted occupations do not get high-wage points');
  assert.equal(gain(profile, 'canadian'), 53, 'unlisted occupation adds only work and transferability points');
}
calculatorFirstYear().then(() => {
  console.log('Score boosters: ten worked profiles, caps, birthday edges, localized accessible rendering passed');
}).catch(error => { console.error(error); process.exitCode = 1; });
