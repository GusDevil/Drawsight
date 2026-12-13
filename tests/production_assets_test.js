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

test("rejects an unavailable or stale ads.txt", async () => {
  for (const result of [{status: 404}, {body: Buffer.from("stale")}]) {
    await assert.rejects(
      compareAssets(requestWith({"ads.txt": result}), "https://example.test", root),
      /ads\.txt: (HTTP 404|content differs)/,
    );
  }
});

test("accepts only the recognized Cloudflare script inserted before the closing body", async () => {
  const html = await readFile(path.join(root, "site", "about.html"), "utf8");
  const script = "<script>(function(){function c(){var b=a.contentDocument||" +
    "window.__CF$cv$params='/cdn-cgi/challenge-platform/scripts/jsd/main.js';}})();</script>";
  const body = Buffer.from(html.replace("</body>", `${script}</body>`));
  await compareAssets(requestWith({ "about.html": { body } }), "https://example.test", root);

  const changed = Buffer.from(html.replace("</body>", `${script}<script>unexpected()</script></body>`));
  await assert.rejects(compareAssets(requestWith({ "about.html": { body: changed } }), "https://example.test", root),
    /about.html: content differs/);
});
