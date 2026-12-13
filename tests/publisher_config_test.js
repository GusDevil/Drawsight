const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const root = path.join(__dirname, '..', 'site');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');

test('publisher ID is consistent across ads.txt, settings and content-page snippets', () => {
  const settings = read('assets/app.js');
  const client = settings.match(/adsenseClient:\s*'(ca-pub-\d+)'/)?.[1];
  assert.ok(client, 'missing publisher ID in site settings');
  const publisher = client.slice(3);
  assert.match(read('ads.txt'), new RegExp(`^google\\.com,\\s*${publisher},\\s*DIRECT,\\s*f08c47fec0942fa0\\s*$`, 'm'));
  for (const file of fs.readdirSync(root).filter(name => name.endsWith('.html') && name !== '404.html')) {
    const html = read(file);
    assert.ok(html.includes(`name="google-adsense-account" content="${client}"`), `${file}: account meta differs`);
    const pause = html.indexOf('pauseAdRequests = 1');
    const script = html.indexOf(`pagead/js/adsbygoogle.js?client=${client}`);
    assert.ok(pause >= 0 && script > pause, `${file}: missing paused AdSense snippet`);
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
