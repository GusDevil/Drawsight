const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

class FakeElement {
  constructor(attributes = {}) {
    this.attributes = {...attributes};
    this.listeners = {};
    this.tabIndex = 0;
    this.focused = false;
  }
  getAttribute(name) { return this.attributes[name] ?? null; }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  addEventListener(name, listener) { this.listeners[name] = listener; }
  focus() { this.focused = true; }
  get id() { return this.attributes.id; }
}

const first = new FakeElement({'data-tab': 'first', id: 'tab-first', 'aria-controls': 'panel'});
const second = new FakeElement({'data-tab': 'second', id: 'tab-second', 'aria-controls': 'panel'});
const panel = new FakeElement();
const list = {
  getAttribute: name => name === 'aria-orientation' ? 'horizontal' : null,
  querySelectorAll: () => [first, second]
};
const document = {
  addEventListener() {},
  getElementById: id => id === 'panel' ? panel : null
};
const window = {};
const source = fs.readFileSync('site/assets/app.js', 'utf8');
vm.runInNewContext(source, {window, document});

const selected = [];
window.DS.wireTabs(list, 'data-tab', 'second', key => selected.push(key));
assert.equal(second.getAttribute('aria-selected'), 'true');
assert.equal(second.tabIndex, 0);
assert.equal(first.getAttribute('aria-selected'), 'false');
assert.equal(first.tabIndex, -1);
assert.equal(panel.getAttribute('aria-labelledby'), 'tab-second');
assert.deepEqual(selected, ['second']);

const keydown = (tab, key) => {
  let prevented = false;
  tab.listeners.keydown({key, preventDefault() { prevented = true; }});
  return prevented;
};
assert.equal(keydown(second, 'ArrowRight'), true);
assert.equal(first.focused, true);
assert.equal(first.getAttribute('aria-selected'), 'true');
assert.equal(panel.getAttribute('aria-labelledby'), 'tab-first');
assert.equal(keydown(first, 'ArrowLeft'), true);
assert.equal(second.getAttribute('aria-selected'), 'true');
assert.equal(keydown(second, 'Home'), true);
assert.equal(first.getAttribute('aria-selected'), 'true');
assert.equal(keydown(first, 'End'), true);
assert.equal(second.getAttribute('aria-selected'), 'true');
assert.equal(keydown(second, 'ArrowDown'), false);

const line = window.DS.lineChart([{name: 'Cutoff', color: '#000', points: [{x: '2026-01-01', y: 500}]}], {label: 'Cutoff history'});
assert.match(line, /class="chart-scroll" role="region" aria-label="Cutoff history, scroll horizontally for details" tabindex="0"/);
assert.match(window.DS.barsChart([{label: '501+', value: 10}], {label: 'Pool bands'}), /class="chart-scroll" role="region"/);
assert.match(window.DS.lineChart([{points: []}]), /No data/);
for (const category of ['CEC', 'French', 'PNP', 'Healthcare', 'STEM', 'Trades']) {
  const cards = window.DS.nextCards('category', category);
  assert.equal(cards[0][0], `forecasts.html?type=${category}`);
  assert.equal(cards[1][0], `explore.html?type=${category}`);
}
assert.equal(window.DS.nextCards('category', 'CEC&score=999')[0][0], 'forecasts.html');
assert.equal(window.DS.nextCards('calculator')[0][0], 'express-entry-process.html');
assert.equal(window.DS.nextCards('process-guide')[0][0], 'calculator.html');
assert.equal(window.DS.nextCards('cutoff-guide')[0][0], 'explore.html');
console.log('Accessible tab keyboard behavior passed');
