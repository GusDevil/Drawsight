/* Recent confirmed results for the category guides. */
(function () {
  'use strict';
  const {T = (s, v) => v ? s.replace(/\{(\w+)\}/g, (m, k) => k in v ? v[k] : m) : s, data, esc, fmtDate, n0, $} = window.DS;
  const P = window.PAGES = window.PAGES || {};
  const categories = new Set(['CEC', 'French', 'PNP', 'Healthcare', 'STEM', 'Trades']);

  P.category = async function () {
    const type = document.body.dataset.category;
    if (!categories.has(type)) throw new Error('Unknown draw category');
    const rounds = await data('rounds');
    if (!Array.isArray(rounds)) throw new Error('Invalid rounds data');
    const recent = rounds.filter(round => round.type === type)
      .slice().sort((a, b) => b.date.localeCompare(a.date) || b.n - a.n).slice(0, 5);
    $('#category-results').innerHTML = recent.length
      ? `<div class="tbl" role="region" aria-label="${T('Recent draws, scroll horizontally for more columns')}" tabindex="0"><table>
          <thead><tr><th>${T('Round')}</th><th>${T('Date')}</th><th class="r">${T('Invitations')}</th><th class="r">${T('CRS cutoff')}</th></tr></thead>
          <tbody>${recent.map(r => `<tr><td>#${esc(n0(r.n))}</td><td>${esc(fmtDate(r.date, 'y'))}</td><td class="r num">${r.size == null ? '—' : esc(n0(r.size))}</td><td class="r num">${r.cutoff == null ? '—' : esc(n0(r.cutoff))}</td></tr>`).join('')}</tbody></table></div>`
      : `<p>${T('No confirmed draws of this type are available in the current data.')}</p>`;
  };
})();
