// node scan.js out-dir/*.json : visible text not inside ⟦ ⟧
const fs = require('fs');
const ALLOW = /^(DrawSight|IRCC|CRS|Express|Entry|NOC|TEER|CLB|NCLC|CEC|PNP|STEM|FSW|FST|Telegram|Facebook|Instagram|Threads|Bluesky|YouTube|X|RSS|CAD|UTC|IELTS|CELPIP|TEF|TCF|PTE|ECA|LMIA|ITA|ITAs|vs|km|k|IRCC's|English|Pseudo)$/;
const found = {};
for (const f of process.argv.slice(2)) {
  for (const [el, kind, val] of JSON.parse(fs.readFileSync(f, 'utf8'))) {
    if (typeof val !== 'string' || /^(new-script|head)/.test(el)) continue;
    if (kind.startsWith('@') && !/^@(aria-label|title|alt|placeholder|aria-description|content)$/.test(kind)) continue;
    let h = val.replace(/<(script|style)[\s\S]*?<\/\1>/g, ' ').replace(/<span lang="en">[\s\S]*?<\/span>/g, ' ');
    const attrs = [...h.matchAll(/\s(?:aria-label|title|alt|placeholder)="([^"]*)"/g)].map(m => m[1]);
    const text = [h.replace(/<[^>]*>/g, ' '), ...attrs].join(' | ');
    let t = text, prev; do { prev = t; t = t.replace(/⟦[^⟦⟧]*⟧/g, ' '); } while (t !== prev);
    t = t.replace(/&[a-z#0-9]+;/g, ' ');
    for (const w of t.match(/[A-Za-z][A-Za-z']+/g) || []) if (!ALLOW.test(w)) {
      const ctx = text.slice(Math.max(0, text.indexOf(w) - 60), text.indexOf(w) + 60).replace(/\s+/g, ' ');
      const key = f.split('/').pop() + ' ' + el + ' ' + kind;
      (found[key] = found[key] || new Set()).add(w + '  ::  ' + ctx);
    }
  }
}
let n = 0; for (const [k, s] of Object.entries(found)) { console.log('== ' + k); for (const x of [...s].slice(0, 12)) console.log('   ' + x); n += s.size; }
console.log('TOTAL', n);
