// Plays real matches again with the Draft page's engine, from players' records before that season, and compares.
//   python scripts/draft_profiles.py --raw-dir raw --backtest 2026 --out bt.json
//   node scripts/draft_backtest.js bt.json [plays per match] [day SD]
'use strict';
const fs = require('fs'), path = require('path');
const {Engine, random} = require(path.join(__dirname, '..', 'assets', 'draft-engine.js'));

const data = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), N = +process.argv[3] || 200;
const engine = Engine(data.tables, process.argv[4] ? {daySd: +process.argv[4]} : {});
const byId = new Map(data.players.map((q) => [q.id, q]));
const mean = (a) => a.reduce((s, x) => s + x, 0) / a.length;
const sd = (a) => { const m = mean(a); return Math.sqrt(mean(a.map((x) => (x - m) ** 2))); };
const f = (x, d = 1) => x.toFixed(d).padStart(7);

const rng = random(2026), games = [];
let skipped = 0;
for (const g of data.games) {
  // the first eleven named; a side needs five men with a bowling record and nine with a batting one
  const xi = g.xi.map((l) => l.map((i) => byId.get(i)).filter(Boolean).slice(0, 12));
  const fit = xi.every((l) => l.length >= 11 && l.filter((q) => q.bowlf).length >= 5 && l.filter((q) => q.known[0] >= 30).length >= 7);
  if (!fit) { skipped++; continue; }
  const sides = xi.map((l) => {                    // twelve names: leave out the one worth least
    while (l.length > 11) {
      const worth = l.map((q, i) => { const t = engine.teamWorth(l.filter((_, j) => j !== i)); return l.filter((r, j) => j !== i && r.bowlf).length < 5 ? -1e9 : t.bat + t.bowl; });
      l = l.filter((_, i) => i !== worth.indexOf(Math.max(...worth)));
    }
    return engine.side(l);
  });
  if (sides.some((s) => !s.plan)) { skipped++; continue; }
  const row = {g, a: [], wa: [], balls: [], p: 0};
  for (let j = 0; j < N; j++) {
    const m = engine.match(sides[0], sides[1], g.env, rng);
    row.a.push(m.innings[0].runs); row.wa.push(m.innings[0].wickets); row.balls.push(m.innings[0].balls);
    row.p += m.winner === 1 ? 1 : m.winner === null ? 0.5 : 0;
  }
  row.p /= N;
  games.push(row);
}
console.log(`${games.length} matches played ${N} times each; ${skipped} skipped (too many players without a record)`);

const real = games.map((r) => r.g.totals[0][0]), sim = games.flatMap((r) => r.a);
console.log(`first innings     real    engine`);
console.log(`  mean         ${f(mean(real))} ${f(mean(sim))}`);
console.log(`  SD           ${f(sd(real))} ${f(sd(sim))}`);
for (const q of [0.05, 0.25, 0.5, 0.75, 0.95]) {
  const at = (l) => l.slice().sort((x, y) => x - y)[Math.floor(q * l.length)];
  console.log(`  ${String(100 * q).padStart(2)}th pct     ${f(at(real), 0)} ${f(at(sim), 0)}`);
}
console.log(`  wickets      ${f(mean(games.map((r) => r.g.totals[0][1])))} ${f(mean(games.flatMap((r) => r.wa)))}`);
console.log(`  bowled out   ${f(100 * mean(games.map((r) => +(r.g.totals[0][1] >= 10))))}%${f(100 * mean(games.flatMap((r) => r.wa.map((w) => +(w >= 10)))))}%`);
console.log(`  chases won   ${f(100 * mean(games.map((r) => r.g.won)))}%${f(100 * mean(games.map((r) => r.p)))}%`);

// where each real total falls among its own simulated ones: flat if the spread is right
const bins = Array(10).fill(0);
games.forEach((r) => { const t = r.g.totals[0][0]; const u = (r.a.filter((x) => x < t).length + rng() * (r.a.filter((x) => x === t).length + 1)) / (N + 1); bins[Math.min(9, Math.floor(10 * u))]++; });
console.log(`  real total's place among its simulated ones, by tenth (10 each if right): ${bins.map((b) => Math.round(100 * b / games.length)).join(' ')}`);

// match odds against a coin and against the season's chase rate
const loss = (p) => -mean(games.map((r) => Math.log(r.g.won ? p(r) : 1 - p(r))));
const clip = (x) => Math.min(0.98, Math.max(0.02, x));
const rate = mean(games.map((r) => r.g.won));
const d = games.map((r) => Math.log(r.g.won ? clip(r.p) : 1 - clip(r.p)) - Math.log(0.5));
console.log(`match odds: log-loss ${loss((r) => clip(r.p)).toFixed(4)}, coin toss ${Math.LN2.toFixed(4)}, chase rate only ${loss(() => rate).toFixed(4)}; ` +
  `gain on a coin ${mean(d).toFixed(4)} +/-${(1.645 * sd(d) / Math.sqrt(d.length)).toFixed(4)}; favourites won ${(100 * mean(games.map((r) => +((r.p > 0.5) === !!r.g.won)))).toFixed(1)}%`);
const order = games.slice().sort((x, y) => x.p - y.p), size = Math.ceil(order.length / 5);
for (let i = 0; i < 5; i++) { const l = order.slice(i * size, (i + 1) * size); console.log(`  odds of the chase ${f(100 * mean(l.map((r) => r.p)), 0)}%  won ${f(100 * mean(l.map((r) => r.g.won)), 0)}%  (${l.length})`); }
const lgs = [...new Set(games.map((r) => r.g.league))];
console.log('by league, first innings real / engine: ' + lgs.map((n) => { const l = games.filter((r) => r.g.league === n); return `${n} ${mean(l.map((r) => r.g.totals[0][0])).toFixed(0)}/${mean(l.flatMap((r) => r.a)).toFixed(0)} (${l.length})`; }).join(', '));
