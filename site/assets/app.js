/* Shared page code: layout, data loading, formatting, charts, ads and consent.
   Each page sets <body data-page="..."> and the matching render function runs. No framework, no tracking of people:
   only anonymous daily totals of page views and calculator uses (see count). */
(function () {
  'use strict';
  const SITE = {
    name: 'DrawSight',
    tagline: 'Independent Express Entry insights',
    domain: 'expressentrydrawsight.com',     // set with tools/set_domain.py
    contact: 'contact@expressentrydrawsight.com',   // forwards to your inbox with Cloudflare Email Routing (see HOSTING-GUIDE.md)
    adsenseClient: 'ca-pub-5928139543583447', // Must match the content-page account metadata and ads.txt.
    adSlots: {home: '', forecasts: '', calculator: '', lookback: '', article: ''},
    // Follow links, set with tools/set_social.py. An empty address shows no link at all (never a dead or placeholder link).
    social: {telegram: 'https://t.me/DrawSight', facebook: 'https://www.facebook.com/share/1AF4ibUtsg/', instagram: 'https://www.instagram.com/drawsight'},
    // Email signup consent (CASL): must match a version in worker/index.js CONSENT word for word (tests check this).
    consent: {v: '2026-12-28', text: 'Yes, email me Express Entry round alerts and weekly forecasts from DrawSight (expressentrydrawsight.com, contact@expressentrydrawsight.com). I can unsubscribe at any time.'}
  };
  window.SITE = SITE;

  // ---------- languages (i18n/languages.json; tools/build_languages.py writes the translated pages) ----------
  // A translated page loads assets/i18n/<code>.js first, which sets DS_I18N and DS_T. English pages load neither,
  // so T() gives back the English text unchanged and LIVE stays empty until a language is checked and live.
  const I18N = window.DS_I18N || null;
  const LANG = I18N ? I18N.lang : 'en';
  const LOC = I18N ? I18N.locale : 'en-CA';
  const T = window.DS_T || ((s, v) => v ? s.replace(/\{(\w+)\}/g, (m, k) => k in v ? v[k] : m) : s);
  const UP = I18N ? '../' : '';   // translated pages sit one folder down (/fr/, /hi/, /zh/)
  const link = h => !I18N || I18N.pages.includes(h.split(/[?#]/)[0].replace(/\.html$/, '')) ? h : UP + h;
  // Live languages and the pages each has, written by tools/build_languages.py: [[code, name, [pages]], ...].
  const LIVE = [["fr", "Français", ["404", "about", "alerts", "calculator", "cec-draws", "changelog", "contact", "crs-cutoff-guide", "explore", "express-entry-documents", "express-entry-process", "express-entry-programs", "forecasts", "french-draws", "healthcare-draws", "how", "how-to-calculate-crs", "immigration-scams", "index", "lookback", "pnp-draws", "pool", "privacy", "proof-of-funds", "readiness", "record", "stem-draws", "terms", "trade-draws", "whats-changed"]], ["hi", "हिन्दी", ["404", "about", "alerts", "calculator", "cec-draws", "changelog", "contact", "crs-cutoff-guide", "explore", "express-entry-documents", "express-entry-process", "express-entry-programs", "forecasts", "french-draws", "healthcare-draws", "how", "how-to-calculate-crs", "immigration-scams", "index", "lookback", "pnp-draws", "pool", "privacy", "proof-of-funds", "readiness", "record", "stem-draws", "terms", "trade-draws", "whats-changed"]], ["zh", "简体中文", ["404", "about", "alerts", "calculator", "cec-draws", "changelog", "contact", "crs-cutoff-guide", "explore", "express-entry-documents", "express-entry-process", "express-entry-programs", "forecasts", "french-draws", "healthcare-draws", "how", "how-to-calculate-crs", "immigration-scams", "index", "lookback", "pnp-draws", "pool", "privacy", "proof-of-funds", "readiness", "record", "stem-draws", "terms", "trade-draws", "whats-changed"]]];

  // ---------- helpers ----------
  const $ = (s, el) => (el || document).querySelector(s);
  const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const names = (o, days) => days.map(d => new Intl.DateTimeFormat(LOC, Object.assign({timeZone: 'UTC'}, o)).format(new Date(Date.UTC(2026, 0, d))));
  // translated pages: month and day names in the page's language (Jan 4, 2026 was a Sunday)
  const MON = I18N ? names({month: 'short'}, [15, 46, 74, 105, 135, 166, 196, 227, 258, 288, 319, 349]) : ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const DAYS = I18N ? names({weekday: 'long'}, [4, 5, 6, 7, 8, 9, 10]) : ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  const D = s => new Date(String(s).slice(0, 10) + 'T12:00:00Z');
  const intlDate = (d, o) => new Intl.DateTimeFormat(LOC, Object.assign({timeZone: 'UTC', month: 'short', day: 'numeric'}, o)).format(d);
  const fmtDate = (s, opt) => { if (!s) return ''; const d = D(s); if (I18N) return intlDate(d, Object.assign(opt === 'day' ? {weekday: 'short'} : {}, opt === 'y' ? {year: 'numeric'} : {})); return (opt === 'day' ? DAYS[d.getUTCDay()].slice(0, 3) + ' ' : '') + MON[d.getUTCMonth()] + ' ' + d.getUTCDate() + (opt === 'y' ? ', ' + d.getUTCFullYear() : ''); };
  const fmtRange = (a, b) => { const x = D(a), y = D(b); if (LANG === 'zh') return `${fmtDate(a, 'y')}至${fmtDate(b, x.getUTCFullYear() === y.getUTCFullYear() ? '' : 'y')}`;   // ICU's Chinese range is all digits
    if (I18N) return new Intl.DateTimeFormat(LOC, {timeZone: 'UTC', month: 'short', day: 'numeric', year: 'numeric'}).formatRange(x, y); return x.getUTCMonth() === y.getUTCMonth() ? `${MON[x.getUTCMonth()]} ${x.getUTCDate()} to ${y.getUTCDate()}, ${y.getUTCFullYear()}` : `${fmtDate(a)} to ${fmtDate(b, 'y')}`; };
  const pct = p => p == null ? '' : (p < 0.01 && p > 0 ? '<1%' : p > 0.99 && p < 1 ? '>99%' : Math.round(p * 100) + '%');
  const n0 = x => x == null ? '' : Math.round(x).toLocaleString(LOC);
  const n1 = x => x == null ? '' : (Math.round(x * 10) / 10).toLocaleString(LOC);
  const addDays = (s, k) => { const d = D(s); d.setUTCDate(d.getUTCDate() + k); return d.toISOString().slice(0, 10); };
  const cache = {};
  async function data(name) {
    if (!cache[name]) cache[name] = fetch(UP + 'data/' + name + '.json', {cache: 'no-cache'}).then(r => {
      if (name === 'challenger' && r.status === 204) return null;
      if (!r.ok) throw new Error(name + ' ' + r.status);
      return r.json();
    }).then(j => {   // each forecast row gets its type's past misses (in units of the 80% range) for the score-chance rule
      if (name === 'forecasts' && j && j.types) Object.values(j.types).forEach(x => { const n = x && x.next; if (n && Array.isArray(n.miss_units)) (n.rows || []).forEach(r => { r.u = n.miss_units; }); });
      return j;
    });
    return cache[name];
  }
  const store = {
    get(k, d) {
      try {
        let v = localStorage.getItem(k === 'profile' ? 'drawsight_profile_v1' : 'ds_' + k);
        if (k === 'profile' && v == null) {
          v = localStorage.getItem('ds_profile');
          if (v != null) {
            JSON.parse(v);
            try {
              localStorage.setItem('drawsight_profile_v1', v);
              localStorage.removeItem('ds_profile');
            } catch (e) { /* A full store must not prevent reading an existing profile. */ }
          }
        }
        return v == null ? d : JSON.parse(v);
      } catch (e) { return d; }
    },
    set(k, v) {
      try {
        localStorage.setItem(k === 'profile' ? 'drawsight_profile_v1' : 'ds_' + k, JSON.stringify(v));
        if (k === 'profile') localStorage.removeItem('ds_profile');
      } catch (e) { /* storage off: keep going */ }
    }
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
  // chance that a score is at or above the cutoff of a round of known forecast: from past misses when given, else normal from the 80% range; ties count half
  function pInvited(score, row) {
    if (score == null || row.cutoff == null) return null;
    if (Array.isArray(row.u) && row.u.length && row.low != null && row.high != null) {   // past misses: same rule as export_site.score_chance
      const half = (row.high - row.low) / 2;
      const k = row.u.reduce((t, u) => { const v = row.cutoff - u * half; return t + (v < score ? 1 : v === score ? 0.5 : 0); }, 0);
      return (k + 0.5) / (row.u.length + 1);
    }
    const sd = Math.max(1.5, (row.high - row.low) / (2 * 1.2816));
    return Phi((score - row.cutoff) / sd);
  }
  function pInvitedRound(score, rows) {
    const withP = rows.filter(r => r.p_size != null);
    if (!withP.length) return null;
    const tot = withP.reduce((t, r) => t + r.p_size, 0);
    return withP.reduce((t, r) => t + r.p_size * pInvited(score, r), 0) / tot;
  }
  // 'Education' is also a CRS factor: the round category has its own key in other languages
  const typeName = t => t === 'Education' && I18N ? T('Education (round category)') : T({Healthcare: 'Healthcare and social services', CEC: 'Canadian Experience Class', PNP: 'Provincial Nominee Program', French: 'French-language proficiency',
    STEM: 'STEM', Trades: 'Trades', Education: 'Education', Transport: 'Transport', Physicians: 'Physicians (Canadian experience)', SeniorManagers: 'Senior managers (Canadian experience)',
    Researchers: 'Researchers (Canadian experience)', Military: 'Skilled military recruits', General: 'General', FSW: 'Federal Skilled Worker', FST: 'Federal Skilled Trades', Agriculture: 'Agriculture (retired)'}[t] || t);
  const confLabel = c => T({high: 'Tested model', medium: 'Partly tested', low: 'Rough guide', none: 'Not modelled'}[c] || c);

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
    const youMark = you != null ? `<line x1="${X(you)}" x2="${X(you)}" y1="16" y2="40" stroke="var(--you)" stroke-width="2"/><circle cx="${X(you)}" cy="16" r="4" fill="var(--you)"/><text x="${X(you)}" y="64" text-anchor="${anchor(X(you))}" style="fill:var(--you);font-weight:700">${T('You {score}', {score: you})}</text>` : '';
    const testMark = tv != null ? `<line x1="${X(tv)}" x2="${X(tv)}" y1="18" y2="40" stroke="var(--ink)" stroke-width="2" stroke-dasharray="3 2"/><polygon points="${X(tv) - 5},44 ${X(tv) + 5},44 ${X(tv)},38" fill="var(--ink)"/>` : '';
    return `<svg class="chart ruler-svg" viewBox="0 -4 300 74" role="img" aria-label="${T('Most likely cutoff {cutoff}, likely between {low} and {high}', {cutoff: Math.round(row.cutoff), low: row.low, high: row.high})}${you != null ? T(', your score {score}', {score: you}) : ''}${tv != null ? T(', testing {score}', {score: tv}) : ''}">
      <line x1="6" x2="294" y1="34" y2="34" stroke="#B9C2D2"/>${ticks}
      <rect x="${X(row.low)}" y="18" width="${Math.max(2, X(row.high) - X(row.low))}" height="16" fill="var(--forecast-fill)" opacity=".55" rx="2"/>
      <line x1="${X(row.cutoff)}" x2="${X(row.cutoff)}" y1="14" y2="34" stroke="var(--forecast)" stroke-width="3"/>
      <text x="${X(row.cutoff)}" y="9" text-anchor="${anchor(X(row.cutoff))}" style="fill:var(--forecast);font-weight:700">${T('Most likely {cutoff}', {cutoff: Math.round(row.cutoff)})}</text>${youMark}${testMark}</svg>`;
  }

  // ---------- small charts (SVG) ----------
  function lineChart(series, opts) {
    // series: [{name, color, dash, points: [{x: 'YYYY-MM-DD', y}], band?: [{x, lo, hi}]}]
    opts = opts || {}; const w = opts.w || 760, h = opts.h || 260, m = {l: 44, r: 12, t: 12, b: 28};
    const xs = series.flatMap(s => s.points.map(p => D(p.x).getTime())).concat(series.flatMap(s => (s.band || []).map(p => D(p.x).getTime())));
    const ys = series.flatMap(s => s.points.map(p => p.y)).concat(series.flatMap(s => (s.band || []).flatMap(p => [p.lo, p.hi]))).concat(opts.yExtra || []);
    if (!xs.length) return `<p class="muted">${T('No data.')}</p>`;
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
      body += s.points.map(p => `<circle cx="${X(D(p.x).getTime())}" cy="${Y(p.y)}" r="${s.r || 3}" fill="${s.hollow ? '#fff' : s.color}" stroke="${s.color}" stroke-width="${s.hollow ? 2 : 0}"><title>${T('{date}: {value}', {date: esc(fmtDate(p.x, 'y')), value: esc(p.label || p.y)})}</title></circle>`).join('');
    }
    if (opts.hline != null) body += `<line x1="${m.l}" x2="${w - m.r}" y1="${Y(opts.hline)}" y2="${Y(opts.hline)}" stroke="var(--you)" stroke-width="1.5" stroke-dasharray="6 4"/><text x="${w - m.r}" y="${Y(opts.hline) - 5}" text-anchor="end" style="fill:var(--you);font-weight:700">${esc(opts.hlineLabel || '')}</text>`;
    const leg = series.filter(s => s.name).map(s => `<span><span class="key" style="background:${s.hollow || s.dash ? 'transparent' : s.color};border:2px ${s.dash ? 'dashed' : 'solid'} ${s.color}"></span>${esc(s.name)}</span>`).join('');
    return `<div class="chart-scroll" role="region" aria-label="${T('{label}, scroll horizontally for details', {label: esc(opts.label || T('Chart'))})}" tabindex="0"><svg class="chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(opts.label || T('chart'))}">${g}${body}</svg></div>${leg ? `<div class="legend">${leg}</div>` : ''}`;
  }
  function barsChart(items, opts) {
    // items: [{label, value, highlight}]
    opts = opts || {}; const w = opts.w || 760, rowH = 24, h = items.length * rowH + 8, lw = opts.labelW || 90;
    const mx = Math.max(...items.map(i => i.value), 1);
    return `<div class="chart-scroll" role="region" aria-label="${T('{label}, scroll horizontally for details', {label: esc(opts.label || T('Bar chart'))})}" tabindex="0"><svg class="chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(opts.label || T('bar chart'))}">` + items.map((it, i) => {
      const bw = (w - lw - 80) * it.value / mx;
      return `<text x="${lw - 8}" y="${i * rowH + 17}" text-anchor="end">${esc(it.label)}</text><rect x="${lw}" y="${i * rowH + 5}" width="${Math.max(1, bw)}" height="15" rx="2" fill="${it.highlight ? 'var(--you)' : 'var(--ink)'}" opacity="${it.highlight ? 1 : .8}"/><text x="${lw + bw + 6}" y="${i * rowH + 17}">${esc(it.text || n0(it.value))}</text>`;
    }).join('') + '</svg></div>';
  }

  // ---------- layout ----------
  const NAV = [['index.html', 'This week'], ['forecasts.html', 'Forecasts'], ['calculator.html', 'CRS & eligibility'], ['explore.html', 'Draw explorer'], ['lookback.html', 'Look back'],
               ['pool.html', 'The pool'], ['record.html', 'Track record'], ['how.html', 'How it works']];
  function statusHtml(m) {
    const rev = (m.review || []).length ? `<span class="flag">${T('Some forecasts are under review.')}</span>` : '';
    return `<span class="indep">${T('Independent. Not IRCC or the Government of Canada.')}</span><span>${T('Latest IRCC round: <b>#{n}</b> {type}, {date}, cutoff <b>{cutoff}</b>', {n: m.last_round.n, type: esc(typeName(m.last_round.type)), date: fmtDate(m.last_round.date, 'y'), cutoff: m.last_round.cutoff})}</span><span>${T('Model updated {date} at {time} ET', {date: esc(fmtDate(m.updated.slice(0, 10))), time: esc(m.updated.slice(11, 16))})}</span>${rev}${(m.fetch_failures || 0) >= 2 && m.feed_fail_since ? `<span>${T("IRCC's data feed hasn't answered since {date} at {time} ET. We keep checking every hour; a round IRCC published since then may not show yet.", {date: esc(fmtDate(m.feed_fail_since.slice(0, 10))), time: esc(m.feed_fail_since.slice(11, 16))})}</span>` : ''}`;
  }
  function headerHtml(here, meta) {
    const logo = `<svg viewBox="0 0 128 128" aria-hidden="true"><defs><linearGradient id="brand-badge" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#263F61"/><stop offset="1" stop-color="#0F2347"/></linearGradient></defs><rect x="3" y="3" width="122" height="122" rx="31" fill="url(#brand-badge)"/><rect x="4" y="4" width="120" height="120" rx="30" fill="none" stroke="#8DA4BC" stroke-opacity=".38" stroke-width="2"/><path d="M37 30h25c22 0 38 13 38 34S84 98 62 98H37Z" fill="none" stroke="#FFFEFB" stroke-width="8" stroke-linejoin="round"/><path d="M76 56l2-3 M80 58l3-3 M84 61l3-2" fill="none" stroke="#FFFEFB" stroke-width="1.7" stroke-linecap="round"/><path d="M48 64c6-6 12-9 20-9s14 3 20 9c-6 6-12 9-20 9s-14-3-20-9Z" fill="#FFFEFB"/><circle cx="68" cy="64" r="6.5" fill="#C49541"/><circle cx="68" cy="64" r="3.5" fill="#0F2347"/><circle cx="66" cy="62" r="1.3" fill="#FFFEFB"/></svg>`;
    return `<a class="skip" href="#main">${T('Skip to content')}</a>
      <div class="top"><div class="wrap"><a class="brand" href="${link('index.html')}">${logo}<span class="brand-text"><span class="brand-wordmark">Draw<strong class="brand-sight">Sight</strong></span><small class="brand-tag">${esc(T(SITE.tagline))}</small></span></a>
      <button class="menu-btn" aria-expanded="false" aria-controls="nav">${T('Menu')}</button>
      <nav class="main" id="nav" aria-label="${T('Main')}">${NAV.map(([h, t]) => `<a href="${link(h)}"${h === here || (here === '' && h === 'index.html') ? ' aria-current="page"' : ''}>${T(t)}</a>`).join('')}</nav></div></div>
      <div class="status-bar" role="status"><div class="wrap" id="statusbar">${meta ? statusHtml(meta) : `<span class="indep">${T('Independent. Not IRCC or the Government of Canada.')}</span><span>${T('Latest data loads when JavaScript is enabled.')}</span>`}</div></div>`;
  }
  function nextCards(page, category) {
    const NEXT = {
      home: ['forecasts', 'calculator', 'record'], forecasts: ['calculator', 'cutoffs', 'record'], calculator: ['process', 'forecasts', 'pool'],
      explore: ['cutoffs', 'forecasts', 'lookback'], lookback: ['record', 'explore', 'forecasts'], pool: ['cutoffs', 'calculator', 'forecasts'],
      record: ['how', 'forecasts', 'lookback'], how: ['record', 'forecasts', 'calculator'], category: ['forecasts', 'explore', 'cutoffs'],
      'cutoff-guide': ['explore', 'forecasts', 'process'], 'process-guide': ['calculator', 'explore', 'cutoffs'],
      changelog: ['how', 'record', 'forecasts'], static: ['index', 'forecasts', 'calculator']
    };
    const CARDS = {
      index: ['index.html', 'Back to this week', 'Today\'s draws and your chances'],
      forecasts: ['forecasts.html', 'Forecast my category', 'Cutoffs by draw type and round size'],
      calculator: ['calculator.html', 'Explore my score', 'Estimate your CRS and explore eligibility'],
      explore: ['explore.html', 'Explore every draw', 'Filter results by category and year'],
      lookback: ['lookback.html', 'Look back at a week', 'Compare past forecasts with what happened'],
      pool: ['pool.html', 'Where do I stand?', 'Compare with published pool score bands'],
      record: ['record.html', 'Can I trust this?', 'Our forecasts, scored in public'],
      how: ['how.html', 'How it works', 'The method, in plain words'],
      cutoffs: ['crs-cutoff-guide.html', 'Understand CRS cutoffs', 'Read draw results and tie-breaking'],
      process: ['express-entry-process.html', 'Profile to application', 'Learn the next steps with IRCC']
    };
    const selected = (NEXT[page] || NEXT.static).map(k => CARDS[k]);
    if (page === 'category' && ['CEC', 'French', 'PNP', 'Healthcare', 'STEM', 'Trades'].includes(category)) {
      selected[0] = [`forecasts.html?type=${encodeURIComponent(category)}`, T('{type} forecasts', {type: typeName(category)}), 'Explore estimates by invitation size'];
      selected[1] = [`explore.html?type=${encodeURIComponent(category)}`, T('{type} results', {type: typeName(category)}), 'Explore the confirmed draw history'];
    }
    return selected;
  }
  // ---------- follow links and email signup ----------
  const FOLLOW = [
    ['telegram', 'Telegram', '<path d="M21 4 3 11.5l6.5 2L11 20l3.2-4.2 4.8 3.7z M9.5 13.5 21 4"/>'],
    ['facebook', 'Facebook', '<rect x="3" y="3" width="18" height="18" rx="5"/><path d="M15.5 8H14a2.5 2.5 0 0 0-2.5 2.5V21 M9 13h6"/>'],
    ['instagram', 'Instagram', '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.3" cy="6.7" r=".6"/>']
  ];
  function followHtml() {
    const links = FOLLOW.filter(([key]) => /^https:\/\//.test(SITE.social[key] || '')).map(([key, name, icon]) =>
      `<a href="${esc(SITE.social[key])}" rel="me noopener"><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${icon}</svg><span>${name}</span></a>`);
    return links.length ? `<span class="follow-links">${links.join('')}</span>` : '';
  }
  function signupHtml(id) {
    // The emails and their consent wording are English only (worker/index.js CONSENT): translated pages link to their alerts page, which explains that.
    if (I18N) return `<p class="small"><a href="${link('alerts.html')}">${T('Email alerts (in English)')}</a></p>`;
    return `<form class="signup" method="post" action="/subscribe" data-signup>
      <label for="${id}-email"><b>${T('Get round alerts and weekly forecasts by email')}</b></label>
      <div class="signup-row"><input id="${id}-email" type="email" name="email" required maxlength="254" autocomplete="email" placeholder="you@example.com"><button class="btn primary" type="submit">${T('Sign up')}</button></div>
      <p class="signup-hp" aria-hidden="true"><label>${T('Leave this empty')} <input name="website" tabindex="-1" autocomplete="off"></label></p>
      <label class="signup-consent"><input type="checkbox" name="consent" value="yes" required> <span>${esc(SITE.consent.text)}</span></label>
      <input type="hidden" name="v" value="${esc(SITE.consent.v)}"><input type="hidden" name="page" value="${esc(location.pathname)}">
      <p class="signup-msg" role="status"></p>
      <p class="small">${T('We have not started sending yet. See <a href="privacy.html#email-alerts">what we keep and how to be removed</a>.')}</p></form>`;
  }
  // with JavaScript the form answers in place; without it, the same form posts and the server shows a short result page
  document.addEventListener('submit', async e => {
    const form = e.target.closest && e.target.closest('form[data-signup]');
    if (!form || !window.fetch) return;
    e.preventDefault();
    const msg = $('.signup-msg', form), button = $('button', form);
    button.disabled = true; msg.textContent = T('Sending…');
    try {
      const r = await fetch('/subscribe', {method: 'POST', body: new URLSearchParams(new FormData(form)), headers: {accept: 'application/json'}});
      const j = await r.json();
      msg.textContent = j.message;
      if (j.ok) form.reset();
    } catch (err) { msg.textContent = T('Could not sign up just now. Please try again later.'); }
    button.disabled = false;
  });
  function shell() {
    const page = document.body.dataset.page;
    const here = (location.pathname.split('/').pop() || 'index').replace(/\.html$/, '') + '.html'; // live URLs drop .html
    let header = $('#site-header');
    if (!header) {
      header = document.createElement('header');
      header.id = 'site-header';
      header.innerHTML = headerHtml(here);
      document.body.prepend(header);
    }
    const TABS = [['index.html', 'Home', 'M3 11l9-8 9 8v10h-6v-6H9v6H3z'], ['forecasts.html', 'Forecasts', 'M4 20V10m6 10V4m6 16v-7m5 7H2'], ['calculator.html', 'My score', 'M12 3a4 4 0 100 8 4 4 0 000-8zM4 21c0-4 4-7 8-7s8 3 8 7'], ['record.html', 'Record', 'M5 13l4 4L19 7']];
    const tabs = document.createElement('nav');
    tabs.className = 'tabbar'; tabs.setAttribute('aria-label', T('Quick links'));
    tabs.innerHTML = TABS.map(([h, t, d]) => `<a href="${link(h)}"${h === here || (here === '' && h === 'index.html') ? ' aria-current="page"' : ''}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg><span>${T(t)}</span></a>`).join('') +
      `<button type="button" class="tab-more" aria-expanded="false" aria-controls="nav"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg><span>${T('More')}</span></button>`;
    document.body.appendChild(tabs);
    const menuButton = $('.menu-btn'), nav = $('#nav'), moreButton = $('.tab-more', tabs);
    moreButton.addEventListener('click', () => {
      menuButton.click();
      menuButton.focus();
      window.scrollTo({top: 0, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
    });
    menuButton.addEventListener('click', () => {
      const open = nav.classList.toggle('open');
      menuButton.setAttribute('aria-expanded', open);
      moreButton.setAttribute('aria-expanded', open);
    });
    header.addEventListener('keydown', e => {
      if (e.key !== 'Escape' || !nav.classList.contains('open')) return;
      nav.classList.remove('open');
      menuButton.setAttribute('aria-expanded', 'false');
      moreButton.setAttribute('aria-expanded', 'false');
      menuButton.focus();
    });
    // "Where next?" on every page: suggestions depend on what the visitor is doing
    const picks = nextCards(page, document.body.dataset.category);
    const next = document.createElement('section');
    next.className = 'wrap where-next'; next.setAttribute('aria-labelledby', 'wn-h');
    next.innerHTML = `<h2 id="wn-h">${T('Where to next?')}</h2><div class="goal-grid">${picks.map(([h, t, d]) => `<a href="${esc(link(h))}"><b>${esc(T(t))}</b><span>${esc(T(d))}</span></a>`).join('')}</div>`;
    const mainEl = document.querySelector('main'); if (mainEl) mainEl.after(next);
    if (page === 'home' || page === 'forecasts') {
      const follow = document.createElement('section');
      follow.className = 'wrap follow-cta'; follow.setAttribute('aria-label', T('Round alerts'));
      follow.innerHTML = `<p><b>${T('Get round alerts:')}</b> ${followHtml()} <a href="${UP}alerts.html">${(I18N ? T('by email (in English)') : T('by email'))}</a></p>`;
      next.before(follow);
    }
    const followLinks = followHtml();   // the alerts page's follow section stays hidden until an address is set
    $$('[data-follow]').forEach(el => { if (!followLinks) return; $$('[data-follow-links]', el).forEach(p => { p.innerHTML = followLinks; }); el.hidden = false; });
    const f = document.createElement('footer');
    const about = I18N ? T('{name} is an independent project. It is not affiliated with Immigration, Refugees and Citizenship Canada (IRCC) or the Government of Canada. Forecasts are estimates from statistical models and can be wrong. They are not immigration or legal advice. Official round results are published by IRCC on canada.ca.', {name: `<b>${esc(SITE.name)}</b>`}) : `<b>${esc(SITE.name)}</b> is an independent project. It is not affiliated with Immigration, Refugees and Citizenship Canada (IRCC) or the Government of Canada.
      Forecasts are estimates from statistical models and can be wrong. They are not immigration or legal advice. Official round results are published by IRCC on canada.ca.`;
    // translated pages: the policy pages are English, and say so
    const policies = I18N ? [['about.html', 'About'], ['how.html', 'How it works'], ['privacy.html', 'Privacy and cookies'], ['#', 'Ad choices'], ['terms.html', 'Terms'], ['alerts.html', 'Email alerts'], ['contact.html', 'Contact']].map(([h, t]) =>
      h === '#' ? `<a href="#" id="ad-choices">${T(t)}</a>` : `<a href="${link(h)}" hreflang="en">${T(t)} <span class="muted">(${T('in English')})</span></a>`).join('') + '</nav>'
      : `<a href="about.html">About</a><a href="how.html">How it works</a><a href="privacy.html">Privacy and cookies</a><a href="#" id="ad-choices">Ad choices</a><a href="terms.html">Terms</a><a href="alerts.html">Email alerts</a><a href="contact.html">Contact</a></nav>`;
    f.innerHTML = `<div class="wrap">${I18N ? scamLine() : ''}<div class="cols"><div class="disclaimer"><a class="footer-brand" href="${link('index.html')}"><img src="${UP}assets/brand-mark.svg?v=202612150440" width="40" height="40" alt="" loading="lazy"><span><strong>${esc(SITE.name)}</strong><small>${esc(T(SITE.tagline))}</small></span></a><p>${about}</p></div>
      <nav class="footer-links" aria-label="${T('About and policies')}"><b>${T('About and policies')}</b>${policies}</div>
      <div class="footer-follow">${followHtml() ? `<p><b>${T('Follow DrawSight')}</b> ${followHtml()}</p>` : ''}${$('form[data-signup]') ? '' : signupHtml('ft')}</div></div>`;
    document.body.append(f);
    $('#ad-choices', f).addEventListener('click', adChoices);
    data('meta').then(m => {
      $('#statusbar').innerHTML = statusHtml(m);
    }).catch(() => { $('#statusbar').textContent = T('Could not load the latest data. Refresh the page to try again.'); });
    languages(header);
    startAds();
  }

  // ---------- language switch, the review notice and the scam line ----------
  // IRCC's own words (canada.ca, online and telephone scams page, modified 2026-09-01): it never starts a conversation on
  // social media and never asks for payment into a personal account, by private money transfer or by telephone.
  function scamLine() {
    return `<p class="scam-line" lang="${esc(LOC)}"><b>${T('Stay safe:')}</b> ${T('IRCC will never start a conversation with you on social media, and never asks you to pay into a personal bank account, through a private money transfer service or by phone. IRCC fees are paid to the Receiver General for Canada.')} <a href="${link('immigration-scams.html')}">${T('How to spot a scam')}</a></p>`;
  }
  function languages(header) {
    const slug = (location.pathname.split('/').pop() || 'index').replace(/\.html$/, '') || 'index';
    const langs = LIVE.slice();
    if (I18N && !langs.some(l => l[0] === LANG)) langs.push([LANG, I18N.name, I18N.pages]);   // a language under review shows only on its own pages
    if (!langs.length) return;   // English pages before any language is live: nothing changes
    const to = l => l === 'en' ? UP + (slug === 'index' ? '' : slug) : (I18N ? UP : '') + l + '/' + ((langs.find(x => x[0] === l) || [0, 0, []])[2].includes(slug) && slug !== 'index' ? slug : '');
    const items = [['en', 'English']].concat(langs.map(l => [l[0], l[1]]));
    const box = document.createElement('div');
    box.className = 'lang-bar';
    box.innerHTML = `<nav class="wrap" aria-label="${T('Language')}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/></svg>${items.map(([c, n]) => c === LANG ? `<b lang="${c}" aria-current="true">${esc(n)}</b>` : `<a href="${esc(to(c))}" lang="${c}" hreflang="${c}" data-lang="${c}">${esc(n)}</a>`).join('')}</nav>`;
    if (I18N) box.querySelector('nav').insertAdjacentHTML('beforeend', `<a class="lang-report" href="mailto:${SITE.contact}?subject=${encodeURIComponent('Translation error (' + LANG + '): /' + LANG + '/' + slug)}">${T('Report a translation error')}</a>`);
    box.addEventListener('click', e => { const a = e.target.closest('[data-lang]'); if (a) store.set('lang', a.dataset.lang); });
    $('.status-bar', header).after(box);
    if (I18N && I18N.status !== 'live') {   // in the header: the calculator redraws all of <main>
      const note = document.createElement('div');
      note.className = 'review-note';
      note.innerHTML = `<p class="wrap" role="note"><b>${T('This translation has not been checked by a native speaker yet.')}</b> ${T('If anything is unclear, the English page is the reference.')} <span lang="en">(This translation has not been checked by a native speaker yet. The English page is the reference.)</span></p>`;
      box.after(note);
    }
  }

  // ---------- ads ----------
  // Load advertising after paint and the location decision, with requests paused until then.
  //   most of Canada and elsewhere: personalised by default (notice + one-tap opt-out, as the OPC's opt-out guidance describes)
  //   Quebec, or location unknown: non-personalised until the visitor opts in (Law 25, s. 8.1: profiling off by default)
  //   EEA, UK, Switzerland: a configured Google-certified consent screen must decide
  // A visitor's own choice ("Ad choices" in the footer) always wins and is remembered on this device.
  const CMP_COUNTRIES = new Set('AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE IS LI NO GB CH'.split(' '));
  // kind sets the reserved height (CSS .ad-mid, .ad-article) so an empty slot and a filled one take the same room
  function adSlot(name, kind) {
    if (!SITE.adsenseClient || !SITE.adSlots[name]) return '';
    return `<aside class="ad${kind ? ' ad-' + kind : ''}" aria-label="${T('Advertisement')}" data-slot="${esc(name)}"><div class="ad-label">${T('Advertisement')}</div><div class="ad-box"></div></aside>`;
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
  let adScriptRequested = false;
  function loadAds() {
    if (adScriptRequested || !adState) return;
    adScriptRequested = true;
    const q = window.adsbygoogle = window.adsbygoogle || [];
    q.pauseAdRequests = 0;
    const script = document.createElement('script');
    script.async = true;
    script.crossOrigin = 'anonymous';
    script.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + encodeURIComponent(SITE.adsenseClient);
    script.addEventListener('load', fillAds);
    script.addEventListener('error', () => console.warn('Advertising could not load; page content is unaffected.'));
    document.head.appendChild(script);
    fillAds();
  }
  function scheduleAds() {
    const afterPaint = () => window.requestAnimationFrame(() => window.requestAnimationFrame(() => {
      let idle, timer;
      const start = () => {
        window.removeEventListener('pointerdown', start);
        window.removeEventListener('keydown', start);
        if (idle != null) window.cancelIdleCallback(idle);
        if (timer != null) window.clearTimeout(timer);
        loadAds();
      };
      window.addEventListener('pointerdown', start, {once: true, passive: true});
      window.addEventListener('keydown', start, {once: true});
      if (window.requestIdleCallback) idle = window.requestIdleCallback(start, {timeout: 2000});
      else timer = window.setTimeout(start, 1000);
    }));
    if (document.readyState === 'complete') afterPaint();
    else window.addEventListener('load', afterPaint, {once: true});
  }
  async function startAds() {
    if (!SITE.adsenseClient) return;
    const g = await visitorPlace(); const def = adDefault(g); const choice = store.get('adchoice', null);
    const mode = def === 'cmp' ? 'cmp' : (choice || def);
    adState = {mode, def, choice, g};
    const q = window.adsbygoogle = window.adsbygoogle || [];
    if (mode === 'npa') q.requestNonPersonalizedAds = 1; else if (mode === 'personalised') q.requestNonPersonalizedAds = 0;
    scheduleAds();
    if (mode !== 'cmp' && !choice) adNotice(mode, true);
  }
  function fillAds() {
    if (!SITE.adsenseClient || !adState || !adScriptRequested) return;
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
    const box = document.createElement('div'); box.className = 'consent'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', T('Ad choices'));
    const on = mode === 'personalised';
    box.innerHTML = on
      ? `<b>${T('Ads on this site')}</b><p class="small" style="margin:6px 0 0">${T('{name} is free and may show Google AdSense ads. Google uses cookies to choose and measure ads, including ads personalised to your interests. You can turn personalisation off now or from “Ad choices” at the bottom of content pages.', {name: esc(SITE.name)})} <a href="${UP}privacy.html">${T('Details')}</a></p>
        <div class="actions"><button class="btn primary" data-c="ok">${T('OK')}</button><button class="linklike" data-c="npa">${T('Turn off personalised ads')}</button></div>`
      : `<b>${T('Ads on this site')}</b><p class="small" style="margin:6px 0 0">${T('{name} is free and may show Google AdSense ads.', {name: esc(SITE.name)})} ${adState && adState.def === 'npa' && !adState.choice ? T('Ads here are not personalised unless you allow it.') : T('You turned off personalised ads.')} ${T('Google may still use cookies to limit repeats, count ads and stop fraud.')} <a href="${UP}privacy.html">${T('Details')}</a></p>
        <div class="actions"><button class="btn primary" data-c="personalised">${T('Allow personalised ads')}</button><button class="btn" data-c="keep">${(firstVisit ? T('Keep them off') : T('Keep off'))}</button></div>`;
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
    const f = e.forecast || {}, m = e.margin || {}, rows = f.rows || [];
    let h = `<h4>${T('Understanding this estimate')}</h4><p>${T("Chances use past draw patterns, not IRCC's plans. They can change and are not guarantees.")}</p>`;
    if (week && week.call_made_at) {
      h += `<p>${T('Before the week started ({date}), the estimated chance was <b>{chance}</b>.', {date: esc(fmtDate(week.call_made_at.slice(0, 10), 'y')), chance: pct(e.p_before_week)})}</p>`;
      if (week.in_progress && e.p_now !== e.p_before_week) {
        h += `<p>${T('The estimate has changed as the week has progressed.')}</p>`;
      }
    }
    h += `<details class="inspect-math"><summary>${T('Inspect the math')}</summary>`;
    if (rows.length) {
      h += `<h4>${T('Forecast cutoff by round size')}</h4><p>${T('IRCC picks the size, so we forecast every likely size.')}${rows[0].p_size != null ? ' ' + T("The chance of each size comes from IRCC's own past rounds of this type.") : ''}</p>
        <div class="tbl" role="region" aria-label="${T('Data table, scroll horizontally for more columns')}" tabindex="0"><table><thead><tr><th>${T('Round size')}</th>${rows[0].p_size != null ? `<th class="r">${T('Chance of this size')}</th>` : ''}<th class="r">${T('Cutoff')}</th><th class="r">${T('Estimated range')}</th>${rows.some(r => r.main != null) ? `<th class="r">${T('Equation model')}</th>` : ''}${rows.some(r => r.sandbox != null) ? `<th class="r">${T('Pool simulation')}</th>` : ''}${rows.some(r => r.statistical != null && r.sandbox != null) ? `<th class="r">${T('Statistical model')}</th>` : ''}</tr></thead><tbody>` +
        rows.map(r => `<tr><td class="num">${n0(r.size)}${r.extrapolated ? ` <span class="muted small">${T('(extended beyond the model)')}</span>` : r.interpolated ? ` <span class="muted small">${T('(in between)')}</span>` : ''}</td>${r.p_size != null ? `<td class="r num">${pct(r.p_size)}</td>` : ''}<td class="r num"><b>${n0(r.cutoff)}</b></td><td class="r num">${r.low}–${r.high}</td>${rows.some(x => x.main != null) ? `<td class="r num">${r.main != null ? n1(r.main) : ''}</td>` : ''}${rows.some(x => x.sandbox != null) ? `<td class="r num">${r.sandbox != null ? n1(r.sandbox) : ''}</td>` : ''}${rows.some(x => x.statistical != null && x.sandbox != null) ? `<td class="r num">${r.statistical != null ? n1(r.statistical) : ''}</td>` : ''}</tr>`).join('') + `</tbody></table></div>`;
    }
    const hm = f.models && f.models[0];
    if (hm && hm.margin != null) h += `<h4>${T('Estimated margin')}</h4><p>${T("Projected margin of the headline: <b>±{margin} points</b>, from {basis}. The tests behind it knew IRCC's actual round size, so live calls can miss by more; the track record shows live calls. Future coverage is not guaranteed.", {margin: n1(hm.margin), basis: esc(T(hm.basis))})} <a href="forecasts.html?type=${esc(e.type)}">${T('See forecast comparisons')}</a></p>`;
    else if (m && m.p80 != null) h += `<h4>${T('Estimated margin')}</h4><p>${T('Historical margin <b>±{margin} points</b> ({basis}, {n} calls).', {margin: n1(m.p80), basis: esc(m.basis ? T(m.basis) : T('tests')), n: m.n})} ${m.within5 == null ? T('Average miss {mae} points.', {mae: n1(m.mae)}) : m.n < 10 ? T('Average miss {mae} points; {k} of {n} calls within 5 points.', {mae: n1(m.mae), k: Math.round(m.within5 * m.n), n: m.n}) : T('Average miss {mae} points; {share} of calls within 5 points.', {mae: n1(m.mae), share: pct(m.within5)})} ${T("These are retrospective tests that knew IRCC's actual round size, so live calls can miss by more; the track record shows live calls. These results do not guarantee future coverage.")} <a href="forecasts.html?type=${esc(e.type)}">${T('See forecast comparisons')}</a></p>`;
    h += `<p><a href="${link('how.html')}">${T('How the models work')}</a></p></details>`;
    h += `<p class="small muted">${T('Where a comparable forecast was saved before a round, explore it alongside the confirmed result. See the <a href="record.html">track record</a> and <a href="lookback.html">look back</a> at past weeks; retrospective backtests are labelled separately.')}</p>`;
    return h;
  }
  // what the pool simulation is and what feeds it (shown wherever its numbers appear)
  function simNote(short) {
    const t = T("This model uses fictional profiles based on published data and assumptions, not IRCC's real candidate records. Some inputs are dated or incomplete. Matching published score bands does not verify individual profiles, and future results may differ.");
    return short ? `<details class="small muted" style="margin-top:8px"><summary>${T('What is the pool simulation?')}</summary><p style="margin-top:6px">${t}</p></details>` : `<div class="note"><b>${T('About the pool simulation.')}</b> ${t}</div>`;
  }
  // Anonymous totals: no cookies, no identifiers. The social platform that brought the visit (utm_source on the landing
  // page) is kept in this tab's sessionStorage so a calculator use later in the same visit is credited to it.
  function count(event) {
    try {
      const q = new URLSearchParams(location.search).get('utm_source');
      if (q) sessionStorage.setItem('ds_src', q);
      const page = (location.pathname.split('/').pop() || 'index').replace(/\.html$/, '') || 'index';
      if (navigator.sendBeacon) navigator.sendBeacon('/hit', JSON.stringify({e: event, p: (I18N ? LANG + '-' : '') + page, s: sessionStorage.getItem('ds_src') || 'direct'}));
    } catch (e) {}
  }
  window.DS = {T, LANG, I18N, UP, link, count, simNote, followHtml, signupHtml, SITE, $, $$, esc, data, store, fmtDate, fmtRange, pct, n0, n1, D, addDays, ruler, lineChart, barsChart, adSlot, explainType, pInvited, pInvitedRound, typeName, confLabel, Phi, DAYS, MON, wireTabs, headerHtml, nextCards};
  // One in-article slot on the long static guides, before their third section. Never on pages with inputs, the scam page
  // or the readiness checklist; nothing is added until an article slot id is set in SITE.adSlots.
  const ARTICLE_AD_PAGES = new Set(['process-guide', 'programs-guide', 'docs-guide', 'crs-guide', 'cutoff-guide']);
  function articleAd() {
    if (!ARTICLE_AD_PAGES.has(document.body.dataset.page)) return;
    const main = $('#main'), heads = main ? $$('h2', main) : [];
    if (heads.length < 4 || $('input, select, textarea, button, form', main)) return;
    const html = adSlot('article', 'article');
    if (html) heads[2].insertAdjacentHTML('beforebegin', html);
  }
  // Dormant monetization flags (data/flags.json). Anything unreadable counts as off. Nothing is built for a flag
  // yet, so a [data-flag] slot is removed unless its flag is on, and an empty slot renders nothing either way.
  async function flags() {
    try { const f = await data('flags'); return f && typeof f === 'object' ? f : {}; } catch (e) { return {}; }
  }
  async function applyFlags(root) {
    const slots = $$('[data-flag]', root);
    if (!slots.length) return;
    const f = await flags();
    slots.forEach(el => { if (f[el.getAttribute('data-flag')] !== true) el.remove(); else el.hidden = !el.children.length && !el.textContent.trim(); });
  }
  Object.assign(window.DS, {flags, applyFlags});
  document.addEventListener('DOMContentLoaded', () => {
    shell();
    applyFlags();
    articleAd();
    count('view');
    const fn = window.PAGES && window.PAGES[document.body.dataset.page];
    if (fn) fn().then(() => fillAds()).catch(err => {
      console.error(err);
      const m = $('#main');
      if (m) {
        const homeLive = $('#home-live', m);
        if (homeLive) homeLive.classList.add('load-failed');
        const loading = $('#loading-state', m);
        if (loading) loading.textContent = T('The latest results and forecasts are temporarily unavailable.');
        m.insertAdjacentHTML('afterbegin', `<div class="alert">${T('Part of this page could not load. Refresh to try again.')}</div>`);
      }
    });
  });
})();
