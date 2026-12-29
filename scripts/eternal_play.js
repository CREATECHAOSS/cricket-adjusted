// Plays real matches many times with the Eternal Cup's engine, for scripts/eternal_check.py.
//   node scripts/eternal_play.js games.json engine.json times  < options (JSON: day)  -> one line a match
const fs = require('fs'), C = require('../assets/eternal-core.js');
const [, , games, tables, times] = process.argv, T = JSON.parse(fs.readFileSync(tables)), G = JSON.parse(fs.readFileSync(games)), N = +times;
const opt = JSON.parse(fs.readFileSync(0, 'utf8') || '{}'); Object.assign(T.day, opt.day || {});
const E = C.Engine(T), out = [];
for (const g of G) {
  const s = g.xi.map(E.side), r = C.random(C.seedOf(g.mk)), o = {win: 0, t: [], w: 0, out: 0, second: 0, runs: [0, 0], wkts: [0, 0, 0], top: 0, hundred: 0, best: 0, twos: 0};
  for (let i = 0; i < N; i++) {
    // half with each side batting first for the winner; the rest is told who did
    const m = E.match(s, g.lead, i % 2, r); o.win += m.won === 0;
    if (!g.full) continue;
    const q = m.first === g.first ? m : E.match(s, g.lead, g.first, r), [a, b] = q.inn;
    o.t.push(a.score); o.w += a.down; o.out += a.down === 10;
    if (!q.tie) { if (b.score > a.score) { o.second++; o.wkts[0]++; o.wkts[1] += 10 - b.down; o.wkts[2] += 300 - b.balls; } else { o.runs[0]++; o.runs[1] += a.score - b.score; } } else o.twos++;
    for (const x of q.inn) { const top = Math.max(...x.bat.map((v) => v[0])); o.top += top / 2; o.hundred += (top >= 100) / 2; o.best += Math.max(...x.bowl.map((v) => v[2])) / 2; }
  }
  o.t.sort((a, b) => a - b); out.push(o);
}
console.log(JSON.stringify(out));
