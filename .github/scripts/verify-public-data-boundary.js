const https = require("node:https");
const { isDeepStrictEqual } = require("node:util");

const variants = [
  (name) => `/data/%${name.charCodeAt(0).toString(16)}${name.slice(1)}`,
  (name) => `/%64ata/${name}`,
  (name) => `/data%2F${name}`,
  (name) => `/data//${name}`,
  (name) => `//data/${name}`,
  (name) => `/data/%2e%2e/data/${name}`,
  (name) => `/data/../data/${name}`,
];
const filteredFiles = ["forecasts.json", "week.json", "wayback.json", "scorecard.json", "meta.json"];

function hasPrivateSource(value) {
  if (!value || typeof value !== "object") return false;
  if (typeof value.source === "string" && value.source &&
      !/^Saved model [0-9a-f]{16}$/.test(value.source)) return true;
  if (typeof value.label === "string" && typeof value.family === "string" &&
      value.label !== value.family) return true;
  return Object.values(value).some(hasPrivateSource);
}

function hasPrivateFields(name, data) {
  if (!data || typeof data !== "object" || Array.isArray(data)) return true;
  if (name !== "meta.json" && hasPrivateSource(data)) return true;
  if (name === "forecasts.json") {
    const healthcareFields = new Set(["by_week", "p_round_in_week", "tie_lags_days"]);
    const weekFields = new Set(["date", "main_date", "cut3500", "cut3500_best", "cut3500_worst",
      "pmf", "pmf_main", "pmf_corner_worst", "pmf_corner_best"]);   // same list as worker/index.js publicData
    return Object.hasOwn(data, "week_call") ||
      Object.values(data.types || {}).some((entry) => Object.hasOwn(entry, "method")) ||
      (data.healthcare && (
        Object.keys(data.healthcare).some((key) => !healthcareFields.has(key)) ||
        (data.healthcare.by_week || []).some((week) => Object.keys(week).some((key) => !weekFields.has(key)))
      ));
  }
  if (name === "week.json") {
    return [data.this_week, data.next_week].some((week) =>
      (week?.expected || []).some((entry) => Object.hasOwn(entry, "method") || Object.hasOwn(entry, "s_later")));
  }
  if (name === "wayback.json") return Object.hasOwn(data, "logged");
  if (name === "scorecard.json") return Object.hasOwn(data, "calibration");
  return !Array.isArray(data.review) ||
    data.review.some((entry) => entry !== "Some forecasts are under review.");
}

function requestPath(base, path, redirects = 0) {
  const origin = new URL(base);
  if (origin.protocol !== "https:" || origin.pathname !== "/" || origin.search || origin.hash) {
    throw new Error("Production site URL must be an HTTPS origin");
  }
  return new Promise((resolve, reject) => {
    const request = https.get({
      hostname: origin.hostname,
      port: origin.port || undefined,
      path,
      headers: { "cache-control": "no-cache" },
      timeout: 30000,
    }, (response) => {
      if ([301, 302, 303, 307, 308].includes(response.statusCode)) {
        response.resume();
        if (!response.headers.location || redirects >= 3) {
          reject(new Error("Invalid or excessive redirect"));
          return;
        }
        let next;
        try {
          next = new URL(response.headers.location, origin.origin + path);
        } catch {
          reject(new Error("Invalid redirect"));
          return;
        }
        if (next.origin !== origin.origin) {
          reject(new Error("Cross-origin redirect refused"));
          return;
        }
        requestPath(origin.origin, next.pathname + next.search, redirects + 1).then(resolve, reject);
        return;
      }
      const chunks = [];
      let size = 0;
      response.on("data", (chunk) => {
        size += chunk.length;
        if (size > 2 * 1024 * 1024) response.destroy(new Error("Response exceeds size limit"));
        else chunks.push(chunk);
      });
      response.on("end", () => resolve({ status: response.statusCode, body: Buffer.concat(chunks) }));
      response.on("error", reject);
    });
    request.on("timeout", () => request.destroy(new Error("Request timed out")));
    request.on("error", reject);
  });
}

async function verifyPublicDataBoundary(get) {
  const machine = await get("/data/machine.json");
  if (machine.status !== 404) throw new Error(`Canonical machine data returned HTTP ${machine.status}`);
  const expected = new Map();
  for (const name of filteredFiles) {
    const response = await get(`/data/${name}`);
    if (response.status !== 200) throw new Error(`Canonical ${name} returned HTTP ${response.status}`);
    let data;
    try {
      data = JSON.parse(response.body.toString("utf8"));
    } catch {
      throw new Error(`Canonical ${name} did not return JSON`);
    }
    if (hasPrivateFields(name, data)) throw new Error(`Canonical ${name} exposes internal fields`);
    expected.set(name, data);
  }
  for (const variant of variants) {
    const machinePath = variant("machine.json");
    const machineResponse = await get(machinePath);
    if (![400, 404].includes(machineResponse.status)) {
      throw new Error(`${machinePath} returned HTTP ${machineResponse.status}, expected a denial`);
    }
    for (const name of filteredFiles) {
      const path = variant(name);
      const response = await get(path);
      if (response.status === 200) {
        let actual;
        try {
          actual = JSON.parse(response.body.toString("utf8"));
        } catch {
          throw new Error(`${path} did not return JSON`);
        }
        if (!isDeepStrictEqual(actual, expected.get(name))) {
          throw new Error(`${path} differs from the filtered canonical response`);
        }
      } else if (![400, 404].includes(response.status)) {
        throw new Error(`${path} returned unexpected HTTP ${response.status}`);
      }
    }
  }
  console.log("Production data-path boundary checks passed");
}

if (require.main === module) {
  verifyPublicDataBoundary((path) => requestPath(process.argv[2], path)).catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}

module.exports = { requestPath, verifyPublicDataBoundary };
