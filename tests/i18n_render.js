// node tests/i18n_render.js <assets dir> <data-page> [language bundle]: every write the page's scripts make to the DOM, as JSON (real data, fixed clock). Used by languages_test.py.
const fs = require('fs'), vm = require('vm'), path = require('path');
const [dir, pageName, bundle] = process.argv.slice(2);
const SITE = path.resolve(__dirname, '../site');
const log = [], els = {};
function stub(name) {
  const t = function () {};
  const store = {name, dataset: {}, value: process.env['V_' + name.replace(/\W/g, '_')] || '', children: []};
  const p = new Proxy(t, {
    get(o, k) {
      if (k in store) return store[k];
      if (k === Symbol.iterator) return function* () {};
      if (k === 'classList') return {add() {}, remove() {}, toggle() {}, contains: () => false};
      if (k === 'style') return {};
      if (k === 'length') return 0;
      if (k === 'then') return undefined;
      if (k === 'insertAdjacentHTML') return (w, h) => log.push([name, 'adj:' + w, h]);
      if (k === 'setAttribute') return (a, v) => log.push([name, '@' + a, String(v)]);
      if (k === 'getAttribute') return () => null;
      if (k === 'querySelector' || k === 'closest') return s => get(name + ' ' + s);
      if (k === 'querySelectorAll') return () => [];
      if (k === 'addEventListener') return (ev, f) => (store.l = store.l || {}, (store.l[ev] = store.l[ev] || []).push(f));
      if (k === 'toString' || k === Symbol.toPrimitive) return () => '';
      return (...a) => stub(name + '.' + String(k));
    },
    set(o, k, v) { if (['innerHTML', 'textContent', 'outerHTML', 'title', 'hidden', 'href', 'value'].includes(k)) log.push([name, k, v]); store[k] = v; return true; },
    apply() { return stub(name + '()'); }
  });
  return p;
}
const get = s => els[s] || (els[s] = stub(s));
const clock = new Date(process.env.NOW || '2026-12-29T17:00:00Z').getTime();
class FixedDate extends Date { constructor(...a) { super(...(a.length ? a : [clock])); } static now() { return clock; } }
const ls = JSON.parse(process.env.LS || '{}');
const body = get('body'); body.dataset.page = pageName; body.dataset.category = process.env.CATEGORY;
const ctx = {console, URLSearchParams, URL, Intl, Date: FixedDate, Math, JSON, Promise, setTimeout: (f) => 0, clearTimeout() {}, setInterval: () => 0, clearInterval() {}, requestAnimationFrame: () => 0,
  location: {search: process.env.SEARCH || '', pathname: '/' + (process.env.PATHNAME || pageName), hash: '', href: 'https://x/', reload() {}, replace() {}},
  history: {replaceState() {}, pushState() {}},
  localStorage: {getItem: k => ls[k] ?? null, setItem: (k, v) => { ls[k] = v; }, removeItem: k => { delete ls[k]; }},
  sessionStorage: {getItem: () => null, setItem() {}}, navigator: {languages: ['en']},
  fetch: async u => { const f = SITE + '/' + String(u).replace(/^(\.\.\/)*\/?/, '').split('?')[0]; return {ok: fs.existsSync(f), status: fs.existsSync(f) ? 200 : 404, json: async () => JSON.parse(fs.readFileSync(f, 'utf8')), text: async () => fs.readFileSync(f, 'utf8')}; },
  getComputedStyle: () => ({}), IntersectionObserver: class { observe() {} disconnect() {} }, matchMedia: () => ({matches: false, addEventListener() {}}),
  document: {addEventListener(ev, f) { if (ev === 'DOMContentLoaded') ctx.__boot = f; }, getElementById: id => get('#' + id), querySelector: s => get(s), querySelectorAll: () => [],
    createElement: t => stub('new-' + t), body, head: stub('head'), documentElement: stub('html'), readyState: 'loading', title: ''},
};
ctx.window = ctx; ctx.addEventListener = () => {}; ctx.removeEventListener = () => {}; ctx.scrollTo = () => {}; ctx.open = () => {};
vm.createContext(ctx);
if (bundle) vm.runInContext(fs.readFileSync(bundle, 'utf8'), ctx);
const files = (process.env.FILES || 'app.js,pages.js').split(',');
for (const f of files) {
  vm.runInContext(fs.readFileSync(path.join(dir, f), 'utf8'), ctx, {filename: f});
  if (f === 'app.js') { const real = ctx.DS.wireTabs; ctx.DS.wireTabs = (list, attr, sel, cb) => { const html = log.map(x => String(x[2])).join(''); const keys = [...new Set([...html.matchAll(new RegExp(attr + '="([^"]+)"', 'g'))].map(m => m[1]))]; (keys.length ? keys : [sel]).forEach(k => { log.push(['tab', attr, k]); cb(k); }); }; }
}
(async () => {
  ctx.__boot();
  for (let i = 0; i < 50; i++) await new Promise(r => setImmediate(r));
  if (!process.env.NOFIRE) for (const [name, e] of Object.entries(els)) for (const ev of ['input', 'change', 'submit', 'toggle']) for (const f of ((e.l || {})[ev] || [])) {
    try { await f({type: ev, target: e, currentTarget: e, preventDefault() {}, stopPropagation() {}}); } catch (err) { log.push([name, 'ERR:' + ev, String(err).slice(0, 80)]); }
    for (let i = 0; i < 10; i++) await new Promise(r => setImmediate(r));
  }
  console.log(JSON.stringify(log, null, 0));
})().catch(e => { console.error(e); process.exit(1); });
