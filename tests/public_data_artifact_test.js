const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');

(async () => {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'drawsight-public-data-'));
  try {
    const fixtures = {
      'forecasts.json': {
        types: {CEC: {method: 'private method', next: {models: [{source: 'private identity'}]}}},
        healthcare: {
          by_week: [{date: '2026-12-24', main_date: '2026-12-24', main: {cutoff: 500}, pmf: {'490': 0.5, '491': 0.5}, pmf_sim: {'490': 1}}],
          p_round_in_week: {'2026-12-24': 0.4},
          tie_lags_days: [65, 101],
          level_model: {coef: [1, 2]},
        },
        week_call: {method: 'private method'},
      },
      'week.json': {
        this_week: {expected: [{method: 'private method', s_later: 0.5,
          forecast: {models: [{source: 'private identity'}]}}]},
      },
      'wayback.json': {weeks: [], logged: [{source: 'private identity'}]},
      'scorecard.json': {
        models_by_round: {'1': [{source: 'private identity'}]},
        calibration: {private: true},
      },
      'meta.json': {review: ['Detailed internal review']},
      'machine.json': {state: {private: true}},
    };
    for (const [name, data] of Object.entries(fixtures)) {
      await fs.writeFile(path.join(directory, name), JSON.stringify(data));
    }

    const { sanitizePublicData } = await import('../.github/scripts/filter-public-data.mjs');
    await sanitizePublicData(directory);
    assert.equal(await fs.access(path.join(directory, 'machine.json')).then(() => true, () => false), false);

    const read = async name => JSON.parse(await fs.readFile(path.join(directory, name), 'utf8'));
    const forecasts = await read('forecasts.json');
    const week = await read('week.json');
    const wayback = await read('wayback.json');
    const scorecard = await read('scorecard.json');
    const meta = await read('meta.json');
    const identity = forecasts.types.CEC.next.models[0].source;

    assert.match(identity, /^Saved model [0-9a-f]{16}$/);
    assert.equal(week.this_week.expected[0].forecast.models[0].source, identity);
    assert.equal(scorecard.models_by_round['1'][0].source, identity);
    assert.equal(forecasts.types.CEC.method, undefined);
    assert.equal(forecasts.week_call, undefined);
    assert.deepEqual(forecasts.healthcare, {   // the cutoff distribution every score's chance needs; model internals stay out
      by_week: [{date: '2026-12-24', main_date: '2026-12-24', pmf: {'490': 0.5, '491': 0.5}}],
      p_round_in_week: {'2026-12-24': 0.4},
      tie_lags_days: [65, 101],
    });
    assert.equal(week.this_week.expected[0].method, undefined);
    assert.equal(week.this_week.expected[0].s_later, undefined);
    assert.equal(wayback.logged, undefined);
    assert.equal(scorecard.calibration, undefined);
    assert.deepEqual(meta.review, ['Some forecasts are under review.']);

    const before = await Promise.all(['forecasts.json', 'week.json', 'wayback.json', 'scorecard.json', 'meta.json']
      .map(name => fs.readFile(path.join(directory, name), 'utf8')));
    await sanitizePublicData(directory);
    const after = await Promise.all(['forecasts.json', 'week.json', 'wayback.json', 'scorecard.json', 'meta.json']
      .map(name => fs.readFile(path.join(directory, name), 'utf8')));
    assert.deepEqual(after, before);

    const workflow = await fs.readFile(path.resolve('.github/workflows/machine.yml'), 'utf8');
    assert.ok(workflow.indexOf('Filter public data artifacts before saving') <
      workflow.indexOf('      - name: Save results'));
    assert.doesNotMatch(workflow, /prospective-weights-|Preserve prospective weight evaluation inputs/);
    assert.doesNotMatch(workflow, /name: machine-failure-log-/);
    assert.match(workflow, /Archive nonhealthy machine log privately[\s\S]*?aws s3api put-object/);
    assert.match(workflow, /MACHINE_OUTCOME[\s\S]*?machine_status[\s\S]*?machine-failure-logs/);
    assert.doesNotMatch(workflow, /run_pipeline\.py \$ARGS \| tee run\.log/);
    console.log('Public data artifact filtering passed');
  } finally {
    await fs.rm(directory, {recursive: true, force: true});
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
