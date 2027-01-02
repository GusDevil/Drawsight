const PUBLIC_DATA = new Set([
  'categories_2026.json', 'challenger.json', 'challenger_record.json', 'flags.json', 'forecasts.json',
  'highwage_2026.json', 'meta.json', 'noc_2021.json', 'phase.json', 'pool.json', 'rounds.json',
  'scorecard.json', 'wayback.json', 'week.json',
]);

async function anonymizeSources(data) {
  const entries = [], ids = new Map();
  function collect(value) {
    if (!value || typeof value !== 'object') return;
    if (typeof value.source === 'string' && value.source &&
        !/^Saved model [0-9a-f]{16}$/.test(value.source)) {
      entries.push([value, value.source]);
      if (!ids.has(value.source)) {
        ids.set(value.source, crypto.subtle.digest('SHA-256', new TextEncoder().encode(value.source)));
      }
    }
    if (typeof value.label === 'string' && typeof value.family === 'string') value.label = value.family;
    for (const child of Object.values(value)) collect(child);
  }
  collect(data);
  const hashes = new Map(await Promise.all([...ids].map(async ([name, digest]) => {
    const bytes = new Uint8Array(await digest);
    return [name, 'Saved model ' + Array.from(bytes.slice(0, 8), b => b.toString(16).padStart(2, '0')).join('')];
  })));
  for (const [object, source] of entries) object.source = hashes.get(source);
}

async function publicData(name, data) {
  if (name === 'forecasts.json') {
    const hc = data.healthcare;
    if (hc) {
      // per-score cutoff distributions (blend, equation model, both corners): every score's chance and stress range (Dec 23)
      const fields = ['date', 'main_date', 'cut3500', 'cut3500_best', 'cut3500_worst',
        'pmf', 'pmf_main', 'pmf_corner_worst', 'pmf_corner_best'];
      data.healthcare = {by_week: (hc.by_week || []).map(row =>
        Object.fromEntries(fields.filter(key => key in row).map(key => [key, row[key]]))),
      p_round_in_week: hc.p_round_in_week};
      if (hc.tie_lags_days) data.healthcare.tie_lags_days = hc.tie_lags_days;   // IRCC tie-break timing of past healthcare rounds
    }
    delete data.week_call;
    for (const entry of Object.values(data.types || {})) delete entry.method;
  } else if (name === 'wayback.json') {
    delete data.logged;
  } else if (name === 'scorecard.json') {
    delete data.calibration;
  } else if (name === 'meta.json') {
    data.review = data.review && data.review.length ? ['Some forecasts are under review.'] : [];
  } else if (name === 'week.json') {
    for (const week of [data.this_week, data.next_week]) {
      for (const entry of (week && week.expected) || []) {
        delete entry.method;
        delete entry.s_later;
      }
    }
  }
  if (['forecasts.json', 'week.json', 'wayback.json', 'scorecard.json'].includes(name)) {
    await anonymizeSources(data);
  }
  return data;
}

// ---------- social cards: images for Instagram and other platforms, stored in the drawsight-cards R2 bucket ----------
// Anyone may read a card. Only this repository's GitHub Actions on main may upload or delete one: the request carries a
// GitHub OIDC token, checked here against GitHub's published keys, so no shared secret exists anywhere.
const GH_ISSUER = 'https://token.actions.githubusercontent.com';
const CARD_AUDIENCE = 'drawsight-cards';
const REPO_ID = '1490621621';   // GusDevil/Drawsight (stable across renames)
const CARD_PATH = /^\/cards\/[a-z0-9][a-z0-9-]{0,120}\.(jpg|mp4)$/;   // .mp4: Reels Instagram fetches (video_url)
const MAX_CARD_BYTES = 8 * 1024 * 1024;
const MAX_REEL_BYTES = 30 * 1024 * 1024;   // our Reels are about 6 MB after ig_safe; a low cap keeps isolate memory safe
let githubKeys = null, githubKeysAt = 0;

function b64url(text) {
  text = text.replace(/-/g, '+').replace(/_/g, '/');
  while (text.length % 4) text += '=';
  return Uint8Array.from(atob(text), c => c.charCodeAt(0));
}

