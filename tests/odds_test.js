const assert = require('assert');
const O = require('../site/assets/odds.js');
const rounds = (type, n, hits) => Array.from({length: n}, (_, i) => ({type, in_range: i < hits}));
const card = live => ({live});

// Gate: 8 rounds at 70% passes (6/8 = 75%); 7 rounds fails; 69% fails; unscored rounds are ignored.
assert.strictEqual(O.gate(card(rounds('A', 8, 6))).A.pass, true);
assert.strictEqual(O.gate(card(rounds('A', 7, 7))).A.pass, false);
assert.strictEqual(O.gate(card(rounds('A', 13, 9))).A.pass, false);   // 69.2%
assert.strictEqual(O.gate(card(rounds('A', 10, 7))).A.pass, true);    // exactly 70%
assert.strictEqual(O.gate(card([...rounds('A', 7, 7), {type: 'A', in_range: null}, {type: 'A'}])).A.pass, false);
assert.deepStrictEqual(O.gate(null), {});
// Streams are discovered from the data, not named in code.
const g = O.gate(card([...rounds('Zed', 9, 9), ...rounds('Yak', 9, 3)]));
assert.ok(g.Zed.pass && !g.Yak.pass && O.passes(card(rounds('Zed', 9, 9)), 'Zed') && !O.passes(card([]), 'Zed'));

// Percent: midpoint is 50 -> 50; clipped to 5..95; rounded to nearest 5.
assert.strictEqual(O.percent(550, 550, 10), 50);
assert.strictEqual(O.percent(700, 550, 10), 95);
assert.strictEqual(O.percent(400, 550, 10), 5);
assert.strictEqual(O.percent(552, 550, 10), 55);                       // 100/(1+e^-0.256)=56.4 -> 55
assert.strictEqual(O.percent(553, 550, 10) % 5, 0);
assert.strictEqual(O.percent(550, 550, 0), null);
assert.strictEqual(O.percent(NaN, 550, 10), null);

// odds(): percent only when the gate passes; otherwise a band with the range.
const f = {low: 545, high: 555, p80: 10};
const good = card(rounds('A', 9, 9)), bad = card(rounds('A', 7, 7));
const p = O.odds(good, 'A', 560, f);
assert.strictEqual(p.mode, 'percent'); assert.ok(p.percent >= 5 && p.percent <= 95); assert.strictEqual(p.label, "DrawSight's estimate, not a guarantee");
const b = O.odds(bad, 'A', 560, f);
assert.strictEqual(b.mode, 'band'); assert.strictEqual(b.band, 'above'); assert.strictEqual(b.text, "Above DrawSight's range, 545–555"); assert.ok(!('percent' in b));
assert.strictEqual(O.odds(bad, 'A', 550, f).band, 'inside');
assert.strictEqual(O.odds(bad, 'A', 540, f).text, "Below DrawSight's range, 545–555");
assert.strictEqual(p.text, 'About ' + p.percent + '% chance');
assert.strictEqual(O.odds(good, 'A', 550, null).mode, null);
assert.strictEqual(O.odds(good, 'A', NaN, f).mode, null);

// Integration: the home strip (sightline.js) applies the computed gate; streams failing it get a band only.
const fs = require('fs'), vm = require('vm');
const window = {};
vm.runInNewContext(fs.readFileSync('site/assets/odds.js', 'utf8'), {window});
vm.runInNewContext(fs.readFileSync('site/assets/sightline.js', 'utf8'), {window});
const S = window.Sightline;
const row = (p80, low, high, cutoff) => ({confidence: 'medium', margin: {p80}, next: {date: '2027-01-05', rows: [{size: 1, cutoff, low, high, p_size: 1}]}});
const forecasts = {types: {CEC: row(10, 545, 555, 550), PNP: row(10, 545, 555, 550)}};
const pool = {latest: {asof: '2026-12-13', total: 10, bands: {'601-1200': 5, '0-600': 5}}, bands: ['601-1200', '0-600']};
const scorecard = card([...rounds('CEC', 9, 8), ...rounds('PNP', 7, 7)]);
const model = S.build({forecasts, pool, typeName: t => t, scorecard});
const cec = S.view(model, 'CEC', 560), pnp = S.view(model, 'PNP', 560);
assert.strictEqual(cec.odds.mode, 'percent');
assert.strictEqual(S.oddsText(cec.odds), 'About ' + cec.odds.percent + "% chance. DrawSight's estimate, not a guarantee");
assert.strictEqual(pnp.odds.mode, 'band');
assert.strictEqual(S.oddsText(pnp.odds), "Above DrawSight's range, 545–555");
assert.strictEqual(S.view(model, 'CEC', 0).odds, null);
// The same data, gate failing for every stream: no percentage anywhere, and a missing scorecard or helper means band only.
assert.ok(!/%/.test(S.oddsText(S.view(S.build({forecasts, pool, typeName: t => t, scorecard: null}), 'CEC', 550).odds)));
const bare = {};
vm.runInNewContext(fs.readFileSync('site/assets/sightline.js', 'utf8'), {window: bare});
assert.strictEqual(bare.Sightline.view(bare.Sightline.build({forecasts, pool, typeName: t => t, scorecard}), 'CEC', 560).odds, null);
// The rendered strip carries the odds line, and the page passes the scorecard to it.
const L = new Proxy({}, {get: (t, k) => k === 'date' ? String : String(k)});
const html = S.html(model, {type: 'CEC', score: 560}, L, {esc: String, n0: String});
assert.ok(html.includes('data-sl-odds>About ' + cec.odds.percent + '% chance'));
assert.match(fs.readFileSync('site/assets/pages.js', 'utf8'), /sightlineStrip\(fc, pool, w, today, y, sc\)/);
// Every page that loads the strip loads the gate helper first.
for (const f of ['site/index.html', 'site/fr/index.html', 'site/hi/index.html', 'site/zh/index.html']) {
  const h = fs.readFileSync(f, 'utf8');
  assert.ok(h.indexOf('assets/odds.js') > 0 && h.indexOf('assets/odds.js') < h.indexOf('assets/sightline.js'), f);
}
// Against the real scorecard: the gate is computed and every passing stream really has the track record.
const real = O.gate(JSON.parse(fs.readFileSync('site/data/scorecard.json', 'utf8')));
for (const g of Object.values(real)) assert.strictEqual(g.pass, g.n >= 8 && g.hit / g.n >= 0.7);
console.log('odds_test ok');
