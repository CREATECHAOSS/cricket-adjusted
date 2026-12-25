// How hard is The Last Over? Bats through every chase with imaginary players of different timing, by the page's own rules.
// node scripts/last_over_check.js [--write]: --write keeps the numbers the page and the README quote in data/last-over/check.json.
'use strict';
const fs = require('fs'), path = require('path'), root = path.join(__dirname, '..'), L = require(path.join(root, 'assets', 'last-over-core.js')), D = JSON.parse(fs.readFileSync(path.join(root, 'data', 'last-over', 'chases.json'), 'utf8'));
const PLAYS = 20, ZONES = ['off', 'straight', 'leg'];
// A sensible batter hits where the captain has fewer men, and goes in the air when he needs more than about two a ball.
const sense = (s) => ({zone: s.plan === 'off' ? 'leg' : 'off', air: s.need / s.balls > 2.2});
const PLAYERS = {
  perfect: (s) => [sense(s), L.LAG],
  sharp: (s, r, bell) => [sense(s), L.LAG + 0.03 * bell()],
  fair: (s, r, bell) => [sense(s), L.LAG + 0.055 * bell()],
  slog: (s, r, bell) => [{zone: ZONES[Math.floor(3 * r())], air: true}, L.LAG + 0.055 * bell()],      // the same timing, always in the air, anywhere
  random: (s, r) => [{zone: ZONES[Math.floor(3 * r())], air: r() < 0.5}, 0.8 * (r() - 0.5)],
  none: () => [{zone: 'off', air: false}, null],
};
function trial(who, plays, see) {
  const r = L.random(2026), bell = () => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r()), t = {n: 0, won: 0, tied: 0, out: 0, good: [0, 0], tail: [0, 0]};
  for (const c of D.chases) for (let j = 0; j < plays; j++) {
    let s = L.start(c, D.players, Math.floor(r() * 2 ** 31));
    while (!s.done) { const ball = L.bowl(s), [shot, late] = PLAYERS[who](s, r, bell), o = L.hit(s, ball, shot, late), next = L.after(s, o); if (see) see(s, ball, o, next); s = next; }
    const won = +(s.done === 'won'), bat = D.players[c.bat[0]][1];
    t.n++; t.won += won; t.tied += +(s.done === 'tied'); t.out += s.out - c.out;
    for (const k of [bat > 0.1 && 'good', bat < -0.2 && 'tail']) if (k) { t[k][0] += won; t[k][1]++; }
  }
  return {won: t.won / t.n, tied: t.tied / t.n, out: t.out / t.n, good: t.good[0] / t.good[1], tail: t.tail[0] / t.tail[1]};
}
// How often the fair player wins one chase with the same balls every time.
function chance(c, seed, plays) {
  const r = L.random(seed + 7), bell = () => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
  let won = 0;
  for (let j = 0; j < plays; j++) {
    let s = L.start(c, D.players, seed);
    while (!s.done) { const [shot, late] = PLAYERS.fair(s, r, bell); s = L.after(s, L.hit(s, L.bowl(s), shot, late)); }
    won += +(s.done === 'won');
  }
  return won / plays;
}
const NAMES = Object.keys(PLAYERS);
module.exports = {L, D, trial, chance, NAMES, PLAYS};
if (require.main === module) {
  const all = {};
  for (const k of NAMES) { const t = all[k] = trial(k, PLAYS); console.log(k.padEnd(8), Object.entries(t).map(([a, b]) => `${a} ${a === 'out' ? b.toFixed(2) : `${(100 * b).toFixed(1)}%`}`).join('  ')); }
  const out = {plays: PLAYS, chases: D.chases.length, real: D.chases.filter((c) => c.won === 'yes').length, ...Object.fromEntries(NAMES.map((k) => [k, Math.round(100 * all[k].won)]))};
  if (process.argv.includes('--write')) fs.writeFileSync(path.join(root, 'data', 'last-over', 'check.json'), JSON.stringify(out) + '\n');
}
