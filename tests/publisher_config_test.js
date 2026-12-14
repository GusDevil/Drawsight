const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const root = path.join(__dirname, '..', 'site');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');

test('publisher ID is consistent and content pages leave advertising to the delayed loader', () => {
  const settings = read('assets/app.js');
  const client = settings.match(/adsenseClient:\s*'(ca-pub-\d+)'/)?.[1];
  assert.ok(client, 'missing publisher ID in site settings');
  const publisher = client.slice(3);
  assert.match(read('ads.txt'), new RegExp(`^google\\.com,\\s*${publisher},\\s*DIRECT,\\s*f08c47fec0942fa0\\s*$`, 'm'));
  for (const file of fs.readdirSync(root).filter(name => name.endsWith('.html') && name !== '404.html')) {
    const html = read(file);
    assert.ok(html.includes(`name="google-adsense-account" content="${client}"`), `${file}: account meta differs`);
    assert.ok(html.includes('pauseAdRequests = 1'), `${file}: missing paused AdSense queue`);
    assert.doesNotMatch(html, /<script[^>]+src="https:\/\/pagead2\.googlesyndication\.com/, `${file}: eagerly loads advertising`);
  }
});

test('error page does not load advertising or shared ad initialization', () => {
  const html = read('404.html');
  assert.doesNotMatch(html, /adsbygoogle|pagead2|\/assets\/app\.js/i);
  assert.match(html, /href="\/"/);
  assert.match(html, /href="\/privacy\.html"/);
});

test('static landing and information pages expose navigation and contact', () => {
  const homepage = read('index.html');
  for (const link of ['about.html', 'privacy.html']) {
    assert.ok(homepage.includes(`href="${link}"`), `homepage missing ${link}`);
  }
  const contact = read('assets/app.js').match(/contact:\s*'([^']+)'/)?.[1];
  assert.ok(contact, 'missing contact in site settings');
  for (const file of ['about.html', 'privacy.html']) {
    assert.ok(read(file).includes(`href="mailto:${contact}"`), `${file}: missing contact`);
  }
});

test('interactive pages provide meaningful fallback content', () => {
  for (const file of ['calculator.html', 'forecasts.html', 'lookback.html', 'pool.html', 'record.html']) {
    const html = read(file);
    const main = html.match(/<main\b[^>]*>[\s\S]*?<\/main>/)?.[0];
    assert.ok(main, `${file}: missing main content`);
    assert.match(main, /<h1>[^<]+<\/h1>/, `${file}: missing fallback heading`);
    assert.match(main, /href="(?:how|lookback|record|forecasts|explore)\.html"/, `${file}: missing fallback navigation`);
    assert.match(main, /id="loading-state"/, `${file}: missing loading error target`);
  }
  assert.match(read('how.html'), /fictional candidate profiles/);
  assert.match(read('how.html'), /not guarantees/);
});
