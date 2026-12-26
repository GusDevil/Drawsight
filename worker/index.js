const PUBLIC_DATA = new Set([
  'categories_2026.json', 'challenger.json', 'challenger_record.json', 'forecasts.json',
  'highwage_2026.json', 'meta.json', 'noc_2021.json', 'pool.json', 'rounds.json',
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
const CARD_PATH = /^\/cards\/[a-z0-9][a-z0-9-]{0,120}\.jpg$/;
const MAX_CARD_BYTES = 8 * 1024 * 1024;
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
      'content-type': 'image/jpeg', 'cache-control': 'public, max-age=31536000, immutable', 'x-content-type-options': 'nosniff'}});
  }
  if (request.method !== 'PUT' && request.method !== 'DELETE') return new Response('Method not allowed', {status: 405});
  const auth = request.headers.get('authorization');
  let ok = false;
  try { ok = await verifyGithubToken(auth, keys); }
  catch { return new Response('Cannot verify', {status: 503}); }
  if (!ok) return new Response('Forbidden', {status: 403});
  if (request.method === 'DELETE') { await env.CARDS.delete(key); return new Response(null, {status: 204}); }
  const body = new Uint8Array(await request.arrayBuffer());
  if (!body.length || body.length > MAX_CARD_BYTES || body[0] !== 0xFF || body[1] !== 0xD8 || body[2] !== 0xFF) {
    return new Response('A JPEG card is required', {status: 400});
  }
  await env.CARDS.put(key, body, {httpMetadata: {contentType: 'image/jpeg'}});
  return new Response(null, {status: 201});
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
  const target = new URL('/' + page, request.url);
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

export { publicData, verifyGithubToken, cards, state, go, hit, heartbeat };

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
    if (path === '/hit') return hit(request, env, ctx);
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
    ctx.waitUntil(heartbeat(env, new Date(event.scheduledTime)));
  },
};
