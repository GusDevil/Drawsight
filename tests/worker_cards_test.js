// Social cards on the Worker: public reads, and uploads only with a valid GitHub OIDC token for this repo's main branch.
const assert = require('node:assert/strict');
const fs = require('node:fs');

(async () => {
  const source = fs.readFileSync('worker/index.js');
  const mod = await import('data:text/javascript;base64,' + source.toString('base64'));
  const {verifyGithubToken, cards, state, go, hit, heartbeat, roundWatch, newestDraw, newestSnapshot, subscribe, unsubscribe, CONSENT} = mod;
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
  const mp4 = new Uint8Array([0, 0, 0, 24, 0x66, 0x74, 0x79, 0x70, 0x69, 0x73, 0x6F, 0x6D, 0, 0, 2, 0, 0x69, 0x73, 0x6F, 0x6D, 0x6D, 0x70, 0x34, 0x31]);
  assert.equal((await call(req('PUT', '/cards/reel-abc.mp4', await token(good), jpeg), '/cards/reel-abc.mp4')).status, 400, 'an mp4 path takes only an MP4');
  assert.equal((await call(req('PUT', '/cards/reel-abc.mp4', null, mp4), '/cards/reel-abc.mp4')).status, 403);
  assert.equal((await call(req('PUT', '/cards/reel-abc.mp4', await token(good), mp4), '/cards/reel-abc.mp4')).status, 201);
  assert.equal((await call(req('GET', '/cards/reel-abc.mp4'), '/cards/reel-abc.mp4')).headers.get('content-type'), 'video/mp4');
  const huge = new Uint8Array(31 * 1024 * 1024); huge.set(mp4);
  assert.equal((await call(req('PUT', '/cards/reel-big.mp4', await token(good), huge), '/cards/reel-big.mp4')).status, 413, 'an oversized Reel is refused');
  assert.ok(!store.has('cards/reel-big.mp4'), 'and nothing is stored');
  assert.equal((await call(req('PUT', '/cards/reel-cut.mp4', await token(good), mp4.slice(0, 16)), '/cards/reel-cut.mp4')).status, 400, 'a truncated ftyp box is refused');
  const declared = new Request('https://example.test/cards/reel-d.mp4', {method: 'PUT', body: mp4, headers: {authorization: await token(good), 'content-length': String(31 * 1024 * 1024)}});
  Object.defineProperty(declared, 'body', {get() { throw new Error('body read despite an oversized Content-Length'); }});
  assert.equal((await call(declared, '/cards/reel-d.mp4')).status, 413, 'an oversized Content-Length is refused unread');
  let pulled = 0, cancelled = false;
  const chunk = new Uint8Array(8 * 1024 * 1024); chunk.set(mp4);
  const endless = new ReadableStream({pull(c) { pulled++; c.enqueue(chunk); }, cancel() { cancelled = true; }});
  assert.equal((await call(new Request('https://example.test/cards/reel-s.mp4', {method: 'PUT', body: endless, duplex: 'half', headers: {authorization: await token(good)}}), '/cards/reel-s.mp4')).status, 413);
  assert.ok(cancelled && pulled <= 5, `the stream stops right after the cap (${pulled} chunks)`);
  const atCap = new Uint8Array(30 * 1024 * 1024); atCap.set(mp4);
  assert.equal((await call(req('PUT', '/cards/reel-cap.mp4', await token(good), atCap), '/cards/reel-cap.mp4')).status, 201, 'exactly at the cap is fine');
  assert.equal((await call(req('PUT', '/cards/reel-e.mp4', await token(good), new Uint8Array(0)), '/cards/reel-e.mp4')).status, 400, 'an empty body is refused');
  assert.equal((await call(req('PUT', '/cards/round-999-abc.jpg', await token(good), mp4), '/cards/round-999-abc.jpg')).status, 400, 'a jpg path takes only a JPEG');
  for (const path of ['/cards/../data/machine.json', '/cards/x.png', '/cards/UP.jpg', '/cards/a/b.jpg', '/cards/x.mov']) {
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
  assert.equal(r.headers.get('location'), 'https://example.test/forecasts?utm_source=fb&utm_medium=social&utm_campaign=forecast-1226');
  await click('/go/fb/forecast-1226/forecasts.html');
  await click('/go/fb/forecast-1226/forecasts.html', 'facebookexternalhit/1.1');
  const day = Object.values(JSON.parse(store.get('state/clicks.json')))[0];
  assert.equal(day['fb/forecast-1226/forecasts.html'], 2);
  assert.equal((await click('/go/fb/x/https:%2F%2Fevil.example')).headers.get('location'), 'https://example.test/');
  assert.equal((await click('/go/zz/x/index.html')).headers.get('location'), 'https://example.test/');
  assert.equal((await click('/go/ig/bio/')).headers.get('location'), 'https://example.test/?utm_source=ig&utm_medium=social&utm_campaign=bio');
  assert.equal((await click('/go/ig/bio/index.html')).headers.get('location'), 'https://example.test/?utm_source=ig&utm_medium=social&utm_campaign=bio');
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

  // email signup: strict input, same origin only, honeypot and robots ignored, duplicates kept once, no IP, unsubscribe by token
  const r2 = new Map(); let etagN = 0, racing = 0;
  const signupEnv = {CARDS: {
    async get(k) { return r2.has(k) ? {body: r2.get(k).body, etag: r2.get(k).etag} : null; },
    async put(k, body, opts = {}) {
      if (racing > 0) { racing--; r2.set(k, {body: r2.get(k).body, etag: 'other-' + (++etagN)}); }   // someone else wrote first
      if (opts.onlyIf && (!r2.has(k) || r2.get(k).etag !== opts.onlyIf.etagMatches)) return null;
      r2.set(k, {body, etag: 'e' + (++etagN)}); return {};
    }}};
  const version = Object.keys(CONSENT)[0];
  const form = fields => new URLSearchParams({email: 'Ana@Example.ca', consent: 'yes', v: version, page: '/forecasts.html', ...fields}).toString();
  const signup = (body, {origin = 'https://example.test', ua = 'Mozilla/5.0', json = true, type = 'application/x-www-form-urlencoded', method = 'POST', env: e = signupEnv} = {}) => {
    const url = new URL('https://example.test/subscribe');
    const headers = {'user-agent': ua, 'content-type': type, ...(json ? {accept: 'application/json'} : {}), ...(origin ? {origin} : {})};
    return subscribe(new Request(url, {method, body: method === 'POST' ? body : undefined, headers}), e, url);
  };
  const list = () => JSON.parse(r2.get('state/subscribers.json').body);
  let res = await signup(form({}));
  assert.equal(res.status, 200); assert.equal(res.headers.get('cache-control'), 'no-store');
  const ok = await res.json();
  assert.deepEqual(ok, {ok: true, message: "You're on the list. We'll start sending round alerts and weekly forecasts soon."});
  const entry = list()['ana@example.ca'];
  assert.deepEqual(Object.keys(entry).sort(), ['consent_at', 'consent_version', 'method', 'page', 'token']);
  assert.equal(entry.consent_version, version); assert.equal(entry.page, '/forecasts.html'); assert.match(entry.token, /^[0-9a-f]{32}$/);
  assert.ok(Math.abs(Date.parse(entry.consent_at) - Date.now()) < 60000);
  res = await signup(form({email: 'ana@example.ca', page: '/evil"<x>'}));
  assert.deepEqual(await res.json(), ok, 'a repeat signup reads the same as a new one');
  assert.equal(list()['ana@example.ca'].token, entry.token, 'the first consent record is kept');
  for (const [fields, why] of [[{consent: ''}, 'unticked'], [{v: '1999-01-01'}, 'unknown wording'], [{email: 'not-an-email'}, 'bad email'],
    [{email: 'a@b'}, 'no dot'], [{email: 'x'.repeat(250) + '@b.ca'}, 'too long'], [{email: 'a b@c.ca'}, 'space'], [{email: '<script>@x.ca'}, 'markup']]) {
    res = await signup(form(fields));
    assert.equal(res.status, 400, why);
    const body = await res.json();
    assert.equal(body.ok, false, why); assert.doesNotMatch(JSON.stringify(body), /script|not-an-email|1999/, 'never echoes input');
  }
  assert.equal((await signup(form({}), {origin: 'https://evil.example'})).status, 403, 'other sites cannot post');
  assert.equal((await signup(form({}), {origin: null})).status, 403, 'no origin and no same-origin fetch header');
  assert.equal((await signup(JSON.stringify({email: 'a@b.ca'}), {type: 'application/json'})).status, 415);
  assert.equal((await signup(form({email: 'big@example.ca', pad: 'x'.repeat(3000)}))).status, 413);
  assert.equal((await signup(null, {method: 'GET'})).status, 405);
  await signup(form({email: 'bot@example.ca', website: 'http://spam.example'}));
  await signup(form({email: 'crawler@example.ca'}), {ua: 'Googlebot/2.1'});
  assert.deepEqual(Object.keys(list()), ['ana@example.ca'], 'honeypot and robots are not stored');
  res = await signup(form({email: 'ben@example.ca'}), {json: false});
  assert.equal(res.status, 200); assert.match(res.headers.get('content-type'), /text\/html/);
  assert.match(await res.text(), /You're on the list/);
  racing = 2;   // two other writes land between read and write: the signup retries and nobody is dropped
  assert.equal((await signup(form({email: 'cy@example.ca'}))).status, 200);
  assert.deepEqual(Object.keys(list()).sort(), ['ana@example.ca', 'ben@example.ca', 'cy@example.ca']);
  racing = 9;
  assert.equal((await signup(form({email: 'dee@example.ca'}))).status, 503, 'gives up after five tries');
  racing = 0;
  assert.equal((await signup(form({}), {env: {}})).status, 503);
  const fullEnv = {CARDS: {async get() { return {body: JSON.stringify(Object.fromEntries(Array.from({length: 5000}, (_, i) => [`u${i}@x.ca`, {}]))), etag: 'f'}; },
    async put() { throw new Error('must not write'); }}};
  assert.equal((await signup(form({email: 'new@example.ca'}), {env: fullEnv})).status, 503, 'the list is capped');
  const leave = (token, method = 'POST') => { const url = new URL('https://example.test/unsubscribe?token=' + token); return unsubscribe(new Request(url, {method}), signupEnv, url); };
  res = await leave(entry.token, 'GET');
  assert.equal(res.status, 200); assert.match(await res.text(), /method="post"/); assert.ok(list()['ana@example.ca'], 'opening the link removes nobody');
  assert.equal((await leave(entry.token)).status, 200);
  assert.equal(list()['ana@example.ca'], undefined, 'unsubscribed');
  assert.equal((await leave('f'.repeat(32))).status, 200, 'an unknown token reads the same');
  assert.equal((await leave('nope')).status, 400);
  assert.equal((await leave(entry.token, 'PUT')).status, 405);
  // the forms show the exact consent wording the worker records
  const appJs = fs.readFileSync('site/assets/app.js', 'utf8'), alerts = fs.readFileSync('site/alerts.html', 'utf8');
  const shown = appJs.match(/consent: \{v: '([^']+)', text: '([^']+)'\}/);
  assert.equal(CONSENT[shown[1]], shown[2], 'app.js consent wording differs from worker/index.js');
  assert.ok(alerts.includes(`name="v" value="${shown[1]}"`) && alerts.includes(CONSENT[shown[1]]), 'alerts.html consent wording differs');
  const wrangler = fs.readFileSync('wrangler.jsonc', 'utf8');
  assert.ok(wrangler.includes('"/subscribe"') && wrangler.includes('"/unsubscribe"'), 'signup routes must run in the worker');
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
  // round watch: reads the start of IRCC's feed, starts the quick round job once per new round, polite conditional requests
  assert.equal(newestDraw('{"rounds":[{"drawNumber":"391","x":1},{"drawNumber":"390"}'), '391');
  assert.equal(newestDraw('{"rounds":[{"drawNumber":"91b"},{"drawNumber":"91a"},{"drawNumber":"90"}'), '91b');
  assert.equal(newestDraw('{"rounds":['), null);
  const watchStore = new Map();
  const watchBucket = {async get(k) { return watchStore.has(k) ? {body: watchStore.get(k)} : null; }, async put(k, v) { watchStore.set(k, v); }};
  const sent = [];
  const fakeFeed = (newest, {status = 200, dispatch = 204, asOn = 'December 21, 2026'} = {}) => async (url, init = {}) => {
    if (url.includes('canada.ca')) {
      sent.push(['feed', init.headers['if-none-match'] || null]);
      if (status !== 200) return new Response(null, {status});
      const body = `{"classes":"","rounds":[{"drawNumber":"${newest}","drawDate":"2027-01-06","drawDistributionAsOn":"${asOn}"},{"drawNumber":"${Number(newest) - 1}"}` + ' '.repeat(40000) + ']}';
      return new Response(body, {headers: {etag: '"v' + newest + '"'}});
    }
    sent.push([init.method, url.split('/workflows/')[1]]);
    return new Response(null, {status: dispatch});
  };
  const wenv = {CARDS: watchBucket, GH_DISPATCH_TOKEN: 't'};
  assert.equal(await roundWatch({CARDS: watchBucket}, tue, fakeFeed('390')), null, 'no token: nothing read');
  let w = await roundWatch(wenv, tue, fakeFeed('390'));
  assert.equal(w.newest, '390'); assert.equal(w.started, undefined, 'first tick only remembers the round');
  w = await roundWatch(wenv, tue, fakeFeed('390', {status: 304}));
  assert.deepEqual(sent.at(-1), ['feed', '"v390"'], 'conditional request with the saved etag');
  assert.equal(w.feed, 304); assert.equal(w.newest, '390');
  sent.length = 0;
  w = await roundWatch(wenv, tue, fakeFeed('391', {dispatch: 500}));
  assert.equal(w.newest, '390', 'a failed start is retried on the next tick');
  sent.length = 0;
  w = await roundWatch(wenv, tue, fakeFeed('391'));
  assert.deepEqual(sent.slice(1), [['POST', 'round-quick.yml/dispatches'], ['POST', 'machine.yml/dispatches']]);
  assert.equal(w.newest, '391'); assert.deepEqual(w.started, {'round-quick.yml': 204, 'machine.yml': 204});
  sent.length = 0;
  await roundWatch(wenv, tue, fakeFeed('391'));
  assert.equal(sent.filter(x => x[0] === 'POST').length, 0, 'the same round starts nothing twice');
  sent.length = 0;
  w = await roundWatch(wenv, tue, fakeFeed('391', {asOn: 'December 28, 2026'}));
  assert.deepEqual(sent.filter(x => x[0] === 'POST'), [['POST', 'machine.yml/dispatches']], 'a new pool snapshot alone starts the machine');
  assert.equal(w.snapshot, 'December 28, 2026');
  sent.length = 0;
  await roundWatch(wenv, tue, fakeFeed('391', {asOn: 'December 28, 2026'}));
  assert.equal(sent.filter(x => x[0] === 'POST').length, 0, 'the same snapshot starts nothing twice');
  w = await roundWatch(wenv, tue, fakeFeed('392', {asOn: 'January 4, 2027'}));
  assert.equal(sent.filter(x => x[0] === 'POST').length, 2, 'a round with its snapshot starts the round jobs once, not a third run');
  assert.equal(w.snapshot, 'January 4, 2027');
  assert.equal(newestSnapshot('{"rounds":[{"drawNumber":"1"}'), null);
  const cron = JSON.parse(wrangler.replace(/^\s*\/\/.*$/gm, '')).triggers.crons;
  assert.deepEqual(cron, ['*/5 * * * *'], 'round watch every 5 minutes; the heartbeat keeps its 30-minute ticks inside it');
  console.log('worker cards ok');
})().catch(e => { console.error(e); process.exit(1); });
