const PUBLIC_DATA = new Set([
  'categories_2026.json', 'challenger.json', 'challenger_record.json', 'forecasts.json',
  'highwage_2026.json', 'meta.json', 'noc_2021.json', 'pool.json', 'rounds.json',
  'scorecard.json', 'wayback.json', 'week.json',
]);
const STRIPE_API = 'https://api.stripe.com/v1/payment_intents';
const SUPPORT_MIN_CENTS = 100;
const SUPPORT_MAX_CENTS = 100000;

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store',
      'x-content-type-options': 'nosniff',
    },
  });
}

async function createSupportIntent(request, env) {
  if (request.method !== 'POST') {
    return new Response(null, {status: 405, headers: {allow: 'POST', 'cache-control': 'no-store'}});
  }
  const origin = request.headers.get('origin');
  if (!origin || origin !== new URL(request.url).origin) return new Response('Forbidden', {status: 403});
  if (!request.headers.get('content-type')?.toLowerCase().startsWith('application/json')) {
    return jsonResponse({error: 'Unsupported content type'}, 415);
  }
  if (env.PAYMENTS_ENABLED !== 'true' || !env.STRIPE_SECRET_KEY || !env.STRIPE_PUBLISHABLE_KEY) {
    return jsonResponse({error: 'Online card payments are temporarily unavailable. Use Stripe hosted checkout instead.'}, 503);
  }
  if (!env.STRIPE_SECRET_KEY.startsWith('sk_test_') || !env.STRIPE_PUBLISHABLE_KEY.startsWith('pk_test_')) {
    return jsonResponse({error: 'Test-mode payment configuration is required.'}, 503);
  }
  const length = Number(request.headers.get('content-length') || 0);
  if (length > 1024) return jsonResponse({error: 'Invalid request'}, 413);
  let raw = '';
  try {
    const reader = request.body?.getReader();
    if (!reader) return jsonResponse({error: 'Invalid request'}, 400);
    const decoder = new TextDecoder();
    let bytes = 0;
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      bytes += value.byteLength;
      if (bytes > 1024) {
        await reader.cancel();
        return jsonResponse({error: 'Invalid request'}, 413);
      }
      raw += decoder.decode(value, {stream: true});
    }
    raw += decoder.decode();
  } catch {
    return jsonResponse({error: 'Invalid request'}, 400);
  }
  let payload;
  try { payload = JSON.parse(raw); }
  catch { return jsonResponse({error: 'Invalid request'}, 400); }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload) ||
      !Number.isSafeInteger(payload.amount) || payload.amount < SUPPORT_MIN_CENTS || payload.amount > SUPPORT_MAX_CENTS) {
    return jsonResponse({error: 'Choose an amount from $1 to $1,000 CAD.'}, 400);
  }

  const body = new URLSearchParams({
    amount: String(payload.amount),
    currency: 'cad',
    'automatic_payment_methods[enabled]': 'true',
    description: 'Optional support for DrawSight',
    'metadata[purpose]': 'project_support',
  });
  let response;
  try {
    response = await fetch(STRIPE_API, {
      method: 'POST',
      headers: {
        authorization: `Bearer ${env.STRIPE_SECRET_KEY}`,
        'content-type': 'application/x-www-form-urlencoded',
      },
      body,
    });
  } catch {
    return jsonResponse({error: 'Payment service is unavailable. Please try hosted checkout.'}, 502);
  }
  if (!response.ok) {
    console.error('Stripe could not create a support payment intent', response.status);
    return jsonResponse({error: 'Payment service could not start checkout. Please use hosted checkout.'}, 502);
  }
  let intent;
  try { intent = await response.json(); }
  catch { return jsonResponse({error: 'Payment service returned an invalid response.'}, 502); }
  if (typeof intent.client_secret !== 'string' || typeof intent.id !== 'string') {
    console.error('Stripe returned an incomplete support payment intent');
    return jsonResponse({error: 'Payment service returned an invalid response.'}, 502);
  }
  return jsonResponse({
    clientSecret: intent.client_secret,
    publishableKey: env.STRIPE_PUBLISHABLE_KEY,
  });
}

function supportConfig(request, env) {
  if (request.method !== 'GET') {
    return new Response(null, {status: 405, headers: {allow: 'GET', 'cache-control': 'no-store'}});
  }
  if (env.PAYMENTS_ENABLED !== 'true' || !env.STRIPE_SECRET_KEY?.startsWith('sk_test_') ||
      !env.STRIPE_PUBLISHABLE_KEY?.startsWith('pk_test_')) {
    return jsonResponse({error: 'Test-mode payments are not enabled.'}, 503);
  }
  return jsonResponse({publishableKey: env.STRIPE_PUBLISHABLE_KEY});
}

async function anonymizeSources(data) {
  const entries = [], ids = new Map();
  function collect(value) {
    if (!value || typeof value !== 'object') return;
    if (typeof value.source === 'string' && value.source) {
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
      const fields = ['date', 'main_date', 'cut3500', 'cut3500_best', 'cut3500_worst',
        'p491', 'p491_best', 'p491_worst'];
      data.healthcare = {by_week: (hc.by_week || []).map(row =>
        Object.fromEntries(fields.filter(key => key in row).map(key => [key, row[key]]))),
      p_round_in_week: hc.p_round_in_week};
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

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/api/create-support-intent') return createSupportIntent(request, env);
    if (url.pathname === '/api/support-config') return supportConfig(request, env);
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
};
