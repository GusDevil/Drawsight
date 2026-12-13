/* Page renderers. Each returns a promise. Uses window.DS helpers from app.js. */
(function () {
  'use strict';
  const {simNote, esc, data, store, fmtDate, fmtRange, pct, n0, n1, D, addDays, ruler, lineChart, barsChart, adSlot, explainType, pInvitedRound, pInvited, typeName, confLabel, DAYS, $, $$, wireTabs} = window.DS;
  const P = window.PAGES = window.PAGES || {};
  const you = () => { const s = store.get('score', null); return s && s.total ? s.total : null; };
  const youCats = () => store.get('cats', null);
  // can the saved profile be invited in this round type? null = no profile saved
  const eligibleFor = t => {
    const cats = youCats(); const prof = store.get('profile', null);
    if (!cats || !prof) return null;
    if (t === 'PNP') return !!prof.pnp;
    if (t === 'General') return true;
    return cats.includes(t);
  };
  P.eligibleFor = eligibleFor;

  // size explorer: cutoff for any round size, interpolated on log size between the sizes the models forecast
  function cutAtSize(rows, z) {
    const r = rows.filter(x => x.size && x.cutoff != null).sort((a, b) => a.size - b.size);
    if (r.length < 2) return null;
    const lx = Math.log(z);
    let i = r.findIndex(x => x.size >= z);
    let a, b, note = '';
    if (i === -1) { a = r[r.length - 2]; b = r[r.length - 1]; note = 'outside'; }
    else if (i === 0) { if (r[0].size === z) return Object.assign({}, r[0], {note: ''}); a = r[0]; b = r[1]; note = 'outside'; }
    else { a = r[i - 1]; b = r[i]; }
    const t = (lx - Math.log(a.size)) / (Math.log(b.size) - Math.log(a.size));
    const f = k => a[k] + t * (b[k] - a[k]);
    return {size: z, cutoff: f('cutoff'), low: Math.floor(f('low')), high: Math.ceil(f('high')), note, minSize: r[0].size, maxSize: r[r.length - 1].size};
  }
  P.cutAtSize = cutAtSize;
  function sizeExplorer(id, rows, typeLabel, typeId) {
    const r = rows.filter(x => x.size && x.cutoff != null);
    if (r.length < 2) return `<p class="small muted">Not enough rounds of this type to estimate how size changes the cutoff, so only the most common size is shown.</p>`;
    const lo = Math.min(...r.map(x => x.size)), hi = Math.max(...r.map(x => x.size));
    const start = r.reduce((best, x) => (x.p_size || 0) > (best.p_size || 0) ? x : best, r[Math.floor(r.length / 2)]).size;
    return `<div class="panel" style="margin-top:10px" data-explorer="${esc(id)}" data-type="${esc(typeId || '')}">
      <label for="sz-${esc(id)}"><b>Try a round size</b> for ${esc(typeLabel)}</label>
      <div class="grid2"><input id="sz-${esc(id)}" type="number" inputmode="numeric" min="100" max="15000" step="100" value="${start}">
      <input type="range" min="${Math.max(100, Math.round(lo / 2 / 100) * 100)}" max="${Math.round(hi * 1.5 / 100) * 100}" step="100" value="${start}" aria-label="Round size slider"></div>
      <div class="sz-out" aria-live="polite" style="margin-top:10px"></div></div>`;
  }
  function wireExplorers(root, rowsById) {
    $$('[data-explorer]', root).forEach(box => {
      const rows = rowsById[box.dataset.explorer]; if (!rows) return;
      const num = box.querySelector('input[type=number]'), rng = box.querySelector('input[type=range]'), out = box.querySelector('.sz-out');
      const draw = z => {
        z = Math.max(100, Math.min(15000, Math.round(+z || 0)));
        const c = cutAtSize(rows, z); if (!c) return;
        const y = eligibleFor(box.dataset.type) === false ? null : you();
        out.innerHTML = `<div style="display:flex;gap:18px;align-items:center;flex-wrap:wrap"><div><div class="muted small">Projected cutoff at ${n0(z)}</div><div class="chance num">${n1(c.cutoff)} <small>likely ${c.low}–${c.high}</small></div></div>
          ${y ? `<div><div class="muted small">Your chance at this size</div><div class="chance num">${pct(pInvited(y, c))}</div></div>` : ''}</div>
          <div class="ruler">${ruler(c, y)}</div>${c.note === 'outside' ? `<p class="small" style="color:var(--forecast)">${n0(z)} is outside the sizes the models ran (${n0(c.minSize)} to ${n0(c.maxSize)}). The number is a straight-line extension and less reliable.</p>` : ''}`;
      };
      num.addEventListener('input', () => { rng.value = num.value; draw(num.value); });
      rng.addEventListener('input', () => { num.value = rng.value; draw(rng.value); });
      draw(num.value);
    });
  }
  P.sizeExplorer = sizeExplorer; P.wireExplorers = wireExplorers;

  function mostLikelyRow(rows, typical) {
    if (!rows || !rows.length) return null;
    const withP = rows.filter(r => r.p_size != null);
    if (withP.length) return withP.reduce((a, b) => b.p_size > a.p_size ? b : a);
    const t = typical || 3000;
    return rows.reduce((a, b) => Math.abs(Math.log(b.size / t)) < Math.abs(Math.log(a.size / t)) ? b : a);
  }
  // the best 3-4 models side by side at the headline size, each with its projected margin; after the round the same models are scored
  function modelTable(f, typeId) {
    const ms = (f && f.models) || [];
    if (!ms.length) return '';
    return `<div class="mtable"><div class="mhead"><span>Model, at ${n0(f.models_size)} invited</span><span>Cutoff</span><span>Margin</span><span></span></div>` + ms.map(m => `<div class="mline${m.headline ? ' head' : ''}">
      <span class="mname">${esc(m.family)}${m.headline ? ' <span class="muted" style="font-weight:400">(headline)</span>' : ''}</span><span class="mval num">${n1(m.value)}</span><span class="mmarg num">${m.margin != null ? '±' + n1(m.margin) : ''}</span><span></span>
      ${(() => { const bits = []; if (m.basis && m.basis !== 'typical miss in tests') bits.push(`margin from ${esc(m.basis)}`); if (m.live && m.live.length) bits.push(`live misses since Nov 3: ${m.live.map(v => n1(v)).join(', ')}`); if (m.note) bits.push(esc(m.note)); return bits.length ? `<span class="hint">${bits.join('; ')}</span>` : ''; })()}</div>`).join('') + `<div class="hint" style="margin-top:2px">Margins use historical errors or model assumptions; future coverage is not guaranteed.</div></div>`;
  }
  P.modelTable = modelTable;
  function modelsBeside(e, top) { return modelTable(e.forecast, e.type); }
  // cutoff adjuster: slide a cutoff, see the chance IRCC's cutoff lands at or below it (averaged over likely round sizes)
  function adjuster(id, rows, top) {
    const lo = Math.floor((top.low - 15) / 5) * 5, hi = Math.ceil((top.high + 15) / 5) * 5;
    const start = you() && you() >= lo && you() <= hi ? you() : Math.round(top.cutoff);
    return `<div class="adjuster" data-adj="${esc(id)}"><label class="small" for="adj-${esc(id)}" style="margin:0">Try a cutoff: slide to see the chance IRCC's cutoff is at or below it</label>
      <input id="adj-${esc(id)}" type="range" min="${lo}" max="${hi}" step="1" value="${start}"><div class="adj-out" aria-live="polite"></div></div>`;
  }
  function wireAdjusters(root, rowsById, topById) {
    $$('[data-adj]', root).forEach(box => {
      const id = box.dataset.adj, rows = rowsById[id], top = topById[id]; if (!rows || !top) return;
      const inp = box.querySelector('input'), out = box.querySelector('.adj-out'), rul = root.querySelector(`[data-ruler="${id}"]`);
      const lo = +inp.min, hi = +inp.max;
      const y0 = rul ? (rul.dataset.you ? +rul.dataset.you : null) : null;
      const draw = () => {
        const v = +inp.value;
        const p = rows.some(r => r.p_size != null) ? pInvitedRound(v + 0.0, rows) : pInvited(v, top);
        const avg = rows.some(r => r.p_size != null);
        out.innerHTML = `Chance the cutoff is <b class="num">${v}</b> or lower: <b class="num">${pct(p)}</b>. Above ${v}: ${pct(1 - p)}.${avg ? ' <span class="muted">Averaged over the likely round sizes, so smaller rounds with higher cutoffs count too.</span>' : ''}`;
        if (rul) rul.innerHTML = ruler(top, rul.dataset.you ? +rul.dataset.you : null, {test: v});
      };
      inp.addEventListener('input', draw); draw();
    });
  }
  P.adjuster = adjuster; P.wireAdjusters = wireAdjusters;
  function forecastRow(e, week, hc, idx, chanceLabel = 'this week') {
    const rows = (e.forecast && e.forecast.rows) || [];
    const top = mostLikelyRow(rows, e.forecast && e.forecast.typical_size); const el = eligibleFor(e.type); const y = el === false ? null : you();
    const pY = y && rows.length ? (rows.some(r => r.p_size != null) ? pInvitedRound(y, rows) : pInvited(y, top)) : null;
    const id = 'x' + idx;
    return `<div class="row reveal">
      <div class="name">${esc(typeName(e.type))}<small>${top ? (top.p_size != null ? `Most likely size ${n0(top.size)}` : `Typical size ${n0(top.size)}`) : 'No cutoff forecast'}</small></div>
      <div><div class="chance num">${pct(e.p_now)}<small>chance ${esc(chanceLabel)}${week && week.in_progress && e.p_before_week !== e.p_now ? `, was ${pct(e.p_before_week)}` : ''}</small></div><div class="meter"><i style="width:${Math.round(e.p_now * 100)}%"></i></div></div>
      <div class="ruler-cell">${top ? `<div class="small"><b class="num">Most likely ${n1(top.cutoff)}</b> <span class="muted num">likely range ${top.low}–${top.high}</span>${pY != null ? `<br><span style="color:var(--you)">Your chance if it runs: <b>${pct(pY)}</b></span>` : el === false ? `<br><span class="muted">Your profile doesn't look eligible for this round type.</span>` : ''}</div>${modelsBeside(e, top)}<div class="ruler" data-ruler="${id}" ${y != null ? `data-you="${y}"` : ''}>${ruler(top, y)}</div>${adjuster(id, rows, top)}` : '<span class="muted small">No cutoff forecast is currently available.</span>'}</div>
      <div style="display:flex;flex-direction:column;gap:6px;align-items:flex-end"><span class="conf ${esc(e.confidence)}">${esc(confLabel(e.confidence))}</span>
        <button class="btn quiet" aria-expanded="false" aria-controls="${id}" data-toggle="${id}">How we got this</button></div>
    </div><div class="detail" id="${id}" hidden>${explainType(e, week, {hc})}${rows.length > 1 ? sizeExplorer(id, rows, typeName(e.type), e.type) : ''}</div>`;
  }
  function wireToggles(root) {
    $$('[data-toggle]', root).forEach(b => b.addEventListener('click', () => {
      const el = document.getElementById(b.dataset.toggle); const open = el.hidden; el.hidden = !open; b.setAttribute('aria-expanded', open);
    }));
  }
  function modelLine(m, actualSize) {
    const sz = m.size_used && m.size_used !== 'any' && String(m.size_used) !== String(actualSize) ? `for ${n0(+m.size_used)} invited, ` : '';
    return `<div class="mline"><span class="mname">${esc(m.family === 'Other saved model' ? m.label : m.family)}</span>
      <span class="mval num">${n1(m.forecast)}</span><span class="mmiss num">${m.error > 0 ? '+' : ''}${n1(m.error)}</span>
      <span class="hint">${sz}saved ${esc(fmtDate(String(m.made_at).slice(0, 10)))}${m.low != null ? `, range ${n0(m.low)}–${n0(m.high)} ${m.in_range ? '<span class="ok">hit</span>' : '<span class="bad">missed</span>'}` : ''}</span></div>`;
  }
  function sideBySide(list, opts) {
    opts = opts || {};
    if (!list.length) return '';
    let hasSim = false;
    const howTxt = h => h === 'exact' ? '' : h === 'extended' ? ' (extended to this size)' : h === 'interpolated' ? ' (between its saved sizes)' : ' (from the two above)';
    const rows = list.map((x, i) => {
      const best = x.matched || [];
      const all = x.models || [];
      if (best.some(m => m.family === 'Pool simulation')) hasSim = true;
      const id = (opts.id || 'sb') + i;
      const experimental = (opts.challenger || []).find(r => String(r.round) === String(x.n) && r.date === x.date &&
        r.type === x.type && r.size === x.size && r.actual === x.cutoff);
      const experimentalLine = experimental ? experimental.status === 'scored'
        ? `<p class="small"><b>Experimental challenger:</b> ${n1(experimental.challenger)}, miss ${experimental.challenger_error > 0 ? '+' : ''}${n1(experimental.challenger_error)}${experimental.challenger_low != null ? `, estimated range ${n1(experimental.challenger_low)}–${n1(experimental.challenger_high)}` : ''}. Saved before the draw date.</p>`
        : `<p class="small muted">Experimental challenger not scored: ${esc(experimental.reason)}.</p>` : '';
      const lines = best.length ? best.map(m => `<div class="mline"><span class="mname">${esc(m.family === 'Main model (headline at the time)' ? 'Main model' : m.family)}</span>
          <span class="mval num">${n1(m.value)}</span><span class="mmarg num">${m.margin != null ? '±' + n1(m.margin) : ''}</span><span class="mmiss num ${m.in_margin === false ? 'bad' : m.in_margin ? 'ok' : ''}">${m.error > 0 ? '+' : ''}${n1(m.error)}</span>
          <span class="hint">at ${n0(x.size)} invited${esc(howTxt(m.how))}; saved ${esc(fmtDate(String(m.made_at).slice(0, 10)))}${m.baseline ? '; a no-change baseline: the model warned before the round that it could not see the Nov 3 rule change' : ''}${m.margin != null ? `; margin from ${esc(m.margin_basis)}` : ''}</span></div>`).join('')
        : (x.ours ? `<div class="mline"><span class="mname">Main model</span><span class="mval num">${n1(x.ours.forecast)}</span><span class="mmarg num">${x.ours.low != null ? '±' + n1((x.ours.high - x.ours.low) / 2) : ''}</span><span class="mmiss num">${x.ours.error > 0 ? '+' : ''}${n1(x.ours.error)}</span><span class="hint">saved ${esc(fmtDate(String(x.ours.made_at).slice(0, 10)))}${x.ours.size_used && x.ours.size_used !== 'any' && String(x.ours.size_used) !== String(x.size) ? `; forecast for ${n0(+x.ours.size_used)} invited` : ''}</span></div>` : '');
      return `<div class="vsrow"><div><b>#${x.n} ${esc(typeName(x.type))}</b><div class="hint">${esc(fmtDate(x.date, 'day'))}${opts.year ? ', ' + D(x.date).getUTCFullYear() : ''}, ${n0(x.size)} invited</div></div>
        <div class="vsact"><span class="muted small">IRCC actual</span><div class="act-num num">${x.cutoff}</div></div>
        <div>${lines ? `<div class="mhead"><span>Best models, saved before the round</span><span>Cutoff</span><span>Margin</span><span>Miss</span></div>${lines}` : '<span class="muted small">No forecast was saved before this round.</span>'}
          ${experimentalLine}<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px">${all.length ? `<button class="btn quiet small-btn" data-toggle="${id}" aria-expanded="false" aria-controls="${id}">All ${all.length} saved forecasts</button>` : ''}<a class="btn quiet small-btn" href="forecasts.html?type=${esc(x.type)}">All ${esc(typeName(x.type))} projections</a></div>
          ${all.length ? `<div id="${id}" hidden class="small" style="margin-top:6px"><div class="tbl"><table><thead><tr><th>Model</th><th>Saved</th><th class="r">For size</th><th class="r">Cutoff</th><th class="r">Saved margin</th><th class="r">Miss</th></tr></thead><tbody>${all.map(m => `<tr><td>${esc(m.family === 'Other saved model' ? m.label : m.family)}</td><td>${esc(String(m.made_at).replace('T', ' '))}</td><td class="r num">${m.size_used === 'any' ? 'any' : n0(+m.size_used)}</td><td class="r num">${n1(m.forecast)}</td><td class="r num">${m.margin != null ? '±' + n1(m.margin) : 'not saved'}</td><td class="r num">${m.error > 0 ? '+' : ''}${n1(m.error)}</td></tr>`).join('')}</tbody></table></div><p class="hint">Each source's latest forecast saved before the round, at its saved size; the miss may reflect a different invitation size.</p></div>` : ''}</div></div>`;
    }).join('');
    return `<div class="vs-list">${rows}</div><p class="small muted">Each model's cutoff is shown at IRCC's actual round size. Where a model only saved other sizes, its value is extended along its own size curve. Margins use historical misses or model assumptions; future coverage is not guaranteed. Miss = model minus IRCC's cutoff.</p>${hasSim ? simNote(true) : ''}`;
  }
  P.sideBySide = sideBySide;

  // ---------- tickets: the same layout for every projection; green with misses once IRCC publishes ----------
  const SHORT = {'Two-model average': 'Average', 'Pool simulation': 'Simulation', 'Equation model': 'Equation', 'Statistical model': 'Statistical',
    'Size-moved last cutoff': 'Last cutoff, size-moved', 'Mean of last 3': 'Mean of last 3', 'Main model (headline at the time)': 'Main model',
    'Headline (two models combined)': 'Average', 'Headline': 'Headline'};
  function forecastTicket(e) {
    const f = e.forecast || {}; const rows = f.rows || [];
    const top = mostLikelyRow(rows, f.typical_size);
    const ms = (f.models || []).filter(m => !(m.note || '').startsWith('not used'));
    return `<div class="ticket forecast"><div class="t-type">${esc(typeName(e.type))}?</div>
      <div class="t-cut num">${top ? n0(top.cutoff) : '—'}</div>
      <div class="t-sub num">${pct(e.p_now)} chance${top ? `, likely ${top.low}–${top.high}` : ''}${f.models_size ? `<br>at ${n0(f.models_size)} invited` : ''}</div>
      ${ms.map(m => `<div class="t-vs num">${esc(SHORT[m.family] || m.family)} ${n1(m.value)}${m.margin != null ? ` ±${n1(m.margin)}` : ''}</div>`).join('')}</div>`;
  }
  function confirmedTicket(x) {
    return `<div class="ticket confirmed"><div class="t-type">${esc(typeName(x.type))}</div><div class="t-cut num">${x.cutoff}</div><div class="t-sub num">#${x.n}, ${n0(x.size)} invited</div>
      ${(x.matched || []).map(m => `<div class="t-vs num">${esc(SHORT[m.family] || m.family)}${m.baseline ? ' (no-change baseline)' : ''} ${n1(m.value)}${m.margin != null ? ` ±${n1(m.margin)}` : ''}, miss ${m.error > 0 ? '+' : ''}${n1(m.error)}${m.in_margin === true ? ' ✓' : m.in_margin === false ? ' ✗' : ''}</div>`).join('')}</div>`;
  }
  // one Monday-to-Friday strip; forecasts go on their likely day when the calendar gives one, the rest are listed under it
  function weekStrip(wk, today, opts) {
    opts = opts || {};
    const days = [0, 1, 2, 3, 4].map(i => addDays(wk.monday, i));
    const hcE = wk.expected.find(e => e.type === 'Healthcare');
    const hcDate = hcE && hcE.forecast && hcE.forecast.date;
    const dayOf = e => {
      const d = e.forecast && e.forecast.date;
      if (e.type === 'Healthcare' && hcDate && days.includes(hcDate) && hcDate >= today) return hcDate;
      if (e.type === 'Physicians' && hcDate && days.includes(addDays(hcDate, -1)) && addDays(hcDate, -1) > today) return addDays(hcDate, -1);
      if (['CEC', 'PNP', 'French'].includes(e.type) && d && days.includes(d) && d > today) return d;
      return null;
    };
    const minP = opts.minP || 0.05;
    const strip = days.map(d => {
      const conf = (wk.happened || []).filter(x => x.date === d).map(confirmedTicket).join('');
      const fc_ = wk.expected.filter(e => dayOf(e) === d && e.p_now >= minP).map(forecastTicket).join('');
      const cls = d === today ? 'today' : d < today ? 'past' : '';
      return `<div class="day ${cls}"><div class="day-name"><b>${DAYS[D(d).getUTCDay()]}</b><span>${fmtDate(d)}</span></div>${conf}${fc_}${!conf && !fc_ ? `<div class="small muted" style="margin-top:8px">${d < today ? 'No round' : ''}</div>` : ''}</div>`;
    }).join('');
    const anyDay = wk.expected.filter(e => !dayOf(e) && e.p_now >= (opts.anyMin || 0.1));
    return `<div class="days">${strip}</div>
      ${anyDay.length ? `<p class="small" style="margin:14px 0 6px"><b>Also possible on any ${wk.in_progress ? 'remaining ' : ''}day:</b></p><div class="any-day">${anyDay.map(forecastTicket).join('')}</div>` : ''}`;
  }

  // ---------- HOME ----------
  P.home = async function () {
    const [w, fc] = await Promise.all([data('week'), data('forecasts')]);
    const challengerRecord = await data('challenger_record').catch(() => null);
    const challenger = challengerRecord && Array.isArray(challengerRecord.rounds) ? challengerRecord.rounds : [];
    const sc = await data('scorecard').catch(() => null);
    const dateParts = new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Toronto', year: 'numeric', month: '2-digit', day: '2-digit'})
      .formatToParts(new Date()).reduce((out, part) => { out[part.type] = part.value; return out; }, {});
    const today = `${dateParts.year}-${dateParts.month}-${dateParts.day}`;
    const wk = w.this_week, ended = today > wk.friday, y = you();
    const next = w.next_week && w.next_week.friday >= today ? w.next_week : null;
    const rounds = await data('rounds');
    const recent = sc ? sc.live.filter(r => r.date >= '2026-10-28').map(r => ({n: r.round, date: r.date, type: r.type, size: r.size, cutoff: r.actual,
      models: (sc.models_by_round || {})[String(r.round)] || [], matched: (sc.matched_by_round || {})[String(r.round)] || [],
      ours: r.forecast != null ? {forecast: r.forecast, low: r.low, high: r.high, size_used: r.size_used, error: r.error, in_range: r.in_range === true || r.in_range === 'True', made_at: r.made_at} : null})).reverse() : [];
    const rest = wk.expected.filter(e => e.p_now >= 0.05);
    const unlikely = wk.expected.filter(e => e.p_now > 0 && e.p_now < 0.05);
    const nextMain = next ? next.expected.filter(e => e.p_now >= 0.10) : [];
    const nextLow = next ? next.expected.filter(e => e.p_now > 0 && e.p_now < 0.10) : [];
    const nextBlock = next ? `<h2>${today >= next.monday ? 'Expected draw week' : 'Next expected draw week'}: ${esc(fmtRange(next.monday, next.friday))}</h2>
      <p class="muted">Early call${next.call_made_at ? `, saved ${esc(fmtDate(String(next.call_made_at).slice(0, 10), 'y'))}` : ''}. These are estimates, not an IRCC schedule; draws can happen in other weeks.${w.today !== today ? ' The view has not yet been updated today.' : ''}</p>
      <section class="week" aria-label="Next expected draw week, day by day">${weekStrip(Object.assign({happened: [], in_progress: false}, next), today, {minP: 0.10, anyMin: 0.10})}
        <div class="legend"><span><span class="key f"></span>Forecast, with each model's projection and margin</span></div></section>
      <h3>Details for the expected week</h3>
      <div class="rows" id="next">${nextMain.map((e, i) => forecastRow(e, null, fc.healthcare, 'n' + i, 'in this expected week')).join('')}</div>
      ${nextLow.length ? `<p class="small muted" style="margin-top:10px">Less likely that week (under 10% each): ${nextLow.map(e => `${esc(typeName(e.type))} ${pct(e.p_now)}`).join(', ')}.</p>` : ''}`
      : '<h2>Next expected draw week</h2><p class="muted">An upcoming week forecast is not currently available.</p>';
    const main = $('#main');
    main.innerHTML = `
      <div class="wrap">
        <div class="home-intro">
          <div><p class="eyebrow">Independent Express Entry insights</p>
            <h1>Understand the draws. Explore what comes next.</h1>
            <p class="lede">See confirmed IRCC results, explore the pool and compare our forecasts with what actually happened.</p>
            <p class="small muted">Forecasts are estimates, not facts or IRCC announcements. The simulation creates fictional candidate profiles using published pool data and assumptions to explore possible outcomes; they are not actual IRCC records.</p>
            <div class="home-actions"><a class="btn primary" href="calculator.html">Calculate my CRS score</a><a class="btn" href="explore.html">Explore past draws</a></div>
          </div>
          <div class="home-latest"><span class="home-latest-label">Latest confirmed round</span>
            ${rounds.length ? (() => { const r = rounds.reduce((a, b) => b.date > a.date || (b.date === a.date && b.n > a.n) ? b : a); return `<strong>${esc(typeName(r.type))}</strong><span>${esc(fmtDate(r.date, 'y'))} · Round #${n0(r.n)}</span><div class="home-stats"><div><b class="num">${n0(r.cutoff)}</b><small>CRS cutoff</small></div><div><b class="num">${n0(r.size)}</b><small>invitations</small></div></div>`; })() : '<span>Round data is unavailable.</span>'}
            <a href="explore.html">Explore confirmed results →</a>
          </div>
        </div>
        <nav class="journeys" aria-label="Find what you need">
          <a href="#draw-week"><b>${ended ? 'What could happen next?' : 'What happened this week?'}</b><span>Results and forecasts</span></a>
          <a href="forecasts.html"><b>What could happen next?</b><span>Explore by category</span></a>
          <a href="pool.html"><b>Where do I stand?</b><span>Explore the pool</span></a>
          <a href="record.html"><b>How accurate are forecasts?</b><span>See the track record</span></a>
        </nav>
        <div id="draw-week"></div>
        ${ended ? nextBlock : ''}
        ${!ended ? `<h2>Express Entry rounds this week</h2>
        <p class="lede">${esc(fmtRange(wk.monday, wk.friday))}. Rounds IRCC has confirmed are solid. Everything with a dotted edge is our forecast, with its chance and its likely range.</p>
        <details class="panel read-guide"><summary>How to read this week's forecasts</summary>
          <ul class="small"><li>Solid green cards are rounds IRCC has confirmed; dotted gold cards are DrawSight forecasts, not announcements.</li>
            <li><b>Chance this week</b> estimates whether a round of that type will happen. <b>Your chance if it runs</b> estimates whether your score reaches its cutoff. They answer different questions.</li>
            <li>The <b>range</b> uses historical misses or model assumptions. Future coverage is unverified, especially for rare categories. Chances are estimates, not guarantees.</li></ul>
        </details>
        <div class="you-bar">${y ? `<div><span class="muted small">Your CRS score</span><div class="you-score num">${y}</div></div><div class="you-cats"><span class="muted small">You look eligible for</span><div>${(youCats() || []).length ? [...new Set(youCats())].map(c => `<span class="pill">${esc(typeName(c))}</span>`).join(' ') : '<span class="small">Add your occupation in the calculator to see your categories.</span>'}</div></div><a class="btn" href="calculator.html">Update</a>`
          : `<div><b>Where do you stand?</b><div class="small muted">Work out your CRS score with the Nov 2026 rules and see which programs and categories you qualify for. Every forecast on this page then shows your chance.</div></div><a class="btn primary" href="calculator.html">Calculate my score and eligibility</a>`}</div>
        <section class="week" aria-label="This week, day by day">
          <div class="week-head"><h2>${wk.in_progress ? 'This draw week' : 'Next draw week'}</h2><span class="small muted">Chances saved before the week: ${esc(wk.call_made_at ? fmtDate(wk.call_made_at.slice(0, 10), 'y') : 'none')}${wk.in_progress ? ', adjusted for days passed' : ''}. View updated ${esc(String(w.made_at).replace('T', ' '))} Toronto time; within-day timing is approximate.</span></div>
          ${weekStrip(wk, today)}
          <div class="legend"><span><span class="key c"></span>Confirmed by IRCC</span><span><span class="key f"></span>Forecast</span>${y ? '<span><span class="key y"></span>Your score</span>' : ''}</div>
          <p class="small muted" style="margin-top:8px">${esc(w.note)}</p>
        </section>

        <h2>Still possible this week</h2>
        <p class="muted">Chance of at least one round of each type before the week ends, and the cutoff if it runs. Open <b>How we got this</b> for the numbers behind each line.</p>
        <div class="rows" id="exp">${rest.map((e, i) => forecastRow(e, wk, fc.healthcare, i)).join('') || '<p>No more rounds expected this week.</p>'}</div>
        ${simNote(true)}
        ${unlikely.length ? `<p class="small muted" style="margin-top:10px">Less likely this week (under 5% each): ${unlikely.map(e => `${esc(typeName(e.type))} ${pct(e.p_now)}`).join(', ')}. <a href="forecasts.html">Their forecasts</a></p>` : ''}` : ''}

        ${wk.happened.length ? `<h2>${ended ? 'Previous forecast week' : 'This week'}: our forecasts against IRCC's results</h2>${sideBySide(wk.happened, {id: 'wk', challenger})}` : ''}

        ${recent.length ? `<h2>Recent rounds: forecast against actual</h2><p class="muted">Every round since our live record started (Oct 28, 2026), newest first. <a href="record.html">Full track record</a></p>${sideBySide(recent, {year: true, id: 'rc', challenger})}` : ''}

        ${adSlot('home')}

        ${!ended && next ? nextBlock : ''}

        <h2>More</h2>
        <div class="split">
          <div class="panel"><h3 style="margin-top:0">Your score and eligibility</h3><p>Score your profile with IRCC's current points grid, see how it changes on future dates, what would raise it most, and which programs and categories you qualify for.</p><a class="btn primary" href="calculator.html">Open the calculator</a></div>
          <div class="panel"><h3 style="margin-top:0">Look back at any week</h3><p>Pick a past week and compare saved forecasts with IRCC's results. Retrospective backtests are labelled separately.</p><a class="btn" href="lookback.html">Look back</a></div>
        </div>
      </div>`;
    wireToggles(main);
    const rowsById = {};
    rest.forEach((e, i) => { rowsById['x' + i] = (e.forecast && e.forecast.rows) || []; });
    nextMain.forEach((e, i) => { rowsById['xn' + i] = (e.forecast && e.forecast.rows) || []; });
    wireExplorers(main, rowsById);
    const topById = {};
    rest.forEach((e, i) => { topById['x' + i] = mostLikelyRow((e.forecast && e.forecast.rows) || [], e.forecast && e.forecast.typical_size); });
    nextMain.forEach((e, i) => { topById['xn' + i] = mostLikelyRow((e.forecast && e.forecast.rows) || [], e.forecast && e.forecast.typical_size); });
    wireAdjusters(main, rowsById, topById);
  };

  // ---------- FORECASTS (every type) ----------
  P.forecasts = async function () {
    const [fc, shadow] = await Promise.all([data('forecasts'), data('challenger').catch(() => null)]); const y0 = you();
    const order = ['Healthcare', 'CEC', 'French', 'PNP', 'Physicians', 'SeniorManagers', 'STEM', 'Trades', 'Education', 'Transport', 'Researchers', 'Military', 'FSW', 'FST', 'General', 'Agriculture'];
    const types = order.filter(t => fc.types[t]);
    const sel = new URLSearchParams(location.search).get('type') || (youCats() && youCats()[0]) || 'Healthcare';
    const initial = types.includes(sel) ? sel : 'Healthcare';
    const main = $('#main');
    main.innerHTML = `<div class="wrap"><h1>Forecasts for every round type</h1>
      <p class="lede">The next round's cutoff for each program and category, by round size, with the chance of a round in the next draw week. Pick a type.</p>
      <p class="small muted">Forecasts are estimates, not facts or IRCC announcements. The simulation creates fictional candidate profiles using published pool data and assumptions to explore possible outcomes; they are not actual IRCC records.</p>
      <div class="steps" id="forecast-tabs" role="tablist" aria-label="Round type" aria-orientation="horizontal">${types.map(t => `<button type="button" role="tab" id="forecast-tab-${t}" aria-controls="forecast-panel" aria-selected="${t === initial}" tabindex="${t === initial ? 0 : -1}" data-t="${t}">${esc(typeName(t))}</button>`).join('')}</div>
      <section id="forecast-panel" role="tabpanel" tabindex="0" aria-labelledby="forecast-tab-${initial}"><div id="fc-body"></div></section>${adSlot('forecasts')}</div>`;
    const draw = t => {
      const x = fc.types[t]; const rows = (x.next && x.next.rows) || []; const y = eligibleFor(t) === false ? null : y0;
      const top = mostLikelyRow(rows, x.next && x.next.typical_size);
      const hist = x.history || [];
      const isHC = t === 'Healthcare';
      let html = `<div class="split"><div>
        <h2 style="margin-top:8px">${esc(x.name)}</h2>
        <p><span class="conf ${esc(x.confidence)}">${esc(confLabel(x.confidence))}</span></p>
        <p>${esc(x.method)}</p>
        ${x.last ? `<p>Last round: <b>#${x.last.n}</b> on ${esc(fmtDate(x.last.date, 'y'))}, ${n0(x.last.size)} invited, cutoff <b>${x.last.cutoff}</b>. Rounds in 2026: ${x.rounds_2026}.</p>` : '<p>No round of this type yet.</p>'}
        ${x.p_next_draw_week != null ? `<p>Chance of a round in the next draw week: <b>${pct(x.p_next_draw_week)}</b>.</p>` : ''}
        ${x.next && x.next.models && x.next.models[0] && x.next.models[0].margin != null ? `<p>Projected margin of the headline: <b>±${n1(x.next.models[0].margin)}</b> points (${esc(x.next.models[0].basis)}). Each model's margin is checked when IRCC publishes the round, and the newest misses feed the next margins.</p>` : ''}
        </div><div class="panel">${top ? `<div class="muted small">Next round${x.next.date ? `, around ${esc(fmtDate(x.next.date, 'y'))}` : ''}, at ${n0(top.size)}</div><div class="score-big num" style="font-size:52px">${n1(top.cutoff)}</div><div class="small muted num">likely ${top.low}–${top.high}</div><div class="ruler" data-ruler="fcadj" ${y != null ? `data-you="${y}"` : ''}>${ruler(top, y)}</div>${modelTable(x.next, t)}${adjuster('fcadj', rows, top)}` : '<p class="muted">No cutoff forecast for this type.</p>'}</div></div>`;
      const currentShadow = shadow && shadow.schema_version === 1 && shadow.site_generated_at === fc.generated_at_utc;
      const alternatives = currentShadow && shadow.categories && shadow.categories[t];
      const comparison = top && Array.isArray(alternatives) ? alternatives.find(r => r.size === top.size) : null;
      html += `<section class="panel shadow-comparison"><h3>Experimental challenger</h3>
        ${comparison ? `<p>At <b>${n0(top.size)}</b> invitations, the current forecast is <b>${n1(top.cutoff)}</b> and this experimental alternative is <b>${n1(comparison.cutoff)}</b>${comparison.low != null && comparison.high != null ? ` (estimated range ${n1(comparison.low)}–${n1(comparison.high)})` : ' (no estimated range available)'}.</p>
        <p class="small muted">Generated ${esc(fmtDate(String(shadow.generated_at).slice(0, 10), 'y'))} at ${esc(String(shadow.generated_at).slice(11, 16))} UTC and paired with the archived current forecast. It uses prior cutoffs and does not adjust its estimate for draw size. Its future accuracy and range coverage are unverified.</p>`
        : '<p class="small muted">No matching current challenger is available for this category. Older or unmatched comparisons are not shown.</p>'}
        <p class="small muted">This is an experimental estimate, not a fact or an IRCC announcement. It uses previous cutoffs to explore a possible outcome; actual results may differ. It is not immigration advice.</p></section>`;
      if (rows.length) {
        html += `<h3>By round size</h3><div class="tbl"><table><thead><tr><th>Size</th>${rows[0].p_size != null ? '<th class="r">Chance of this size</th>' : ''}<th class="r">Cutoff</th><th class="r">Estimated range</th>${y ? '<th class="r">Your chance</th>' : ''}</tr></thead><tbody>${rows.map(r => `<tr><td class="num">${n0(r.size)}</td>${r.p_size != null ? `<td class="r num">${pct(r.p_size)}</td>` : ''}<td class="r num"><b>${n1(r.cutoff)}</b></td><td class="r num">${r.low}–${r.high}</td>${y ? `<td class="r num">${pct(pInvited(y, r))}</td>` : ''}</tr>`).join('')}</tbody></table></div>`;
        html += sizeExplorer('fc-' + t, rows, x.name, t);
        if (rows.some(r => r.sandbox != null)) html += simNote(true);
      }
      const tests = x.tests;
      if (tests && Object.keys(tests.common_mae || {}).length) {
        const NM = {repeat_last: 'Repeat the last cutoff', mean_last3: 'Mean of the last 3 cutoffs', median_last4: 'Median of the last 4', last_size_adj: 'Last cutoff, moved for round size', ensemble: 'Statistical ensemble', simulation: 'Pool simulation', avg_sim_ens: 'Average: simulation + statistical ensemble', avg_sim_size: 'Average: simulation + size-moved last cutoff'};
        const yrs = Object.keys(tests.by_year || {});
        const ms = Object.keys(tests.common_mae).sort((a, b) => tests.common_mae[a] - tests.common_mae[b]);
        html += `<h3>How this method was chosen</h3><p>These retrospective tests compare methods on IRCC's ${esc(x.name)} rounds since April 2025, using IRCC's actual round size. Some simulation settings were tuned using later data, so not every result is a strictly time-safe forecast. Average miss in points (lower is better), on the ${tests.common_n} round${tests.common_n === 1 ? '' : 's'} where every method made a call:</p>
          <div class="tbl"><table><thead><tr><th>Method</th><th class="r">All</th>${yrs.map(y => `<th class="r">${y}</th>`).join('')}</tr></thead><tbody>${ms.map(m => `<tr${m === x.method_id ? ' class="you"' : ''}><td>${esc(NM[m] || m)}${m === x.method_id ? ' <b>(used)</b>' : ''}</td><td class="r num">${n1(tests.common_mae[m])}</td>${yrs.map(y => `<td class="r num">${tests.by_year[y][m] != null ? n1(tests.by_year[y][m]) : ''}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
          ${tests.common_n < 3 ? '<p class="small" style="color:var(--forecast)">Fewer than 3 rounds: too few to choose between methods for this category alone, so the choice comes from all small categories pooled.</p>' : ''}
          <p class="small muted">The simulation's calls are a softer test than the others: its settings were tuned on IRCC data up to Dec 6, 2026.</p>`;
      }
      if (isHC && fc.healthcare && fc.healthcare.by_week && fc.healthcare.by_week.length) {
        const bw = fc.healthcare.by_week;
        html += `<h3>Healthcare in the coming draw weeks (if a round runs that week)</h3><div class="tbl"><table><thead><tr><th>Week of</th><th class="r">Cutoff at 3,500</th><th class="r">Best to worst</th><th class="r">Chance a 491 is invited</th><th class="r">Chance a healthcare round runs that week</th></tr></thead><tbody>${bw.map(b => `<tr><td>${esc(fmtDate(b.date, 'y'))}</td><td class="r num"><b>${n1(b.cut3500)}</b></td><td class="r num">${n1(b.cut3500_best)}–${n1(b.cut3500_worst)}</td><td class="r num">${pct(b.p491)} <span class="muted">(${pct(b.p491_worst)}–${pct(b.p491_best)})</span></td><td class="r num">${pct((fc.healthcare.p_round_in_week || {})[b.main_date])}</td></tr>`).join('')}</tbody></table></div>
          <p class="small muted">The 491 column is shown because the model was first built around that score; use the calculator for yours. Cutoffs rise week by week because the pool keeps gaining high scorers between rounds.</p>`;
        const e = {type: 'Healthcare', forecast: x.next, margin: x.margin, method: x.method, confidence: x.confidence};
        html += `<button class="btn quiet" data-toggle="hcx" aria-expanded="false" aria-controls="hcx">How we got this</button><div class="detail" id="hcx" hidden>${explainType(e, null, {hc: fc.healthcare})}</div>`;
      }
      if (hist.length) {
        html += `<h3>Past cutoffs since 2024</h3>${lineChart([{name: 'Cutoff', color: 'var(--confirmed)', points: hist.map(h => ({x: h.date, y: h.cutoff, label: `${h.cutoff} (${n0(h.size)} invited)`}))}], {label: `${x.name} cutoffs since 2024`, hline: y0, hlineLabel: y0 ? `You ${y0}` : ''})}`;
        html += `<div class="tbl"><table><thead><tr><th>Date</th><th class="r">Invited</th><th class="r">Cutoff</th></tr></thead><tbody>${hist.slice().reverse().slice(0, 12).map(h => `<tr><td>${esc(fmtDate(h.date, 'y'))}</td><td class="r num">${n0(h.size)}</td><td class="r num">${h.cutoff}</td></tr>`).join('')}</tbody></table></div>`;
      }
      $('#fc-body').innerHTML = html;
      wireToggles($('#fc-body'));
      const ex = {}; ex['fc-' + t] = rows; wireExplorers($('#fc-body'), ex);
      if (top) wireAdjusters($('#fc-body'), {fcadj: rows}, {fcadj: top});
      history.replaceState(null, '', '?type=' + t);
    };
    wireTabs($('#forecast-tabs'), 'data-t', initial, draw);
  };

  // ---------- LOOK BACK ----------
  P.lookback = async function () {
    const wb = await data('wayback');
    const challengerRecord = await data('challenger_record').catch(() => null);
    const challenger = challengerRecord && Array.isArray(challengerRecord.rounds) ? challengerRecord.rounds : [];
    const weeks = wb.weeks.slice().reverse();
    const sel = new URLSearchParams(location.search).get('week') || weeks[0].monday;
    const main = $('#main');
    main.innerHTML = `<div class="wrap"><h1>Look back</h1>
      <p class="lede">Explore completed weeks with recorded rounds or saved week forecasts. Live calls are forecasts saved at the time. Backtests are retrospective re-runs, not live calls; historical publication times and some input vintages have not been independently verified.</p>
      <div class="grid2" style="max-width:520px"><div><label for="wk">Week</label><select id="wk">${weeks.map(w => `<option value="${w.monday}"${w.monday === sel ? ' selected' : ''}>Week of ${esc(fmtDate(w.monday, 'y'))} (${w.rounds.length} round${w.rounds.length > 1 ? 's' : ''})</option>`).join('')}</select></div>
      <div style="display:flex;gap:8px;align-items:flex-end"><button class="btn" id="prev">Earlier</button><button class="btn" id="next">Later</button></div></div>
      <div id="wk-body" style="margin-top:18px"></div>${adSlot('lookback')}
      <h2>Explore saved forecast accuracy</h2>
      <p class="muted">Filter forecasts recorded before completed rounds. Summary statistics use only forecasts saved for the actual invitation size (or marked as size-independent); other sizes remain in the table for context. Backtests are excluded.</p>
      <div class="panel"><div class="explorer-controls">
        <div><label for="history-type">Category</label><select id="history-type"><option value="">All categories</option></select></div>
        <div><label for="history-model">Model</label><select id="history-model"><option value="">All models</option></select></div>
        <div><label for="history-year">Year</label><select id="history-year"><option value="">All years</option></select></div>
      </div></div><div id="history-results" aria-live="polite"></div>
      <h2>Every forecast we saved</h2><p class="muted">The full log, oldest first. Entries are never changed after they are saved.</p><div id="log"></div></div>`;
    const draw = m => {
      const w = weeks.find(x => x.monday === m); if (!w) return;
      let h = `<h2 style="margin-top:0">Week of ${esc(fmtRange(w.monday, addDays(w.monday, 4)))}</h2>`;
      if (w.week_call) h += `<h3>Chances saved before the week</h3><p class="small muted">Saved ${esc(String(w.week_call.made_at).replace('T', ' '))} ET. Outcomes reflect rounds recorded at the latest update and may change if IRCC data arrives late.</p><div class="tbl"><table><thead><tr><th>Type</th><th class="r">Chance</th><th>Recorded outcome</th></tr></thead><tbody>${Object.entries(w.week_call.probs).filter(([k]) => k !== 'any_other_category').sort((a, b) => b[1] - a[1]).map(([k, v]) => `<tr><td>${esc(typeName(k))}</td><td class="r num">${pct(v)}</td><td>${w.rounds.some(r => r.type === k) ? 'Round recorded' : 'No round recorded'}</td></tr>`).join('')}</tbody></table></div>`;
      if (!w.rounds.length) h += '<p>No confirmed round is recorded for this week in the data available at the last update.</p>';
      h += `<div class="tbl"><table><thead><tr><th>Round</th><th>Date</th><th>Type</th><th class="r">Invited</th><th class="r">Actual cutoff</th><th class="r">Live call (saved before)</th><th class="r">Backtest call</th><th class="r">Miss</th></tr></thead><tbody>` +
        w.rounds.map(r => {
          const lv = r.live, bt = r.backtest; const miss = lv ? lv.error : bt ? bt.error : null;
          return `<tr><td>#${r.n}</td><td>${esc(fmtDate(r.date, 'day'))}</td><td>${esc(typeName(r.type))}</td><td class="r num">${n0(r.size)}</td><td class="r num"><b>${r.cutoff}</b></td><td class="r num">${lv ? `${n1(lv.forecast)} <span class="muted">(${n0(lv.low)}–${n0(lv.high)})</span>` : '<span class="muted">none</span>'}</td><td class="r num">${bt ? n1(bt.forecast) : '<span class="muted">none</span>'}</td><td class="r num">${miss != null ? (miss > 0 ? '+' : '') + n1(miss) : ''}</td></tr>`;
        }).join('') + `</tbody></table></div><p class="small muted">Miss = forecast minus actual (live call when there is one, otherwise backtest). Positive means we said higher than IRCC's cutoff.</p>`;
      if (w.rounds.length) h += `<h3>Saved model comparisons</h3>${sideBySide(w.rounds, {id: 'archive', challenger})}`;
      $('#wk-body').innerHTML = h;
      wireToggles($('#wk-body'));
      $('#wk').value = m; history.replaceState(null, '', '?week=' + m);
    };
    $('#wk').addEventListener('change', e => draw(e.target.value));
    $('#prev').addEventListener('click', () => { const i = weeks.findIndex(x => x.monday === $('#wk').value); if (i < weeks.length - 1) draw(weeks[i + 1].monday); });
    $('#next').addEventListener('click', () => { const i = weeks.findIndex(x => x.monday === $('#wk').value); if (i > 0) draw(weeks[i - 1].monday); });
    draw(weeks.some(x => x.monday === sel) ? sel : weeks[0].monday);
    const records = weeks.flatMap(w => w.rounds.flatMap(r => {
      const saved = (r.models || []).filter(m => Number.isFinite(m.forecast) && Number.isFinite(m.error))
        .map(m => ({round: r, model: m, exact: m.size_used === 'any' || Number(m.size_used) === r.size}));
      const c = challenger.find(x => x.status === 'scored' && String(x.round) === String(r.n) && x.date === r.date &&
        x.type === r.type && x.size === r.size && x.actual === r.cutoff);
      if (c) saved.push({round: r, exact: true, model: {source: 'Experimental challenger (research)', size_used: String(c.size),
        forecast: c.challenger, error: c.challenger_error, in_range: c.challenger_in_range}});
      return saved;
    }))
      .sort((a, b) => b.round.date.localeCompare(a.round.date) || b.round.n - a.round.n);
    const typeSelect = $('#history-type'), modelSelect = $('#history-model'), yearSelect = $('#history-year');
    const addOptions = (select, values, label) => {
      select.innerHTML += values.map(v => `<option value="${esc(v)}">${esc(label(v))}</option>`).join('');
    };
    addOptions(typeSelect, [...new Set(records.map(x => x.round.type))].sort(), typeName);
    addOptions(modelSelect, [...new Set(records.map(x => x.model.source))].sort(), String);
    addOptions(yearSelect, [...new Set(records.map(x => x.round.date.slice(0, 4)))].sort().reverse(), String);
    const drawHistory = () => {
      const selected = records.filter(x => (!typeSelect.value || x.round.type === typeSelect.value) &&
        (!modelSelect.value || x.model.source === modelSelect.value) &&
        (!yearSelect.value || x.round.date.slice(0, 4) === yearSelect.value));
      const comparable = selected.filter(x => x.exact);
      const covered = comparable.filter(x => typeof x.model.in_range === 'boolean');
      const mean = values => values.reduce((sum, value) => sum + value, 0) / values.length;
      $('#history-results').innerHTML = `<p role="status">${n0(selected.length)} saved forecast${selected.length === 1 ? '' : 's'}; ${n0(comparable.length)} at the actual size or size-independent.</p>
        ${comparable.length ? `<div class="explorer-summary">
          <section class="panel"><b>Average absolute miss</b><div class="num">${n1(mean(comparable.map(x => Math.abs(x.model.error))))} points</div></section>
          <section class="panel"><b>Average signed miss</b><div class="num">${n1(mean(comparable.map(x => x.model.error)))} points</div></section>
          <section class="panel"><b>Inside saved range</b><div class="num">${covered.length ? `${n0(covered.filter(x => x.model.in_range).length)} of ${n0(covered.length)}` : 'No saved ranges'}</div></section>
        </div>` : '<p>No comparable saved forecasts for these filters.</p>'}
        ${selected.length ? `<div class="tbl"><table><thead><tr><th>Round</th><th>Category</th><th>Model</th><th class="r">Actual size</th><th class="r">Saved size</th><th class="r">Forecast</th><th class="r">Actual</th><th class="r">Saved margin</th><th class="r">Miss</th></tr></thead><tbody>${selected.map(({round: r, model: m, exact}) => `<tr><td>#${n0(r.n)}<br><span class="small muted">${esc(fmtDate(r.date, 'y'))}</span></td><td>${esc(typeName(r.type))}</td><td>${esc(m.source)}</td><td class="r num">${n0(r.size)}</td><td class="r num">${m.size_used === 'any' ? 'any' : esc(m.size_used)}${exact ? '' : ' *'}</td><td class="r num">${n1(m.forecast)}</td><td class="r num">${n1(r.cutoff)}</td><td class="r num">${m.margin != null ? '±' + n1(m.margin) : 'not saved'}</td><td class="r num">${m.error > 0 ? '+' : ''}${n1(m.error)}</td></tr>`).join('')}</tbody></table></div>` : ''}
        <p class="small muted">* Different invitation size: excluded from summary statistics. Miss = forecast minus actual. Experimental challenger results may combine different versions and are descriptive only. Figures count saved forecasts, not unique rounds; small samples do not establish future accuracy.</p>`;
    };
    [typeSelect, modelSelect, yearSelect].forEach(el => el.addEventListener('change', drawHistory));
    drawHistory();
    const lg = wb.logged.filter(l => l.type !== 'weekcall' || l.probs);
    $('#log').innerHTML = `<div class="tbl"><table><thead><tr><th>Saved</th><th>Type</th><th>Source</th><th>For</th><th>Forecast</th></tr></thead><tbody>${lg.map(l => {
      const v = l.type === 'weekcall' ? Object.entries(l.probs || {}).filter(([k, v]) => v >= 0.2).map(([k, v]) => `${typeName(k)} ${pct(v)}`).join(', ')
        : l.by_size ? Object.entries(l.by_size).filter(([k]) => /^\d/.test(k)).slice(0, 5).map(([k, v]) => `${n0(+k)}: ${v == null ? '' : n1(v)}`).join(', ') : '';
      return `<tr><td class="num">${esc(String(l.made_at).replace('T', ' '))}</td><td>${esc(l.type === 'weekcall' ? 'Week call' : typeName(l.type))}${l.primary ? ' <span class="conf high">primary</span>' : ''}</td><td class="small">${esc(l.source || '')}</td><td>${esc(l.week_start ? 'week of ' + fmtDate(l.week_start) : l.expected_date ? fmtDate(l.expected_date) : '')}</td><td class="small num">${esc(v)}</td></tr>`;
    }).join('')}</tbody></table></div>`;
  };

  // ---------- POOL ----------
  P.pool = async function () {
    const pool = await data('pool'); const y = you();
    const L = pool.latest; const order = pool.bands.slice().reverse();
    const bandOf = s => { for (const b of pool.bands) { const [a, c] = b.split('-').map(Number); if (s >= a && s <= c) return b; } return null; };
    let above = null;
    if (y) {
      above = 0; for (const b of pool.bands) { const [a, c] = b.split('-').map(Number); if (a > y) above += L.bands[b]; else if (c >= y) above += L.bands[b] * (c - y) / (c - a + 1); }
    }
    const main = $('#main');
    main.innerHTML = `<div class="wrap"><h1>The Express Entry pool</h1>
      <p class="lede">IRCC publishes how many candidates are in each score band with every round. Latest: <b>${n0(L.total)}</b> candidates as of ${esc(fmtDate(L.asof, 'y'))} (published with round #${L.round}).</p>
      ${y ? `<div class="note">About <b>${n0(above)}</b> candidates had a higher score than your ${y} on ${esc(fmtDate(L.asof, 'y'))}, across all programs and categories. A category round only counts candidates in that category, so your place in a category line is much better than this. Within a 10-point band, candidates are assumed spread evenly.</div>` : ''}
      <h2>Candidates by score band</h2>${barsChart(order.map(b => ({label: b, value: L.bands[b], highlight: y && bandOf(y) === b})), {label: 'Candidates by CRS band', labelW: 80})}
      <h2>How the top of the pool has changed</h2><p class="muted">Candidates at 501 and above, 451 to 500, and 401 to 450, at each IRCC snapshot since 2023.</p>
      ${lineChart([
        {name: '501 and above', color: 'var(--ink)', points: pool.series.map(s => ({x: s.date, y: s['501-600'] + s['601-1200']}))},
        {name: '451 to 500', color: 'var(--confirmed)', points: pool.series.map(s => ({x: s.date, y: ['491-500', '481-490', '471-480', '461-470', '451-460'].reduce((t, b) => t + s[b], 0)}))},
        {name: '401 to 450', color: '#9A6400', points: pool.series.map(s => ({x: s.date, y: ['441-450', '431-440', '421-430', '411-420', '401-410'].reduce((t, b) => t + s[b], 0)}))}
      ], {label: 'Pool bands over time', yMin: 0, yFmt: v => (v / 1000) + 'k'})}
      <p class="small muted">Since Nov 3, 2026 many candidates gained points for Canadian work in high-wage jobs or job offers, so the 501+ group jumped.</p>
      <h2>Total pool</h2>${lineChart([{name: 'Total candidates', color: 'var(--ink)', points: pool.series.map(s => ({x: s.date, y: s.total}))}], {label: 'Total pool', yMin: 0, yFmt: v => (v / 1000) + 'k'})}</div>`;
  };

  // ---------- TRACK RECORD ----------
  P.record = async function () {
    const sc = await data('scorecard');
    const main = $('#main');
    const yrs = Object.keys(sc.backtest_summary);
    const types = ['CEC', 'Healthcare', 'French', 'PNP'];
    main.innerHTML = `<div class="wrap"><h1>Track record</h1>
      <p class="lede">Every forecast is saved before the round and scored after it, misses included. Two kinds of record: live calls (made before the round, since Nov 2026) and backtests (the model re-run on past dates using only the data available then).</p>
      <h2>Live calls</h2>${sc.live.filter(r => r.forecast != null).length ? `<div class="tbl"><table><thead><tr><th>Round</th><th>Type</th><th class="r">Invited</th><th class="r">Actual</th><th class="r">Our call</th><th class="r">Range</th><th class="r">Miss</th><th>Inside range?</th><th>Saved</th></tr></thead><tbody>${sc.live.filter(r => r.forecast != null).map(r => `<tr><td>#${r.round}</td><td>${esc(typeName(r.type))}</td><td class="r num">${n0(r.size)}</td><td class="r num"><b>${r.actual}</b></td><td class="r num">${n1(r.forecast)}${r.size_used && r.size_used !== 'any' && String(r.size_used) !== String(r.size) ? `<br><span class="small muted">at size ${n0(+r.size_used)}</span>` : ''}</td><td class="r num">${n0(r.low)}–${n0(r.high)}</td><td class="r num">${r.error > 0 ? '+' : ''}${n1(r.error)}</td><td>${r.in_range ? '<span class="ok">Yes</span>' : '<span class="bad">No</span>'}</td><td class="small">${esc(String(r.made_at).slice(0, 10))}</td></tr>`).join('')}</tbody></table></div>` : '<p>No live calls scored yet.</p>'}
      <p class="small muted">The live record is short because the current models started on Oct 28, 2026. It grows with every round.</p>
      <h2>Backtests by round type</h2><div class="tbl"><table><thead><tr><th>Type</th>${yrs.map(y => `<th class="r">${y}: average miss</th><th class="r">${y}: within 5</th><th class="r">${y}: rounds</th>`).join('')}</tr></thead><tbody>${types.map(t => `<tr><td>${esc(typeName(t))}</td>${yrs.map(y => { const s = sc.backtest_summary[y][t]; return s ? `<td class="r num">${n1(s.mae)}</td><td class="r num">${pct(s.within5)}</td><td class="r num">${s.n}</td>` : '<td></td><td></td><td></td>'; }).join('')}</tr>`).join('')}</tbody></table></div>
      <p class="small muted">PNP cutoffs swing widely because nominees get 600 points; small categories are not shown because they have too few rounds to score fairly.</p>
      <h2>Every method, every round type</h2><p class="muted">Walk-forward test on IRCC's rounds since April 2025: average miss in points of each method (lower is better). The method each type uses is highlighted.</p><div id="alltests"></div>
      <h2>Backtest calls against IRCC's cutoffs</h2><div id="btc"></div>
      <h2>Notes</h2><ul>${sc.notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul></div>`;
    const draw = t => {
      const r = sc.backtest.filter(x => x.type === t);
      return `<h3>${esc(typeName(t))}</h3>` + lineChart([{name: 'IRCC cutoff', color: 'var(--confirmed)', points: r.map(x => ({x: x.date, y: x.actual}))}, {name: 'Backtest call', color: 'var(--forecast)', hollow: true, dotsOnly: true, points: r.map(x => ({x: x.date, y: x.forecast, label: `${n1(x.forecast)} (miss ${n1(x.error)})`}))}], {label: t + ' backtest'});
    };
    $('#btc').innerHTML = ['CEC', 'Healthcare', 'French'].map(draw).join('');
    const fc = await data('forecasts');
    const NM = {repeat_last: 'Repeat last', mean_last3: 'Mean of last 3', median_last4: 'Median of last 4', last_size_adj: 'Last, moved for size', ensemble: 'Statistical ensemble', simulation: 'Pool simulation', avg_sim_ens: 'Simulation + ensemble', avg_sim_size: 'Simulation + size-moved'};
    const ms = Object.keys(NM);
    const ts = Object.entries(fc.types).filter(([t, x]) => x.tests && x.tests.n_rounds);
    $('#alltests').innerHTML = `<div class="tbl"><table><thead><tr><th>Type</th><th class="r">Rounds</th>${ms.map(m => `<th class="r">${esc(NM[m])}</th>`).join('')}</tr></thead><tbody>${ts.map(([t, x]) => `<tr><td>${esc(typeName(t))}</td><td class="r num">${x.tests.n_rounds}</td>${ms.map(m => { const v = (x.tests.common_mae || {})[m] != null && x.tests.common_n >= 3 ? x.tests.common_mae[m] : (x.tests.methods && x.tests.methods[m] ? x.tests.methods[m].mae : null); return `<td class="r num"${m === x.method_id ? ' style="background:#EEF2FE;font-weight:700"' : ''}>${v != null ? n1(v) : ''}</td>`; }).join('')}</tr>`).join('')}</tbody></table></div>
      <p class="small muted">Types with 3 or more rounds: average miss on the rounds where every method made a call. Smaller types: each method's own average miss, too few rounds to choose with; they use the method that did best across all small categories pooled (last cutoff moved for size: average miss ${n1(((fc.pooled_small || {}).last_size_adj || {}).mae)} on ${((fc.pooled_small || {}).last_size_adj || {}).n} rounds). The simulation's figures are a softer test: its settings were tuned on data up to Dec 6, 2026.</p>`;
  };

  // ---------- HOW IT WORKS (+ the machine) ----------
  P.how = async function () {
    const mc = await data('machine'); const L = mc.learned || {}; const st = mc.state || {};
    const steps = [['Check', 'Every hour on weekdays, the machine reads IRCC\'s public round data.'], ['Verify', 'It checks that IRCC\'s band counts add up. If they don\'t, it publishes nothing and flags the problem.'],
      ['Score', 'It scores the forecast it saved before the round against IRCC\'s cutoff.'], ['Learn', 'It recalibrates ranges and re-estimates the Nov 3 rule effect. Proposed model weights are not applied without verification.'],
      ['Re-forecast', 'Both models re-run on the new pool: the equation in seconds, the pool simulation (every candidate, 24 runs) in about 30 minutes.'], ['Publish', 'Forecasts, the track record and this changelog update on the site. Nothing earlier is overwritten.']];
    const main = $('#main');
    main.innerHTML = `<div class="wrap"><h1>How it works</h1>
      <p class="lede">The forecasts come from a machine that updates itself after every IRCC round. It adjusts its own settings from its own track record. It does not rewrite its own code: if its misses grow beyond what it promised, it marks the forecast "under review" and a person checks it.</p>
      <h2>The learning loop</h2><ol>${steps.map(([a, b]) => `<li style="margin-bottom:8px"><b>${a}.</b> ${esc(b)}</li>`).join('')}</ol>
      <p>Status: <b>${st.status === 'ok' ? '<span class="ok">Running normally</span>' : '<span class="bad">Under review</span>'}</b>. Last checked ${esc(String(st.last_check || mc.made_at).replace('T', ' '))} ET. Last round seen: #${esc(st.last_round_seen)}.</p>
      <h2>How it improves itself</h2>
      <ul>
        <li><b>After every round:</b> it scores saved forecasts, updates calibration and the estimated rule effect, proposes healthcare weights for review, and re-runs method tests.</li>
        <li><b>Every Saturday:</b> it compares methods on historical rounds. Some simulation settings were tuned retrospectively and historical input vintages remain unverified.</li>
        <li><b>Its limit, on purpose:</b> it never switches its own methods or code. A winning new method opens an issue for review first, so one lucky run can't quietly make the forecasts worse.</li>
      </ul>
      ${mc.innovate && mc.innovate.types ? `<p>Latest method search (${esc(String(mc.innovate.at || '').replace('T', ' '))}): ${Object.entries(mc.innovate.types).map(([t, v]) => `${esc(typeName(t))}: ${v.tested} new methods tested, best ${v.best && v.best[0] ? `"${esc(v.best[0].name)}" at ${n1(v.best[0].mae)} vs ${n1(v.best[0].in_use_mae)} for the method in use` : 'none'}`).join('; ')}. ${(mc.innovate.flags || []).length ? '<b>New method found:</b> ' + mc.innovate.flags.map(esc).join(' | ') : 'None beats the methods in use in every year, so nothing changes.'}</p>` : ''}
      ${mc.self_review && mc.self_review.mirror ? `<p>Latest mirror check (${esc(String(mc.self_review.at).replace('T', ' '))}): the simulation replayed every IRCC round. Average miss: CEC ${n1(mc.self_review.mirror.CEC.mae)} (${mc.self_review.mirror.CEC.n} rounds), healthcare ${n1(mc.self_review.mirror.HC.mae)} (${mc.self_review.mirror.HC.n}), French ${n1(mc.self_review.mirror.FR.mae)} (${mc.self_review.mirror.FR.n}); score-band snapshots within ${(mc.self_review.mirror.mape * 100).toFixed(1)}%.</p>` : ''}
      <h2>What it has learned so far</h2><div class="tbl"><table><tbody>
        <tr><td>Strength of the Nov 3, 2026 rule effect on healthcare cutoffs</td><td class="r num"><b>${n1(L.kappa)}×</b> ± ${n1(L.kappa_sd)}</td><td class="small">${L.cec_learning ? `Learned from CEC round #${L.cec_learning.round}: ${L.cec_learning.actual} vs ${L.cec_learning.predicted} expected at its size.` : 'Not yet learned.'}</td></tr>
        <tr><td>Pool simulation's bias correction</td><td class="r num">+${L.sandbox_bias_correction}</td><td class="small">It ran about 2 points low on past healthcare rounds; +1 is added (+2 in the worst case).</td></tr>
        <tr><td>Weights of the two healthcare models</td><td class="r num">${L.weights && L.weights.Healthcare ? `${pct(L.weights.Healthcare.main)} / ${pct(L.weights.Healthcare.sandbox)}` : '50% / 50%'}</td><td class="small">${esc(L.weights && L.weights.Healthcare ? L.weights.Healthcare.note : '')}</td></tr>
        <tr><td>Range calibration</td><td class="r num">${Object.keys(L.calibration || {}).length ? Object.entries(L.calibration).map(([t, v]) => `${esc(typeName(t))}: ×${v._all.factor}`).join('<br>') : 'none yet'}</td><td class="small">×1 means past ranges were honest. Shrunk toward 1 so one lucky hit or one big miss can't swing it.</td></tr>
      </tbody></table></div>
      <h2>The models</h2>
      <h3>The pool simulation</h3><p>The model creates synthetic candidates; they are not actual IRCC records. Their attributes, occupations and eligibility are estimates informed by incomplete published aggregates and assumptions. A rounded, partly suppressed October 19, 2026 occupation derivative is one dated input, not a current census of the pool. Reconciliation to published score bands imposes agreement and does not validate hidden attributes. Future arrivals and departures are scenarios.</p>
      <h3>The equation models</h3><p>For healthcare: an equation fitted to IRCC's healthcare rounds (size, time since the last round, last cutoff) plus the simulated effect of the Nov 3 rule change. For CEC, French and PNP: statistical models tested walk-forward on 2025 and 2026 rounds.</p>
      <h3>Why two models</h3><p>The equation and simulation use different methods but share data and assumptions, so their errors may be related. Agreement does not guarantee accuracy.</p>
      <h3>Ranges and chances</h3><p>Ranges use historical misses or model assumptions and do not guarantee future coverage. Invitation estimates assume a simplified cutoff distribution and do not model IRCC's tie-breaking dates. Round timing probabilities use historical patterns, not IRCC's plans.</p>
      <h3>What it can't know</h3><ul><li>IRCC's round sizes and dates are policy choices. We give a chance for each, never a certainty.</li><li>New rules (new categories, points changes) make forecasts less reliable until the models are re-tested on rounds under the new rules.</li><li>Small categories (physicians, senior managers, trades, transport, education) have too few rounds for a tested model. Their ranges are wide on purpose.</li></ul>
      <h2>Changes to the machine</h2><p class="muted">Every change, with its effect on forecasts.</p>
      <div class="rows">${(mc.changelog || []).slice(0, 8).map(c => `<div class="row" style="grid-template-columns:150px 1fr"><div class="small muted">${esc(String(c.at).replace('T', ' '))}</div><div><b>${esc(c.title)}</b><p class="small" style="margin:4px 0 0">${esc(c.text)}</p></div></div>`).join('')}</div>
      <p><a href="changelog.html">Full changelog</a></p></div>`;
  };
  P.changelog = async function () {
    const mc = await data('machine');
    $('#main').innerHTML = `<div class="wrap"><h1>Changelog</h1><p class="lede">Every change to the data, the models and the site, newest first.</p><div class="rows">${(mc.changelog || []).map(c => `<div class="row" style="grid-template-columns:150px 1fr"><div class="small muted">${esc(String(c.at).replace('T', ' '))}<br>${esc(c.kind)}</div><div><b>${esc(c.title)}</b><p class="small" style="margin:4px 0 0">${esc(c.text)}</p></div></div>`).join('')}</div></div>`;
  };
})();
