/* Independent, single-input CRS scenarios. No profile leaves the browser. */
(function (root) {
  'use strict';
  const C = typeof module !== 'undefined' && module.exports ? require('./crs.js') : root.CRS;
  const T = (s, v) => root.DS_T ? root.DS_T(s, v) : v ? s.replace(/\{(\w+)\}/g, (m, k) => k in v ? v[k] : m) : s;
  const clone = p => JSON.parse(JSON.stringify(p));

  function evaluate(p, on) {
    on = on || p.asOf || C.iso(new Date());
    const base = C.score(p, on).total;
    const scenarios = [];
    const add = (id, label, change, note = '') => {
      const q = clone(p);
      change(q);
      const total = C.score(q, on).total;
      scenarios.push({id, label, total, gain: total - base, note});
    };
    add('french', T('French at NCLC 7 in all four abilities'), q => {
      const key = q.lang1 && q.lang1.lang === 'fr' ? 'lang1' : 'lang2';
      const french = q[key] && q[key].lang === 'fr' ? q[key] : {};
      q[key] = {...french, lang: 'fr', clb: (french.clb || [0, 0, 0, 0]).map(c => Math.max(c, 7))};
    });
    if (p.lang1 && p.lang1.clb) {
      const weakest = p.lang1.clb.indexOf(Math.min(...p.lang1.clb));
      add('language', T('First language: {ability} one CLB band higher', {ability: T(C.ABIL[weakest])}),
        q => { q.lang1.clb[weakest] = Math.min(12, q.lang1.clb[weakest] + 1); });
    }
    add('canadian', T('One more year of Canadian skilled work'),
      q => { q.cdnWork = {years: C.workYears(p.cdnWork, on) + 1}; });
    add('foreign', T('One more year of foreign work'),
      q => { q.frnYears = Math.max(0, Math.floor(Number(p.frnYears || 0))) + 1; });
    add('nomination', T('Provincial or territorial nomination'), q => { q.pnp = true; }, T('Given once; additional points are capped.'));
    if (p.spouse === 'accompanying') {
      add('spouse', T('Partner reaches CLB 9 in all four'), q => {
        q.sp = q.sp || {};
        const lang = q.sp.lang || {};
        q.sp.lang = {...lang, clb: (lang.clb || [0, 0, 0, 0]).map(c => Math.max(c, 9))};
      });
    }

    let birthday = null;
    const age = p.dob ? C.ageOn(p.dob, on) : p.age == null ? null : Number(p.age);
    if (Number.isInteger(age) && age >= 0 && (!p.dob || String(p.dob) <= on)) {
      let date = p.dob ? C.iso(C.addYears(p.dob, age + 1)) : null;
      if (date && date <= on) date = C.iso(C.addYears(p.dob, age + 2));
      const nextAge = date ? C.ageOn(p.dob, date) : age + 1;
      const withSpouse = p.spouse === 'accompanying';
      const gain = C.agePoints(nextAge, withSpouse) - C.agePoints(age, withSpouse);
      birthday = {date, age: nextAge, gain, total: base + gain};
    }
    return {base, scenarios, birthday};
  }

  function render(p, {esc, fmtDate}) {
    const result = evaluate(p);
    const signed = n => n >= 0 ? '+' + n : String(n);
    const b = result.birthday;
    return `<section aria-labelledby="boosters-heading"><h3 id="boosters-heading">${T('What could change my score')}</h3>
      <p class="small muted">${T('Each row changes one answer only. Other answers stay the same; changes are not added together. A gain of +0 means no extra points for this profile.')}</p>
      <div class="tbl" role="region" aria-label="${T('Data table, scroll horizontally for more columns')}" tabindex="0"><table><thead><tr><th>${T('Change')}</th><th class="r">${T('Gain')}</th><th class="r">${T('New score')}</th></tr></thead><tbody>${result.scenarios.map(x => `<tr><td>${esc(x.label)}${x.note ? `<div class="hint">${esc(x.note)}</div>` : ''}</td><td class="r num"><b>${signed(x.gain)}</b></td><td class="r num">${x.total}</td></tr>`).join('')}</tbody></table></div>
      ${b ? `<p><b>${T('Your score on your next birthday')}</b>: ${b.total} (${signed(b.gain)}) · ${T('Age ({age})', {age: b.age})}${b.date ? ' · ' + esc(fmtDate(b.date, 'y')) : ''}</p><p class="small muted">${T('Birthday change uses only age points. Work experience and all other answers are held unchanged.')}</p>` : `<p class="small muted">${T('Add your date of birth to see your next birthday score.')}</p>`}
      <p class="small muted">${T("Checked against IRCC's points grid in force since Nov 3, 2026. Confirm with IRCC's own tool before you act on it.")}</p></section>`;
  }

  const api = {evaluate, render};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.BOOSTERS = api;
})(typeof window !== 'undefined' ? window : globalThis);
