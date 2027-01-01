/* The home page's score strip: DrawSight's estimated cutoff range for a stream, the visitor's score as a needle,
   and IRCC's published pool bands behind them. Bars use IRCC's own band edges and nothing finer. Text comes from the
   caller (already translated); this file holds geometry, markup and keyboard/pointer behaviour only. */
(function () {
  const MAIN = ['CEC', 'French', 'Healthcare', 'STEM', 'PNP'];
  const MAX_SCORE = 1200;
  const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
  const fill = (s, v) => String(s).replace(/\{(\w+)\}/g, (m, k) => k in v ? v[k] : m);

  function bandEdges(label) { const [a, c] = label.split('-').map(Number); return [a, c]; }

  // Bands are drawn as equal-width bars in ascending order; a score sits inside its band in proportion to the points it spans.
  function position(model, score) {
    const n = model.bands.length;
    if (!n) return 0;
    if (score <= model.bands[0].a) return 0;
    if (score > model.bands[n - 1].c) return 1;
    const i = model.bands.findIndex(b => score >= b.a && score <= b.c);
    if (i < 0) return 0;
    const b = model.bands[i];
    return (i + clamp((score - b.a) / (b.c - b.a + 1), 0, 1)) / n;
  }

  function scoreAt(model, x) {
    const n = model.bands.length;
    if (!n) return 0;
    const at = clamp(x, 0, 1) * n, i = Math.min(n - 1, Math.floor(at)), b = model.bands[i];
    return clamp(Math.round(b.a + (at - i) * (b.c - b.a + 1)), 0, MAX_SCORE);
  }

  // The range shown is the forecast row IRCC-size most likely for the next round (highest chance of that size).
  function pickRow(next) {
    const rows = (next && next.rows || []).filter(r => Number.isFinite(r.low) && Number.isFinite(r.high) && Number.isFinite(r.cutoff));
    return rows.reduce((best, r) => !best || (r.p_size || 0) > (best.p_size || 0) ? r : best, null);
  }

  function build({forecasts, pool, typeName, scorecard}) {
    const types = (forecasts && forecasts.types) || {};
    const streams = Object.keys(types).map(type => {
      const t = types[type], row = t && t.confidence !== 'none' ? pickRow(t.next) : null;
      return row ? {type, name: typeName(type), main: MAIN.includes(type), low: row.low, high: row.high, cutoff: row.cutoff,
        size: row.size, date: t.next.date || null, p80: t.margin ? t.margin.p80 : null} : null;
    }).filter(Boolean);
    streams.sort((a, b) => {
      const ia = MAIN.indexOf(a.type), ib = MAIN.indexOf(b.type);
      return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
    });
    const latest = pool && pool.latest, order = pool && pool.bands || [];
    const bands = latest ? order.slice().reverse().map(label => {
      const [a, c] = bandEdges(label);
      return {label, a, c, count: latest.bands[label]};
    }).filter(b => Number.isFinite(b.a) && Number.isFinite(b.c) && Number.isFinite(b.count)) : [];
    return {streams, bands, scorecard: scorecard || null, asof: latest ? latest.asof : null, total: latest ? latest.total : null};
  }

  function relation(stream, score) {
    if (!stream || !(score > 0)) return null;
    if (score > stream.high) return {kind: 'above', n: score - stream.high};
    if (score < stream.low) return {kind: 'below', n: stream.low - score};
    return {kind: 'inside', n: 0};
  }

  // A percentage only for streams passing the odds gate (computed from the scorecard); otherwise a band with the range.
  function oddsFor(model, stream, score) {
    const O = window.DSOdds;
    if (!O || !(score > 0 && score <= MAX_SCORE)) return null;
    const o = O.odds(model.scorecard, stream.type, score, {low: stream.low, high: stream.high, mid: stream.cutoff, p80: stream.p80});
    return o.mode ? o : null;
  }

  // Everything the strip draws for a stream and score, as plain numbers (0–1 across the bar).
  function view(model, type, score) {
    const stream = model.streams.find(s => s.type === type) || null;
    if (!stream) return null;
    const valid = score > 0 && score <= MAX_SCORE;
    const left = position(model, stream.low), right = position(model, stream.high);
    return {stream, left, width: Math.max(right - left, 0.004), cutoff: position(model, stream.cutoff),
      needle: valid ? position(model, score) : null, relation: valid ? relation(stream, score) : null, odds: valid ? oddsFor(model, stream, score) : null};
  }

  function sentence(L, rel, score) {
    if (!rel) return L.none;
    const key = rel.kind === 'inside' ? 'inside' : rel.kind + (rel.n === 1 ? 'One' : 'Many');
    return fill(L[key], {score, n: rel.n});
  }

  function rangeText(L, s, n0) {
    return fill(s.date ? L.rangeDated : L.range, {stream: s.name, low: n0(s.low), high: n0(s.high), cutoff: n0(s.cutoff), date: s.date ? L.date(s.date) : ''});
  }

  const oddsText = o => o ? (o.mode === 'percent' ? o.text + '. ' + o.label : o.text) : '';

  const pct = x => (x * 100).toFixed(2) + '%';

  function html(model, state, L, u) {
    const {esc, n0} = u;
    const v = view(model, state.type, state.score);
    const max = Math.max(...model.bands.map(b => b.count), 1);
    const pill = s => `<button type="button" class="pill" data-sl-type="${esc(s.type)}" aria-pressed="${s.type === state.type}">${esc(s.name.replace(/ \(.*\)/, ''))}</button>`;
    const more = model.streams.filter(s => !s.main);
    const bars = model.bands.map(b => `<span class="sl-bar" style="height:${Math.max(2, Math.round(b.count / max * 100))}%" title="${esc(fill(L.bandTitle, {band: b.label.replace('-', '–'), n: n0(b.count)}))}"></span>`).join('');
    const ticks = model.bands.map((b, i) => `<span class="sl-tick${i % 2 ? ' odd' : ''}">${b.a}</span>`).join('');
    const score = state.score > 0 && state.score <= MAX_SCORE ? state.score : null;
    return `<section class="sightline" id="sightline" aria-labelledby="sl-h" data-sl>
      <h2 id="sl-h">${esc(L.heading)}</h2>
      <div class="sl-pills" role="group" aria-label="${esc(L.streams)}">${model.streams.filter(s => s.main).map(pill).join('')}${more.length ? `<details class="sl-more"><summary>${esc(L.more)}</summary><div class="sl-pills">${more.map(pill).join('')}</div></details>` : ''}</div>
      <p class="sl-range" data-sl-range-text>${esc(v ? rangeText(L, v.stream, n0) : '')}</p>
      <div class="sl-track" data-sl-track>
        <div class="sl-bars" aria-hidden="true">${bars}</div>
        <div class="sl-range-band" data-sl-range aria-hidden="true" style="left:${pct(v ? v.left : 0)};width:${pct(v ? v.width : 0)}"></div>
        <div class="sl-cutoff" data-sl-cutoff aria-hidden="true" style="left:${pct(v ? v.cutoff : 0)}"></div>
        <div class="sl-needle" data-sl-needle role="slider" tabindex="0" aria-label="${esc(L.slider)}" aria-valuemin="0" aria-valuemax="${MAX_SCORE}" aria-valuenow="${score || 0}" aria-valuetext="${esc(sentence(L, v && v.relation, score))}"${v && v.needle != null ? ` style="left:${pct(v.needle)}"` : ' data-idle style="left:0"'}></div>
      </div>
      <div class="sl-ticks" aria-hidden="true">${ticks}</div>
      <p class="sr-only">${esc(fill(L.bars, {date: model.asof ? L.date(model.asof) : '', total: n0(model.total)}))}</p>
      <div class="sl-score"><label for="sl-score">${esc(L.score)}</label>
        <input id="sl-score" type="number" inputmode="numeric" min="0" max="${MAX_SCORE}" value="${score || ''}" placeholder="${esc(L.placeholder)}" data-sl-input></div>
      <p class="sl-verdict" data-sl-verdict role="status">${esc(score ? sentence(L, v && v.relation, score) : '')}</p>
      <p class="sl-odds" data-sl-odds>${esc(oddsText(v && v.odds))}</p>
      ${L.boosters ? `<p><a class="btn quiet" href="${esc(L.boostersUrl)}">${esc(L.boosters)}</a></p>` : ''}
      <p class="small muted sl-legend">${esc(L.bandNote)}</p>
      <p class="small muted sl-note">${esc(L.note)} <a href="#home-guide">${esc(L.noteLink)}</a></p>
    </section>`;
  }

  function mount(root, model, state, L, u, onScore) {
    const el = root.querySelector('[data-sl]');
    if (!el) return null;
    const $ = s => el.querySelector(s);
    const track = $('[data-sl-track]'), needle = $('[data-sl-needle]'), input = $('[data-sl-input]');
    const paint = () => {
      const v = view(model, state.type, state.score);
      if (!v) return;
      $('[data-sl-range]').style.left = pct(v.left); $('[data-sl-range]').style.width = pct(v.width);
      $('[data-sl-cutoff]').style.left = pct(v.cutoff);
      $('[data-sl-range-text]').textContent = rangeText(L, v.stream, u.n0);
      const text = state.score > 0 ? sentence(L, v.relation, state.score) : L.none;
      if (v.needle == null) { needle.setAttribute('data-idle', ''); needle.style.left = '0%'; } else { needle.removeAttribute('data-idle'); needle.style.left = pct(v.needle); }
      needle.setAttribute('aria-valuenow', state.score > 0 ? state.score : 0);
      needle.setAttribute('aria-valuetext', text);
      $('[data-sl-verdict]').textContent = state.score > 0 ? text : '';
      $('[data-sl-odds]').textContent = oddsText(v.odds);
      el.querySelectorAll('[data-sl-type]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.slType === state.type)));
    };
    const commit = score => {
      state.score = clamp(Math.round(score), 0, MAX_SCORE);
      input.value = state.score || '';
      paint();
      if (state.score > 0 && onScore) onScore(state.score);
    };
    el.querySelectorAll('[data-sl-type]').forEach(b => b.addEventListener('click', () => { state.type = b.dataset.slType; paint(); }));
    input.addEventListener('input', () => { const n = Math.round(+input.value); state.score = n > 0 && n <= MAX_SCORE ? n : null; paint(); });
    input.addEventListener('change', () => { const n = Math.round(+input.value); if (n > 0 && n <= MAX_SCORE) commit(n); else { state.score = null; input.value = ''; paint(); } });
    needle.addEventListener('keydown', ev => {
      const step = {ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 10, PageDown: -10}[ev.key];
      const jump = {Home: 0, End: MAX_SCORE}[ev.key];
      if (step === undefined && jump === undefined) return;
      ev.preventDefault();
      const v = view(model, state.type, null), from = state.score > 0 ? state.score : Math.round(v ? v.stream.cutoff : 0);
      commit(jump !== undefined ? jump : from + (state.score > 0 ? step : 0));
    });
    const fromPointer = ev => { const r = track.getBoundingClientRect(); if (r.width > 0) commit(scoreAt(model, (ev.clientX - r.left) / r.width)); };
    track.addEventListener('pointerdown', ev => {
      fromPointer(ev);
      if (!track.setPointerCapture) return;
      try { track.setPointerCapture(ev.pointerId); } catch (e) { return; }
      const move = e => fromPointer(e), up = () => { track.removeEventListener('pointermove', move); track.removeEventListener('pointerup', up); };
      track.addEventListener('pointermove', move); track.addEventListener('pointerup', up);
    });
    paint();
    return {paint, state};
  }

  window.Sightline = {MAIN, build, view, position, scoreAt, html, mount, sentence, oddsText};
})();
