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
  for (const file of ['app.js', 'odds.js', 'sightline.js', 'pages.js']) {
    vm.runInContext(await fs.readFile(path.join(root, 'site/assets', file), 'utf8'), context, {filename: file});
  }
  await window.PAGES.home();
  const intro = main.innerHTML.match(/^<div class="wrap">([\s\S]*?)<div id="home-live">/)?.[1];
  if (!intro || !intro.includes('class="hero')) throw new Error('Homepage intro could not be rendered');
  const meta = await (await publicFetch('data/meta.json')).json();
  return {
    intro: intro.replace(/[ \t]+$/gm, ''),
    header: `<header id="site-header">${window.DS.headerHtml('index.html', meta)}</header>`,
    headerForPage: here => `<header id="site-header">${window.DS.headerHtml(here)}</header>`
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
  const {intro, header, headerForPage} = await renderHomepage(site, now);
  const filename = path.join(site, 'index.html');
  const original = await fs.readFile(filename, 'utf8');
  const updated = replaceSection(replaceSection(original, 'HOME_HEADER', header), 'HOME_INTRO', intro);
  let changed = updated !== original;
  if (changed) await fs.writeFile(filename, updated);
  for (const name of await fs.readdir(site)) {
    if (!name.endsWith('.html') || name === 'index.html' || name === '404.html') continue;
    const pagePath = path.join(site, name);
    const page = await fs.readFile(pagePath, 'utf8');
    const content = headerForPage(name);
    let result;
    if (page.includes('<!-- SHARED_HEADER_START -->')) {
      result = replaceSection(page, 'SHARED_HEADER', content);
    } else {
      const body = page.match(/<body\b[^>]*>/g);
      if (!body || body.length !== 1) throw new Error(`${name} needs exactly one body tag`);
      result = page.replace(body[0], `${body[0]}\n<!-- SHARED_HEADER_START -->\n${content}\n<!-- SHARED_HEADER_END -->`);
    }
    if (result !== page) {
      await fs.writeFile(pagePath, result);
      changed = true;
    }
  }
  return changed;
}

module.exports = {renderHomepage, updateHomepage, replaceSection};
if (require.main === module) {
  updateHomepage(path.resolve(process.argv[2] || 'site')).then(changed => {
    console.log(changed ? 'Refreshed prerendered homepage' : 'Prerendered homepage is current');
  }).catch(error => { console.error(error); process.exitCode = 1; });
}