async function verifyGithubToken(auth, keys, now = Date.now() / 1000) {
  const m = /^Bearer ([\w-]+)\.([\w-]+)\.([\w-]+)$/.exec(auth || '');
  if (!m) return false;
  let header, claims;
  try {
    header = JSON.parse(new TextDecoder().decode(b64url(m[1])));
    claims = JSON.parse(new TextDecoder().decode(b64url(m[2])));
  } catch { return false; }
  if (header.alg !== 'RS256') return false;
  const find = list => list.find(k => k.kid === header.kid && k.kty === 'RSA');
  const jwk = find(await keys()) || find(await keys(true));   // unknown key id: GitHub may have rotated its keys
  if (!jwk) return false;
  const key = await crypto.subtle.importKey('jwk', {kty: 'RSA', n: jwk.n, e: jwk.e, alg: 'RS256', ext: true},
    {name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256'}, false, ['verify']);
  const signed = await crypto.subtle.verify('RSASSA-PKCS1-v1_5', key, b64url(m[3]), new TextEncoder().encode(m[1] + '.' + m[2]));
  return signed && claims.iss === GH_ISSUER && claims.aud === CARD_AUDIENCE && String(claims.repository_id) === REPO_ID
    && claims.ref === 'refs/heads/main' && typeof claims.exp === 'number' && claims.exp > now && (claims.nbf || 0) <= now + 60;
}

async function githubJwks(refresh = false) {
  if (!githubKeys || (refresh && Date.now() - githubKeysAt > 600000)) {   // refetch at most every 10 minutes
    githubKeysAt = Date.now();
    const response = await fetch(GH_ISSUER + '/.well-known/jwks', {headers: {accept: 'application/json'}});
    if (!response.ok) throw new Error('GitHub keys unavailable');
    githubKeys = (await response.json()).keys || [];
  }
  return githubKeys;
}

async function cards(request, env, path, keys = githubJwks) {
  if (!env.CARDS) return new Response('Cards unavailable', {status: 503});
  if (!CARD_PATH.test(path)) return new Response('Not found', {status: 404});
  const key = path.slice(1);
  if (request.method === 'GET' || request.method === 'HEAD') {
    const object = await env.CARDS.get(key);
    if (!object) return new Response('Not found', {status: 404});
    return new Response(request.method === 'HEAD' ? null : object.body, {headers: {
      'content-type': key.endsWith('.mp4') ? 'video/mp4' : 'image/jpeg', 'cache-control': 'public, max-age=31536000, immutable', 'x-content-type-options': 'nosniff'}});
  }
  if (request.method !== 'PUT' && request.method !== 'DELETE') return new Response('Method not allowed', {status: 405});
  const auth = request.headers.get('authorization');
  let ok = false;
  try { ok = await verifyGithubToken(auth, keys); }
  catch { return new Response('Cannot verify', {status: 503}); }
  if (!ok) return new Response('Forbidden', {status: 403});
  if (request.method === 'DELETE') { await env.CARDS.delete(key); return new Response(null, {status: 204}); }
  const body = await readCapped(request, key.endsWith('.mp4') ? MAX_REEL_BYTES : MAX_CARD_BYTES);
  if (!body) return new Response('Too large', {status: 413});
  if (key.endsWith('.mp4')) {   // an MP4 Reel: 'ftyp' box at byte 4
    const box = body.length >= 4 ? new DataView(body.buffer, body.byteOffset, 4).getUint32(0) : 0;   // the ftyp box's own size
    if (body.length < 16 || String.fromCharCode(...body.slice(4, 8)) !== 'ftyp' || box < 16 || box > body.length) {
      return new Response('An MP4 video is required', {status: 400});
    }
    await env.CARDS.put(key, body, {httpMetadata: {contentType: 'video/mp4'}});
    return new Response(null, {status: 201});
  }
  if (!body.length || body.length > MAX_CARD_BYTES || body[0] !== 0xFF || body[1] !== 0xD8 || body[2] !== 0xFF) {
    return new Response('A JPEG card is required', {status: 400});
  }
  await env.CARDS.put(key, body, {httpMetadata: {contentType: 'image/jpeg'}});
  return new Response(null, {status: 201});
}

// The request body, read chunk by chunk and abandoned as soon as it passes `max` bytes, so an oversized
// upload never sits whole in the isolate's shared memory. Null when it is too large.
async function readCapped(request, max) {
  if (Number(request.headers.get('content-length') || 0) > max) return null;
  if (!request.body) return new Uint8Array(0);
  const reader = request.body.getReader(), parts = [];
  let size = 0;
  for (;;) {
    const {done, value} = await reader.read();
    if (done) break;
    size += value.length;
    if (size > max) { await reader.cancel(); return null; }
    parts.push(value);
  }
  const out = new Uint8Array(size);
  let at = 0;
  for (const part of parts) { out.set(part, at); at += part.length; }
  return out;
}

// Private machine state (e.g. what was already posted where a platform cannot be read back), also in the
// drawsight-cards bucket under state/. Every read and write needs the same GitHub OIDC token as card uploads.
const STATE_PATH = /^\/state\/[a-z0-9][a-z0-9-]{0,60}\.json$/;
const MAX_STATE_BYTES = 256 * 1024;

async function state(request, env, path, keys = githubJwks) {
  if (!env.CARDS) return new Response('State unavailable', {status: 503});
  if (!STATE_PATH.test(path)) return new Response('Not found', {status: 404});
  if (!['GET', 'PUT'].includes(request.method)) return new Response('Method not allowed', {status: 405});
  let ok = false;
  try { ok = await verifyGithubToken(request.headers.get('authorization'), keys); }
  catch { return new Response('Cannot verify', {status: 503}); }
  if (!ok) return new Response('Forbidden', {status: 403});
  const key = path.slice(1);
  const headers = {'content-type': 'application/json', 'cache-control': 'private, no-store'};
  if (request.method === 'GET') {
    const object = await env.CARDS.get(key);
    return object ? new Response(object.body, {headers}) : new Response('{}', {headers});
  }
  const body = await request.text();
  if (body.length > MAX_STATE_BYTES) return new Response('Too large', {status: 413});
  try { JSON.parse(body); } catch { return new Response('JSON required', {status: 400}); }
  await env.CARDS.put(key, body, {httpMetadata: {contentType: 'application/json'}});
  return new Response(null, {status: 204});
}

// Social links go through /go/<platform>/<post>/<page>: one click is counted (for the machine's results report) and
// the visitor lands on the page. Only our own pages are allowed (no open redirect); link-preview robots are not counted.
const GO_PATH = /^\/go\/(fb|ig|th|bs|tg|yt|tt)\/([a-z0-9-]{1,40})\/([a-z0-9-]{0,60}(?:\.html)?)$/;
const ROBOT = /bot|crawl|spider|slurp|facebookexternalhit|facebot|preview|whatsapp|telegram|bluesky|cardyb|embedly|curl|python/i;
const CLICK_DAYS = 60;

async function go(request, env, path, ctx) {
  const m = GO_PATH.exec(path);
  if (!m) return Response.redirect(new URL('/', request.url).toString(), 302);
  const [, src, post, page] = m;
  // Land on the URL Cloudflare serves (it answers /page.html with a 307 to /page), saving a redirect per click
  const target = new URL('/' + page.replace(/^index\.html$/, '').replace(/\.html$/, ''), request.url);
  target.search = new URLSearchParams({utm_source: src, utm_medium: 'social', utm_campaign: post}).toString();
  if (env.CARDS && !ROBOT.test(request.headers.get('user-agent') || '')) {
    // shortcut: read-modify-write can drop a click when two land at once; fine at this volume, use a Durable Object if traffic grows
    const count = (async () => {
      const object = await env.CARDS.get('state/clicks.json');
      const clicks = object ? JSON.parse(await new Response(object.body).text()) : {};
      const day = new Date().toISOString().slice(0, 10), key = `${src}/${post}/${page}`;
      clicks[day] = clicks[day] || {}; clicks[day][key] = (clicks[day][key] || 0) + 1;
      for (const d of Object.keys(clicks).sort().slice(0, -CLICK_DAYS)) delete clicks[d];
      await env.CARDS.put('state/clicks.json', JSON.stringify(clicks), {httpMetadata: {contentType: 'application/json'}});
    })().catch(error => console.error('Click not counted', error));
    if (ctx && ctx.waitUntil) ctx.waitUntil(count); else await count;
  }
  return new Response(null, {status: 302, headers: {location: target.toString(), 'cache-control': 'private, no-store'}});
}

// Anonymous site totals: a page view or a calculator use adds 1 to a daily count (no cookies, no IDs, no IP kept), with the
// social platform that brought the visit, so the machine can see which posts bring useful visits, not just clicks.
const HIT_EVENTS = new Set(['view', 'calc']);
const HIT_SOURCES = new Set(['fb', 'ig', 'th', 'bs', 'tg', 'yt', 'tt', 'direct']);

async function hit(request, env, ctx) {
  if (request.method !== 'POST') return new Response('Method not allowed', {status: 405});
  const text = (await request.text()).slice(0, 300);
  let body; try { body = JSON.parse(text); } catch { return new Response(null, {status: 204}); }
  const page = String(body.p || ''), event = String(body.e || '');
  if (!HIT_EVENTS.has(event) || !/^[a-z0-9-]{1,40}$/.test(page) || !env.CARDS || ROBOT.test(request.headers.get('user-agent') || '')) {
    return new Response(null, {status: 204});
  }
  const src = HIT_SOURCES.has(String(body.s)) ? String(body.s) : 'other';
  // shortcut: read-modify-write can drop a count when two land at once; move to Workers Analytics Engine or D1 past ~30k views a day
  const add = (async () => {
    const object = await env.CARDS.get('state/visits.json');
    const visits = object ? JSON.parse(await new Response(object.body).text()) : {};
    const day = new Date().toISOString().slice(0, 10), key = `${event}/${page}/${src}`;
    visits[day] = visits[day] || {}; visits[day][key] = (visits[day][key] || 0) + 1;
    for (const d of Object.keys(visits).sort().slice(0, -CLICK_DAYS)) delete visits[d];
    await env.CARDS.put('state/visits.json', JSON.stringify(visits), {httpMetadata: {contentType: 'application/json'}});
  })().catch(error => console.error('Visit not counted', error));
  if (ctx && ctx.waitUntil) ctx.waitUntil(add); else await add;
  return new Response(null, {status: 204, headers: {'cache-control': 'no-store'}});
}

// ---------- email signup: express consent under Canada's anti-spam law (CASL), kept in the private state/subscribers.json ----------
// The exact wording a visitor ticked, by version; the site's forms send the version and tests/worker_cards_test.js checks that the
// forms show this same text. Changing the wording means adding a new version here, never editing an old one (proof of consent).
const CONSENT = {
  '2026-12-28': 'Yes, email me Express Entry round alerts and weekly forecasts from DrawSight (expressentrydrawsight.com, contact@expressentrydrawsight.com). I can unsubscribe at any time.',
};
const SUBSCRIBERS = 'state/subscribers.json';
const MAX_SUBSCRIBERS = 5000;   // about 1 MB of JSON; past this the form says the list is full rather than growing the file without end
const EMAIL = /^[a-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$/;
const SIGNUP_PAGE = /^\/[a-z0-9-]{0,60}(?:\.html)?$/;
const TOKEN = /^[0-9a-f]{32}$/;
const OK_SIGNUP = "You're on the list. We'll start sending round alerts and weekly forecasts soon.";

function noticePage(title, message, status = 200) {
  const esc = s => s.replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  return new Response(`<!DOCTYPE html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>${esc(title)} | DrawSight</title><link rel="stylesheet" href="/assets/style.css"></head>
<body><main id="main"><div class="wrap"><h1>${esc(title)}</h1>${message}<p><a href="/">Back to DrawSight</a></p></div></main></body></html>`,
  {status, headers: {'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-robots-tag': 'noindex'}});
}

async function readSubscribers(env) {
  const object = await env.CARDS.get(SUBSCRIBERS);
  return object ? {list: JSON.parse(await new Response(object.body).text()), etag: object.etag} : {list: {}, etag: null};
}

// Read, change, write back only if nobody wrote in between (R2's etag condition), so two signups at once cannot drop one.
async function changeSubscribers(env, change) {
  for (let attempt = 0; attempt < 5; attempt++) {
    const {list, etag} = await readSubscribers(env);
    const result = change(list);
    if (!result.write) return result;
    // shortcut: the very first write has no etag to check, so two first-ever signups in the same instant could keep only one
    const written = await env.CARDS.put(SUBSCRIBERS, JSON.stringify(list),
      {httpMetadata: {contentType: 'application/json'}, ...(etag ? {onlyIf: {etagMatches: etag}} : {})});
    if (written) return result;
  }
  return {busy: true};
}

async function subscribe(request, env, url) {
  const json = (request.headers.get('accept') || '').includes('application/json');
  const reply = (ok, message, status) => json
    ? new Response(JSON.stringify({ok, message}), {status, headers: {'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store'}})
    : noticePage(ok ? 'Signed up' : 'Not signed up', `<p>${message}</p>`, status);
  if (request.method !== 'POST') return new Response('Method not allowed', {status: 405, headers: {allow: 'POST'}});
  const origin = request.headers.get('origin');
  if (origin ? origin !== url.origin : request.headers.get('sec-fetch-site') !== 'same-origin') {
    return reply(false, 'Please sign up from the form on expressentrydrawsight.com.', 403);
  }
  if (!(request.headers.get('content-type') || '').startsWith('application/x-www-form-urlencoded')) {
    return reply(false, 'Please use the signup form.', 415);
  }
  const text = await request.text();
  if (text.length > 2048) return reply(false, 'Please use the signup form.', 413);
  const form = new URLSearchParams(text);
  // honeypot field or a robot: answer as if it worked and keep nothing
  if (form.get('website') || ROBOT.test(request.headers.get('user-agent') || '')) return reply(true, OK_SIGNUP, 200);
  const email = (form.get('email') || '').trim().toLowerCase(), version = form.get('v') || '';
  if (email.length > 254 || !EMAIL.test(email)) return reply(false, 'Please enter a valid email address.', 400);
  if (form.get('consent') !== 'yes' || !Object.hasOwn(CONSENT, version)) {
    return reply(false, 'Please tick the box to agree to receive the emails.', 400);
  }
  if (!env.CARDS) return reply(false, 'Signup is not available right now. Please try again later.', 503);
  const page = SIGNUP_PAGE.test(form.get('page') || '') ? form.get('page') : '/';
  const token = Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('');
  const result = await changeSubscribers(env, list => {
    if (Object.hasOwn(list, email)) return {};   // already on the list: keep the first consent record, and say the same as a new signup
    if (Object.keys(list).length >= MAX_SUBSCRIBERS) return {full: true};
    // proof of consent: when, which exact wording, where and how; no IP address or other detail is kept
    list[email] = {consent_at: new Date().toISOString(), consent_version: version, page, method: 'web form, unticked checkbox', token};
    return {write: true};
  }).catch(error => { console.error('Signup not saved', error); return {busy: true}; });
  if (result.full) return reply(false, 'The list is full for now. Please follow DrawSight on Telegram for round alerts.', 503);
  if (result.busy) return reply(false, 'Signup is not available right now. Please try again later.', 503);
  return reply(true, OK_SIGNUP, 200);
}

// The link in every email: GET shows a button (so mail scanners that open links do not unsubscribe anyone), POST removes the
// entry, which also serves one-click unsubscribe (RFC 8058) from mail apps. The answer is the same whether the token was known.
async function unsubscribe(request, env, url) {
  if (!['GET', 'POST'].includes(request.method)) return new Response('Method not allowed', {status: 405, headers: {allow: 'GET, POST'}});
  const token = url.searchParams.get('token') || '';
  if (!TOKEN.test(token)) return noticePage('Unsubscribe', '<p>This unsubscribe link is not complete. Please email contact@expressentrydrawsight.com and we will remove you.</p>', 400);
  if (request.method === 'GET') {
    return noticePage('Unsubscribe', `<p>Stop all DrawSight emails to this address?</p><form method="post" action="/unsubscribe?token=${token}"><button class="btn primary" type="submit">Unsubscribe</button></form>`);
  }
  if (!env.CARDS) return noticePage('Unsubscribe', '<p>Please try again later, or email contact@expressentrydrawsight.com and we will remove you.</p>', 503);
  const result = await changeSubscribers(env, list => {
    const email = Object.keys(list).find(key => list[key].token === token);
    if (!email) return {};
    delete list[email];
    return {write: true};
  }).catch(error => { console.error('Unsubscribe not saved', error); return {busy: true}; });
  if (result.busy) return noticePage('Unsubscribe', '<p>Please try again later, or email contact@expressentrydrawsight.com and we will remove you.</p>', 503);
  return noticePage('Unsubscribed', '<p>You will not get any more DrawSight emails at this address.</p>');
}

// ---------- heartbeat: GitHub drops scheduled runs under load (Dec 25-26 2026: 0 of 5 hourly social slots and 2 of 22 weekday machine
// slots ran), so every 30 minutes this starts the posting run when it has not run for 55 minutes, and a machine check in the machine's
// weekday hours when the machine has not run for 40. Does nothing until the GH_DISPATCH_TOKEN secret exists (a fine-grained token for
// this repository only, Actions: read and write). Only starts runs; never passes secrets or content.
const GH_API = 'https://api.github.com/repos/GusDevil/Drawsight/actions/workflows';
const BUSY = new Set(['queued', 'in_progress', 'waiting', 'pending', 'requested']);
const toronto = now => {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', {timeZone: 'America/Toronto', weekday: 'short', hour: 'numeric', hourCycle: 'h23'})
    .formatToParts(now).map(x => [x.type, x.value]));
  return {weekday: p.weekday, hour: Number(p.hour)};
};
const BEAT = [
  {file: 'social.yml', minutes: 55, inputs: {}, when: () => true},
  // the machine's own schedule: every 30 minutes, 8:00 to 22:30 Toronto time, Monday to Friday
  {file: 'machine.yml', minutes: 40, inputs: {mode: 'check'},
   when: now => { const t = toronto(now); return !['Sat', 'Sun'].includes(t.weekday) && t.hour >= 8 && t.hour <= 22; }},
];

async function heartbeat(env, now = new Date(), fetchFn = fetch) {
  const started = [], checks = [];
  if (env.GH_DISPATCH_TOKEN) {
    const headers = {authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`, accept: 'application/vnd.github+json',
      'user-agent': 'drawsight-heartbeat', 'x-github-api-version': '2022-11-28'};
    for (const job of BEAT) {
      if (!job.when(now)) continue;
      const res = await fetchFn(`${GH_API}/${job.file}/runs?per_page=1`, {headers});
      const check = {file: job.file, read: res.status};
      checks.push(check);
      if (!res.ok) { console.error('Heartbeat could not read runs', job.file, res.status); continue; }
      const run = ((await res.json()).workflow_runs || [])[0];
      if (run) check.minutes_since = Math.round((now - new Date(run.created_at)) / 60000);
      if (run && (BUSY.has(run.status) || now - new Date(run.created_at) < job.minutes * 60000)) continue;
      const sent = await fetchFn(`${GH_API}/${job.file}/dispatches`, {method: 'POST', headers: {...headers, 'content-type': 'application/json'},
        body: JSON.stringify({ref: 'main', inputs: job.inputs})});
      check.start = sent.status;
      if (sent.status === 204) started.push(job.file);
      else console.error('Heartbeat could not start', job.file, sent.status);
    }
  }
  // the posting run reads this (private machine state) and warns when ticks stop, the key is missing or GitHub refuses it
  if (env.CARDS) await env.CARDS.put('state/heartbeat.json', JSON.stringify({at: now.toISOString(), key: !!env.GH_DISPATCH_TOKEN, checks, started}),
    {httpMetadata: {contentType: 'application/json'}}).catch(error => console.error('Heartbeat not recorded', error));
  return started;
}

// ---------- round watch: IRCC publishes a round with no set time, and the machine's own checks run every 30 minutes (and wait behind
// long simulation runs). Every 5 minutes this reads the start of IRCC's rounds feed (newest round first) and, when the newest draw
// number changes, starts the quick round job (posts the result within minutes) and a machine check (learns from it). Polite to
// canada.ca: one small conditional request per tick, about 290 a day. Does nothing until the GH_DISPATCH_TOKEN secret exists.
const IRCC_FEED = 'https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json';
const FEED_HEAD_BYTES = 32 * 1024;   // the newest ~15 rounds; IRCC lists the newest first
const WATCH_STATE = 'state/round-watch.json';
const WATCH_STARTS = [{file: 'round-quick.yml', inputs: {}}, {file: 'machine.yml', inputs: {mode: 'check'}}];
const drawBase = n => Number(String(n).replace(/[ab]$/, ''));

async function feedHead(response) {
  // reads only the first part of the feed, so a tick stays well inside the Worker's CPU limit
  const reader = response.body.getReader(), decoder = new TextDecoder();
  let text = '';
  while (text.length < FEED_HEAD_BYTES) {
    const {done, value} = await reader.read();
    if (done) break;
    text += decoder.decode(value, {stream: true});
  }
  await reader.cancel().catch(() => {});
  return text;
}

// the pool snapshot date of the newest round in the feed: IRCC can publish a new snapshot without a new round (owner, 2026-12-29:
// a snapshot sets off the machine as fast as a round does)
function newestSnapshot(text) {
  const m = text.match(/"drawDistributionAsOn"\s*:\s*"([^"]+)"/);
  return m ? m[1] : null;
}

function newestDraw(text) {
  const numbers = [...text.matchAll(/"drawNumber"\s*:\s*"?(\d+[ab]?)"?/g)].map(m => m[1]);
  return numbers.length ? numbers.reduce((a, b) => (drawBase(b) > drawBase(a) || (drawBase(b) === drawBase(a) && b > a) ? b : a)) : null;
}

async function roundWatch(env, now = new Date(), fetchFn = fetch) {
  if (!env.CARDS || !env.GH_DISPATCH_TOKEN) return null;
  const saved = await env.CARDS.get(WATCH_STATE).then(o => o ? new Response(o.body).json() : {}).catch(() => ({}));
  const headers = {'user-agent': 'DrawSight/1.0 (Express Entry forecasts; +https://expressentrydrawsight.com; contact@expressentrydrawsight.com)',
    accept: 'application/json'};
  if (saved.etag) headers['if-none-match'] = saved.etag;
  if (saved.modified) headers['if-modified-since'] = saved.modified;
  const record = {...saved, at: now.toISOString()};
  let response;
  try { response = await fetchFn(IRCC_FEED, {headers, redirect: 'manual'}); }
  catch (error) { console.error('Round watch: IRCC feed did not answer', String(error)); record.feed = 'unreachable'; }
  if (response) {
    record.feed = response.status;
    if (response.status === 200) {
      record.etag = response.headers.get('etag') || undefined;
      record.modified = response.headers.get('last-modified') || undefined;
      const head = await feedHead(response);
      const newest = newestDraw(head), snapshot = newestSnapshot(head);
      const gh = {authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`, accept: 'application/vnd.github+json', 'content-type': 'application/json',
        'user-agent': 'drawsight-round-watch', 'x-github-api-version': '2022-11-28'};
      const newRound = newest && saved.newest && (drawBase(newest) > drawBase(saved.newest) || (drawBase(newest) === drawBase(saved.newest) && newest > saved.newest));
      if (snapshot && !saved.snapshot) record.snapshot = snapshot;   // first sight: remember it, start nothing
      else if (snapshot && snapshot !== saved.snapshot && !newRound) {   // a new pool snapshot with no new round: the machine records it and re-forecasts
        const sent = await fetchFn(`${GH_API}/machine.yml/dispatches`, {method: 'POST', headers: gh, body: JSON.stringify({ref: 'main', inputs: {mode: 'check'}})})
          .then(r => r.status).catch(() => 'failed');
        record.snapshot_started = sent;
        if (sent === 204) { record.snapshot = snapshot; record.snapshot_found_at = now.toISOString(); }
        else console.error('Round watch could not start the machine for a new pool snapshot', sent);
        console.log('Round watch: new pool snapshot', snapshot, sent);
      }
      if (!newest) console.error('Round watch: no draw number at the start of the feed');
      else if (!saved.newest) record.newest = newest;   // first tick: remember the current round, start nothing
      else if (drawBase(newest) > drawBase(saved.newest) || (drawBase(newest) === drawBase(saved.newest) && newest > saved.newest)) {
        record.started = {};
        for (const job of WATCH_STARTS) {
          const sent = await fetchFn(`${GH_API}/${job.file}/dispatches`, {method: 'POST', headers: gh, body: JSON.stringify({ref: 'main', inputs: job.inputs})})
            .then(r => r.status).catch(() => 'failed');
          record.started[job.file] = sent;
          if (sent !== 204) console.error('Round watch could not start', job.file, sent);
        }
        // the round counts as handled only once the quick job is started; otherwise the next tick tries again
        if (record.started['round-quick.yml'] === 204) { record.newest = newest; record.found_at = now.toISOString(); if (snapshot) record.snapshot = snapshot; }
        console.log('Round watch: new round', newest, JSON.stringify(record.started));
      }
    } else if (response.status !== 304) {
      await response.body?.cancel().catch(() => {});
      console.error('Round watch: IRCC feed answered', response.status);
    }
  }
  await env.CARDS.put(WATCH_STATE, JSON.stringify(record), {httpMetadata: {contentType: 'application/json'}})
    .catch(error => console.error('Round watch not recorded', error));
  return record;
}

const IRCC_ROUNDS = 'https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/rounds-invitations.html';

function icsEscape(value) {
  return String(value).replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r\n|\r|\n/g, '\\n');
}

