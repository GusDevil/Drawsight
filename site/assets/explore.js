/* Interactive summaries of published rounds; no forecasts or personal data. */
(function () {
  'use strict';
  const {data, esc, fmtDate, n0, n1, typeName, $} = window.DS;
  const P = window.PAGES = window.PAGES || {};

  function summarize(rounds, type, year) {
    const selected = rounds.filter(r => r.type === type && (!year || r.date.slice(0, 4) === year))
      .slice().sort((a, b) => b.date.localeCompare(a.date) || b.n - a.n);
    const scored = selected.filter(r => Number.isFinite(r.cutoff));
    const invitations = selected.filter(r => Number.isFinite(r.size));
    return {
      rounds: selected,
      average: scored.length ? scored.reduce((sum, r) => sum + r.cutoff, 0) / scored.length : null,
      invitations: invitations.length === selected.length ? invitations.reduce((sum, r) => sum + r.size, 0) : null,
      latest: scored.length ? scored[0] : null
    };
  }
  P.summarizeDraws = summarize;

  P.explore = async function () {
    const rounds = await data('rounds');
    const types = [...new Set(rounds.map(r => r.type))].sort((a, b) => typeName(a).localeCompare(typeName(b)));
    const years = [...new Set(rounds.map(r => r.date.slice(0, 4)))].sort().reverse();
    const options = types.map(t => `<option value="${esc(t)}">${esc(typeName(t))}</option>`).join('');
    const main = $('#main');
    main.innerHTML = `<div class="wrap"><h1>Explore Express Entry draws</h1>
      <p class="lede">Compare confirmed IRCC results by year and category. These are historical results, not forecasts.</p>
      <div class="panel"><div class="explorer-controls">
        <div><label for="draw-type">First category</label><select id="draw-type">${options}</select></div>
        <div><label for="compare-type">Compare with</label><select id="compare-type"><option value="">No comparison</option>${options}</select></div>
        <div><label for="draw-year">Year</label><select id="draw-year"><option value="">All years</option>${years.map(y => `<option value="${esc(y)}">${esc(y)}</option>`).join('')}</select></div>
      </div></div>
      <p id="draw-count" class="small muted" role="status"></p><div id="draw-results"></div>
      <div class="note"><b>Why might results differ?</b> IRCC chooses who is eligible and how many invitations to issue for each round. Categories, pool composition, policy and timing can change; a comparison alone cannot identify the cause of a cutoff or predict the next one.</div>
      <p class="small muted">Source: published IRCC round data, refreshed by DrawSight. Invitation totals sum the displayed rounds; average cutoff is an unweighted mean of their reported cutoffs. The latest result is for the selected period, not necessarily the most recent round overall. <a href="https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/rounds-invitations.html">Check official IRCC results</a>.</p>
      <p><a class="btn" href="forecasts.html">Explore forecasts</a> <a class="btn" href="lookback.html">Compare past forecasts</a> <a class="btn" href="crs-cutoff-guide.html">Understand CRS cutoffs</a></p></div>`;
    const first = $('#draw-type'), second = $('#compare-type'), year = $('#draw-year');
    const requestedType = new URLSearchParams(location.search).get('type');
    if (types.includes(requestedType)) first.value = requestedType;
    else if (types.includes('CEC')) first.value = 'CEC';
    const draw = () => {
      const selectedTypes = [...new Set([first.value, second.value].filter(Boolean))];
      const summaries = selectedTypes.map(t => ({type: t, ...summarize(rounds, t, year.value)}));
      const cards = summaries.map(s => `<section class="panel"><h2>${esc(typeName(s.type))}</h2><dl>
        <dt>Rounds</dt><dd class="num">${n0(s.rounds.length)}</dd>
        <dt>Invitations</dt><dd class="num">${s.invitations == null ? 'Unavailable' : n0(s.invitations)}</dd>
        <dt>Average cutoff</dt><dd class="num">${s.average == null ? 'Unavailable' : n1(s.average)}</dd>
        <dt>Latest cutoff in period</dt><dd class="num">${s.latest ? n0(s.latest.cutoff) : 'Unavailable'}</dd>
        </dl></section>`).join('');
      const list = [...new Map(summaries.flatMap(s => s.rounds).map(r => [r.n, r])).values()]
        .sort((a, b) => b.date.localeCompare(a.date) || b.n - a.n);
      $('#draw-count').textContent = `${list.length} matching round${list.length === 1 ? '' : 's'}.`;
      $('#draw-results').innerHTML = `<div class="explorer-summary">${cards}</div><h2>Matching rounds</h2>
        ${list.length ? `<div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Round</th><th>Date</th><th>Category</th><th class="r">Invitations</th><th class="r">Cutoff</th></tr></thead><tbody>${list.map(r => `<tr><td>#${n0(r.n)}</td><td>${esc(fmtDate(r.date, 'y'))}</td><td>${esc(typeName(r.type))}</td><td class="r num">${r.size == null ? '—' : n0(r.size)}</td><td class="r num">${r.cutoff == null ? '—' : n0(r.cutoff)}</td></tr>`).join('')}</tbody></table></div>` : '<p>No matching rounds were found.</p>'}`;
    };
    [first, second, year].forEach(el => el.addEventListener('change', draw));
    draw();
  };
})();
