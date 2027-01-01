const assert = require('node:assert/strict');
const fs = require('node:fs');

(async () => {
  const source = fs.readFileSync('worker/index.js');
  const worker = (await import('data:text/javascript;base64,' + source.toString('base64'))).default;
  const {buildIcs, icsEscape, icsFold} = await import('data:text/javascript;base64,' + source.toString('base64'));
  const assets = {async fetch(request) {
    try { return new Response(fs.readFileSync('site' + new URL(request.url).pathname)); }
    catch { return new Response('Not found', {status: 404}); }
  }};
  const get = (path, method = 'GET') => worker.fetch(new Request('https://example.test' + path, {method}), {ASSETS: assets});

  assert.equal(icsEscape('a,b;c\\d\ne'), 'a\\,b\\;c\\\\d\\ne');
  const folded = icsFold('X:' + 'é'.repeat(100));
  for (const line of folded.split('\r\n')) assert.ok(Buffer.byteLength(line) <= 75);
  assert.equal(folded.replace(/\r\n /g, ''), 'X:' + 'é'.repeat(100));

  const rounds = [{n: 7, date: '2026-01-05', type: 'CEC', name: 'A, B; C', size: 1000, cutoff: 500, pool: {private: 'secret'}},
    {n: 8, date: '2026-01-12', type: 'PNP', name: 'PNP', size: null}];
  const week = {made_at: '2027-01-01T11:31', next_week: {monday: '2027-01-04'}, this_week: {expected: [{method: 'secret'}]}};
  const ics = buildIcs(rounds, week);
  assert.equal(ics, buildIcs(structuredClone(rounds), structuredClone(week)), 'stable across rebuilds');
  assert.ok(ics.startsWith('BEGIN:VCALENDAR\r\n') && ics.endsWith('END:VCALENDAR\r\n'));
  assert.doesNotMatch(ics, /(?<!\r)\n/);
  assert.equal((ics.match(/^UID:/gm) || []).length, 3);
  assert.equal((ics.match(/^DTSTAMP:/gm) || []).length, 3);
  assert.match(ics, /UID:ircc-round-7-CEC@expressentrydrawsight\.com/);
  assert.match(ics, /SUMMARY:IRCC round 7: A\\, B\\; C\\, cutoff 500/);
  assert.match(ics, /DTSTART;VALUE=DATE:20260105\r\nDTEND;VALUE=DATE:20260106/);
  assert.match(ics, /SUMMARY:DrawSight forecast updated/);
  assert.doesNotMatch(ics, /secret|private/);
  const cec = buildIcs(rounds, week, 'cec');
  assert.equal((cec.match(/BEGIN:VEVENT/g) || []).length, 1);

  const all = await get('/cal/all.ics');
  assert.equal(all.status, 200);
  assert.equal(all.headers.get('cache-control'), 'public, max-age=900');
  assert.match(all.headers.get('content-type'), /^text\/calendar/);
  const body = await all.text();
  assert.match(body, /^BEGIN:VCALENDAR\r\n/);
  assert.doesNotMatch(body, /Expected|predicted draw on/i);
  assert.ok(!/pool_total|"pool"|Saved model|s_later/.test(body));
  for (const line of body.split('\r\n')) assert.ok(Buffer.byteLength(line) <= 75);
  assert.equal((await get('/cal/cec.ics')).status, 200);
  assert.equal((await get('/cal/nope.ics')).status, 404);
  assert.equal((await get('/cal/all.ics', 'HEAD')).status, 200);
  assert.equal((await get('/cal/all.ics', 'HEAD')).headers.get('cache-control'), 'public, max-age=900');
  console.log('ics tests passed');
})();
