/* Interactive summaries of published rounds; no forecasts or personal data. */
(function () {
  'use strict';
  const {data, esc, fmtDate, n0, n1, typeName, $, lineChart, barsChart} = window.DS;
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  // Validated pair (dataviz validator, light surface): blue #2555A4 and amber #8A5700; the second is also dashed and hollow
  const SERIES = ['#2555A4', '#8A5700'];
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

  // Invitations per month for one round type: the chosen year's months, or the 12 months ending with the latest round.
  // Months with no round stay in the list (an honest gap, not a dropped bar).
  function monthly(rounds, type, year) {
    const last = rounds.reduce((m, r) => r.date > m ? r.date : m, '');
    if (!last) return [];
    const end = year ? (year === last.slice(0, 4) ? last.slice(0, 7) : year + '-12') : last.slice(0, 7);
    const months = [];
    for (let y = +end.slice(0, 4), m = +end.slice(5, 7); months.length < (year ? +end.slice(5, 7) : 12); m--) {
      if (m === 0) { m = 12; y--; }
      months.unshift(`${y}-${String(m).padStart(2, '0')}`);
    }
    return months.map(key => {
      const inMonth = rounds.filter(r => r.type === type && r.date.slice(0, 7) === key);
      const known = inMonth.every(r => Number.isFinite(r.size));
      return {month: key, rounds: inMonth.length, invitations: known ? inMonth.reduce((sum, r) => sum + r.size, 0) : null};
    });
  }
  P.monthlyInvitations = monthly;
  const monthName = key => `${MONTHS[+key.slice(5, 7) - 1]} ${key.slice(0, 4)}`;

  function chartsHtml(rounds, summaries, year) {
    const withCutoffs = summaries.map(s => ({...s, scored: s.rounds.filter(r => Number.isFinite(r.cutoff)).slice().reverse()})).filter(s => s.scored.length > 1);
    const names = summaries.map(s => typeName(s.type)).join(' and ');
    const line = withCutoffs.length ? `<h2>Cutoffs over time</h2>${lineChart(withCutoffs.map((s, i) => ({
      name: withCutoffs.length > 1 ? typeName(s.type) : '', color: SERIES[i], dash: i === 1, hollow: i === 1,
      points: s.scored.map(r => ({x: r.date, y: r.cutoff, label: `${r.cutoff} (${n0(r.size)} invited, round #${r.n})`}))
    })), {h: 240, label: `Lowest CRS score invited in each ${names} round${year ? ' in ' + year : ''}. Every value is in the matching rounds table below.`})}` : '';
    const bars = summaries.map(s => {
      const rows = monthly(rounds, s.type, year);
      if (!rows.some(r => r.rounds)) return '';
      const title = `${typeName(s.type)}: invitations by month, ${year || 'last 12 months'}`;
      return `<h3>${esc(title)}</h3>${barsChart(rows.map(r => ({label: monthName(r.month), value: r.invitations || 0,
        text: r.rounds ? (r.invitations == null ? 'Not published' : n0(r.invitations)) : 'No round'})), {label: title, labelW: 84})}
        <details class="small"><summary>Show as a table</summary><div class="tbl" role="region" aria-label="${esc(title)}, table" tabindex="0"><table><thead><tr><th>Month</th><th class="r">Rounds</th><th class="r">Invitations</th></tr></thead><tbody>${rows.map(r => `<tr><td>${esc(monthName(r.month))}</td><td class="r num">${r.rounds}</td><td class="r num">${r.rounds ? (r.invitations == null ? 'Not published' : n0(r.invitations)) : '—'}</td></tr>`).join('')}</tbody></table></div></details>`;
    }).join('');
    return line + (bars ? `<h2>Invitations by month</h2>${bars}` : '');
  }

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
      $('#draw-results').innerHTML = `<div class="explorer-summary">${cards}</div>${chartsHtml(rounds, summaries, year.value)}<h2>Matching rounds</h2>
        ${list.length ? `<div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Round</th><th>Date</th><th>Category</th><th class="r">Invitations</th><th class="r">Cutoff</th></tr></thead><tbody>${list.map(r => `<tr><td>#${n0(r.n)}</td><td>${esc(fmtDate(r.date, 'y'))}</td><td>${esc(typeName(r.type))}</td><td class="r num">${r.size == null ? '—' : n0(r.size)}</td><td class="r num">${r.cutoff == null ? '—' : n0(r.cutoff)}</td></tr>`).join('')}</tbody></table></div>` : '<p>No matching rounds were found.</p>'}`;
    };
    [first, second, year].forEach(el => el.addEventListener('change', draw));
    draw();
  };
})();
