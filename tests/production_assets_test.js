const assert = require("node:assert/strict");
const { readFile } = require("node:fs/promises");
const path = require("node:path");
const test = require("node:test");
const { assets, compareAssets } = require("../.github/scripts/verify-static-assets.js");

const root = path.resolve(__dirname, "..");

function requestWith(overrides = {}) {
  return {
    async get(url) {
      const asset = new URL(url).pathname.slice(1);
      const result = overrides[asset] || {};
      return {
        status: () => result.status ?? 200,
        body: async () => result.body ?? readFile(path.join(root, "site", asset)),
      };
    },
  };
}

test("accepts live assets matching the checked-out files", async () => {
  await compareAssets(requestWith(), "https://example.test", root);
});

test("reports mismatches and HTTP failures together", async () => {
  const request = requestWith({
    [assets[0]]: { body: Buffer.from("stale") },
    [assets[1]]: { status: 403 },
  });
  await assert.rejects(
    compareAssets(request, "https://example.test", root),
    (error) => error.message.includes(`${assets[0]}: content differs`) &&
      error.message.includes(`${assets[1]}: HTTP 403`),
  );
});
