/* Pages that exist only in the translated versions (/fr/, /hi/, /zh/): the language home ("hub") and a forecast summary.
   They read the same data files as the English pages; every sentence comes from the language file through T().
   The full forecast page, with every round size, the models and their record, stays in English and is linked. */
(function () {
  'use strict';
  const {T, UP, esc, data, fmtDate, fmtRange, pct, n0, typeName, $} = window.DS;
  const P = window.PAGES = window.PAGES || {};

  // the round size IRCC is most likely to use (the English pages' rule: highest size chance, else nearest the usual size)
  function likeliest(f) {
    const rows = (f && f.rows) || [];
    if (!rows.length) return null;
    const withP = rows.filter(r => r.p_size != null);
    if (withP.length) return withP.reduce((a, b) => b.p_size > a.p_size ? b : a);
    const t = (f && f.typical_size) || 3000;
    return rows.reduce((a, b) => Math.abs(Math.log(b.size / t)) < Math.abs(Math.log(a.size / t)) ? b : a);
  }
  const english = t => `${UP}forecasts.html?type=${encodeURIComponent(t)}`;
  function roundCard(e, week, last) {
    const r = likeliest(e.forecast);
    const when = e.forecast && e.forecast.date ? fmtDate(e.forecast.date, 'day') : fmtRange(week.monday, week.friday);
    return `<div class="panel intl-round"><h3>${esc(typeName(e.type))}</h3>
      <p class="intl-chance"><b class="num">${pct(e.p_now != null ? e.p_now : e.p_before_week)}</b> ${T('chance of a round ({when})', {when: esc(when)})}</p>
      ${r ? `<p>${T('Likely cutoff: <b>{cutoff}</b> (range {low} to {high}) if about {size} people are invited.', {cutoff: n0(r.cutoff), low: n0(r.low), high: n0(r.high), size: n0(r.size)})}</p>`
        : `<p class="muted">${T('No cutoff estimate for this round type yet.')}</p>`}
      ${last ? `<p class="small muted">${T('Last round of this type: {date}, cutoff {cutoff}, {size} invited.', {date: esc(fmtDate(last.date, 'y')), cutoff: n0(last.cutoff), size: n0(last.size)})}</p>` : ''}
      <a class="small" href="${english(e.type)}" hreflang="en">${T('Every round size and the method (in English)')}</a></div>`;
  }
  function weekBlock(w, fc, key, title, limit) {   // title: range => heading
    const wk = w[key];
    const list = ((wk && wk.expected) || []).slice().sort((a, b) => (b.p_now || 0) - (a.p_now || 0));
    if (!list.length) return '';
    const shown = limit ? list.slice(0, limit) : list;
    const lastOf = t => fc && fc.types[t] && fc.types[t].last;
    return `<section class="intl-week"><h2>${title(esc(fmtRange(wk.monday, wk.friday)))}</h2>
      <div class="intl-grid">${shown.map(e => roundCard(e, wk, lastOf(e.type))).join('')}</div></section>`;
  }
  function happened(w) {
    const done = (w.this_week && w.this_week.happened) || [];
    if (!done.length) return '';
    return `<section class="intl-week"><h2>${T('Rounds IRCC held this week')}</h2><ul>${done.map(r => `<li>${T('{type}, {date}: cutoff {cutoff}, {size} invited.', {type: esc(typeName(r.type)), date: esc(fmtDate(r.date, 'day')), cutoff: n0(r.cutoff), size: n0(r.size)})}</li>`).join('')}</ul></section>`;
  }
  const caveat = () => `<p class="small muted">${T('These are DrawSight estimates from past rounds, not IRCC announcements. IRCC does not announce round dates in advance, and only IRCC sends invitations.')}</p>`;

  P.hub = async function () {
    const [w, fc, m] = await Promise.all([data('week'), data('forecasts').catch(() => null), data('meta')]);
    const lr = m.last_round;
    $('#hub-live').innerHTML = `<div class="panel"><span class="hero-label dark">${T('Last round')}</span>
        <p>${T('Round #{n}, {type}, {date}: cutoff <b>{cutoff}</b>.', {n: lr.n, type: esc(typeName(lr.type)), date: esc(fmtDate(lr.date, 'y')), cutoff: n0(lr.cutoff)})}</p></div>
      ${happened(w)}${weekBlock(w, fc, w.this_week && w.this_week.in_progress && (w.this_week.expected || []).length ? 'this_week' : 'next_week', range => T('Most likely rounds, week of {range}', {range}), 3)}
      <p><a class="btn primary" href="forecasts.html">${T('All forecasts')}</a> <a class="btn" href="calculator.html">${T('Calculate my CRS score')}</a></p>${caveat()}`;
  };

  P['forecasts-intl'] = async function () {
    const [w, fc] = await Promise.all([data('week'), data('forecasts').catch(() => null)]);
    const thisWeek = w.this_week && w.this_week.in_progress ? weekBlock(w, fc, 'this_week', range => T('Still possible this week ({range})', {range})) : '';
    $('#forecast-live').innerHTML = `${happened(w)}${thisWeek}${weekBlock(w, fc, 'next_week', range => T('Week of {range}', {range}))}${caveat()}`;
  };
})();
