// Social cards on the Worker: public reads, and uploads only with a valid GitHub OIDC token for this repo's main branch.
const assert = require('node:assert/strict');
const fs = require('node:fs');

(async () => {
  const source = fs.readFileSync('worker/index.js');
  const mod = await import('data:text/javascript;base64,' + source.toString('base64'));
  const {verifyGithubToken, cards, state, go, hit, heartbeat} = mod;
  const pair = await crypto.subtle.generateKey({name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256'}, true, ['sign', 'verify']);
  const jwk = {...await crypto.subtle.exportKey('jwk', pair.publicKey), kid: 'k1'};
  const keys = async () => [jwk];
  const enc = obj => Buffer.from(JSON.stringify(obj)).toString('base64url');
  const now = Math.floor(Date.now() / 1000);
  const good = {iss: 'https://token.actions.githubusercontent.com', aud: 'drawsight-cards', repository_id: '1490621621', ref: 'refs/heads/main', exp: now + 300};
  async function token(claims, kid = 'k1', key = pair.privateKey) {
    const head = enc({alg: 'RS256', kid}), body = enc(claims);
    const sig = Buffer.from(await crypto.subtle.sign('RSASSA-PKCS1-v1_5', key, new TextEncoder().encode(head + '.' + body))).toString('base64url');
    return `Bearer ${head}.${body}.${sig}`;
  }
  assert.equal(await verifyGithubToken(await token(good), keys), true);
  for (const bad of [{aud: 'other'}, {repository_id: '1'}, {ref: 'refs/heads/feature'}, {exp: now - 1}, {iss: 'https://evil.example'}]) {
    assert.equal(await verifyGithubToken(await token({...good, ...bad}), keys), false, JSON.stringify(bad));
  }
  const other = await crypto.subtle.generateKey({name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256'}, true, ['sign']);
  assert.equal(await verifyGithubToken(await token(good, 'k1', other.privateKey), keys), false, 'forged signature');
  assert.equal(await verifyGithubToken('Bearer nonsense', keys), false);
  assert.equal(await verifyGithubToken(null, keys), false);

  const store = new Map();
  const env = {CARDS: {
    async get(k) { return store.has(k) ? {body: store.get(k)} : null; },
    async put(k, v) { store.set(k, v); }, async delete(k) { store.delete(k); }}};
  const jpeg = new Uint8Array([0xFF, 0xD8, 0xFF, 0xE0, 1, 2, 3]);
  const req = (method, path, auth, body) => new Request('https://example.test' + path, {method, body, headers: auth ? {authorization: auth} : {}});
  const call = (r, path) => cards(r, env, path, keys);
  assert.equal((await call(req('PUT', '/cards/round-999-abc.jpg', null, jpeg), '/cards/round-999-abc.jpg')).status, 403);
  assert.equal((await call(req('PUT', '/cards/round-999-abc.jpg', await token(good), new Uint8Array([1, 2])), '/cards/round-999-abc.jpg')).status, 400);
  assert.equal((await call(req('PUT', '/cards/round-999-abc.jpg', await token(good), jpeg), '/cards/round-999-abc.jpg')).status, 201);
  const got = await call(req('GET', '/cards/round-999-abc.jpg'), '/cards/round-999-abc.jpg');
  assert.equal(got.status, 200); assert.equal(got.headers.get('content-type'), 'image/jpeg');
  for (const path of ['/cards/../data/machine.json', '/cards/x.png', '/cards/UP.jpg', '/cards/a/b.jpg']) {
    assert.equal((await call(req('GET', path), path)).status, 404, path);
  }
  assert.equal((await call(req('DELETE', '/cards/round-999-abc.jpg', await token(good)), '/cards/round-999-abc.jpg')).status, 204);
  assert.equal((await call(req('GET', '/cards/round-999-abc.jpg'), '/cards/round-999-abc.jpg')).status, 404);
  assert.equal((await cards(req('GET', '/cards/a.jpg'), {}, '/cards/a.jpg', keys)).status, 503);
  const st = (r, path) => state(r, env, path, keys);
  assert.equal((await st(req('GET', '/state/telegram.json'), '/state/telegram.json')).status, 403, 'state is private');
  assert.equal((await st(req('PUT', '/state/telegram.json', await token(good), '{"posted":["Round #1"]}'), '/state/telegram.json')).status, 204);
  assert.deepEqual(await (await st(req('GET', '/state/telegram.json', await token(good)), '/state/telegram.json')).json(), {posted: ['Round #1']});
  assert.deepEqual(await (await st(req('GET', '/state/new.json', await token(good)), '/state/new.json')).json(), {});
  assert.equal((await st(req('PUT', '/state/telegram.json', await token(good), 'not json'), '/state/telegram.json')).status, 400);
  assert.equal((await st(req('GET', '/state/../x.json', await token(good)), '/state/../x.json')).status, 404);
  // social links: counted once per human click, robots not counted, only our own pages
  const click = (path, ua = 'Mozilla/5.0') => go(new Request('https://example.test' + path, {headers: {'user-agent': ua}}), env, path);
  let r = await click('/go/fb/forecast-1226/forecasts.html');
  assert.equal(r.status, 302);
  assert.equal(r.headers.get('location'), 'https://example.test/forecasts.html?utm_source=fb&utm_medium=social&utm_campaign=forecast-1226');
  await click('/go/fb/forecast-1226/forecasts.html');
  await click('/go/fb/forecast-1226/forecasts.html', 'facebookexternalhit/1.1');
  const day = Object.values(JSON.parse(store.get('state/clicks.json')))[0];
  assert.equal(day['fb/forecast-1226/forecasts.html'], 2);
  assert.equal((await click('/go/fb/x/https:%2F%2Fevil.example')).headers.get('location'), 'https://example.test/');
  assert.equal((await click('/go/zz/x/index.html')).headers.get('location'), 'https://example.test/');
  assert.equal((await click('/go/ig/bio/')).headers.get('location'), 'https://example.test/?utm_source=ig&utm_medium=social&utm_campaign=bio');
  // anonymous visit totals: views and calculator uses by source; robots, bad input and other methods are not counted
  const beacon = (body, ua = 'Mozilla/5.0', method = 'POST') => hit(new Request('https://example.test/hit', {method, body: method === 'POST' ? body : undefined, headers: {'user-agent': ua}}), env);
  assert.equal((await beacon(JSON.stringify({e: 'view', p: 'calculator', s: 'fb'}))).status, 204);
  await beacon(JSON.stringify({e: 'calc', p: 'calculator', s: 'fb'}));
  await beacon(JSON.stringify({e: 'view', p: 'calculator', s: 'evil.example'}));
  await beacon(JSON.stringify({e: 'view', p: '../x', s: 'fb'}));
  await beacon(JSON.stringify({e: 'view', p: 'index', s: 'ig'}), 'Googlebot');
  assert.equal((await beacon('', 'Mozilla/5.0', 'GET')).status, 405);
  const v = Object.values(JSON.parse(store.get('state/visits.json')))[0];
  assert.deepEqual(v, {'view/calculator/fb': 1, 'calc/calculator/fb': 1, 'view/calculator/other': 1});
  // heartbeat: starts only stale, idle workflows, and only with its token
  const calls = [];
  const fakeGitHub = runs => async (url, init = {}) => {
    calls.push([init.method || 'GET', url.split('/workflows/')[1]]);
    if (init.method === 'POST') return new Response(null, {status: 204});
    const file = url.split('/workflows/')[1].split('/')[0];
    return new Response(JSON.stringify({workflow_runs: runs[file] ? [runs[file]] : []}));
  };
  const tue = new Date('2026-12-29T15:00:00Z');   // Tuesday 10:00 Toronto
  assert.deepEqual(await heartbeat({}, tue, fakeGitHub({})), []);
  assert.equal(calls.length, 0, 'no token: no calls');
  const old = {status: 'completed', created_at: '2026-12-29T13:00:00Z'};
  assert.deepEqual(await heartbeat({GH_DISPATCH_TOKEN: 't'}, tue, fakeGitHub({'social.yml': old, 'machine.yml': old})), ['social.yml', 'machine.yml']);
  const fresh = {status: 'completed', created_at: '2026-12-29T14:40:00Z'}, busy = {status: 'in_progress', created_at: '2026-12-29T12:00:00Z'};
  assert.deepEqual(await heartbeat({GH_DISPATCH_TOKEN: 't'}, tue, fakeGitHub({'social.yml': fresh, 'machine.yml': busy})), []);
  const sat = new Date('2026-12-26T15:00:00Z');   // Saturday: the machine keeps its own weekend schedule
  assert.deepEqual(await heartbeat({GH_DISPATCH_TOKEN: 't'}, sat, fakeGitHub({'social.yml': {status: 'completed', created_at: '2026-12-26T12:00:00Z'}})), ['social.yml']);
  const night = new Date('2026-12-30T05:00:00Z');   // Wednesday 00:00 Toronto
  assert.deepEqual(await heartbeat({GH_DISPATCH_TOKEN: 't'}, night, fakeGitHub({})), ['social.yml']);
  const kept = {};
  const bucket = {put: async (key, body) => { kept[key] = JSON.parse(body); }};
  await heartbeat({CARDS: bucket}, tue, fakeGitHub({}));
  assert.deepEqual(kept['state/heartbeat.json'], {at: '2026-12-29T15:00:00.000Z', key: false, checks: [], started: []});
  await heartbeat({CARDS: bucket, GH_DISPATCH_TOKEN: 't'}, sat, fakeGitHub({'social.yml': {status: 'completed', created_at: '2026-12-26T12:00:00Z'}}));
  assert.deepEqual(kept['state/heartbeat.json'].checks, [{file: 'social.yml', read: 200, minutes_since: 180, start: 204}]);
  console.log('worker cards ok');
})().catch(e => { console.error(e); process.exit(1); });
