const assert = require('node:assert/strict');
const fs = require('node:fs');

(async () => {
  const config = JSON.parse(fs.readFileSync('wrangler.jsonc', 'utf8').replace(/^\s*\/\/.*$/gm, ''));
  assert.deepEqual(config.assets.run_worker_first, ['/geo', '/meta.json', '/data/*', '/cards/*', '/state/*', '/go/*', '/cal/*', '/hit', '/subscribe', '/unsubscribe']);
  const source = fs.readFileSync('worker/index.js');
  const worker = (await import('data:text/javascript;base64,' + source.toString('base64'))).default;
  const assets = {async fetch(request) {
    const path = new URL(request.url).pathname;
    try { return new Response(fs.readFileSync('site' + path)); }
    catch (error) {
      if (error.code === 'ENOENT') return new Response('Not found', {status: 404});
      throw error;
    }
  }};
  const get = path => worker.fetch(new Request('https://example.test' + path), {ASSETS: assets});
  for (const path of ['/data/machine.json', '/data/%6dachine.json', '/%64ata/machine.json',
    '/data//machine.json', '/data/unknown.json']) {
    assert.equal((await get(path)).status, 404, path);
  }
  const forecasts = await (await get('/data/forecasts.json')).json();
  assert.ok(Array.isArray(forecasts.types.Healthcare.next.rows));
  assert.ok(Array.isArray(forecasts.healthcare.by_week));
  assert.equal(forecasts.healthcare.level_model, undefined);
  assert.equal(forecasts.healthcare.kappa, undefined);
  assert.ok(forecasts.healthcare.by_week.every(week => week.main === undefined));
  assert.equal(forecasts.week_call, undefined);
  assert.equal(forecasts.types.Healthcare.method, undefined);
  assert.equal((await (await get('/data/wayback.json')).json()).logged, undefined);
  const flags = await (await get('/data/flags.json')).json();
  assert.deepEqual(Object.keys(flags).sort(), ['adsense', 'licensed_consultant_bridge', 'partner_cards', 'pro_portal', 'supporter_pass']);
  assert.ok(Object.values(flags).every(v => typeof v === 'boolean'));
  const scorecard = await (await get('/data/scorecard.json')).json();
  assert.equal(scorecard.calibration, undefined);
  const models = Object.values(scorecard.models_by_round).flat();
  assert.ok(models.length);
  assert.ok(models.every(model => /^Saved model [0-9a-f]{16}$/.test(model.source)));
  assert.doesNotMatch(JSON.stringify(scorecard.models_by_round), /calib\.py|final7\.py|cecscan/);
  const week = await (await get('/data/week.json')).json();
  assert.ok(week.this_week.monday);
  for (const entry of [...(week.this_week.expected || []), ...(week.next_week?.expected || [])]) {
    assert.equal(entry.s_later, undefined);
    assert.equal(entry.method, undefined);
  }
  const phase = await (await get('/data/phase.json')).json();
  assert.deepEqual(Object.keys(phase).sort(), ['made_at', 'phase', 'signals', 'source_status', 'sources', 'streams']);
  assert.deepEqual(Object.keys(phase.signals).sort(), ['holiday_closed_days', 'ircc_news_48h', 'pool_snapshot_new',
    'round_in_last_48h', 'round_today', 'surprise_last_round']);
  assert.deepEqual(Object.keys(phase.source_status).sort(), ['closed_days_current', 'rounds_current', 'week_current']);
  assert.deepEqual(phase.sources, ['site/data/rounds.json', 'site/data/week.json', 'site/data/meta.json', 'site/data/scorecard.json',
    'site/data/pool.json', 'IRCC news feed (tools/policy_watch.py)']);
  for (const stream of Object.values(phase.streams)) {
    assert.deepEqual(Object.keys(stream).sort(), ['chance_this_week', 'days_since_last', 'gap_state', 'last_round', 'typical_gap_days']);
  }
  assert.doesNotMatch(JSON.stringify(phase), /private_|calib\.py|final7\.py|cecscan|Saved model|method|kappa/i);
  const synthetic = {
    '/data/forecasts.json': {types: {CEC: {next: {models: [{source: 'private identity'}]}}}},
    '/data/scorecard.json': {models_by_round: {'1': [{source: 'private identity', conditional_scenario: true}]}},
    '/data/week.json': {
      this_week: {expected: [{method: 'private method', s_later: 0.5, forecast: {models: [{source: 'private identity'}]}}]},
      next_week: {expected: [{method: 'private method', s_later: 0.5}]},
    },
  };
  const fixtureAssets = {fetch: async request => new Response(JSON.stringify(synthetic[new URL(request.url).pathname]))};
  const fixture = async path => (await worker.fetch(new Request('https://example.test' + path), {ASSETS: fixtureAssets})).json();
  const f = await fixture('/data/forecasts.json'), s = await fixture('/data/scorecard.json'), w = await fixture('/data/week.json');
  const id = f.types.CEC.next.models[0].source;
  assert.match(id, /^Saved model [0-9a-f]{16}$/);
  assert.equal(id, s.models_by_round['1'][0].source);
  assert.equal(s.models_by_round['1'][0].conditional_scenario, true);
  assert.equal(id, w.this_week.expected[0].forecast.models[0].source);
  for (const entry of [w.this_week.expected[0], w.next_week.expected[0]]) {
    assert.equal(entry.method, undefined);
    assert.equal(entry.s_later, undefined);
  }
  for (const data of [forecasts, scorecard, week, await (await get('/data/wayback.json')).json()]) {
    assert.doesNotMatch(JSON.stringify(data), /(?:bt3\/iter3_timing|hc_dist\/hc_bands3|nov22\/calib)\.py/);
  }
  for (const file of fs.readdirSync('site/rounds')) {
    const receipt = fs.readFileSync('site/rounds/' + file, 'utf8');
    assert.doesNotMatch(receipt, /(?:bt3\/iter3_timing|hc_dist\/hc_bands3|nov22\/calib)\.py|private_[a-z_]+|Saved model [0-9a-f]{16}/);
  }
  const head = await worker.fetch(new Request('https://example.test/data/forecasts.json', {method: 'HEAD'}), {ASSETS: assets});
  assert.equal(head.status, 200);
  assert.equal(await head.text(), '');
  const challengerRequest = new Request('https://example.test/data/challenger.json');
  const missingChallenger = await worker.fetch(challengerRequest, {
    ASSETS: {fetch: async () => new Response('Not found', {status: 404})}
  });
  assert.equal(missingChallenger.status, 204);
  assert.equal(await missingChallenger.text(), '');
  const brokenChallenger = await worker.fetch(challengerRequest, {
    ASSETS: {fetch: async () => new Response('Unavailable', {status: 503})}
  });
  assert.equal(brokenChallenger.status, 503);
  const broken = {fetch: async () => new Response('{bad')};
  const saved = console.error;
  console.error = () => {};
  try {
    assert.equal((await worker.fetch(new Request('https://example.test/data/forecasts.json'), {ASSETS: broken})).status, 502);
  } finally { console.error = saved; }
  console.log('Public data boundary passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
