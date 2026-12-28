// The Turning Points: node scripts/test_turning.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path');
const root = path.join(__dirname, '..'), T = require('../assets/turning-core.js');
const read = (f) => JSON.parse(fs.readFileSync(path.join(root, f), 'utf8')), P = read('data/turning/page.json'), D = read('data/turning/balls.json');
const near = (a, b, e, m) => assert(Math.abs(a - b) <= e, `${m || ''} ${a} v ${b}`), sum = (v) => v.reduce((a, b) => a + b, 0);

// every ball that can be opened, on every ending the page offers
D.rows.forEach((_, i) => {
  const b = T.ball(D, i);
  for (const p of [b.p, b.to, ...b.alts.map((a) => a[2])]) {
    assert(p >= 0 && p <= 1);
    const t = T.titles(D, b, p);
    assert(t.every((x) => x[1] >= 0 && x[1] <= 1)); near(sum(t.map((x) => x[1])), 1, .02, `titles ${i}`);
  }
  near(T.moved(D, b, b.p, b.to), b.moved, .35, `moved ${i}`);
  near(sum(b.alts.map((a) => a[1])), 1, .01, `how often ${i}`);
  assert(T.stood(b) && T.got(b) && !/undefined|NaN/.test(T.stood(b) + T.got(b) + T.stage(b.f)));
  assert(T.shown(D, b).length >= 1);
  // more runs never hurt the side batting, nor is a wicket better than no run, but for the odds' own small wobbles (3 points at worst, West Indies' semi-final of 2016)
  const at = Object.fromEntries(b.alts.map((a) => [a[0], b.inn === 0 || (b.inn === 2 && b.bat !== b.chaser) ? 1 - a[2] : a[2]])), up = ['0', '1', '2', '3', '4', '6'];
  up.slice(1).forEach((k, j) => assert(at[k] >= at[up[j]] - .012, `${i} ${k}: ${at[k]} v ${at[up[j]]}`));
  assert(at.W <= at[0] + .035, `wicket ${i}`);
});
// a final decides the title: the winner has it all
for (let i = 0; i < D.rows.length; i++) { const b = T.ball(D, i); if (b.f.r === 'Final') { const t = T.titles(D, b, 1).find((x) => x[0] === b.chaser); near(t[1], 1, 1e-6); near(b.moved, 100 * Math.abs(b.to - b.p), .11); } }
// the lists
assert.strictEqual(P.top.length, 100);
P.top.slice(1).forEach((x, j) => assert(D.rows[x][14] <= D.rows[P.top[j]][14]));
P.cups.filter(Boolean).forEach((c, i) => { assert(c.big.length === 10 && c.s.top <= c.s.hundred && c.s.hundred <= c.s.all); });
P.famous.forEach((f) => assert(/^https:\/\//.test(f.u) && D.rows[f.i]));
// the final of 2019: Stokes's six, and what a tie was worth
{
  const b = T.ball(D, P.famous[0].i), a = Object.fromEntries(b.alts.map((x) => [x[0], x[2]]));
  assert(b.chaser === 'England' && b.runs + b.extras === 6 && a[2] < a[5] && a[5] < b.to && P.tie19 > .5);
}
assert.strictEqual(T.pct(.004), 'under 1%'); assert.strictEqual(T.pct(.995), 'over 99%'); assert.strictEqual(T.pct(.456), '46%');
console.log(`The Turning Points: ${D.rows.length} balls fine`);