// RFC 5545 folding: at most 75 octets per line, never splitting a UTF-8 character.
function icsFold(line) {
  const encoder = new TextEncoder();
  const out = [];
  let current = '', size = 0;
  for (const ch of line) {
    const width = encoder.encode(ch).length;
    if (size + width > (out.length ? 74 : 75)) { out.push(current); current = ''; size = 0; }
    current += ch;
    size += width;
  }
  out.push(current);
  return out.join('\r\n ');
}

function icsDay(iso, offset = 0) {
  const d = new Date(iso + 'T00:00:00Z');
  d.setUTCDate(d.getUTCDate() + offset);
  return d.toISOString().slice(0, 10).replace(/-/g, '');
}

function icsEvent(uid, stamp, day, summary, description, url) {
  return ['BEGIN:VEVENT', `UID:${uid}@expressentrydrawsight.com`, `DTSTAMP:${stamp}`,
    `DTSTART;VALUE=DATE:${icsDay(day)}`, `DTEND;VALUE=DATE:${icsDay(day, 1)}`,
    `SUMMARY:${icsEscape(summary)}`, `DESCRIPTION:${icsEscape(description)}`, `URL:${url}`,
    'TRANSP:TRANSPARENT', 'END:VEVENT'];
}

// Confirmed rounds only (plus the weekly forecast note in the all-streams feed); never predicted draw days.
function buildIcs(rounds, week, stream = null) {
  if (!Array.isArray(rounds)) throw new Error('rounds must be an array');
  const valid = rounds.filter(r => r && Number.isInteger(r.n) && r.n > 0 && /^\d{4}-\d{2}-\d{2}$/.test(r.date)
    && typeof r.type === 'string' && typeof r.name === 'string' && (!stream || r.type.toLowerCase() === stream));
  const recent = valid.sort((a, b) => b.date.localeCompare(a.date) || b.n - a.n);
  const title = stream ? `DrawSight: confirmed ${recent[0]?.type || stream} rounds` : 'DrawSight: confirmed Express Entry rounds';
  const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//DrawSight//Express Entry rounds//EN', 'CALSCALE:GREGORIAN',
    'METHOD:PUBLISH', `X-WR-CALNAME:${icsEscape(title)}`,
    'X-WR-CALDESC:Confirmed IRCC rounds republished by DrawSight. No predicted draw days: IRCC does not publish them.',
    'REFRESH-INTERVAL;VALUE=DURATION:PT1H', 'X-PUBLISHED-TTL:PT1H'];
  for (const r of recent) {
    const size = Number.isInteger(r.size) ? r.size.toLocaleString('en-CA') : 'unavailable';
    lines.push(...icsEvent(`ircc-round-${r.n}-${r.type}`, icsDay(r.date) + 'T000000Z', r.date,
      `IRCC round ${r.n}: ${r.name}` + (Number.isInteger(r.cutoff) ? `, cutoff ${r.cutoff}` : ''),
      `Draw date: ${r.date}. Invitations: ${size}. Source: IRCC rounds page ${IRCC_ROUNDS} (independently republished by DrawSight; check official results for confirmation).`,
      IRCC_ROUNDS));
  }
  const monday = week?.next_week?.monday || week?.this_week?.monday;
  if (!stream && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(week?.made_at || '') && /^\d{4}-\d{2}-\d{2}$/.test(monday || '')) {
    const made = week.made_at;
    lines.push(...icsEvent(`forecast-updated-${monday}`, made.slice(0, 10).replace(/-/g, '') + 'T' + made.slice(11, 13) + made.slice(14, 16) + '00Z',
      made.slice(0, 10), 'DrawSight forecast updated',
      `DrawSight's independent estimates for the week of ${monday} were updated. Estimates, not IRCC announcements. IRCC does not publish draw dates.`,
      'https://expressentrydrawsight.com/'));
  }
  lines.push('END:VCALENDAR');
  return lines.map(line => icsFold(line) + '\r\n').join('');
}

