const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const flagsFile = JSON.parse(fs.readFileSync('site/data/flags.json', 'utf8'));
assert.deepEqual(flagsFile, {adsense: true, partner_cards: false, licensed_consultant_bridge: false, pro_portal: false, supporter_pass: false});

function run(flags) {
  const slots = ['partner_cards', 'pro_portal', 'adsense'].map(name => ({
    name, removed: false, hidden: false, children: [], textContent: '',
    getAttribute() { return name; }, remove() { this.removed = true; }
  }));
  const document = {addEventListener() {}, querySelectorAll: s => s === '[data-flag]' ? slots : []};
  const fetch = async () => flags === null ? {ok: false, status: 404} : {ok: true, status: 200, json: async () => flags};
  const window = {};
  vm.runInNewContext(fs.readFileSync('site/assets/app.js', 'utf8'), {window, document, fetch});
  return window.DS.applyFlags().then(() => slots);
}

(async () => {
  let slots = await run(flagsFile);
  assert.deepEqual(slots.map(s => s.removed), [true, true, false]);
  slots = await run(null);
  assert.ok(slots.every(s => s.removed), 'unreadable flags must count as off');

  for (const file of fs.readdirSync('site').filter(n => n.endsWith('.html'))) {
    const html = fs.readFileSync('site/' + file, 'utf8');
    assert.ok(!/data-flag="(partner_cards|licensed_consultant_bridge|pro_portal|supporter_pass)"[^>]*>\s*\S/.test(html), file + ' has markup in a dormant flag slot');
    assert.ok(!/rel="[^"]*sponsored|href="[^"]*(affiliate|[?&]aff=|[?&]ref=)/i.test(html), file + ' has affiliate markup');
  }
  console.log('flags_test OK');
})();
