const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');

const source = fs.readFileSync('worker/index.js');
let workerPromise;
async function worker() {
  workerPromise ||= import('data:text/javascript;base64,' + source.toString('base64')).then(module => module.default);
  return workerPromise;
}

const env = {
  PAYMENTS_ENABLED: 'true',
  STRIPE_SECRET_KEY: 'sk_test_unit_test_secret',
  STRIPE_PUBLISHABLE_KEY: 'pk_test_unit_test_public',
};
const request = (path, {method = 'GET', body, origin = 'https://drawsight.test', contentType = 'application/json'} = {}) =>
  new Request(`https://drawsight.test${path}`, {
    method,
    headers: {...(origin ? {origin} : {}), ...(contentType ? {'content-type': contentType} : {})},
    ...(body === undefined ? {} : {body: typeof body === 'string' ? body : JSON.stringify(body)}),
  });
const getConfig = async (settings = env, method = 'GET') =>
  (await (await worker()).fetch(request('/api/support-config', {method}), settings)).json();

test('payment endpoints stay disabled until test secrets and explicit enablement are set', async () => {
  assert.equal((await getConfig({...env, PAYMENTS_ENABLED: 'false'})).error.includes('not enabled'), true);
  const response = await (await worker()).fetch(request('/api/create-support-intent', {
    method: 'POST', body: {amount: 1000},
  }), {...env, PAYMENTS_ENABLED: 'false'});
  assert.equal(response.status, 503);
});

test('Stripe publishable config is public but secret keys never leave the Worker', async () => {
  const config = await getConfig();
  assert.deepEqual(config, {publishableKey: env.STRIPE_PUBLISHABLE_KEY});
  assert.equal(config.secretKey, undefined);
  const response = await (await worker()).fetch(request('/api/support-config', {method: 'POST'}), env);
  assert.equal(response.status, 405);
});

test('payment intent rejects wrong methods, cross-origin requests and invalid content types', async () => {
  const run = await worker();
  assert.equal((await run.fetch(request('/api/create-support-intent'), env)).status, 405);
  assert.equal((await run.fetch(request('/api/create-support-intent', {
    method: 'POST', body: {amount: 1000}, origin: 'https://other.test',
  }), env)).status, 403);
  assert.equal((await run.fetch(request('/api/create-support-intent', {
    method: 'POST', body: '{}', contentType: 'text/plain',
  }), env)).status, 415);
});

test('payment intent validates integer amounts and bounds request body size', async () => {
  const run = await worker();
  for (const body of [null, {}, {amount: 0}, {amount: 99}, {amount: 100001}, {amount: 100.5}, {amount: '1000'}]) {
    const response = await run.fetch(request('/api/create-support-intent', {method: 'POST', body}), env);
    assert.equal(response.status, 400, JSON.stringify(body));
  }
  const large = await run.fetch(request('/api/create-support-intent', {
    method: 'POST', body: `{"amount":1000,"extra":"${'x'.repeat(1200)}"}`,
  }), env);
  assert.equal(large.status, 413);
});

test('payment intent sends only the validated CAD amount to Stripe and returns the client secret', async () => {
  const originalFetch = global.fetch;
  let captured;
  global.fetch = async (url, options) => {
    captured = {url: String(url), options};
    return Response.json({id: 'pi_test_123', client_secret: 'pi_test_123_secret_client'});
  };
  try {
    const response = await (await worker()).fetch(request('/api/create-support-intent', {
      method: 'POST', body: {amount: 500},
    }), env);
    assert.equal(response.status, 200);
    const result = await response.json();
    assert.deepEqual(result, {
      clientSecret: 'pi_test_123_secret_client',
      publishableKey: env.STRIPE_PUBLISHABLE_KEY,
    });
    assert.equal(captured.url, 'https://api.stripe.com/v1/payment_intents');
    assert.equal(captured.options.headers.authorization, `Bearer ${env.STRIPE_SECRET_KEY}`);
    const body = new URLSearchParams(captured.options.body);
    assert.equal(body.get('amount'), '500');
    assert.equal(body.get('currency'), 'cad');
    assert.equal(body.get('automatic_payment_methods[enabled]'), 'true');
    assert.doesNotMatch(JSON.stringify(result), /sk_test_/);
  } finally { global.fetch = originalFetch; }
});

test('Stripe errors are generic to clients and expose no secret response content', async () => {
  const originalFetch = global.fetch;
  const originalError = console.error;
  global.fetch = async () => new Response(JSON.stringify({error: {message: 'contains-sensitive-details'}}), {status: 401});
  console.error = () => {};
  try {
    const response = await (await worker()).fetch(request('/api/create-support-intent', {
      method: 'POST', body: {amount: 1000},
    }), env);
    assert.equal(response.status, 502);
    const message = await response.text();
    assert.doesNotMatch(message, /contains-sensitive-details|sk_test_unit_test_secret/);
  } finally {
    global.fetch = originalFetch;
    console.error = originalError;
  }
});
