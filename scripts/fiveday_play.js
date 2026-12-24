// Plays a season's real Tests again with assets/test-engine.js, for scripts/fiveday_backtest.py.
//   node scripts/fiveday_play.js fiveday_2023.json 300 out.json [swing]
// out.json: per match, per play: [result, side batting first, overs available, overs bowled, follow-on, then per innings team, runs, wickets, overs, declared].
'use strict';
const fs = require('fs'), path = require('path');
const {Engine, random} = require(path.join(__dirname, '..', 'assets', 'test-engine.js'));

const data = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), N = +process.argv[3];
const E = Engine(data.tables, process.argv[5] ? {swing: +process.argv[5]} : {}), rng = random(20261224);
const byCode = new Map(data.codes.map((c, i) => [c, data.players[i]]));
const BOWLER = Math.log(0.08);

// A man on debut has no role on file. If his side is short of four regular bowlers, debutants fill the gap, drawn at random.
function eleven(codes) {
  const xi = codes.map((c) => byCode.get(c)), fresh = xi.filter((q) => !q.tests);
  let short = 4 - xi.filter((q) => q.share > BOWLER).length;
  while (short-- > 0 && fresh.length) {
    const q = fresh.splice(Math.floor(rng() * fresh.length), 1)[0];
    xi[xi.indexOf(q)] = Object.assign({}, q, {pos: 9.5, share: Math.log(0.18), opens: q.spin ? 0 : 0.3, batf: data.tail});
  }
  return E.battingOrder(xi.map((q) => (q.pos ? q : Object.assign({}, q, {pos: 5}))));
}
const out = data.games.map((g) => {
  const plays = [];
  for (let j = 0; j < N; j++) {
    const m = E.match(g.xi.map(eleven), g, j % 2, rng), row = [m.result, j % 2, m.overs, m.spent, +m.followOn];
    for (const i of m.innings) row.push(i.team, i.runs, i.wickets, i.over, +i.declared);
    plays.push(row);
  }
  return plays;
});
fs.writeFileSync(process.argv[4], JSON.stringify(out));
