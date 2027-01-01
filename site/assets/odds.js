/* Odds gate: shows a percentage only for streams whose saved forecasts have a live track record.
   Gate, computed from site/data/scorecard.json (never a hard-coded list of streams): at least MIN_ROUNDS scored live rounds
   and at least MIN_HIT of those had the actual cutoff inside the saved range. Other streams get a band only.
   Pure functions, no page code. Tested in tests/odds_test.js. */
(function (root) {
  'use strict';
  const MIN_ROUNDS = 8, MIN_HIT = 0.7;
  const LABEL = "DrawSight's estimate, not a guarantee";

  // { type: {n, hit, rate, pass} } over live rounds that carry a saved range (in_range is true/false, not null).
  function gate(scorecard) {
    const out = {};
    for (const r of (scorecard && scorecard.live) || []) {
      if (!r || !r.type || typeof r.in_range !== 'boolean') continue;
      const g = out[r.type] || (out[r.type] = {n: 0, hit: 0, rate: 0, pass: false});
      g.n++;
      if (r.in_range) g.hit++;
    }
    for (const g of Object.values(out)) {
      g.rate = g.hit / g.n;
      g.pass = g.n >= MIN_ROUNDS && g.hit >= MIN_HIT * g.n;
    }
    return out;
  }

  const passes = (scorecard, type) => !!gate(scorecard)[type]?.pass;

  // Chance the cutoff lands at or below the score: logistic on (score - mid) / (p80 / 1.28), clipped 5-95, nearest 5.
  function percent(score, mid, p80) {
    if (![score, mid, p80].every(Number.isFinite) || p80 <= 0) return null;
    const p = 100 / (1 + Math.exp(-(score - mid) / (p80 / 1.28)));
    return Math.round(Math.min(95, Math.max(5, p)) / 5) * 5;
  }

  const band = (score, low, high) => !Number.isFinite(score) || !Number.isFinite(low) || !Number.isFinite(high) ? null
    : score > high ? 'above' : score < low ? 'below' : 'inside';
  const BAND_TEXT = {above: "Above DrawSight's range", inside: "Inside DrawSight's range", below: "Below DrawSight's range"};

  // f: {low, high, mid?, p80}; mid defaults to the range midpoint. Returns {mode: 'percent'|'band'|null, ...}.
  function odds(scorecard, type, score, f) {
    if (!f) return {mode: null};
    const b = band(score, f.low, f.high);
    if (!b) return {mode: null};
    const mid = Number.isFinite(f.mid) ? f.mid : (f.low + f.high) / 2;
    const pct = passes(scorecard, type) ? percent(score, mid, f.p80) : null;
    if (pct === null) return {mode: 'band', band: b, text: BAND_TEXT[b], low: f.low, high: f.high};
    return {mode: 'percent', percent: pct, band: b, text: 'about ' + pct + '% chance', label: LABEL, low: f.low, high: f.high};
  }

  const api = {MIN_ROUNDS, MIN_HIT, LABEL, BAND_TEXT, gate, passes, percent, band, odds};
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.DSOdds = api;
})(typeof window !== 'undefined' ? window : globalThis);
