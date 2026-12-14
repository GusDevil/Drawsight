const assert = require("node:assert/strict");
const { EventEmitter } = require("node:events");
const fs = require("node:fs");
const https = require("node:https");
const { PassThrough } = require("node:stream");
const test = require("node:test");
const { requestPath, verifyPublicDataBoundary } = require("../.github/scripts/verify-public-data-boundary.js");

const publicData = {
  "forecasts.json": Buffer.from('{"forecast":123}'),
  "week.json": Buffer.from('{"this_week":{"expected":[]}}'),
  "wayback.json": Buffer.from("{}"),
  "scorecard.json": Buffer.from("{}"),
  "meta.json": Buffer.from('{"review":[]}'),
};

function responses(overrides = {}) {
  return async (path) => {
    if (overrides[path]) return overrides[path];
    const name = decodeURIComponent(path).split("/").pop();
    return publicData[name] ? { status: 200, body: publicData[name] }
      : { status: 404, body: Buffer.alloc(0) };
  };
}

test("accepts filtered forecasts and denied internal paths", async () => {
  await verifyPublicDataBoundary(responses());
});

test("rejects an alternate path exposing internal data", async () => {
  await assert.rejects(verifyPublicDataBoundary(responses({
    "/%64ata/machine.json": { status: 200, body: Buffer.from("{}") },
  })), /expected a denial/);
});

test("rejects an unfiltered canonical forecast", async () => {
  await assert.rejects(verifyPublicDataBoundary(responses({
    "/data/forecasts.json": { status: 200, body: Buffer.from('{"week_call":{}}') },
  })), /exposes internal fields/);
});

test("accepts actual data filtered by the local Worker", async () => {
  const source = fs.readFileSync("worker/index.js");
  const worker = (await import("data:text/javascript;base64," + source.toString("base64"))).default;
  const assets = { async fetch(request) {
    try {
      return new Response(fs.readFileSync("site" + new URL(request.url).pathname));
    } catch (error) {
      if (error.code === "ENOENT") return new Response("Not found", { status: 404 });
      throw error;
    }
  } };
  await verifyPublicDataBoundary(async (path) => {
    const response = await worker.fetch(new Request("https://example.test" + path), { ASSETS: assets });
    return { status: response.status, body: Buffer.from(await response.arrayBuffer()) };
  });
});

test("rejects an alternate path returning unfiltered forecasts", async () => {
  await assert.rejects(verifyPublicDataBoundary(responses({
    "/data%2Fforecasts.json": { status: 200, body: Buffer.from('{"forecast":123,"private":true}') },
  })), /differs from the filtered canonical response/);
});

test("rejects private weekly fields and model identities", async () => {
  await assert.rejects(verifyPublicDataBoundary(responses({
    "/data/week.json": { status: 200, body: Buffer.from('{"this_week":{"expected":[{"s_later":0.5}]}}') },
  })), /exposes internal fields/);
  await assert.rejects(verifyPublicDataBoundary(responses({
    "/data/scorecard.json": { status: 200, body: Buffer.from('{"models":[{"source":"private"}]}') },
  })), /exposes internal fields/);
});

test("rejects an alternate path exposing scorecard calibration", async () => {
  await assert.rejects(verifyPublicDataBoundary(responses({
    "/data%2Fscorecard.json": { status: 200, body: Buffer.from('{"calibration":{}}') },
  })), /differs from the filtered canonical response/);
});

test("rejects private historical and metadata fields", async () => {
  for (const [name, body] of [
    ["wayback.json", '{"logged":[]}'],
    ["meta.json", '{"review":["private details"]}'],
  ]) {
    await assert.rejects(verifyPublicDataBoundary(responses({
      [`/data/${name}`]: { status: 200, body: Buffer.from(body) },
    })), /exposes internal fields/);
  }
});

test("does not mistake a challenge response for a successful check", async () => {
  await assert.rejects(verifyPublicDataBoundary(responses({
    "/data//machine.json": { status: 403, body: Buffer.alloc(0) },
  })), /expected a denial/);
});

test("sends encoded paths without normalizing the request target", async (t) => {
  let target;
  t.mock.method(https, "get", (options, callback) => {
    target = options.path;
    const request = new EventEmitter();
    process.nextTick(() => {
      const response = new PassThrough();
      response.statusCode = 404;
      response.headers = {};
      callback(response);
      response.end();
    });
    return request;
  });
  assert.equal((await requestPath("https://example.test", "/data/%2e%2e/data/machine.json")).status, 404);
  assert.equal(target, "/data/%2e%2e/data/machine.json");
});

test("refuses cross-origin redirects", async (t) => {
  t.mock.method(https, "get", (options, callback) => {
    const request = new EventEmitter();
    process.nextTick(() => {
      const response = new PassThrough();
      response.statusCode = 302;
      response.headers = { location: "https://other.example/machine.json" };
      callback(response);
      response.end();
    });
    return request;
  });
  await assert.rejects(requestPath("https://example.test", "/data/machine.json"), /Cross-origin redirect refused/);
});
