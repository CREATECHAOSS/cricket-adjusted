/* The Grid's days: data/grid/days.json, one grid for each day, 400 kept ready.

     node scripts/grid_days.js [YYYY-MM-DD]     # after grid.py; the day to count from is today, or the one given

   A day once written stays, so everyone has the same grid and nobody's changes under him. Only if a correction to who is who leaves a day that hasn't begun
   without enough answers is that day drawn again. keys: the facts used; grids: three rows and three columns, by place in keys.
   quiet: for each day, Mystery Cricketer's answer as a number (mark in grid-core.js), so this page doesn't name him among the men who would have fitted. */
const fs = require('fs'), path = require('path'), C = require('../assets/grid-core.js');
const at = (f) => path.join(__dirname, '../data/grid', f), AHEAD = 400, DAY = 86400000, REST = 2;
const w = C.open(JSON.parse(fs.readFileSync(at('men.json'), 'utf8')));
const old = fs.existsSync(at('days.json')) ? JSON.parse(fs.readFileSync(at('days.json'), 'utf8')) : {first: '2026-12-30', keys: [], grids: []};
const from = process.argv[2] || [w.through, old.first, new Date().toISOString().slice(0, 10)].sort().pop(), now = Math.max(0, Math.round((Date.parse(from) - Date.parse(old.first)) / DAY));
const days = old.grids.map((g) => g.map((i) => old.keys[i])), fixed = [];
const make = (n) => {
  const name = new Date(Date.parse(old.first) + n * DAY).toISOString().slice(0, 10), rand = C.dice(`grid ${name}`);
  const near = days.slice(Math.max(0, n - REST), n).concat(days.slice(n + 1, n + 1 + REST)).flat(), seen = new Set(days.map((g) => [...g].sort().join()));
  for (let i = 0; i < 60; i++) {
    const g = C.draw(w, rand, new Set(near)) || C.draw(w, rand);
    if (g && !seen.has([...g].sort().join())) return g;
  }
  throw new Error(`no grid for ${name}`);
};
for (let n = now + 10; n < days.length; n++) if (!C.sound(w, days[n])) { days[n] = make(n); fixed.push(n + 1); }        // ten days: it may be a week before this is published
while (days.length < now + AHEAD) days.push(make(days.length));
const M = JSON.parse(fs.readFileSync(path.join(__dirname, '../data/mystery/answers.json'), 'utf8')), ids = JSON.parse(fs.readFileSync(path.join(__dirname, '../.refresh/grid/facts.json'), 'utf8')).ids;
const quiet = days.map((_, n) => { const k = Math.round((Date.parse(old.first) - Date.parse(M.first)) / DAY) + n, p = ids.indexOf(M.order[k % M.order.length]); if (p < 0) throw new Error(`no ${M.order[k % M.order.length]}`); return C.mark(w, p, n + 1); });
const keys = [...old.keys];
days.flat().forEach((k) => { if (!keys.includes(k)) keys.push(k); });
fs.writeFileSync(at('days.json'), `{"first":"${old.first}","keys":${JSON.stringify(keys)},"grids":[\n${days.map((g) => JSON.stringify(g.map((k) => keys.indexOf(k)))).join(',\n')}],\n"quiet":${JSON.stringify(quiet)}}\n`);
console.log(`${days.length} days from ${old.first}${fixed.length ? `, drawn again: ${fixed.join(', ')}` : ''}`);
