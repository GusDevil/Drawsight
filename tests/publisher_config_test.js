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
  assert.match(html, /src="\/assets\/brand-mark\.svg\?/);
});

test('content pages share a valid branded social preview', () => {
  const png = fs.readFileSync(path.join(root, 'assets/social-preview.png'));
  assert.equal(png.subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
  const width = png.readUInt32BE(16), height = png.readUInt32BE(20);
  for (const file of fs.readdirSync(root).filter(name => name.endsWith('.html') && name !== '404.html')) {
    const html = read(file);
    const image = html.match(/<meta property="og:image" content="([^"]+)">/g) || [];
    assert.equal(image.length, 1, `${file}: expected one social image`);
    const url = new URL(image[0].match(/content="([^"]+)"/)[1]);
    assert.equal(url.pathname, '/assets/social-preview.png');
    assert.match(html, new RegExp(`<meta property="og:image:width" content="${width}">`));
    assert.match(html, new RegExp(`<meta property="og:image:height" content="${height}">`));
    assert.match(html, /<meta property="og:image:alt" content="[^"]+">/);
    assert.match(html, /<meta name="twitter:card" content="summary_large_image">/);
  }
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

test('support form provides editable CAD amounts and a hosted Stripe fallback', () => {
  const homepage = read('index.html');
  const section = homepage.match(/<section class="support-card"[\s\S]*?<\/section>/)?.[0];
  assert.ok(section);
  assert.ok(homepage.indexOf('<!-- HOME_INTRO_END -->') < homepage.indexOf(section));
  assert.ok(homepage.indexOf(section) < homepage.indexOf('<div id="home-live">'));
  assert.deepEqual([...section.matchAll(/class="btn support-amount[^"]*"[^>]+data-amount="(\d+)"/g)].map(match => match[1]),
    ['500', '1000', '1500', '2000']);
  assert.match(section, /id="support-custom-amount" type="number" min="1" max="1000" step="0\.01"/);
  assert.match(section, /id="support-payment-element"/);
  assert.match(section, /https:\/\/buy\.stripe\.com\/28E4gs4tueNW90R6i8fYY00\?prefilled_amount=1000/);
  assert.match(section, /entirely optional/);
  assert.match(homepage, /assets\/support\.js\?/);
  const supportScript = read('assets/support.js');
  assert.match(supportScript, /amounts\.forEach\(button => \{ button\.disabled = true; \}\)/);
  assert.match(supportScript, /custom\.disabled = true/);
  assert.doesNotMatch(supportScript, /pk_(?:test|live)_[A-Za-z0-9]+/);
  assert.match(read('privacy.html'), /Stripe's privacy policy/);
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
