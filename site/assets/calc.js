/* Calculator page: CRS score, future score, what would raise it, eligibility (programs and categories), and chances by round type. */
(function () {
  'use strict';
  const {esc, data, store, fmtDate, pct, n0, n1, D, ruler, lineChart, adSlot, pInvited, pInvitedRound, typeName, $, $$, wireTabs} = window.DS;
  const C = window.CRS;
  const P = window.PAGES = window.PAGES || {};
  const TODAY = new Date().toISOString().slice(0, 10);

  const FSW_EDU = {none: 0, sec: 5, '1yr': 15, '2yr': 19, bach: 21, two: 22, mast: 23, phd: 25};
  const teerOf = noc => /^\d{5}$/.test(noc || '') ? +String(noc)[1] : null;
  const fstNoc = noc => /^\d{5}$/.test(noc || '') && (['72', '73', '82', '83', '92', '93'].includes(noc.slice(0, 2)) || noc.slice(0, 4) === '6320' || noc === '62200');

  function langInputs(prefix, tests, def) {
    return `<label for="${prefix}-test">Test</label><select id="${prefix}-test" name="${prefix}-test">${tests.map(([k, v]) => `<option value="${k}"${k === def ? ' selected' : ''}>${esc(v)}</option>`).join('')}</select>
      <div class="grid4" style="margin-top:6px">${C.ABIL.map((a, i) => `<div><label for="${prefix}-${i}">${a}</label><input id="${prefix}-${i}" name="${prefix}-${i}" inputmode="decimal" autocomplete="off"><div class="clb" id="${prefix}-clb-${i}"></div></div>`).join('')}</div>`;
  }
  const TESTS1 = Object.entries(C.TESTS).map(([k, v]) => [k, v.label]);
  const TESTS2 = [['', 'No second language test']].concat(TESTS1);

  function form(hw, cats) {
    const nocs = new Map();
    cats.categories.forEach(c => c.nocs.forEach(n => nocs.set(n.code, n.name)));
    hw.nocs.forEach(n => nocs.set(n.code, n.name));
    const opts = [...nocs.entries()].sort().map(([c, n]) => `<option value="${c}">${esc(n)}</option>`).join('');
    return `<form id="calc" novalidate>
      <fieldset><legend>About you</legend>
        <div class="grid2"><div><label for="dob">Date of birth</label><input id="dob" name="dob" type="date" max="${TODAY}"><div class="hint">Age points change on your birthday.</div></div>
        <div><label for="asof">Score on this date</label><input id="asof" name="asof" type="date" value="${TODAY}"><div class="hint">Today, or a future date.</div></div></div>
        <label for="spouse">Partner</label><select id="spouse" name="spouse">
          <option value="none">No spouse or common-law partner</option>
          <option value="accompanying">Partner who will come with me (not a Canadian citizen or PR)</option>
          <option value="none-cit">Partner who is a Canadian citizen or PR, or won't come with me</option></select></fieldset>
      <fieldset><legend>Education</legend>
        <label for="edu">Highest level</label><select id="edu" name="edu">${C.EDU.map(e => `<option value="${e.id}"${e.id === 'bach' ? ' selected' : ''}>${esc(e.label)}</option>`).join('')}</select>
        <label for="cdnEdu">Post-secondary study in Canada</label><select id="cdnEdu" name="cdnEdu"><option value="">None</option><option value="1yr">A credential of 1 or 2 years</option><option value="3yr">A credential of 3 years or longer, a master's or a PhD</option></select>
        <label class="check"><input type="checkbox" id="coq" name="coq">I have a certificate of qualification in a trade from a Canadian province or territory</label></fieldset>
      <fieldset><legend>First official language</legend>${langInputs('l1', TESTS1, 'ielts')}
        <label for="l1-date">Test date (optional)</label><input id="l1-date" name="l1-date" type="date" max="${TODAY}"><div class="hint">Results must be under 2 years old.</div></fieldset>
      <fieldset><legend>Second official language <span class="muted small">(optional)</span></legend>${langInputs('l2', TESTS2, '')}</fieldset>
      <fieldset><legend>Work</legend>
        <div class="panel" style="padding:12px 14px;margin:6px 0 4px">
          <label for="nocq" style="margin-top:0"><b>Find your NOC code and TEER</b>: type your job title</label>
          <input id="nocq" type="search" placeholder="e.g. nurse, software developer, truck driver, cook" autocomplete="off" data-skip="1">
          <div id="noc-results" aria-live="polite"></div>
          <div class="hint">Matches official NOC 2021 titles. If yours isn't here, search <a href="https://noc.esdc.gc.ca/" rel="noopener" target="_blank">ESDC's NOC site</a> (noc.esdc.gc.ca): your duties matter more than your job title.</div>
        </div>
        <label for="noc">Your main occupation (NOC code)</label><input id="noc" name="noc" list="noclist" inputmode="numeric" placeholder="e.g. 31301" autocomplete="off"><datalist id="noclist">${opts}</datalist>
        <div class="hint" id="noc-name">Type a 5-digit NOC 2021 code, or start typing to pick from the category and high-wage lists. <a href="https://noc.esdc.gc.ca/" rel="noopener" target="_blank">Find your NOC</a></div>
        <div class="grid2"><div><label for="cdnStart">Skilled work in Canada started on</label><input id="cdnStart" name="cdnStart" type="date" max="${TODAY}"><div class="hint">Paid work in a TEER 0, 1, 2 or 3 job. Leave empty if none.</div></div>
        <div><label for="cdnEnd">Ended on</label><input id="cdnEnd" name="cdnEnd" type="date"><div class="hint">Leave empty if you still work there.</div></div></div>
        <div class="grid2"><div><label for="hours">Hours a week</label><select id="hours" name="hours"><option value="30">30 or more (full-time)</option><option value="25">25</option><option value="20">20</option><option value="15">15</option><option value="10">10</option></select></div>
        <div><label for="frn">Skilled work outside Canada, last 10 years</label><select id="frn" name="frn">${[0, 1, 2, 3, 4, 5, 6].map(y => `<option value="${y}">${y === 6 ? '6 years or more' : y + (y === 1 ? ' year' : ' years')}</option>`).join('')}</select></div></div>
        <div class="grid2"><div><label for="moCdn">Months in your main occupation in Canada, last 3 years</label><input id="moCdn" name="moCdn" type="number" min="0" max="36" inputmode="numeric"></div>
        <div><label for="moAbr">Months in it outside Canada, last 3 years</label><input id="moAbr" name="moAbr" type="number" min="0" max="36" inputmode="numeric"></div></div>
        <div class="hint">Used for category eligibility (12 months needed). Part-time counts pro rata.</div>
        <label class="check"><input type="checkbox" id="offer" name="offer">I have a job offer in Canada (full-time, at least 1 year)</label>
        <div id="offer-more" hidden><label for="offerNoc">Job offer occupation (NOC code)</label><input id="offerNoc" name="offerNoc" list="noclist" inputmode="numeric" autocomplete="off"><div class="hint" id="offer-hw"></div></div></fieldset>
      <fieldset id="sp-box" hidden><legend>Your partner</legend>
        <label for="sp-edu">Partner's highest education</label><select id="sp-edu" name="sp-edu">${C.EDU.map(e => `<option value="${e.id}">${esc(e.label)}</option>`).join('')}</select>
        ${langInputs('sp', [['', 'No test']].concat(TESTS1), '')}
        <label for="sp-cdn">Partner's skilled work in Canada</label><select id="sp-cdn" name="sp-cdn">${[0, 1, 2, 3, 4, 5].map(y => `<option value="${y}">${y === 5 ? '5 years or more' : y + (y === 1 ? ' year' : ' years')}</option>`).join('')}</select></fieldset>
      <fieldset><legend>Other</legend>
        <label class="check"><input type="checkbox" id="sib" name="sib">A brother or sister in Canada (18+, citizen or PR)</label>
        <label class="check"><input type="checkbox" id="pnp" name="pnp">I have a provincial or territorial nomination</label></fieldset>
      <p class="small muted">Nothing you enter leaves your device. It is saved in this browser only, so the site can show where you stand. <button type="button" class="btn quiet" id="clear">Clear my answers</button></p>
    </form>`;
  }

  function readForm(hw) {
    const v = id => { const el = document.getElementById(id); return el ? (el.type === 'checkbox' ? el.checked : el.value) : null; };
    const lang = (pfx) => {
      const t = v(pfx + '-test'); if (!t) return null;
      const raw = [0, 1, 2, 3].map(i => v(`${pfx}-${i}`));
      if (raw.every(x => x === '' || x == null)) return null;
      return {test: t, lang: C.TESTS[t].lang, raw, clb: C.toCLB(t, raw.map(x => x === '' ? 0 : +x)), testDate: pfx === 'l1' ? v('l1-date') || null : null};
    };
    const noc = (v('noc') || '').trim(), offerNoc = (v('offerNoc') || '').trim();
    const hwOf = c => { const x = hw.nocs.find(n => n.code === c); return x ? x.level : 0; };
    const moCdn = +v('moCdn') || 0;
    const p = {
      asOf: v('asof') || TODAY, dob: v('dob') || null, spouse: v('spouse') === 'accompanying' ? 'accompanying' : 'none', spouseRaw: v('spouse'),
      edu: v('edu'), cdnEdu: v('cdnEdu') || null, coq: v('coq'),
      lang1: lang('l1'), lang2: lang('l2'),
      cdnWork: v('cdnStart') ? {start: v('cdnStart'), end: v('cdnEnd') || null, hours: +v('hours')} : null,
      frnYears: +v('frn'), noc, moCdn, moAbr: +v('moAbr') || 0,
      // high-wage points need 12+ months of Canadian work in an eligible occupation
      highWage: hwOf(noc) && (moCdn >= 12 || (v('cdnStart') && C.workYears({start: v('cdnStart'), end: v('cdnEnd') || null, hours: +v('hours')}, v('asof') || TODAY) >= 1)) ? hwOf(noc) : 0,
      hasOffer: v('offer'), offerNoc, offerLevel: v('offer') ? hwOf(offerNoc || noc) : 0,
      sp: {edu: v('sp-edu'), lang: lang('sp'), cdnWork: {years: +v('sp-cdn')}},
      sibling: v('sib'), pnp: v('pnp')
    };
    return p;
  }
  function fillForm(p) {
    if (!p) return;
    const set = (id, val) => { const el = document.getElementById(id); if (!el || val == null) return; if (el.type === 'checkbox') el.checked = !!val; else el.value = val; };
    set('dob', p.dob); set('spouse', p.spouseRaw || p.spouse); set('edu', p.edu); set('cdnEdu', p.cdnEdu || ''); set('coq', p.coq);
    for (const [pfx, l] of [['l1', p.lang1], ['l2', p.lang2], ['sp', p.sp && p.sp.lang]]) if (l) { set(pfx + '-test', l.test); l.raw.forEach((x, i) => set(`${pfx}-${i}`, x)); }
    if (p.lang1 && p.lang1.testDate) set('l1-date', p.lang1.testDate);
    if (p.cdnWork) { set('cdnStart', p.cdnWork.start); set('cdnEnd', p.cdnWork.end); set('hours', p.cdnWork.hours); }
    set('frn', p.frnYears); set('noc', p.noc); set('moCdn', p.moCdn || ''); set('moAbr', p.moAbr || ''); set('offer', p.hasOffer); set('offerNoc', p.offerNoc);
    if (p.sp) { set('sp-edu', p.sp.edu); set('sp-cdn', p.sp.cdnWork && p.sp.cdnWork.years); }
    set('sib', p.sibling); set('pnp', p.pnp);
  }

  // ---------- eligibility ----------
  function fswPoints(p, on) {
    const l1 = (p.lang1 && p.lang1.clb) || [0, 0, 0, 0];
    const lang = l1.reduce((t, c) => t + (c >= 9 ? 6 : c === 8 ? 5 : c === 7 ? 4 : 0), 0) + (p.lang2 && Math.min(...p.lang2.clb) >= 5 ? 4 : 0);
    const age = p.dob ? C.ageOn(p.dob, on) : null;
    const ageP = age == null ? 0 : age < 18 ? 0 : age <= 35 ? 12 : Math.max(0, 12 - (age - 35));
    const cdnY = C.workYears(p.cdnWork, on), yrs = Math.min(10, (p.frnYears || 0) + cdnY);
    const exp = yrs >= 6 ? 15 : yrs >= 4 ? 13 : yrs >= 2 ? 11 : yrs >= 1 ? 9 : 0;
    const offerOK = p.hasOffer && (teerOf(p.offerNoc || p.noc) == null || teerOf(p.offerNoc || p.noc) <= 3);
    let ad = 0; const adl = [];
    if (p.spouse === 'accompanying' && p.sp && p.sp.lang && Math.min(...p.sp.lang.clb) >= 4) { ad += 5; adl.push('partner\'s language (5)'); }
    if (p.cdnEdu === '3yr') { ad += 5; adl.push('your study in Canada (5)'); }
    if (cdnY >= 1) { ad += 10; adl.push('your work in Canada (10)'); }
    if (p.spouse === 'accompanying' && p.sp && p.sp.cdnWork && p.sp.cdnWork.years >= 1) { ad += 5; adl.push('partner\'s work in Canada (5)'); }
    if (offerOK) { ad += 5; adl.push('job offer (5)'); }
    if (p.sibling) { ad += 5; adl.push('relative in Canada (5)'); }
    const parts = [['Language', lang, 28], ['Education', FSW_EDU[p.edu] || 0, 25], ['Work experience', exp, 15], ['Age', ageP, 12], ['Arranged employment', offerOK ? 10 : 0, 10], ['Adaptability', Math.min(10, ad), 10]];
    return {total: parts.reduce((t, x) => t + x[1], 0), parts, adl, yrs};
  }
  function eligibility(p, cats) {
    const on = p.asOf || TODAY; const l1 = (p.lang1 && p.lang1.clb) || [0, 0, 0, 0]; const mn = Math.min(...l1);
    const teer = teerOf(p.noc); const out = {programs: [], cats: []};
    // months of Canadian skilled work in the last 3 years
    let cdnMo3 = 0;
    if (p.cdnWork && p.cdnWork.start) {
      const lim = C.iso(C.addYears(on, -3)); const s = p.cdnWork.start > lim ? p.cdnWork.start : lim;
      const e = p.cdnWork.end && D(p.cdnWork.end) < D(on) ? p.cdnWork.end : on;
      cdnMo3 = Math.max(0, (D(e) - D(s)) / 864e5 / 30.44 * Math.min(30, p.cdnWork.hours || 30) / 30);
    }
    // CEC
    const cecLang = teer == null ? null : teer <= 1 ? 7 : 5;
    const cecWork = cdnMo3 >= 12;
    const cecLangOK = cecLang == null ? mn >= 7 ? true : mn >= 5 ? null : false : mn >= cecLang;
    out.programs.push({id: 'CEC', name: 'Canadian Experience Class', ok: cecWork && cecLangOK === true ? true : (!cecWork || cecLangOK === false) ? false : null,
      why: [`${cecWork ? '✓' : '✗'} At least 12 months of skilled work in Canada in the last 3 years (you: about ${Math.floor(cdnMo3)} months)`,
        cecLang == null ? `${mn >= 7 ? '✓' : mn >= 5 ? '?' : '✗'} Language: CLB 7 for TEER 0 or 1 jobs, CLB 5 for TEER 2 or 3 (you: lowest CLB ${mn}; add your NOC to check)` : `${cecLangOK ? '✓' : '✗'} Language: CLB ${cecLang} in all four for a TEER ${teer} job (you: lowest CLB ${mn})`,
        'Work while you were a full-time student, and self-employment, do not count.']});
    // FSW
    const fp = fswPoints(p, on); const fswWork = (p.frnYears || 0) + C.workYears(p.cdnWork, on) >= 1;
    const fswOK = mn >= 7 && fswWork && fp.total >= 67 && p.edu !== 'none';
    out.programs.push({id: 'FSW', name: 'Federal Skilled Worker', ok: fswOK ? true : false, points: fp,
      why: [`${fswWork ? '✓' : '✗'} At least 1 year of continuous full-time skilled work (TEER 0 to 3) in one occupation in the last 10 years`,
        `${mn >= 7 ? '✓' : '✗'} CLB 7 or higher in all four abilities (you: lowest CLB ${mn})`,
        `${p.edu !== 'none' ? '✓' : '✗'} Secondary or post-secondary education (foreign credentials need an Educational Credential Assessment)`,
        `${fp.total >= 67 ? '✓' : '✗'} At least 67 of 100 selection points (you: ${fp.total})`,
        'Proof of funds is needed unless you can work in Canada now and have a valid job offer. Amounts change every year: check canada.ca.']});
    // FST
    const tradeNoc = fstNoc(p.noc); const fstLang = l1[0] >= 5 && l1[3] >= 5 && l1[1] >= 4 && l1[2] >= 4;
    const tradeMo = (p.moCdn || 0) + (p.moAbr || 0);
    out.programs.push({id: 'FST', name: 'Federal Skilled Trades', ok: tradeNoc && fstLang && (p.hasOffer || p.coq) ? (tradeMo >= 24 ? true : null) : false,
      why: [`${tradeNoc ? '✓' : '✗'} A skilled trade occupation (NOC major groups 72, 73, 82, 83, 92, 93, minor group 6320, or chefs)`,
        `${tradeMo >= 24 ? '✓' : '?'} At least 2 years of full-time trade work in the last 5 years (we only asked about the last 3)`,
        `${fstLang ? '✓' : '✗'} CLB 5 speaking and listening, CLB 4 reading and writing`,
        `${p.hasOffer || p.coq ? '✓' : '✗'} A full-time job offer of at least 1 year, or a Canadian certificate of qualification in your trade`]});
    const anyProgram = out.programs.some(x => x.ok !== false);
    // categories
    for (const c of cats.categories) {
      let ok, why;
      if (c.id === 'French') {
        const fr = [p.lang1, p.lang2].find(l => l && l.lang === 'fr');
        ok = !!fr && Math.min(...fr.clb) >= 7; why = fr ? `Your lowest French level is NCLC ${Math.min(...fr.clb)} (need 7 in all four).` : 'No French test entered.';
      } else if (c.id === 'Military') { ok = null; why = 'Needs an offer from the Canadian Forces Recruiting Group. Not checked here.'; }
      else {
        const inList = c.nocs.some(n => n.code === p.noc);
        const mo = c.canada_only ? (p.moCdn || 0) : (p.moCdn || 0) + (p.moAbr || 0);
        ok = inList && mo >= 12;
        why = !p.noc ? 'Add your NOC code to check.' : !inList ? `${p.noc} is not on this category's list.` : `${p.noc} is on the list. ${mo >= 12 ? '✓' : '✗'} ${n0(mo)} of 12 months needed${c.canada_only ? ' (Canadian work only)' : ''} in the last 3 years.`;
      }
      out.cats.push({id: c.id, name: c.name, ok: ok && !anyProgram ? false : ok, why: ok && !anyProgram ? why + ' But you also need to qualify for CEC, FSW or FST.' : why, rule: c.rule});
    }
    return out;
  }

  // ---------- results ----------
  function render(p, ctx) {
    const s = C.score(p, p.asOf);
    store.set('profile', p);
    store.set('score', {total: s.total, on: s.on});
    const el = eligibility(p, ctx.cats);
    store.set('cats', el.cats.filter(c => c.ok).map(c => c.id).concat(el.programs.filter(x => x.ok && x.id === 'CEC').map(() => 'CEC')));
    // CLB hints
    for (const pfx of ['l1', 'l2', 'sp']) {
      const l = pfx === 'l1' ? p.lang1 : pfx === 'l2' ? p.lang2 : p.sp.lang;
      [0, 1, 2, 3].forEach(i => { const h = document.getElementById(`${pfx}-clb-${i}`); if (h) h.textContent = l ? `${l.lang === 'fr' ? 'NCLC' : 'CLB'} ${l.clb[i]}` : ''; });
    }
    const nn = ctx.nocName(p.noc); $('#noc-name').innerHTML = p.noc ? (nn ? `<b>${esc(nn)}</b>, TEER ${teerOf(p.noc)}. ${p.highWage ? `High-wage list: ${esc(ctx.hw.levels[String(p.highWage)])} (+${p.highWage} with 12 months of Canadian work).` : ctx.hwLevel(p.noc) ? `On the high-wage list (${esc(ctx.hw.levels[String(ctx.hwLevel(p.noc))])}); points start after 12 months of Canadian work in it.` : 'Not on the high-wage list.'}` : `Code ${esc(p.noc)}: not in our lists. Categories and high-wage points won't apply unless it is listed.`) : 'Type a 5-digit NOC 2021 code, or start typing to pick from the category and high-wage lists.';
    $('#offer-more').hidden = !p.hasOffer;
    $('#offer-hw').textContent = p.hasOffer ? (p.offerLevel ? `High-wage job offer: +${C.OFFER_PTS[p.offerLevel]} (used if higher than your Canadian work points).` : 'Not on the high-wage list: no CRS points for this offer (it can still help with FSW and FST).') : '';
    $('#sp-box').hidden = p.spouse !== 'accompanying';
    const tab = ctx.tab;
    let body = '';
    const empty = !p.dob || !p.lang1;
    if (tab === 'score') {
      body = (empty ? `<div class="note">Add ${!p.dob ? 'your date of birth' : ''}${!p.dob && !p.lang1 ? ' and ' : ''}${!p.lang1 ? 'your language test scores' : ''} to get a real score. The total below counts only what you've entered so far.</div>` : '') + `<div class="muted small">Your CRS score on ${esc(fmtDate(s.on, 'y'))}</div><div class="score-big num">${s.total}</div>
        ${s.notes.map(n => `<div class="note">${esc(n)}</div>`).join('')}
        <div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0" style="margin-top:12px"><table><tbody>${s.sections.map(sec => `<tr><th colspan="2">${esc(sec.label)}</th><th class="r num">${sec.pts} / ${sec.max}</th></tr>` + sec.lines.map(l => `<tr><td colspan="2" class="small">${esc(l.label)}</td><td class="r num small">${l.pts} / ${l.max}</td></tr>`).join('')).join('')}</tbody></table></div>
        <p class="small muted">Checked against IRCC's points grid in force since Nov 3, 2026. Confirm with IRCC's own tool before you act on it.</p>`;
    } else if (tab === 'future') {
      const tl = C.timeline(p, p.asOf, 4);
      body = `<p>Your score changes on these dates if nothing else changes:</p><div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Date</th><th class="r">Score</th><th class="r">Change</th><th>Why</th></tr></thead><tbody>${tl.map(r => `<tr><td>${esc(fmtDate(r.date, 'y'))}</td><td class="r num"><b>${r.total}</b></td><td class="r num">${r.change ? (r.change > 0 ? '+' : '') + r.change : ''}</td><td class="small">${esc(r.why)}</td></tr>`).join('')}</tbody></table></div>
        ${tl.length > 1 ? lineChart([{color: 'var(--you)', points: tl.map(r => ({x: r.date, y: r.total}))}], {h: 200, label: 'Your score over time'}) : ''}
        <p class="small muted">Based on your birthday, your Canadian work continuing at the same hours${p.lang1 && p.lang1.testDate ? ', and your language test expiring after 2 years' : ''}.</p>`;
    } else if (tab === 'raise') {
      const w = C.whatIf(p, p.asOf);
      body = w.length ? `<p>Single changes, ranked by points gained:</p><div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Change</th><th class="r">Gain</th><th class="r">New score</th></tr></thead><tbody>${w.map(x => `<tr><td>${esc(x.label)}<div class="hint">${esc(x.how)}</div></td><td class="r num"><b>+${x.gain}</b></td><td class="r num">${x.total}</td></tr>`).join('')}</tbody></table></div>` : '<p>No single change in our list raises your score.</p>';
    } else if (tab === 'elig') {
      const mark = ok => ok === true ? '<span class="ok">✓</span>' : ok === false ? '<span class="bad">✗</span>' : '<span style="color:var(--forecast)">?</span>';
      body = `<h3 style="margin-top:0">Programs</h3>${el.programs.map(x => `<div class="elig"><div class="mark">${mark(x.ok)}</div><div><b>${esc(x.name)}</b>${x.points ? ` <span class="muted small">${x.points.total} of 100 selection points</span>` : ''}<ul class="small" style="margin:4px 0 0;padding-left:18px">${x.why.map(w => `<li>${esc(w)}</li>`).join('')}</ul>${x.points ? `<div class="small muted">${x.points.parts.map(q => `${q[0]} ${q[1]}/${q[2]}`).join('; ')}</div>` : ''}</div></div>`).join('')}
        <h3>Categories (2026)</h3>${el.cats.map(c => `<div class="elig"><div class="mark">${mark(c.ok)}</div><div><b>${esc(c.name)}</b><div class="small">${esc(c.why)}</div><div class="hint">${esc(c.rule)}</div></div></div>`).join('')}
        <p class="small muted">An estimate using the site's configured 2026 rules, not a legal assessment. Rules and round instructions can change; verify eligibility with <a href="https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/rounds-invitations/category-based-selection.html" rel="noopener" target="_blank">IRCC's current category rules</a>.</p>`;
    } else if (tab === 'chances') {
      const fc = ctx.fc; const mine = ['CEC'].filter(() => el.programs.find(x => x.id === 'CEC').ok !== false).concat(el.cats.filter(c => c.ok).map(c => c.id));
      if (p.pnp) mine.unshift('PNP');
      const show = [...new Set(mine)].filter(t => fc.types[t] && fc.types[t].next && fc.types[t].next.rows && fc.types[t].next.rows.length);
      body = show.length ? `<p>Model estimates for round types you may be eligible for. These are not verified invitation probabilities; eligibility, round sizes, timing and tie-breaking remain uncertain.</p>` + show.map(t => {
        const x = fc.types[t], rows = x.next.rows; const pr = rows.some(r => r.p_size != null) ? pInvitedRound(s.total, rows) : pInvited(s.total, rows.reduce((a, b) => Math.abs(Math.log(b.size / (x.next.typical_size || 3000))) < Math.abs(Math.log(a.size / (x.next.typical_size || 3000))) ? b : a));
        const typ = x.next.typical_size || 3000; const top = rows.some(r => r.p_size != null) ? rows.reduce((a, b) => (b.p_size || 0) > (a.p_size || 0) ? b : a, rows[0]) : rows.reduce((a, b) => Math.abs(Math.log(b.size / typ)) < Math.abs(Math.log(a.size / typ)) ? b : a);
        return `<div class="panel" style="margin:10px 0"><b>${esc(x.name)}</b> <span class="conf ${esc(x.confidence)}">${esc(window.DS.confLabel(x.confidence))}</span>
          <div class="grid2" style="margin-top:8px"><div><div class="muted small">If a round runs</div><div class="chance num">${pct(pr)}</div></div><div><div class="muted small">Round next draw week</div><div class="chance num">${pct(x.p_next_draw_week)}</div></div></div>
          <div class="ruler">${ruler(top, s.total)}</div><a class="small" href="forecasts.html?type=${t}">All sizes and the size explorer</a></div>`;
      }).join('') + `<p class="small muted">"If a round runs" averages over IRCC's likely round sizes. It treats the forecast range as a bell curve: a simplification. A tie at the cutoff is broken by profile date, which this doesn't model.</p>`
        : '<p>Fill in your occupation and work months to see your categories, or your Canadian work for CEC.</p>';
      body += `<p><a href="pool.html">See your place in the whole pool</a></p>`;
    }
    $('#res-body').innerHTML = body;
  }

  const TEER_TXT = ['Management jobs', 'Usually needs a university degree', 'Usually needs a college diploma or apprenticeship of 2+ years, or is a supervisor job',
    'Usually needs a college diploma or apprenticeship under 2 years, or 6+ months of on-the-job training', 'Usually needs high school or several weeks of training', 'Usually needs short-term training only'];
  function nocSearch(q, noc, cats, hw) {
    q = (q || '').toLowerCase().trim();
    if (q.length < 2) return [];
    if (/^\d{2,5}$/.test(q)) return noc.nocs.filter(n => n.code.startsWith(q)).slice(0, 8);
    const words = q.split(/[^a-z0-9]+/).filter(w => w.length > 1);
    const score = new Map();
    for (const [k, codes] of Object.entries(noc.syn || {})) {
      const key = k.trim();
      if ((' ' + q + ' ').includes(' ' + key + ' ') || q === key) codes.forEach((c, i) => score.set(c, (score.get(c) || 0) + 20 - i));
    }
    for (const n of noc.nocs) {
      const t = n.title.toLowerCase(); let sc = score.get(n.code) || 0;
      if (t.includes(q)) sc += 12;
      for (const w of words) {
        const stem = w.length > 4 ? w.replace(/(ers|ists|ians|ing|er|ist|ian|s)$/, '') : w;
        if (new RegExp('\\b' + stem.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).test(t)) sc += 4;
      }
      if (sc > 0) score.set(n.code, sc);
    }
    return [...score.entries()].sort((a, b) => b[1] - a[1]).map(([c]) => noc.nocs.find(n => n.code === c)).filter(Boolean).slice(0, 8);
  }
  function nocResults(list, cats, hw) {
    if (!list.length) return '<p class="small muted" style="margin:6px 0 0">No match in our list. Try a broader word, or search ESDC\'s NOC site.</p>';
    return `<ul class="noc-list">${list.map(n => {
      const inCats = cats.categories.filter(c => c.nocs.some(x => x.code === n.code)).map(c => c.name);
      const h = hw.nocs.find(x => x.code === n.code);
      const ee = n.teer <= 3;
      return `<li><div><b class="num">${n.code}</b> ${esc(n.title)}</div>
        <div class="small"><span class="pill">TEER ${n.teer}</span> ${esc(TEER_TXT[n.teer])}</div>
        <div class="small">${ee ? '<span class="ok">Counts for Express Entry (TEER 0 to 3)</span>' : '<span class="bad">Not skilled work for Express Entry (TEER 4 or 5)</span>'}${inCats.length ? `; categories: ${esc(inCats.join(', '))}` : ''}${h ? `; high-wage list (${esc(hw.levels[String(h.level)])})` : ''}</div>
        <button type="button" class="btn quiet small-btn" data-usenoc="${n.code}">Use ${n.code}</button></li>`;
    }).join('')}</ul>`;
  }
  P.calculator = async function () {
    const [hw, cats, fc, noc] = await Promise.all([data('highwage_2026'), data('categories_2026'), data('forecasts'), data('noc_2021')]);
    const main = $('#main');
    const tabs = [['score', 'Score'], ['future', 'Future'], ['raise', 'Raise it'], ['elig', 'Eligibility'], ['chances', 'Your chances']];
    const requestedTab = new URLSearchParams(location.search).get('tab');
    const initialTab = tabs.some(([key]) => key === requestedTab) ? requestedTab : 'score';
    main.innerHTML = `<div class="wrap"><h1>CRS score and eligibility</h1>
      <p class="lede">Uses IRCC's points grid as in force since Nov 3, 2026, including the new labour-market points. Answer what you can: the score updates as you type.</p>
      <p><a class="btn quiet" href="#calculator-results">View live results</a></p>
      <div class="split"><div>${form(hw, cats)}</div>
      <div class="sticky" id="calculator-results"><div class="panel"><h2 class="results-heading">Your results</h2><p class="small muted">These update as you change your answers. <a href="#calc">Back to your answers</a></p><div class="steps" id="calc-tabs" role="tablist" aria-label="Calculator results" aria-orientation="horizontal">${tabs.map(([k, v]) => `<button type="button" role="tab" id="calc-tab-${k}" aria-controls="calc-panel" data-tab="${k}" aria-selected="${k === initialTab}" tabindex="${k === initialTab ? 0 : -1}">${v}</button>`).join('')}</div><div id="calc-panel" role="tabpanel" tabindex="0" aria-labelledby="calc-tab-${initialTab}"><div id="res-body" aria-live="polite"></div></div></div>${adSlot('calculator')}</div></div></div>`;
    const ctx = {hw, cats, fc, tab: initialTab, nocName: c => { const z = noc.nocs.find(n => n.code === c); if (z) return z.title; for (const k of cats.categories) { const x = k.nocs.find(n => n.code === c); if (x) return x.name; } const y = hw.nocs.find(n => n.code === c); return y ? y.name : null; },
      hwLevel: c => { const y = hw.nocs.find(n => n.code === c); return y ? y.level : 0; }};
    const saved = store.get('profile', null);
    if (saved) fillForm(saved);
    const go = () => render(readForm(hw), ctx);
    const q = $('#nocq'), res = $('#noc-results');
    q.addEventListener('input', e => { e.stopPropagation(); res.innerHTML = q.value.trim().length < 2 ? '' : nocResults(nocSearch(q.value, noc, cats, hw), cats, hw); });
    res.addEventListener('click', e => {
      const b = e.target.closest('[data-usenoc]'); if (!b) return;
      $('#noc').value = b.dataset.usenoc; res.innerHTML = `<p class="small ok" style="margin:6px 0 0">Using ${esc(b.dataset.usenoc)}. Now add your months of work in it below.</p>`; q.value = ''; go();
    });
    $('#calc').addEventListener('input', go); $('#calc').addEventListener('change', go);
    $('#calc').addEventListener('input', () => window.DS && DS.count('calc'), {once: true});   // counted once per visit to the calculator
    $('#clear').addEventListener('click', () => { try { ['profile', 'score', 'cats', 'profile_date'].forEach(k => localStorage.removeItem('ds_' + k)); } catch (e) {} location.reload(); });
    wireTabs($('#calc-tabs'), 'data-tab', initialTab, key => { ctx.tab = key; go(); });
  };
})();
