const C = require(require('fs').existsSync(__dirname + '/../assets/crs.js') ? '../assets/crs.js' : '../site/assets/crs.js');
let fail = 0;
const eq = (name, got, want) => { const ok = got === want; if (!ok) fail++; console.log((ok ? 'ok  ' : 'FAIL') + ' ' + name + ': ' + got + (ok ? '' : ' (expected ' + want + ')')); };
// 1. Example A: single, born mid-1998, bachelor's, IELTS L8 R7 W7 S7, Canadian work since 2025-02-15, 3+ yrs foreign
const ielts = C.toCLB('ielts', [8.0, 7.0, 7.0, 7.0]);
eq('IELTS 8/7/7/7 -> CLB', ielts.join('/'), '9/9/9/9');
const exA = {spouse: 'none', dob: '1998-06-01', edu: 'bach', lang1: {lang: 'en', clb: ielts}, cdnWork: {start: '2025-02-15'}, frnYears: 3};
eq('Example A Dec 9 2026', C.score(exA, '2026-12-09').total, 482);
eq('Example A Feb 15 2027 (2 yrs Canadian)', C.score(exA, '2027-02-15').total, 507);
eq('Example A Feb 14 2027 (still 1 yr)', C.score(exA, '2027-02-14').total, 482);
// 2. IRCC-style: single 29, master's, CLB 9, 3 yrs foreign, no Canadian -> 469
eq('single 29 masters CLB9', C.score({spouse: 'none', age: 29, edu: 'mast', lang1: {lang: 'en', clb: [9, 9, 9, 9]}, frnYears: 3}).total, 469);
// 3. married 30, bachelor's, CLB 8, 1 yr Cdn, spouse bachelor's CLB 7 -> 376
eq('married 30', C.score({spouse: 'accompanying', age: 30, edu: 'bach', lang1: {lang: 'en', clb: [8, 8, 8, 8]}, cdnWork: {years: 1}, frnYears: 0,
  sp: {edu: 'bach', lang: {clb: [7, 7, 7, 7]}}}).total, 376);
