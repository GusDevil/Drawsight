const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const Odds = require('../site/assets/odds.js');
global.DSOdds = Odds;
const Cards = require('../site/assets/sharecard.js');

function canvas() {
  const text = [];
  const ctx = {
    fillRect() {},
    fillText(value, x, y) { text.push({value: String(value), x, y, font: this.font}); },
    measureText(value) { return {width: String(value).length * 12}; },
    drawImage() {},
  };
  return {
    text,
    getContext(type) { assert.equal(type, '2d'); return ctx; },
    setAttribute(name, value) { this[name] = value; },
    toBlob(callback) { callback({type: 'image/png'}); },
  };
}

const scorecard = hits => ({live: Array.from({length: 8}, (_, i) =>
  ({type: 'CEC', in_range: i < hits}))});
const data = {type: 'CEC', stream: 'Canadian Experience Class', low: 545, high: 555,
  cutoff: 550, p80: 10, score: 550, scorecard: scorecard(6), date: '2027-01-01'};

test('renders only the two supported share-card dimensions and labels the estimate', async () => {
  for (const [size, [width, height]] of Object.entries(Cards.SIZES)) {
    const output = canvas();
    await Cards.renderSightline(output, data, {size});
    assert.equal(output.width, width);
    assert.equal(output.height, height);
    const words = output.text.map(line => line.value).join(' ');
    assert.match(words, /Canadian Experience Class/);
    assert.match(words, /545–555/);
    assert.match(words, /Data as of 2027-01-01/);
    assert.match(words, /DrawSight estimate, not IRCC/);
    assert.doesNotMatch(words, /Your CRS score/);
    assert.match(output['aria-label'], /545 to 555/);
  }
});

test('score stays hidden unless opted in and odds use the real shared gate', async () => {
  const hidden = canvas();
  await Cards.renderSightline(hidden, data, {size: 'landscape'});
  assert.doesNotMatch(hidden.text.map(line => line.value).join(' '), /550|chance/);

  const gatedOff = canvas();
  await Cards.renderSightline(gatedOff, {...data, scorecard: scorecard(5)}, {includeScore: true});
  const withoutOdds = gatedOff.text.map(line => line.value).join(' ');
  assert.match(withoutOdds, /Your CRS score: 550/);
  assert.doesNotMatch(withoutOdds, /chance|%/);

  const gatedOn = canvas();
  await Cards.renderSightline(gatedOn, data, {includeScore: true});
  const withOdds = gatedOn.text.map(line => line.value).join(' ');
  assert.match(withOdds, /Your CRS score: 550/);
  assert.match(withOdds, /About 50% chance/);
  assert.match(withOdds, /DrawSight's estimate, not a guarantee/);
});

test('receipt cards use the saved range and actual cutoff, never a visitor score', async () => {
  const history = {live: [{round: 458, type: 'CEC', date: '2026-12-09', actual: 550,
    low: 546, high: 566, made_at: '2026-12-01T19:40'}]};
  const receipt = Cards.receiptFromScorecard(history, 458, 'CEC', '2026-12-09', 'Canadian Experience Class');
  assert.deepEqual(receipt, {round: 458, type: 'CEC', stream: 'Canadian Experience Class',
    date: '2026-12-09', actual: 550, low: 546, high: 566});
  assert.equal(Cards.receiptFromScorecard({...history, live: [{...history.live[0], made_at: '2026-12-09T08:00'}]},
    458, 'CEC', '2026-12-09', 'Canadian Experience Class'), null);
  assert.equal(Cards.receiptFromScorecard(history, 459, 'CEC', '2026-12-09', 'Canadian Experience Class'), null);

  const output = canvas();
  await Cards.renderReceipt(output, receipt, {size: 'landscape'});
  const words = output.text.map(line => line.value).join(' ');
  assert.equal(output.width, 1200);
  assert.equal(output.height, 630);
  assert.match(words, /Round #458/);
  assert.match(words, /546–566/);
  assert.match(words, /IRCC cutoff 550/);
  assert.match(words, /DrawSight estimate, not IRCC/);
  assert.doesNotMatch(words, /chance|%|Your CRS score/);
});

test('share-card code has no network submission path', () => {
  const source = fs.readFileSync('site/assets/sharecard.js', 'utf8');
  assert.doesNotMatch(source, /\bfetch\s*\(|XMLHttpRequest|sendBeacon|WebSocket/);
});
