const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync('site/assets/share.js', 'utf8');
const url = 'https://expressentrydrawsight.com/';

function setup(navigator) {
  let click;
  const button = {hidden: true, addEventListener(type, handler) {
    assert.equal(type, 'click');
    click = handler;
  }};
  const status = {textContent: ''};
  const document = {getElementById(id) { return id === 'share-site' ? button : status; }};
  vm.runInNewContext(source, {navigator, document, console});
  assert.equal(button.hidden, false);
  return {click, status};
}

test('native sharing includes only the public homepage, not visitor data', async () => {
  let shared;
  const {click, status} = setup({share: async data => { shared = data; }});
  await click();
  assert.equal(shared.url, url);
  assert.equal(shared.title, 'DrawSight');
  assert.equal(shared.text, 'Independent Express Entry draw results and forecasts.');
  assert.deepEqual(Object.keys(shared).sort(), ['text', 'title', 'url']);
  assert.equal(status.textContent, '');
});

test('dismissed native share does not copy or show an error', async () => {
  let copied = false;
  const {click, status} = setup({
    share: async () => { const error = new Error('cancelled'); error.name = 'AbortError'; throw error; },
    clipboard: {writeText: async () => { copied = true; }},
  });
  await click();
  assert.equal(copied, false);
  assert.equal(status.textContent, '');
});

test('falls back to copying the public link or showing it for manual copying', async () => {
  let copied;
  const copy = setup({clipboard: {writeText: async text => { copied = text; }}});
  await copy.click();
  assert.equal(copied, url);
  assert.equal(copy.status.textContent, 'Link copied.');
  const manual = setup({});
  await manual.click();
  assert.equal(manual.status.textContent, `Copy this link: ${url}`);
});
