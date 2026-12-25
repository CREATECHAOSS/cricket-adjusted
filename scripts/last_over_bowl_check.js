// How hard is it to defend a last over? Bowls through every chase with imaginary bowlers, by the page's own rules (assets/last-over-bowl.js).
// node scripts/last_over_bowl_check.js [--write]: --write keeps the numbers the page and the README quote in data/last-over/check-bowl.json.
'use strict';
const fs = require('fs'), path = require('path'), root = path.join(__dirname, '..'), {L, D} = require('./last_over_check.js'), B = require(path.join(root, 'assets', 'last-over-bowl.js'));
const PLAYS = 20, any = (r, list) => list[Math.floor(r() * list.length)], LINES = Object.keys(B.LINES), FAIR = 0.055;
// Bowls what they expect least, to a field on the same side.
const mix = (s, r) => { const e = B.expects(s).type, type = Object.keys(e).reduce((a, b) => (e[b] < e[a] ? b : a)), line = any(r, ['off', 'off', 'stumps']); return {type, line, field: line === 'stumps' ? 'straight' : line}; };
const same = (n) => (s) => ({type: Object.keys(B.balls(s))[n], line: 'stumps', field: 'straight'});
const whim = (s, r) => ({type: any(r, Object.keys(B.balls(s))), line: any(r, LINES), field: any(r, B.PLANS)});
const PLAYERS = {                             // [what to bowl, how late]
  perfect: [mix, () => L.LAG], sharp: [mix, (r, b) => L.LAG + 0.03 * b()], fair: [mix, (r, b) => L.LAG + FAIR * b()],
  poor: [mix, (r, b) => L.LAG + 0.12 * b()],
  blind: [whim, (r, b) => L.LAG + FAIR * b()],                                     // the same timing, no plan
  same0: [same(0), (r, b) => L.LAG + FAIR * b()], same1: [same(1), (r, b) => L.LAG + FAIR * b()], same2: [same(2), (r, b) => L.LAG + FAIR * b()], same3: [same(3), (r, b) => L.LAG + FAIR * b()],
  random: [whim, (r) => 1.2 * r() - 0.95],                                         // taps anywhere in the run-up
  crossed: [(s, r) => { const p = mix(s, r), line = any(r, ['off', 'leg']); return {...p, line, field: line === 'off' ? 'leg' : 'off'}; }, (r, b) => L.LAG + FAIR * b()],      // the field on the wrong side
};
function trial(who, plays, see) {
  const r = L.random(2027), bell = () => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r()), [what, when] = PLAYERS[who];
  const t = {n: 0, won: 0, tied: 0, out: 0, runs: 0, balls: 0, good: [0, 0], weak: [0, 0], star: [0, 0], tail: [0, 0], small: [0, 0], big: [0, 0]};
  for (const c of D.chases) for (let j = 0; j < plays; j++) {
    let s = B.start(c, D.players, Math.floor(r() * 2 ** 31));
    while (!s.done) { const o = B.play(s, what(s, r), when(r, bell)), next = B.after(s, o); if (see) see(s, o, next); s = next; }
    const won = +(s.done === 'lost' || s.done === 'all out'), ball = D.players[c.bowler][2], bat = D.players[c.bat[0]][1];
    t.n++; t.won += won; t.tied += +(s.done === 'tied'); t.out += s.out - c.out; t.runs += s.made; t.balls += c.balls - s.balls;
    for (const k of [ball > 0.12 && 'good', ball < 0 && 'weak', bat > 0.1 && 'star', bat < -0.2 && 'tail', c.need <= 8 && 'small', c.need >= 16 && 'big']) if (k) { t[k][0] += won; t[k][1]++; }
  }
  const share = (k) => t[k][0] / t[k][1];
  return {won: t.won / t.n, tied: t.tied / t.n, out: t.out / t.n, runs: t.runs / t.balls * 6, good: share('good'), weak: share('weak'), star: share('star'), tail: share('tail'), small: share('small'), big: share('big')};
}
const NAMES = Object.keys(PLAYERS);
module.exports = {L, B, D, trial, NAMES, PLAYS};
if (require.main === module) {
  const all = {}, plays = +(process.argv[2] || 0) || PLAYS;
  for (const k of NAMES) { const t = all[k] = trial(k, plays); console.log(k.padEnd(8), Object.entries(t).map(([a, b]) => `${a} ${a === 'out' || a === 'runs' ? b.toFixed(2) : `${(100 * b).toFixed(0)}%`}`).join('  ')); }
  const out = Object.fromEntries(['perfect', 'sharp', 'fair', 'blind', 'random'].map((k) => [k, Math.round(100 * all[k].won)]));
  out.same = Math.round(25 * [0, 1, 2, 3].reduce((a, i) => a + all[`same${i}`].won, 0)); out.crossed = Math.round(100 * all.crossed.won);
  out.real = D.chases.filter((c) => c.won === 'no').length;
  if (process.argv.includes('--write')) fs.writeFileSync(path.join(root, 'data', 'last-over', 'check-bowl.json'), JSON.stringify(out) + '\n');
}
