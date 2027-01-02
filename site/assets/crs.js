/* CRS calculator engine.
   Rules: IRCC "Comprehensive Ranking System (CRS) criteria" page, as in force from November 3, 2026
   (Labour Market Integration factor). Language charts: IRCC "Language test equivalency charts".
   Pure functions, no page code. Checked against worked profiles in tests/crs_test.js. */
(function (root) {
  'use strict';
  // Translated pages set window.DS_T (assets/i18n/<code>.js); in English and in Node it only fills in {placeholders}.
  const T = (s, v) => (typeof window !== 'undefined' && window.DS_T ? window.DS_T : (x, w) => w ? x.replace(/\{(\w+)\}/g, (m, k) => k in w ? w[k] : m) : x)(s, v);

  // ---------- Grid ----------
  // index = age in years; with spouse (m) / without (s)
  const AGE_S = {17: 0, 18: 99, 19: 105, 30: 105, 31: 99, 32: 94, 33: 88, 34: 83, 35: 77, 36: 72, 37: 66, 38: 61, 39: 55, 40: 50, 41: 39, 42: 28, 43: 17, 44: 6};
  const AGE_M = {17: 0, 18: 90, 19: 95, 30: 95, 31: 90, 32: 85, 33: 80, 34: 75, 35: 70, 36: 65, 37: 60, 38: 55, 39: 50, 40: 45, 41: 35, 42: 25, 43: 15, 44: 5};
  function agePoints(age, withSp) {
    if (age == null || isNaN(age)) return 0;
    if (age <= 17 || age >= 45) return 0;
    if (age >= 20 && age <= 29) return withSp ? 100 : 110;
    return (withSp ? AGE_M : AGE_S)[age];
  }

  // tr: 0 = no post-secondary, 1 = one credential of 1 year or longer, 2 = two or more (one 3+ years), master's, professional degree or PhD
  const EDU = [
    {id: 'none', label: 'Less than secondary school (high school)', s: 0, m: 0, sp: 0, tr: 0},
    {id: 'sec', label: 'Secondary diploma (high school graduation)', s: 30, m: 28, sp: 2, tr: 0},
    {id: '1yr', label: 'One-year program at a university, college, trade or technical school', s: 90, m: 84, sp: 6, tr: 1},
    {id: '2yr', label: 'Two-year program at a university, college, trade or technical school', s: 98, m: 91, sp: 7, tr: 1},
    {id: 'bach', label: "Bachelor's degree, or a program of three or more years", s: 120, m: 112, sp: 8, tr: 1},
    {id: 'two', label: 'Two or more certificates, diplomas or degrees (one must be three years or longer)', s: 128, m: 119, sp: 9, tr: 2},
    {id: 'mast', label: "Master's degree, or professional degree needed to practise a licensed profession", s: 135, m: 126, sp: 10, tr: 2},
    {id: 'phd', label: 'Doctoral degree (PhD)', s: 150, m: 140, sp: 10, tr: 2}
  ];
  const eduById = id => EDU.find(e => e.id === id) || EDU[0];

  function lang1PerAbility(clb, withSp) {
    if (clb >= 10) return withSp ? 32 : 34;
    if (clb === 9) return withSp ? 29 : 31;
    if (clb === 8) return withSp ? 22 : 23;
    if (clb === 7) return withSp ? 16 : 17;
    if (clb === 6) return withSp ? 8 : 9;
    if (clb >= 4) return 6;
    return 0;
  }
  function lang2PerAbility(clb) { return clb >= 9 ? 6 : clb >= 7 ? 3 : clb >= 5 ? 1 : 0; }
  function spLangPerAbility(clb) { return clb >= 9 ? 5 : clb >= 7 ? 3 : clb >= 5 ? 1 : 0; }

  const WORK_S = [0, 40, 53, 64, 72, 80], WORK_M = [0, 35, 46, 56, 63, 70];
  const SP_CDN = [0, 5, 7, 8, 9, 10];
  const HW_LEVELS = {70: '2 times the median wage or more', 40: '1.5 times the median wage or more', 20: '1.3 times the median wage or more'};
  const OFFER_PTS = {70: 100, 40: 70, 20: 50};   // job offer points by the occupation's high-wage level

  // ---------- Language tests -> CLB / NCLC ----------
  // order of abilities everywhere: [listening, reading, writing, speaking]
  const ABIL = ['Listening', 'Reading', 'Writing', 'Speaking'];
  // each table: rows of [level, minL, minR, minW, minS] (first row = highest level)
  const TESTS = {
    clb: {label: 'I already know my CLB levels', lang: 'en', direct: true},
    nclc: {label: 'I already know my NCLC levels (French)', lang: 'fr', direct: true},
    celpip: {label: 'CELPIP-General', lang: 'en', direct: true, step: 1, min: 0, max: 12},
    ielts: {label: 'IELTS General Training', lang: 'en', step: 0.5, min: 0, max: 9, rows: [
      [10, 8.5, 8.0, 7.5, 7.5], [9, 8.0, 7.0, 7.0, 7.0], [8, 7.5, 6.5, 6.5, 6.5], [7, 6.0, 6.0, 6.0, 6.0],
      [6, 5.5, 5.0, 5.5, 5.5], [5, 5.0, 4.0, 5.0, 5.0], [4, 4.5, 3.5, 4.0, 4.0]]},
    pte: {label: 'PTE Core', lang: 'en', step: 1, min: 10, max: 90, rows: [
      [10, 89, 88, 90, 89], [9, 82, 78, 88, 84], [8, 71, 69, 79, 76], [7, 60, 60, 69, 68],
      [6, 50, 51, 60, 59], [5, 39, 42, 51, 51], [4, 28, 33, 41, 42], [3, 18, 24, 32, 34]]},
    tef: {label: 'TEF Canada (enter the "Équivalence ancien score" column)', lang: 'fr', step: 1, min: 0, max: 450, rows: [
      [10, 316, 263, 393, 393], [9, 298, 248, 371, 371], [8, 280, 233, 349, 349], [7, 249, 207, 310, 310],
      [6, 217, 181, 271, 271], [5, 181, 151, 226, 226], [4, 145, 121, 181, 181]]},
    tcf: {label: 'TCF Canada', lang: 'fr', step: 1, min: 0, max: 699, rows: [
      [10, 549, 549, 16, 16], [9, 523, 524, 14, 14], [8, 503, 499, 12, 12], [7, 458, 453, 10, 10],
      [6, 398, 406, 7, 7], [5, 369, 375, 6, 6], [4, 331, 342, 4, 4]]}
  };
  function toCLB(testId, scores) {
    const t = TESTS[testId];
    if (!t || !scores) return [0, 0, 0, 0];
    return scores.map((v, i) => {
      v = Number(v);
      if (!isFinite(v)) return 0;
      if (t.direct) return Math.max(0, Math.min(12, Math.floor(v)));
      for (const r of t.rows) if (v >= r[1 + i]) return r[0];
      return 0;
    });
  }

  // ---------- Dates ----------
  const D = s => (s instanceof Date ? new Date(s.getTime()) : new Date(String(s).slice(0, 10) + 'T12:00:00Z'));
  const iso = d => d.toISOString().slice(0, 10);
  function addYears(d, n) { const x = D(d); x.setUTCFullYear(x.getUTCFullYear() + n); return x; }
  function fullYears(from, to) {   // calendar anniversaries
    const a = D(from), b = D(to);
    let y = b.getUTCFullYear() - a.getUTCFullYear();
    if (b.getUTCMonth() < a.getUTCMonth() || (b.getUTCMonth() === a.getUTCMonth() && b.getUTCDate() < a.getUTCDate())) y--;
    return Math.max(0, y);
  }
  function ageOn(dob, on) { return dob ? fullYears(dob, on) : null; }
  // Canadian experience in full years on a date. 1 year = 1,560 hours (30 h/week); hours above 30 a week don't count extra.
  function workYears(w, on) {
    if (!w) return 0;
    if (w.years != null && !w.start) return Math.max(0, Math.floor(w.years));
    if (!w.start) return 0;
    const end = w.end && D(w.end) < D(on) ? w.end : on;
    if (D(end) <= D(w.start)) return 0;
    const h = Math.min(30, Number(w.hours || 30));
    if (h >= 30) return fullYears(w.start, end);
    const weeks = (D(end) - D(w.start)) / 864e5 / 7;
    return Math.floor(weeks * h / 1560 + 1e-9);
  }

  // ---------- Score ----------
  function score(p, on) {
    on = on || p.asOf || iso(new Date());
    const withSp = p.spouse === 'accompanying';
    const age = p.dob ? ageOn(p.dob, on) : (p.age != null ? Number(p.age) : null);
    const edu = eduById(p.edu);
    const l1 = (p.lang1 && p.lang1.clb) || [0, 0, 0, 0];
    const l2 = p.lang2 && p.lang2.clb ? p.lang2.clb : null;
    const cdn = workYears(p.cdnWork, on);
    const frn = Math.max(0, Math.floor(Number(p.frnYears || 0)));
    const out = {on, age, cdnYears: cdn, withSpouse: withSp, sections: [], notes: []};

    // A. Core
    const aAge = agePoints(age, withSp);
    const aEdu = withSp ? edu.m : edu.s;
    const aL1 = l1.reduce((t, c) => t + lang1PerAbility(c, withSp), 0);
    const aL2 = l2 ? Math.min(withSp ? 22 : 24, l2.reduce((t, c) => t + lang2PerAbility(c), 0)) : 0;
    const wl = (withSp ? WORK_M : WORK_S)[Math.min(5, cdn)];
    let hw = 0;
    if (p.highWage && cdn >= 1) hw = [70, 40, 20].includes(Number(p.highWage)) ? Number(p.highWage) : 0;
    if (p.highWage && cdn < 1) out.notes.push('High-wage points need at least 12 months of Canadian work in the eligible occupation.');
    const routeWork = wl + hw;
    const routeOffer = OFFER_PTS[Number(p.offerLevel)] || 0;
    const lmi = Math.min(withSp ? 140 : 150, Math.max(routeWork, routeOffer));
    const coreLines = [
      {k: 'age', label: age == null ? T('Age') : T('Age ({age})', {age}), pts: aAge, max: withSp ? 100 : 110},
      {k: 'edu', label: T('Education'), pts: aEdu, max: withSp ? 140 : 150},
      {k: 'lang1', label: T('First official language'), pts: aL1, max: withSp ? 128 : 136},
      {k: 'lang2', label: T('Second official language'), pts: aL2, max: withSp ? 22 : 24},
      {k: 'lmi', label: routeOffer > routeWork ? T('Labour market integration (job offer)') :
        hw ? T('Labour market integration ({years} yr Canadian work + high-wage)', {years: cdn}) : T('Labour market integration ({years} yr Canadian work)', {years: cdn}), pts: lmi, max: withSp ? 140 : 150,
        detail: {workLength: wl, highWage: hw, jobOffer: routeOffer, used: routeOffer > routeWork ? 'offer' : 'work'}}
    ];
    out.sections.push({id: 'core', label: T('Core: you'), lines: coreLines, pts: coreLines.reduce((t, l) => t + l.pts, 0), max: withSp ? 530 : 570});

    // B. Spouse
    if (withSp) {
      const s = p.sp || {};
      const se = eduById(s.edu).sp;
      const sl = ((s.lang && s.lang.clb) || [0, 0, 0, 0]).reduce((t, c) => t + spLangPerAbility(c), 0);
      const sc = SP_CDN[Math.min(5, workYears(s.cdnWork, on))];
      const lines = [
        {k: 'sp_edu', label: T("Partner's education"), pts: se, max: 10},
        {k: 'sp_lang', label: T("Partner's first official language"), pts: Math.min(20, sl), max: 20},
        {k: 'sp_cdn', label: T("Partner's Canadian work"), pts: sc, max: 10}];
      out.sections.push({id: 'spouse', label: T('Your partner'), lines, pts: lines.reduce((t, l) => t + l.pts, 0), max: 40});
    }

    // C. Skill transferability (uses first official language and years of Canadian work)
    const mn = Math.min(...l1);
    const hi9 = mn >= 9, mid7 = mn >= 7 && !hi9;
    const t1 = edu.tr;
    const eA = t1 === 2 ? (hi9 ? 50 : mid7 ? 25 : 0) : t1 === 1 ? (hi9 ? 25 : mid7 ? 13 : 0) : 0;
    const eB = t1 === 2 ? (cdn >= 2 ? 50 : cdn === 1 ? 25 : 0) : t1 === 1 ? (cdn >= 2 ? 25 : cdn === 1 ? 13 : 0) : 0;
    const fA = frn >= 3 ? (hi9 ? 50 : mid7 ? 25 : 0) : frn >= 1 ? (hi9 ? 25 : mid7 ? 13 : 0) : 0;
    const fB = frn >= 3 ? (cdn >= 2 ? 50 : cdn === 1 ? 25 : 0) : frn >= 1 ? (cdn >= 2 ? 25 : cdn === 1 ? 13 : 0) : 0;
    const cq = p.coq ? (mn >= 7 ? 50 : mn >= 5 ? 25 : 0) : 0;
    const eduSub = Math.min(50, eA + eB), frnSub = Math.min(50, fA + fB), cqSub = Math.min(50, cq);
    const trTot = Math.min(100, eduSub + frnSub + cqSub);
    out.sections.push({id: 'trans', label: T('Skill transferability'), pts: trTot, max: 100, lines: [
      {k: 'tr_edu', label: T('Education with language and Canadian work'), pts: eduSub, max: 50, detail: {language: eA, canadian: eB}},
      {k: 'tr_frn', label: T('Foreign work ({years} yr) with language and Canadian work', {years: frn >= 3 ? '3+' : frn}), pts: frnSub, max: 50, detail: {language: fA, canadian: fB}},
      {k: 'tr_coq', label: T('Trade certificate of qualification'), pts: cqSub, max: 50}]});

    // D. Additional
    const langs = [p.lang1, p.lang2].filter(x => x && x.clb);
    const fr = langs.find(x => x.lang === 'fr'), en = langs.find(x => x.lang === 'en');
    let frPts = 0;
    if (fr && Math.min(...fr.clb) >= 7) frPts = en && Math.min(...en.clb) >= 5 ? 50 : 25;
    const cdnEdu = p.cdnEdu === '3yr' ? 30 : p.cdnEdu === '1yr' ? 15 : 0;
    const add = [
      {k: 'pnp', label: T('Provincial or territorial nomination'), pts: p.pnp ? 600 : 0, max: 600},
      {k: 'french', label: T('French-language skills'), pts: frPts, max: 50},
      {k: 'cdnedu', label: T('Post-secondary education in Canada'), pts: cdnEdu, max: 30},
      {k: 'sib', label: T('Brother or sister in Canada'), pts: p.sibling ? 15 : 0, max: 15}];
    out.sections.push({id: 'add', label: T('Additional points'), lines: add, pts: Math.min(600, add.reduce((t, l) => t + l.pts, 0)), max: 600});

    out.total = out.sections.reduce((t, s) => t + s.pts, 0);
    if (p.lang1 && p.lang1.testDate && D(addYears(p.lang1.testDate, 2)) <= D(on))
      out.notes.push('Your first language test is more than 2 years old on this date. IRCC needs results under 2 years old.');
    if (age != null && age >= 45) out.notes.push('No age points from 45 on.');
    return out;
  }

  // ---------- Future: every date the score changes ----------
  function timeline(p, from, years) {
    from = from || p.asOf || iso(new Date());
    const end = addYears(from, years || 4);
    const dates = new Set();
    if (p.dob) for (let y = 0; y <= (years || 4) + 1; y++) {
      const b = addYears(p.dob, fullYears(p.dob, from) + y);
      if (b > D(from) && b <= end) dates.add(iso(b));
    }
    const w = p.cdnWork;
    if (w && w.start) {
      const h = Math.min(30, Number(w.hours || 30));
      for (let n = 1; n <= 6; n++) {
        const d = h >= 30 ? addYears(w.start, n) : new Date(D(w.start).getTime() + Math.ceil(n * 1560 / h * 7) * 864e5);
        if (d > D(from) && d <= end && (!w.end || d <= D(w.end))) dates.add(iso(d));
      }
    }
    for (const l of [p.lang1, p.lang2]) if (l && l.testDate) {
      const d = addYears(l.testDate, 2); if (d > D(from) && d <= end) dates.add(iso(d));
    }
    const base = score(p, from);
    const rows = [{date: from, total: base.total, change: 0, why: T('Today')}];
    let prev = base;
    for (const d of [...dates].sort()) {
      const s = score(p, d);
      const why = [];
      if (s.age !== prev.age) why.push(T('turn {age}', {age: s.age}));
      if (s.cdnYears !== prev.cdnYears) why.push(s.cdnYears > 1 ? T('{years} years of Canadian work', {years: s.cdnYears}) : T('{years} year of Canadian work', {years: s.cdnYears}));
      if (s.notes.some(n => n.includes('2 years old')) && !prev.notes.some(n => n.includes('2 years old'))) why.push(T('language test expires'));
      if (s.total !== prev.total || why.length) rows.push({date: d, total: s.total, change: s.total - prev.total, why: why.join(', ')});
      prev = s;
    }
    return rows;
  }

  // ---------- What-if planner: single changes ranked by points gained ----------
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function whatIf(p, on, opts) {
    on = on || p.asOf || iso(new Date());
    opts = opts || {};
    const base = score(p, on).total, out = [];
    const tryIt = (label, f, how) => {
      const q = clone(p); if (f(q) === false) return;
      const s = score(q, on).total;
      if (s > base) out.push({label, gain: s - base, total: s, how: how ? T(how) : ''});
    };
    const l1 = (p.lang1 && p.lang1.clb) || [0, 0, 0, 0];
    if (p.lang1 && p.lang1.clb) {
      l1.forEach((c, i) => {
        if (c < 10) tryIt(T('{ability} one level higher (CLB {from} to {to})', {ability: T(ABIL[i]), from: c, to: c + 1}), q => { q.lang1.clb[i] = c + 1; }, 'Retake the test');
      });
      if (Math.min(...l1) < 9) tryIt(T('CLB 9 in all four abilities'), q => { q.lang1.clb = q.lang1.clb.map(c => Math.max(c, 9)); }, 'Retake the test');
      if (Math.min(...l1) < 10) tryIt(T('CLB 10 in all four abilities'), q => { q.lang1.clb = q.lang1.clb.map(c => Math.max(c, 10)); }, 'Retake the test');
    }
    const hasFr = [p.lang1, p.lang2].some(x => x && x.lang === 'fr' && Math.min(...x.clb) >= 7);
    if (!hasFr) {
      tryIt(T('French at NCLC 7 in all four abilities'), q => { q.lang2 = {lang: 'fr', clb: [7, 7, 7, 7]}; }, 'TEF Canada or TCF Canada');
      tryIt(T('French at NCLC 9 in all four abilities'), q => { q.lang2 = {lang: 'fr', clb: [9, 9, 9, 9]}; }, 'TEF Canada or TCF Canada');
      tryIt(T('French at NCLC 5 in all four abilities'), q => { q.lang2 = {lang: 'fr', clb: [5, 5, 5, 5]}; }, 'TEF Canada or TCF Canada');
    }
    const cdn = workYears(p.cdnWork, on);
    if (cdn < 5) tryIt(T('One more year of Canadian work'), q => { q.cdnWork = {years: cdn + 1}; }, 'Keep working in a skilled job');
    const ei = EDU.findIndex(e => e.id === p.edu);
    for (const id of ['two', 'mast', 'phd']) {
      const j = EDU.findIndex(e => e.id === id);
      if (j > ei) { tryIt(T('Add a credential: {credential}', {credential: T(EDU[j].label) === EDU[j].label ? EDU[j].label.split(',')[0].toLowerCase() : T(EDU[j].label).split(/[,，、]/)[0]}), q => { q.edu = id; }, 'Get it assessed (ECA) if from outside Canada'); break; }
    }
    if (p.cdnEdu !== '3yr') tryIt(p.cdnEdu === '1yr' ? T('Canadian credential of 3+ years') : T('Canadian credential of 1 to 2 years'),
      q => { q.cdnEdu = p.cdnEdu === '1yr' ? '3yr' : '1yr'; }, 'Study in Canada');
    if (!p.offerLevel) for (const lv of [20, 40, 70]) tryIt(T('Job offer in a high-wage occupation ({level})', {level: T(HW_LEVELS[lv])}),
      q => { q.offerLevel = lv; }, 'Only occupations on IRCC\'s high-wage list count');
    if (p.spouse === 'accompanying') {
      const s = p.sp || {};
      const sl = (s.lang && s.lang.clb) || [0, 0, 0, 0];
      if (Math.min(...sl) < 9) tryIt(T('Partner reaches CLB 9 in all four'), q => { q.sp = q.sp || {}; q.sp.lang = {lang: 'en', clb: [9, 9, 9, 9]}; }, 'Partner takes or retakes a test');
      tryIt(T('Apply as a single applicant (partner not coming)'), q => { q.spouse = 'none'; },
        'Only if true: points are counted without a partner when your partner is a Canadian citizen or PR, or is not coming with you');
    }
    if (!p.pnp) tryIt(T('Provincial nomination'), q => { q.pnp = true; }, 'Apply to a province\'s Express Entry stream');
    return out.sort((a, b) => b.gain - a.gain);
  }

  const api = {EDU, TESTS, ABIL, HW_LEVELS, OFFER_PTS, toCLB, score, timeline, whatIf, workYears, ageOn, agePoints, iso, addYears};
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.CRS = api;
})(typeof window !== 'undefined' ? window : globalThis);
