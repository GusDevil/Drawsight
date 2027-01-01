const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');

test('all pages reference the approved PNG favicon', () => {
  for (const dir of ['site', 'site/fr', 'site/hi', 'site/zh']) {
    for (const file of fs.readdirSync(dir).filter(name => name.endsWith('.html'))) {
      const html = fs.readFileSync(`${dir}/${file}`, 'utf8');
      assert.match(html, /<link rel="icon" href="(?:\.\.\/|\/)?favicon\.png\?v=20270101" type="image\/png">/, `${dir}/${file}`);
    }
  }
});

test('homepage manifest points to valid, correctly sized app icons', () => {
  const homepage = fs.readFileSync('site/index.html', 'utf8');
  assert.match(homepage, /rel="manifest" href="manifest\.webmanifest"/);
  const manifest = JSON.parse(fs.readFileSync('site/manifest.webmanifest', 'utf8'));
  assert.equal(manifest.start_url, '/');
  assert.equal(manifest.scope, '/');
  for (const size of [192, 512]) {
    const icon = manifest.icons.find(item => item.sizes === `${size}x${size}`);
    assert.ok(icon);
    assert.equal(icon.type, 'image/png');
    const png = fs.readFileSync(`site${icon.src}`);
    assert.equal(png.subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
    assert.equal(png.readUInt32BE(16), size);
    assert.equal(png.readUInt32BE(20), size);
  }
});
