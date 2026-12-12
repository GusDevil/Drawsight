const { readFile } = require("node:fs/promises");
const path = require("node:path");

const assets = [
  "index.html",
  "about.html",
  "assets/app.js",
  "assets/calc.js",
  "assets/crs.js",
  "assets/pages.js",
  "assets/style.css",
];

async function compareAssets(request, baseUrl, root) {
  const failures = [];
  for (const asset of assets) {
    try {
      const expected = await readFile(path.join(root, "site", asset));
      const response = await request.get(new URL(`/${asset}`, baseUrl).href, {
        timeout: 30000,
        headers: { "cache-control": "no-cache" },
      });
      if (response.status() !== 200) {
        failures.push(`${asset}: HTTP ${response.status()}`);
      } else {
        const actual = await response.body();
        if (!expected.equals(actual)) {
          let offset = 0;
          while (offset < Math.min(expected.length, actual.length) && expected[offset] === actual[offset]) offset++;
          console.log(`${asset}: first difference at byte ${offset}, expected=${JSON.stringify(expected.subarray(offset, offset + 100).toString())}, actual=${JSON.stringify(actual.subarray(offset, offset + 2000).toString())}`);
          failures.push(`${asset}: content differs from checked-out commit`);
        } else {
          console.log(`${asset}: matches checked-out commit`);
        }
      }
    } catch (error) {
      failures.push(`${asset}: ${error.message}`);
    }
  }
  if (failures.length) {
    throw new Error(`Static asset verification failed: ${failures.join("; ")}`);
  }
}

module.exports = { assets, compareAssets };