// 4. LMI: single 1 yr Cdn + high-wage 70 -> work route 110; with job offer level 70 (100) -> max stays 110
const hw = {spouse: 'none', age: 29, edu: 'bach', lang1: {lang: 'en', clb: [9, 9, 9, 9]}, cdnWork: {years: 1}, frnYears: 0, highWage: 70, offerLevel: 70};
const s4 = C.score(hw); eq('LMI work 40+70 vs offer 100 -> 110', s4.sections[0].lines[4].pts, 110);
// 5. LMI: no Canadian work, offer at 2x -> 100; high-wage ignored without 12 months
const s5 = C.score({spouse: 'none', age: 29, edu: 'bach', lang1: {lang: 'en', clb: [9, 9, 9, 9]}, frnYears: 3, highWage: 70, offerLevel: 70});
eq('LMI offer only -> 100', s5.sections[0].lines[4].pts, 100);
// 6. LMI cap with spouse: 5 yrs (70) + 70 = 140
eq('LMI cap with spouse 140', C.score({spouse: 'accompanying', age: 29, edu: 'bach', lang1: {lang: 'en', clb: [9, 9, 9, 9]}, cdnWork: {years: 5}, highWage: 70, sp: {edu: 'sec'}}).sections[0].lines[4].pts, 140);
// 7. French bonus + second language: English CLB 9 first, French NCLC 7 second -> +50 and 3*4=12
const f = C.score({spouse: 'none', age: 29, edu: 'bach', lang1: {lang: 'en', clb: [9, 9, 9, 9]}, lang2: {lang: 'fr', clb: [7, 7, 7, 7]}, frnYears: 0});
eq('French bonus 50', f.sections.find(s => s.id === 'add').lines[1].pts, 50);
eq('second language 12', f.sections[0].lines[3].pts, 12);
// 8. French first, no English -> 25
eq('French only bonus 25', C.score({spouse: 'none', age: 29, edu: 'bach', lang1: {lang: 'fr', clb: [7, 7, 7, 7]}}).sections.find(s => s.id === 'add').lines[1].pts, 25);
// 9. second language cap 24 / 22
eq('second lang cap single 24', C.score({spouse: 'none', age: 29, edu: 'bach', lang1: {lang: 'en', clb: [9, 9, 9, 9]}, lang2: {lang: 'fr', clb: [10, 10, 10, 10]}}).sections[0].lines[3].pts, 24);
eq('second lang cap spouse 22', C.score({spouse: 'accompanying', age: 29, edu: 'bach', lang1: {lang: 'en', clb: [9, 9, 9, 9]}, lang2: {lang: 'fr', clb: [10, 10, 10, 10]}, sp: {}}).sections[0].lines[3].pts, 22);
// 10. certificate of qualification: CLB 7 all -> 50 (transferability total capped at 100)
eq('COQ CLB7 50', C.score({spouse: 'none', age: 29, edu: 'sec', lang1: {lang: 'en', clb: [7, 7, 7, 7]}, coq: true}).sections.find(s => s.id === 'trans').lines[2].pts, 50);
eq('COQ CLB5/6 25', C.score({spouse: 'none', age: 29, edu: 'sec', lang1: {lang: 'en', clb: [5, 6, 6, 6]}, coq: true}).sections.find(s => s.id === 'trans').lines[2].pts, 25);
// 11. test converters
eq('PTE 90/90/90/90', C.toCLB('pte', [90, 90, 90, 90]).join('/'), '10/10/10/10');
eq('PTE 71/69/79/76 -> 8', C.toCLB('pte', [71, 69, 79, 76]).join('/'), '8/8/8/8');
eq('TCF 523/524/14/14 -> 9', C.toCLB('tcf', [523, 524, 14, 14]).join('/'), '9/9/9/9');
eq('TEF ancien 280/233/349/349 -> 8', C.toCLB('tef', [280, 233, 349, 349]).join('/'), '8/8/8/8');
eq('CELPIP 9/10/8/12', C.toCLB('celpip', [9, 10, 8, 12]).join('/'), '9/10/8/12');
// 12. part-time Canadian work: 15 h/week for 2 calendar years = 1 year
eq('part-time 15h x 2y = 1', C.workYears({start: '2024-01-01', hours: 15}, '2026-01-02'), 1);
// 13. age points at 30 single
eq('age 30 single', C.score({spouse: 'none', age: 30, edu: 'none', lang1: {clb: [0, 0, 0, 0]}}).total, 105);
// 14. timeline for example A
console.log(JSON.stringify(C.timeline(exA, '2026-12-09', 3)));
console.log(JSON.stringify(C.whatIf(exA, '2026-12-09').slice(0, 8)));
// An incomplete profile has no first-language test yet.
for (const lang1 of [null, undefined]) {
  const suggestions = C.whatIf({spouse: 'none', edu: 'bach', lang1}, '2026-12-09');
  eq(`what-if without first language (${lang1})`, suggestions.some(x => x.label === 'Provincial nomination'), true);
  eq(`no retest suggested without a test (${lang1})`, suggestions.some(x => x.how === 'Retake the test'), false);
}
eq('what-if still suggests retesting when a test exists',
  C.whatIf({spouse: 'none', edu: 'bach', lang1: {lang: 'en', clb: [8, 8, 8, 8]}}, '2026-12-09')
    .some(x => x.how === 'Retake the test'), true);
// 15. Python reference: random profiles vs recon/crs.py (written to tests/py_ref.json)
const fs = require('fs');
if (fs.existsSync(__dirname + '/py_ref.json')) {
  const ref = JSON.parse(fs.readFileSync(__dirname + '/py_ref.json'));
  const E = ['sec', '1yr', '2yr', 'bach', 'two', 'mast', 'phd'];
  let bad = 0;
  for (const r of ref) {
    const p = {spouse: r.sp ? 'accompanying' : 'none', age: r.age, edu: E[r.edu], lang1: {lang: 'en', clb: r.clb}, cdnWork: {years: r.cdn}, frnYears: r.frn,
      sp: r.sp ? {edu: E[r.sp_edu], lang: {clb: r.sp_clb}, cdnWork: {years: r.sp_cdn}} : undefined, sibling: r.sib === 1, cdnEdu: r.cdn_edu === 30 ? '3yr' : r.cdn_edu === 15 ? '1yr' : null};
    if (C.score(p, '2026-12-09').total !== r.total) { bad++; if (bad < 5) console.log('mismatch', JSON.stringify(r), C.score(p).total); }
  }
  eq(`random profiles vs Python reference (${ref.length})`, bad, 0);
}
process.exit(fail ? 1 : 0);
