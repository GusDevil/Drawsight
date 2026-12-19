const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function parsePage(html) {
  const makeNode = (tagName, attributes = {}) => {
    const dataset = {};
    for (const [name, value] of Object.entries(attributes)) {
      if (name.startsWith('data-')) {
        const key = name.slice(5).replace(/-([a-z])/g, (_, letter) => letter.toUpperCase());
        dataset[key] = value;
      }
    }
    const node = {
      tagName, attributes, dataset, children: [], textContent: '',
      value: attributes.value || '', checked: false, listeners: {}, className: attributes.class || '',
      addEventListener(type, callback) { this.listeners[type] = callback; },
      querySelectorAll(selector) {
        const selectors = selector.split(',').map(value => value.trim());
        const matches = candidate => selectors.some(query => {
          if (query.startsWith('#')) return candidate.attributes.id === query.slice(1);
          const exact = query.match(/^\[([^\]=]+)="([^"]+)"\]$/);
          if (exact) return candidate.attributes[exact[1]] === exact[2];
          const present = query.match(/^\[([^\]]+)\]$/);
          return present ? Object.hasOwn(candidate.attributes, present[1]) : false;
        });
        const found = [];
        const visit = parent => parent.children.forEach(child => {
          if (matches(child)) found.push(child);
          visit(child);
        });
        visit(this);
        return found;
      },
      querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
    };
    return node;
  };
  const root = makeNode('#document');
  const stack = [root];
  for (const token of html.match(/<!--[\s\S]*?-->|<![^>]*>|<\/?[a-zA-Z][^>]*>|[^<]+/g) || []) {
    if (token.startsWith('<!--') || token.startsWith('<!')) continue;
    if (token.startsWith('</')) {
      if (stack.length > 1) stack.pop();
      continue;
    }
    if (token.startsWith('<')) {
      const match = token.match(/^<([a-zA-Z][\w-]*)([\s\S]*?)\/?>$/);
      if (!match) continue;
      const attributes = {};
      for (const attr of match[2].matchAll(/([^\s=/>]+)(?:="([^"]*)")?/g)) attributes[attr[1]] = attr[2] || '';
      const node = makeNode(match[1].toLowerCase(), attributes);
      stack[stack.length - 1].children.push(node);
      if (!/^(area|base|br|col|embed|hr|img|input|link|meta|param|source|track|wbr)$/.test(node.tagName) && !token.endsWith('/>')) {
        stack.push(node);
      }
      continue;
    }
    stack[stack.length - 1].textContent += token;
  }
  return root;
}

const html = fs.readFileSync('site/readiness.html', 'utf8');
const document = parsePage(html);
const form = document.querySelector('#readiness-form');
const workPeriods = document.querySelectorAll('[data-cec-period]');
assert.equal(form.querySelectorAll('[data-cec-period]').length, 0,
  'the work estimator is outside the saved-checklist container');
assert.equal(workPeriods.length, 3);

const storage = new Map();
const window = {localStorage: {
  getItem(key) { return storage.get(key) ?? null; },
  setItem(key, value) { storage.set(key, value); },
  removeItem(key) { storage.delete(key); }
}, DS: {
  $: (selector, rootNode) => (rootNode || document).querySelector(selector),
  $$: (selector, rootNode) => (rootNode || document).querySelectorAll(selector)
}};
vm.runInNewContext(fs.readFileSync('site/assets/pages.js', 'utf8'), {window, Date, Intl});

(async () => {
  await window.PAGES.readiness();
  const weeks = workPeriods[0].querySelector('[data-cec-weeks]');
  const hours = workPeriods[0].querySelector('[data-cec-hours]');
  weeks.value = '52';
  hours.value = '40';
  hours.listeners.input();
  assert.match(document.querySelector('#cec-work-result').textContent, /1,560 of 1,560/);

  const program = document.querySelector('#funds-program');
  const familySize = document.querySelector('#funds-family-size');
  program.value = 'FSW';
  familySize.value = '3';
  program.listeners.input();
  assert.match(document.querySelector('#funds-result').textContent, /23,360 CAD/);
  console.log('Readiness page DOM integration passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