async function calendar(request, env, path) {
  const match = /^\/cal\/([a-z0-9-]+)\.ics$/i.exec(path);
  if (!match || !['GET', 'HEAD'].includes(request.method)) return new Response('Not found', {status: 404});
  const stream = match[1].toLowerCase() === 'all' ? null : match[1].toLowerCase();
  const read = async name => {
    const response = await env.ASSETS.fetch(new Request(new URL('/data/' + name, request.url), {method: 'GET'}));
    if (!response.ok) throw new Error(name + ' unavailable');
    return response.json();
  };
  let body;
  try {
    const [rounds, week] = await Promise.all([read('rounds.json'), stream ? null : read('week.json').catch(() => null)]);
    if (stream && !rounds.some(r => typeof r?.type === 'string' && r.type.toLowerCase() === stream)) {
      return new Response('Not found', {status: 404});
    }
    body = buildIcs(rounds, week, stream);
  } catch (error) {
    console.error('Calendar could not be prepared', error);
    return new Response('Calendar temporarily unavailable', {status: 502, headers: {'cache-control': 'no-store'}});
  }
  return new Response(request.method === 'HEAD' ? null : body, {headers: {
    'content-type': 'text/calendar; charset=utf-8', 'cache-control': 'public, max-age=900', 'x-content-type-options': 'nosniff'}});
}

