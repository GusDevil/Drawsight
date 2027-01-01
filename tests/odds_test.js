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
assert.strictEqual(b.mode, 'band'); assert.strictEqual(b.band, 'above'); assert.strictEqual(b.text, "Above DrawSight's range"); assert.ok(!('percent' in b));
assert.strictEqual(O.odds(bad, 'A', 550, f).band, 'inside');
assert.strictEqual(O.odds(bad, 'A', 540, f).text, "Below DrawSight's range");
assert.strictEqual(O.odds(good, 'A', 550, null).mode, null);
assert.strictEqual(O.odds(good, 'A', NaN, f).mode, null);
console.log('odds_test ok');
