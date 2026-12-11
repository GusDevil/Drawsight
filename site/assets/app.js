/* Shared page code: layout, data loading, formatting, charts, ads and consent.
   Each page sets <body data-page="..."> and the matching render function runs. No framework, no tracking. */
(function () {
  'use strict';
  const SITE = {
    name: 'DrawSight',
    tagline: 'Express Entry forecasts, scored in public',
    domain: 'expressentrydrawsight.com',     // set with tools/set_domain.py
    contact: 'contact@expressentrydrawsight.com',   // forwards to your inbox with Cloudflare Email Routing (see HOSTING-GUIDE.md)
    adsenseClient: 'ca-pub-5928139543583447',                       // e.g. 'ca-pub-1234567890123456' once AdSense approves the site; empty = no ads load
    adSlots: {home: '', forecasts: '', calculator: '', lookback: ''}
  };
  window.SITE = SITE;

  // ---------- helpers ----------
  const $ = (s, el) => (el || document).querySelector(s);
  const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  const D = s => new Date(String(s).slice(0, 10) + 'T12:00:00Z');
  const fmtDate = (s, opt) => { if (!s) return ''; const d = D(s); return (opt === 'day' ? DAYS[d.getUTCDay()].slice(0, 3) + ' ' : '') + MON[d.getUTCMonth()] + ' ' + d.getUTCDate() + (opt === 'y' ? ', ' + d.getUTCFullYear() : ''); };
  const fmtRange = (a, b) => { const x = D(a), y = D(b); return x.getUTCMonth() === y.getUTCMonth() ? `${MON[x.getUTCMonth()]} ${x.getUTCDate()} to ${y.getUTCDate()}, ${y.getUTCFullYear()}` : `${fmtDate(a)} to ${fmtDate(b, 'y')}`; };
  const pct = p => p == null ? '' : (p < 0.01 && p > 0 ? '<1%' : p > 0.99 && p < 1 ? '>99%' : Math.round(p * 100) + '%');
  const n0 = x => x == null ? '' : Math.round(x).toLocaleString('en-CA');
  const n1 = x => x == null ? '' : (Math.round(x * 10) / 10).toLocaleString('en-CA');
  const addDays = (s, k) => { const d = D(s); d.setUTCDate(d.getUTCDate() + k); return d.toISOString().slice(0, 10); };
  const cache = {};
  async function data(name) {
    if (!cache[name]) cache[name] = fetch('data/' + name + '.json', {cache: 'no-cache'}).then(r => { if (!r.ok) throw new Error(name + ' ' + r.status); return r.json(); });
    return cache[name];
  }
  const store = {
    get(k, d) { try { const v = localStorage.getItem('ds_' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem('ds_' + k, JSON.stringify(v)); } catch (e) { /* storage off: keep going */ } }
  };
  function wireTabs(list, keyAttribute, selected, onSelect) {
    if (!list) return;
    const tabs = $$('[role="tab"]', list);
    if (!tabs.length) return;
    const vertical = list.getAttribute('aria-orientation') === 'vertical';
    const activate = (tab, focus) => {
      tabs.forEach(item => {
        const active = item === tab;
        item.setAttribute('aria-selected', String(active));
        item.tabIndex = active ? 0 : -1;
      });
      const panel = document.getElementById(tab.getAttribute('aria-controls'));
      if (panel) panel.setAttribute('aria-labelledby', tab.id);
      if (focus) tab.focus();
      onSelect(tab.getAttribute(keyAttribute));
    };
    tabs.forEach((tab, index) => {
      tab.addEventListener('click', () => activate(tab, false));
      tab.addEventListener('keydown', e => {
        let next;
        if (e.key === (vertical ? 'ArrowDown' : 'ArrowRight')) next = (index + 1) % tabs.length;
        else if (e.key === (vertical ? 'ArrowUp' : 'ArrowLeft')) next = (index - 1 + tabs.length) % tabs.length;
        else if (e.key === 'Home') next = 0;
        else if (e.key === 'End') next = tabs.length - 1;
        else return;
        e.preventDefault();
        activate(tabs[next], true);
      });
    });
    activate(tabs.find(tab => tab.getAttribute(keyAttribute) === selected) || tabs[0], false);
  }
  // normal CDF (Abramowitz-Stegun 7.1.26)
  function Phi(z) { const t = 1 / (1 + 0.3275911 * Math.abs(z) / Math.SQRT2); const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-z * z / 2); return z >= 0 ? 0.5 * (1 + y) : 0.5 * (1 - y); }
  // chance that a score is at or above the cutoff of a round of known forecast (80% range low-high); ties count half
  function pInvited(score, row) {
    if (score == null || row.cutoff == null) return null;
    const sd = Math.max(1.5, (row.high - row.low) / (2 * 1.2816));
    return Phi((score - row.cutoff) / sd);
  }
  function pInvitedRound(score, rows) {
    const withP = rows.filter(r => r.p_size != null);
    if (!withP.length) return null;
    const tot = withP.reduce((t, r) => t + r.p_size, 0);
    return withP.reduce((t, r) => t + r.p_size * pInvited(score, r), 0) / tot;
  }
  const typeName = t => ({Healthcare: 'Healthcare and social services', CEC: 'Canadian Experience Class', PNP: 'Provincial Nominee Program', French: 'French-language proficiency',
    STEM: 'STEM', Trades: 'Trades', Education: 'Education', Transport: 'Transport', Physicians: 'Physicians (Canadian experience)', SeniorManagers: 'Senior managers (Canadian experience)',
    Researchers: 'Researchers (Canadian experience)', Military: 'Skilled military recruits', General: 'General', FSW: 'Federal Skilled Worker', FST: 'Federal Skilled Trades', Agriculture: 'Agriculture (retired)'}[t] || t);
  const confLabel = c => ({high: 'Tested model', medium: 'Partly tested', low: 'Rough guide', none: 'Not modelled'}[c] || c);

  // ---------- ruler: CRS scale with forecast band, centre, your score ----------
  function ruler(row, you, opts) {
    opts = opts || {};
    if (!row || row.cutoff == null) return '';
    const tv = opts.test != null ? opts.test : null;
    const pts = [row.low, row.high, row.cutoff].concat(you != null ? [you] : []).concat(tv != null ? [tv] : []);
    const lo0 = Math.min(...pts), hi0 = Math.max(...pts);
    const pad = Math.max(4, (hi0 - lo0) * 0.18);
    const a = Math.floor((lo0 - pad) / 5) * 5, b = Math.ceil((hi0 + pad) / 5) * 5;
    const X = v => 6 + (v - a) / (b - a) * 288;
    const anchor = x => x < 50 ? 'start' : x > 250 ? 'end' : 'middle';
    let ticks = '';
    const step = [5, 10, 20, 25, 50, 100, 200].find(st => (b - a) / st <= 6) || 200;
    for (let v = Math.ceil(a / step) * step; v <= b; v += step) ticks += `<line x1="${X(v)}" x2="${X(v)}" y1="34" y2="38" stroke="#B9C2D2"/><text x="${X(v)}" y="50" text-anchor="middle">${v}</text>`;
    // labels: "Most likely" above the band; your score below the axis (so they never collide); the tested cutoff as a dashed line
    const youMark = you != null ? `<line x1="${X(you)}" x2="${X(you)}" y1="16" y2="40" stroke="var(--you)" stroke-width="2"/><circle cx="${X(you)}" cy="16" r="4" fill="var(--you)"/><text x="${X(you)}" y="64" text-anchor="${anchor(X(you))}" style="fill:var(--you);font-weight:700">You ${you}</text>` : '';
    const testMark = tv != null ? `<line x1="${X(tv)}" x2="${X(tv)}" y1="18" y2="40" stroke="var(--ink)" stroke-width="2" stroke-dasharray="3 2"/><polygon points="${X(tv) - 5},44 ${X(tv) + 5},44 ${X(tv)},38" fill="var(--ink)"/>` : '';
    return `<svg class="chart ruler-svg" viewBox="0 -4 300 74" role="img" aria-label="Most likely cutoff ${Math.round(row.cutoff)}, likely between ${row.low} and ${row.high}${you != null ? ', your score ' + you : ''}${tv != null ? ', testing ' + tv : ''}">
      <line x1="6" x2="294" y1="34" y2="34" stroke="#B9C2D2"/>${ticks}
      <rect x="${X(row.low)}" y="18" width="${Math.max(2, X(row.high) - X(row.low))}" height="16" fill="var(--forecast-fill)" opacity=".55" rx="2"/>
      <line x1="${X(row.cutoff)}" x2="${X(row.cutoff)}" y1="14" y2="34" stroke="var(--forecast)" stroke-width="3"/>
      <text x="${X(row.cutoff)}" y="9" text-anchor="${anchor(X(row.cutoff))}" style="fill:var(--forecast);font-weight:700">Most likely ${Math.round(row.cutoff)}</text>${youMark}${testMark}</svg>`;
  }

  // ---------- small charts (SVG) ----------
  function lineChart(series, opts) {
    // series: [{name, color, dash, points: [{x: 'YYYY-MM-DD', y}], band?: [{x, lo, hi}]}]
    opts = opts || {}; const w = opts.w || 760, h = opts.h || 260, m = {l: 44, r: 12, t: 12, b: 28};
    const xs = series.flatMap(s => s.points.map(p => D(p.x).getTime())).concat(series.flatMap(s => (s.band || []).map(p => D(p.x).getTime())));
    const ys = series.flatMap(s => s.points.map(p => p.y)).concat(series.flatMap(s => (s.band || []).flatMap(p => [p.lo, p.hi]))).concat(opts.yExtra || []);
    if (!xs.length) return '<p class="muted">No data.</p>';
    const x0 = Math.min(...xs), x1 = Math.max(...xs), yMin = opts.yMin != null ? opts.yMin : Math.floor(Math.min(...ys) / 10) * 10, yMax = opts.yMax != null ? opts.yMax : Math.ceil(Math.max(...ys) / 10) * 10;
    const X = t => m.l + (t - x0) / Math.max(1, x1 - x0) * (w - m.l - m.r), Y = v => m.t + (1 - (v - yMin) / Math.max(1, yMax - yMin)) * (h - m.t - m.b);
    let g = '';
    const ystep = (yMax - yMin) > 200 ? 100 : (yMax - yMin) > 80 ? 20 : 10;
    for (let v = Math.ceil(yMin / ystep) * ystep; v <= yMax; v += ystep) g += `<line x1="${m.l}" x2="${w - m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="#E4E8EF"/><text x="${m.l - 6}" y="${Y(v) + 4}" text-anchor="end">${opts.yFmt ? opts.yFmt(v) : v}</text>`;
    const y0 = new Date(x0).getUTCFullYear(), y1 = new Date(x1).getUTCFullYear();
    for (let yy = y0; yy <= y1 + 1; yy++) for (const mo of (x1 - x0 < 400 * 864e5 ? [0, 3, 6, 9] : [0])) {
      const t = Date.UTC(yy, mo, 1); if (t < x0 || t > x1) continue;
      g += `<text x="${X(t)}" y="${h - 8}" text-anchor="middle">${MON[mo]}${mo === 0 ? ' ' + yy : ''}</text><line x1="${X(t)}" x2="${X(t)}" y1="${h - m.b}" y2="${h - m.b + 4}" stroke="#B9C2D2"/>`;
    }
    let body = '';
    for (const s of series) {
      if (s.band && s.band.length) {
        const up = s.band.map(p => `${X(D(p.x).getTime())},${Y(p.hi)}`).join(' '), dn = s.band.slice().reverse().map(p => `${X(D(p.x).getTime())},${Y(p.lo)}`).join(' ');
        body += `<polygon points="${up} ${dn}" fill="${s.bandColor || 'var(--forecast-fill)'}" opacity=".35"/>`;
      }
      if (s.points.length > 1 && !s.dotsOnly) body += `<polyline fill="none" stroke="${s.color}" stroke-width="2" ${s.dash ? 'stroke-dasharray="4 4"' : ''} points="${s.points.map(p => `${X(D(p.x).getTime())},${Y(p.y)}`).join(' ')}"/>`;
      body += s.points.map(p => `<circle cx="${X(D(p.x).getTime())}" cy="${Y(p.y)}" r="${s.r || 3}" fill="${s.hollow ? '#fff' : s.color}" stroke="${s.color}" stroke-width="${s.hollow ? 2 : 0}"><title>${esc(fmtDate(p.x, 'y'))}: ${esc(p.label || p.y)}</title></circle>`).join('');
    }
    if (opts.hline != null) body += `<line x1="${m.l}" x2="${w - m.r}" y1="${Y(opts.hline)}" y2="${Y(opts.hline)}" stroke="var(--you)" stroke-width="1.5" stroke-dasharray="6 4"/><text x="${w - m.r}" y="${Y(opts.hline) - 5}" text-anchor="end" style="fill:var(--you);font-weight:700">${esc(opts.hlineLabel || '')}</text>`;
    const leg = series.filter(s => s.name).map(s => `<span><span class="key" style="background:${s.hollow ? '#fff' : s.color};border:2px solid ${s.color}"></span>${esc(s.name)}</span>`).join('');
    return `<svg class="chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(opts.label || 'chart')}">${g}${body}</svg>${leg ? `<div class="legend">${leg}</div>` : ''}`;
  }
  function barsChart(items, opts) {
    // items: [{label, value, highlight}]
    opts = opts || {}; const w = opts.w || 760, rowH = 24, h = items.length * rowH + 8, lw = opts.labelW || 90;
    const mx = Math.max(...items.map(i => i.value), 1);
    return `<svg class="chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(opts.label || 'bar chart')}">` + items.map((it, i) => {
      const bw = (w - lw - 80) * it.value / mx;
      return `<text x="${lw - 8}" y="${i * rowH + 17}" text-anchor="end">${esc(it.label)}</text><rect x="${lw}" y="${i * rowH + 5}" width="${Math.max(1, bw)}" height="15" rx="2" fill="${it.highlight ? 'var(--you)' : 'var(--ink)'}" opacity="${it.highlight ? 1 : .8}"/><text x="${lw + bw + 6}" y="${i * rowH + 17}">${esc(it.text || n0(it.value))}</text>`;
    }).join('') + '</svg>';
  }

  // ---------- layout ----------
  const NAV = [['index.html', 'This week'], ['forecasts.html', 'Forecasts'], ['calculator.html', 'CRS & eligibility'], ['lookback.html', 'Look back'],
               ['pool.html', 'The pool'], ['record.html', 'Track record'], ['how.html', 'How it works']];
  function shell(meta) {
    const page = document.body.dataset.page;
    const here = (location.pathname.split('/').pop() || 'index.html');
    const logo = `<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="2" y="2" width="28" height="28" rx="6" fill="none" stroke="#fff" stroke-width="2"/><line x1="7" y1="22" x2="25" y2="22" stroke="#fff" stroke-width="2"/><line x1="11" y1="22" x2="11" y2="18" stroke="#fff" stroke-width="2"/><line x1="16" y1="22" x2="16" y2="10" stroke="#F2C14E" stroke-width="3"/><line x1="21" y1="22" x2="21" y2="18" stroke="#fff" stroke-width="2"/></svg>`;
    const header = document.createElement('header');
    header.innerHTML = `<a class="skip" href="#main">Skip to content</a>
      <div class="top"><div class="wrap"><a class="brand" href="index.html">${logo}<span>${esc(SITE.name)}<small class="brand-tag">${esc(SITE.tagline)}</small></span></a>
      <button class="menu-btn" aria-expanded="false" aria-controls="nav">Menu</button>
      <nav class="main" id="nav" aria-label="Main">${NAV.map(([h, t]) => `<a href="${h}"${h === here || (here === '' && h === 'index.html') ? ' aria-current="page"' : ''}>${t}</a>`).join('')}</nav></div></div>
      <div class="status-bar" role="status"><div class="wrap" id="statusbar">Loading the latest data…</div></div>`;
    document.body.prepend(header);
    const menuButton = $('.menu-btn'), nav = $('#nav');
    menuButton.addEventListener('click', () => {
      const open = nav.classList.toggle('open');
      menuButton.setAttribute('aria-expanded', open);
    });
    header.addEventListener('keydown', e => {
      if (e.key !== 'Escape' || !nav.classList.contains('open')) return;
      nav.classList.remove('open');
      menuButton.setAttribute('aria-expanded', 'false');
      menuButton.focus();
    });
    const f = document.createElement('footer');
    f.innerHTML = `<div class="wrap"><div class="cols"><div class="disclaimer"><p><b>${esc(SITE.name)}</b> is an independent project. It is not affiliated with Immigration, Refugees and Citizenship Canada (IRCC) or the Government of Canada.
      Forecasts are estimates from statistical models and can be wrong. They are not immigration or legal advice. Official round results are published by IRCC on canada.ca.</p></div>
      <div><a href="about.html">About</a><br><a href="how.html">How it works</a><br><a href="changelog.html">Changelog</a><br><a href="privacy.html">Privacy and cookies</a><br><a href="#" id="ad-choices">Ad choices</a><br><a href="terms.html">Terms</a></div></div></div>`;
    document.body.append(f);
    $('#ad-choices', f).addEventListener('click', adChoices);
    data('meta').then(m => {
      const rev = (m.review || []).length ? `<span class="flag">Under review: ${esc(m.review.join(', '))}</span>` : '';
      $('#statusbar').innerHTML = `<span class="indep">Independent. Not IRCC or the Government of Canada.</span><span>Latest IRCC round: <b>#${m.last_round.n}</b> ${esc(typeName(m.last_round.type))}, ${fmtDate(m.last_round.date, 'y')}, cutoff <b>${m.last_round.cutoff}</b></span><span>Model updated ${esc(fmtDate(m.updated.slice(0, 10)))} at ${esc(m.updated.slice(11, 16))} ET</span>${rev}${(m.fetch_failures || 0) >= 2 && m.feed_fail_since ? `<span>IRCC's data feed hasn't answered since ${esc(fmtDate(m.feed_fail_since.slice(0, 10)))} at ${esc(m.feed_fail_since.slice(11, 16))} ET. We keep checking every hour; a round IRCC published since then may not show yet.</span>` : ''}`;
    }).catch(() => { $('#statusbar').textContent = 'Could not load the latest data. Refresh the page to try again.'; });
    startAds();
  }

  // ---------- ads ----------
  // The AdSense script is in every page's <head> with ad requests paused. Here we decide how ads may be shown, then release them:
  //   most of Canada and elsewhere: personalised by default (notice + one-tap opt-out, as the OPC's opt-out guidance describes)
  //   Quebec, or location unknown: non-personalised until the visitor opts in (Law 25, s. 8.1: profiling off by default)
  //   EEA, UK, Switzerland: Google's own certified consent screen decides (Google's EU user consent policy)
  // A visitor's own choice ("Ad choices" in the footer) always wins and is remembered on this device.
  const CMP_COUNTRIES = new Set('AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE IS LI NO GB CH'.split(' '));
  function adSlot(name) {
    return `<aside class="ad${SITE.adsenseClient ? ' wait' : ''}" aria-label="Advertisement" data-slot="${esc(name)}"><div class="ad-label">Advertisement</div><div class="ad-box">${SITE.adsenseClient ? '' : 'Ad space'}</div></aside>`;
  }
  async function visitorPlace() {
    const c = store.get('geo', null);
    if (c && c.at && Date.now() - c.at < 864e5) return c;
    try {
      const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 3000);
      const r = await fetch('/geo', {cache: 'no-store', signal: ctl.signal}); clearTimeout(t);
      if (!r.ok) throw new Error('geo ' + r.status);
      const g = await r.json(); const v = {country: g.country || null, region: g.region || null, at: Date.now()};
      store.set('geo', v); return v;
    } catch (e) { return {country: null, region: null, at: 0}; }
  }
  function adDefault(g) {
    if (g.country && CMP_COUNTRIES.has(g.country)) return 'cmp';
    if (!g.country || (g.country === 'CA' && g.region === 'QC')) return 'npa';
    return 'personalised';
  }
  let adState = null;
  async function startAds() {
    if (!SITE.adsenseClient) return;
    const g = await visitorPlace(); const def = adDefault(g); const choice = store.get('adchoice', null);
    const mode = def === 'cmp' ? 'cmp' : (choice || def);
    adState = {mode, def, choice, g};
    const q = window.adsbygoogle = window.adsbygoogle || [];
    if (mode === 'npa') q.requestNonPersonalizedAds = 1; else if (mode === 'personalised') q.requestNonPersonalizedAds = 0;
    q.pauseAdRequests = 0;
    fillAds();
    if (mode !== 'cmp' && !choice) adNotice(mode, true);
  }
  function fillAds() {
    if (!SITE.adsenseClient || !adState) return;
    const q = window.adsbygoogle = window.adsbygoogle || [];
    $$('.ad:not(.live)').forEach(a => {
      const slot = SITE.adSlots[a.dataset.slot] || '';
      if (!slot) return;
      a.classList.add('live');
      a.querySelector('.ad-box').innerHTML = `<ins class="adsbygoogle" style="display:block" data-ad-client="${esc(SITE.adsenseClient)}" data-ad-slot="${esc(slot)}" data-ad-format="auto" data-full-width-responsive="true"></ins>`;
      try { q.push({}); } catch (e) { /* ad blocked */ }
    });
  }
  function setAdChoice(v) { store.set('adchoice', v); location.reload(); }
  function adNotice(mode, firstVisit) {
    const old = $('.consent'); if (old) old.remove();
    if (mode === 'cmp') { try { (window.googlefc = window.googlefc || {}).callbackQueue = window.googlefc.callbackQueue || []; window.googlefc.callbackQueue.push(() => window.googlefc.showRevocationMessage()); } catch (e) {} return; }
    const box = document.createElement('div'); box.className = 'consent'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', 'Ad choices');
    const on = mode === 'personalised';
    box.innerHTML = on
      ? `<b>Ads on this site</b><p class="small" style="margin:6px 0 0">${esc(SITE.name)} is free and paid for by ads from Google AdSense. Google uses cookies to choose and measure ads, including ads personalised to your interests. You can turn personalisation off now or any time from “Ad choices” at the bottom of every page. <a href="privacy.html">Details</a></p>
        <div class="actions"><button class="btn primary" data-c="ok">OK</button><button class="linklike" data-c="npa">Turn off personalised ads</button></div>`
      : `<b>Ads on this site</b><p class="small" style="margin:6px 0 0">${esc(SITE.name)} is free and paid for by ads from Google AdSense. ${adState && adState.def === 'npa' && !adState.choice ? 'Ads here are not personalised unless you allow it.' : 'You turned off personalised ads.'} Google still uses some cookies to limit repeats, count ads and stop fraud. <a href="privacy.html">Details</a></p>
        <div class="actions"><button class="btn primary" data-c="personalised">Allow personalised ads</button><button class="btn" data-c="keep">${firstVisit ? 'Keep them off' : 'Keep off'}</button></div>`;
    document.body.append(box);
    box.addEventListener('click', e => {
      const v = e.target.dataset && e.target.dataset.c; if (!v) return;
      if (v === 'ok') { store.set('adchoice', 'personalised'); box.remove(); }
      else if (v === 'keep') { store.set('adchoice', 'npa'); box.remove(); }
      else if (v === 'npa' || v === 'personalised') { if (adState && adState.mode === v) { store.set('adchoice', v); box.remove(); } else setAdChoice(v); }
    });
  }
  function adChoices(e) { if (e) e.preventDefault(); if (!adState) return; adNotice(adState.mode, false); }

  // ---------- "How we got this" panel ----------
  function explainType(e, week, opts) {
    opts = opts || {};
    const f = e.forecast || {}, m = e.margin || {}, rows = f.rows || [];
    let h = `<h4>Chance of a ${esc(typeName(e.type))} round this week</h4>`;
    if (week && week.call_made_at) {
      h += `<p>Before the week started (${esc(fmtDate(week.call_made_at.slice(0, 10), 'y'))}) the model gave <b>${pct(e.p_before_week)}</b>. It comes from how often IRCC ran this type of round in draw weeks in 2025 and 2026, depending on how long it had been since the last one. In a 2026 test this beat plain long-run rates only slightly (accuracy score 0.101 vs 0.103; lower is better), so read it as a well-calibrated base rate, not inside knowledge.</p>`;
      if (week.in_progress && e.p_now !== e.p_before_week) {
        h += `<p>Now that part of the week has passed with no ${esc(typeName(e.type))} round, the chance is updated with the share of past rounds of this type that came later in the week (s):</p>
          <div class="formula num">chance now = p × s ÷ (1 − p + p × s), with p = ${e.p_before_week.toFixed(3)} and s = ${e.s_later != null ? e.s_later.toFixed(2) : '?'}: ${e.p_before_week.toFixed(3)} × ${e.s_later != null ? e.s_later.toFixed(2) : 's'} ÷ (1 − ${e.p_before_week.toFixed(3)} + ${e.p_before_week.toFixed(3)} × ${e.s_later != null ? e.s_later.toFixed(2) : 's'}) = <b>${pct(e.p_now)}</b></div>
          <p class="small muted">s counts rounds of this type in 2025 and 2026 that came after today's weekday, plus half of those that came on the same weekday (a round can still come later today).</p>`;
      }
    }
    if (rows.length) {
      h += `<h4>Forecast cutoff by round size</h4><p>IRCC picks the size, so we forecast every likely size.${rows[0].p_size != null ? ' The chance of each size comes from IRCC\'s own past rounds of this type.' : ''}</p>
        <div class="tbl"><table><thead><tr><th>Round size</th>${rows[0].p_size != null ? '<th class="r">Chance of this size</th>' : ''}<th class="r">Cutoff</th><th class="r">Likely range (80%)</th>${rows.some(r => r.main != null) ? '<th class="r">Equation model</th>' : ''}${rows.some(r => r.sandbox != null) ? '<th class="r">Pool simulation</th>' : ''}${rows.some(r => r.statistical != null && r.sandbox != null) ? '<th class="r">Statistical model</th>' : ''}</tr></thead><tbody>` +
        rows.map(r => `<tr><td class="num">${n0(r.size)}${r.interpolated ? ' <span class="muted small">(in between)</span>' : ''}</td>${r.p_size != null ? `<td class="r num">${pct(r.p_size)}</td>` : ''}<td class="r num"><b>${n1(r.cutoff)}</b></td><td class="r num">${r.low}–${r.high}</td>${rows.some(x => x.main != null) ? `<td class="r num">${r.main != null ? n1(r.main) : ''}</td>` : ''}${rows.some(x => x.sandbox != null) ? `<td class="r num">${r.sandbox != null ? n1(r.sandbox) : ''}</td>` : ''}${rows.some(x => x.statistical != null && x.sandbox != null) ? `<td class="r num">${r.statistical != null ? n1(r.statistical) : ''}</td>` : ''}</tr>`).join('') + `</tbody></table></div>`;
    }
    if (e.type === 'Healthcare' && opts.hc) h += explainHealthcare(opts.hc, f.date);
    else h += `<h4>Method</h4><p>${esc(e.method || '')}</p>`;
    const hm = f.models && f.models[0];
    if (hm && hm.margin != null) h += `<h4>Margin of error</h4><p>Projected margin of the headline: <b>±${n1(hm.margin)} points</b>, from ${esc(hm.basis)}. In the tests, 8 in 10 misses of this method were smaller. When IRCC publishes the round, every model's miss is shown against the margin it stated before the round, and the newest misses feed the next margins. <a href="forecasts.html?type=${esc(e.type)}">How the method was chosen</a></p>`;
    else if (m && m.p80 != null) h += `<h4>Margin of error</h4><p>Typical miss <b>±${n1(m.p80)} points</b>: 8 in 10 past calls of this method missed by less (${esc(m.basis || 'walk-forward tests')}, ${m.n} calls since April 2025). Average miss ${n1(m.mae)} points${m.within5 != null ? `; ${pct(m.within5)} of calls within 5 points` : ''}.${e.confidence === 'low' ? ' This round type has very few rounds, so the range is wide on purpose.' : ''} <a href="forecasts.html?type=${esc(e.type)}">How the method was chosen</a></p>`;
    h += `<p class="small muted">Every forecast is saved before the round and scored after it. See the <a href="record.html">track record</a> and <a href="lookback.html">look back</a> at past weeks.</p>`;
    return h;
  }
  function explainHealthcare(hc, date) {
    const wk = (hc.by_week || []).find(w => w.date === date) || (hc.by_week || [])[0];
    if (!wk) return '';
    const lm = hc.level_model || {}, c = lm.coef || [], last = hc.last || {};
    const gap = Math.round((D(date) - D(last.date)) / 864e5);
    const kap = hc.kappa || {};
    return `<h4>How the two models are combined</h4>
      <p>Two independent models, run side by side. Neither overrides the other.</p>
      <div class="tbl"><table><thead><tr><th>Model</th><th class="r">Cutoff at 3,500</th><th class="r">Chance a 491 is invited</th></tr></thead><tbody>
      <tr><td>1. Equation fitted to IRCC's 10 healthcare rounds, plus the Nov 3 rule effect</td><td class="r num">${n1(wk.main.cut['3500'])}</td><td class="r num">${pct(wk.main.p491)}</td></tr>
      <tr><td>2a. Pool simulation, setup A</td><td class="r num">${n1(wk.A.cut['3500'])}</td><td class="r num">${pct(wk.A.p491)}</td></tr>
      <tr><td>2b. Pool simulation, setup B (more new profiles with job offers)</td><td class="r num">${n1(wk.B.cut['3500'])}</td><td class="r num">${pct(wk.B.p491)}</td></tr>
      <tr><td><b>Combined</b> = average of model 1 and the mean of 2a and 2b</td><td class="r num"><b>${n1(wk.cut3500)}</b></td><td class="r num"><b>${pct(wk.p491)}</b></td></tr>
      <tr><td>Worst case (every uncertain assumption against a 491)</td><td class="r num">${n1(wk.cut3500_worst)}</td><td class="r num">${pct(wk.p491_worst)}</td></tr>
      <tr><td>Best case (every uncertain assumption for a 491)</td><td class="r num">${n1(wk.cut3500_best)}</td><td class="r num">${pct(wk.p491_best)}</td></tr></tbody></table></div>
      <h4>Model 1: the equation</h4>
      <div class="formula num">cutoff = ${c[0]} − ${Math.abs(c[1])} × ln(size) + ${c[2]} × ln(days since last healthcare round) + ${c[3]} × last cutoff + rule effect</div>
      <p class="small">Here: last healthcare round ${esc(fmtDate(last.date, 'y'))} (size ${n0(last.size)}, cutoff ${last.cutoff}), ${gap} days before this date. Without the rule change it gives about ${n1(hc.by_size_main && hc.by_size_main['3500'] ? hc.by_size_main['3500'].no_change_level : null)} at 3,500. The Nov 3, 2026 rule change adds points to candidates with high-wage experience or job offers; its effect on healthcare cutoffs comes from a simulation and is scaled by a factor the machine learns from new rounds (now ${kap.mean != null ? kap.mean.toFixed(2) : '1.00'}× ± ${kap.sd != null ? kap.sd.toFixed(2) : ''}). Tested on IRCC's past healthcare rounds, the equation's average miss was 3.1 points (leave-one-out, including model selection).</p>
      <h4>Model 2: the pool simulation</h4>
      <p class="small">Every candidate in the pool is simulated one by one with IRCC's exact points grid: ages, language, education, Canadian experience and the new labour-market points. It replays every IRCC round, matches IRCC's published score distribution at each snapshot and IRCC's occupation table of Oct 19, 2026, then plays the next rounds forward. Its recent misses: CEC round #458 called at 551 (actual 550).</p>`;
  }

  // what the pool simulation is and what feeds it (shown wherever its numbers appear)
  function simNote(short) {
    const t = `<b>About the pool simulation.</b> It is our own model of the whole Express Entry pool, not IRCC data. It simulates every candidate one by one with IRCC's points rules and plays IRCC's rounds forward. It is fed only by IRCC's published data: every round's results and score-band counts (since 2015), IRCC's table of the pool by program, occupation and score as of Oct 19, 2026 (released by IRCC on request), IRCC's open data on invited candidates (age, education, program, 2025 and 2026), IRCC's category occupation lists and the points grid, including the Nov 3, 2026 changes. Who exactly is in the pool (each person's occupation, job offer, work history) is estimated from those tables, because IRCC doesn't publish it. Its settings were last tuned on data up to Dec 6, 2026.`;
    return short ? `<details class="small muted" style="margin-top:8px"><summary>What is the pool simulation?</summary><p style="margin-top:6px">${t.replace('<b>About the pool simulation.</b> ', '')}</p></details>` : `<div class="note">${t}</div>`;
  }
  window.DS = {simNote, SITE, $, $$, esc, data, store, fmtDate, fmtRange, pct, n0, n1, D, addDays, ruler, lineChart, barsChart, adSlot, explainType, pInvited, pInvitedRound, typeName, confLabel, Phi, DAYS, MON, wireTabs};
  document.addEventListener('DOMContentLoaded', () => {
    shell();
    const fn = window.PAGES && window.PAGES[document.body.dataset.page];
    if (fn) fn().then(() => fillAds()).catch(err => { console.error(err); const m = $('#main'); if (m) m.insertAdjacentHTML('afterbegin', `<div class="alert">Part of this page could not load (${esc(err.message)}). Refresh to try again.</div>`); });
  });
})();
