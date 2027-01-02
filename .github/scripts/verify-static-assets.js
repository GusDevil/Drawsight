const { readFile } = require("node:fs/promises");
const path = require("node:path");

const assets = [
  "index.html",
  "about.html",
  "explore.html",
  "crs-cutoff-guide.html",
  "express-entry-process.html",
  "stem-draws.html",
  "trade-draws.html",
  "robots.txt",
  "sitemap.xml",
  "draws.xml",
  "manifest.webmanifest",
  "ads.txt",
  "favicon.svg",
  "favicon.ico",
  "apple-touch-icon.png",
  "apple-touch-icon-precomposed.png",
  "assets/brand-mark.svg",
  "assets/app-icon-192.png",
  "assets/app-icon-512.png",
  "assets/social-preview.png",
  "assets/app.js",
  "assets/calc.js",
  "assets/crs.js",
  "assets/odds.js",
  "assets/sightline.js",
  "assets/pages.js",
  "assets/explore.js",
  "assets/category.js",
  "assets/share.js",
  "assets/style.css",
  "assets/fonts/atkinson-hyperlegible-latin-400-normal.woff2",
  "assets/fonts/atkinson-hyperlegible-latin-700-normal.woff2",
];

function matchesCloudflareInjection(expected, actual) {
  const bodyEnd = expected.lastIndexOf(Buffer.from("</body>"));
  if (bodyEnd < 0) return false;
  const prefix = expected.subarray(0, bodyEnd);
  const suffix = expected.subarray(bodyEnd);
  if (actual.length <= expected.length ||
      !actual.subarray(0, prefix.length).equals(prefix) ||
      !actual.subarray(actual.length - suffix.length).equals(suffix)) return false;
  const inserted = actual.subarray(prefix.length, actual.length - suffix.length).toString("utf8");
  return inserted.startsWith("<script>(function(){function c(){var b=a.contentDocument||") &&
    inserted.endsWith("</script>") &&
    inserted.indexOf("</script>") === inserted.lastIndexOf("</script>") &&
    !inserted.slice("<script>".length).includes("<script") &&
    inserted.includes("window.__CF$cv$params=") &&
    inserted.includes("/cdn-cgi/challenge-platform/scripts/jsd/main.js");
}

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
          if (asset.endsWith(".html") && matchesCloudflareInjection(expected, actual)) {
            console.log(`${asset}: matches except for the Cloudflare challenge script`);
          } else {
            failures.push(`${asset}: content differs from checked-out commit`);
          }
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
