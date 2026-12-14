/* Render the homepage's first screen through the same public-data boundary as visitors. */
const fs = require('node:fs/promises');
const path = require('node:path');
const vm = require('node:vm');

async function renderHomepage(site, now = new Date()) {
  const root = path.resolve(__dirname, '..');
  const workerSource = await fs.readFile(path.join(root, 'worker/index.js'), 'utf8');
  const {default: worker} = await import('data:text/javascript;base64,' + Buffer.from(workerSource).toString('base64'));
  const assets = {async fetch(request) {
    try {
      return new Response(await fs.readFile(path.join(site, new URL(request.url).pathname)));
    } catch (error) {
      if (error.code === 'ENOENT') return new Response('Not found', {status: 404});
      throw error;
    }
  }};
  const publicFetch = resource => worker.fetch(new Request(new URL(resource, 'https://prerender.test/')), {ASSETS: assets});
  const main = {innerHTML: '', querySelector: () => null, querySelectorAll: () => []};
  const document = {
    addEventListener() {},
    querySelector: selector => selector === '#main' ? main : null,
    querySelectorAll: () => []
  };
  class Clock extends Date {
    constructor(...args) { super(...(args.length ? args : [now])); }
  }
  const window = {};
  const context = vm.createContext({window, document, fetch: publicFetch, Date: Clock, Intl});
  for (const file of ['app.js', 'pages.js']) {
    vm.runInContext(await fs.readFile(path.join(root, 'site/assets', file), 'utf8'), context, {filename: file});
  }
  await window.PAGES.home();
  const intro = main.innerHTML.match(/^<div class="wrap">([\s\S]*?)<div id="home-live">/)?.[1];
  if (!intro || !intro.includes('class="hero')) throw new Error('Homepage intro could not be rendered');
  const meta = await (await publicFetch('data/meta.json')).json();
  return {
    intro: intro.replace(/[ \t]+$/gm, ''),
    header: `<header id="site-header">${window.DS.headerHtml('index.html', meta)}</header>`
  };
}

function replaceSection(html, name, content) {
  const start = `<!-- ${name}_START -->`, end = `<!-- ${name}_END -->`;
  if (html.split(start).length !== 2 || html.split(end).length !== 2 || html.indexOf(end) < html.indexOf(start)) {
    throw new Error(`Homepage needs exactly one ordered ${name} marker pair`);
  }
  return html.slice(0, html.indexOf(start) + start.length) + '\n' + content + '\n' + html.slice(html.indexOf(end));
}

async function updateHomepage(site, now) {
  const {intro, header} = await renderHomepage(site, now);
  const filename = path.join(site, 'index.html');
  const original = await fs.readFile(filename, 'utf8');
  const updated = replaceSection(replaceSection(original, 'HOME_HEADER', header), 'HOME_INTRO', intro);
  if (updated !== original) await fs.writeFile(filename, updated);
  return updated !== original;
}

module.exports = {renderHomepage, updateHomepage, replaceSection};
if (require.main === module) {
  updateHomepage(path.resolve(process.argv[2] || 'site')).then(changed => {
    console.log(changed ? 'Refreshed prerendered homepage' : 'Prerendered homepage is current');
  }).catch(error => { console.error(error); process.exitCode = 1; });
}