export { buildIcs, icsEscape, icsFold, calendar, publicData, verifyGithubToken, cards, state, go, hit, heartbeat, roundWatch, newestDraw, newestSnapshot, subscribe, unsubscribe, CONSENT };

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === '/geo') {
      const cf = request.cf || {};
      return new Response(JSON.stringify({ country: cf.country || null, region: cf.regionCode || null }), {
        headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'private, no-store' },
      });
    }
    let path;
    try { path = decodeURIComponent(url.pathname); }
    catch { return new Response('Invalid path', {status: 400}); }
    path = path.replace(/\/+/g, '/');
    if (path.startsWith('/cards/')) return cards(request, env, path);
    if (path.startsWith('/state/')) return state(request, env, path);
    if (path.startsWith('/go/')) return go(request, env, path, ctx);
    if (path.startsWith('/cal/')) return calendar(request, env, path);
    if (path === '/hit') return hit(request, env, ctx);
    if (path === '/subscribe') return subscribe(request, env, url);
    if (path === '/unsubscribe') return unsubscribe(request, env, url);
    if (path === '/meta.json') path = '/data/meta.json';
    if (path.startsWith('/data/')) {
      const name = path.slice('/data/'.length);
      if (!PUBLIC_DATA.has(name)) return new Response('Not found', {status: 404});
      if (name === 'challenger.json') {
        const response = await env.ASSETS.fetch(request);
        // A challenger is optional and is removed when a new forecast supersedes it.
        return response.status === 404
          ? new Response(null, {status: 204, headers: {'cache-control': 'public, max-age=60'}})
          : response;
      }
      if (!['forecasts.json', 'wayback.json', 'scorecard.json', 'meta.json', 'week.json'].includes(name)) {
        return env.ASSETS.fetch(request);
      }
      url.pathname = '/data/' + name;
      const response = await env.ASSETS.fetch(new Request(url, {method: 'GET', headers: request.headers}));
      if (!response.ok) return response;
      try {
        const body = JSON.stringify(await publicData(name, await response.json()));
        return new Response(request.method === 'HEAD' ? null : body, {
          headers: {'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store'},
        });
      } catch (error) {
        console.error('Public data could not be prepared', name, error);
        return new Response('Data temporarily unavailable', {status: 502, headers: {'cache-control': 'no-store'}});
      }
    }
    return env.ASSETS.fetch(request);
  },
  async scheduled(event, env, ctx) {
    const now = new Date(event.scheduledTime);
    ctx.waitUntil(roundWatch(env, now));   // every 5 minutes
    if (now.getUTCMinutes() % 30 === 0) ctx.waitUntil(heartbeat(env, now));   // every 30 minutes, as before
  },
};
