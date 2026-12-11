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

console.log('Accessible tab keyboard behavior passed');
