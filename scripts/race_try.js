// Runs races through The Race's own sums for race_check.py: node race_try.js < [[list, by, [men], [where...]]...]
const A = require('../assets/race.js'), files = {};
const get = (f) => files[f] || (files[f] = A.open(require(`../data/race/${f}.json`)));
const out = JSON.parse(require('fs').readFileSync(0, 'utf8')).map(([list, by, men, xs]) => {
  const D = get(A.file(list)), M = men.map((i) => D.all[i]), L = M.map((m) => A.line(m, list, by));
  return {passes: A.passes(L), totals: xs.map((x) => L.map((l) => A.total(l, x))), says: xs.map((x) => A.say(A.standing(M, L, x), list)),
    world: D.leads[A.what(list)] && by === 'date' ? xs.map((x) => { const r = A.holder(A.reigns(D, A.what(list)), x); return [r && r.men, A.total(A.worldLine(D, list), x)]; }) : null};
});
console.log(JSON.stringify(out));
