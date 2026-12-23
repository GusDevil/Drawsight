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

export { publicData };

export default {
  async fetch(request, env) {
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
