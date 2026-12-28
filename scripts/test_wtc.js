// The Road to the Final page: what the browser plays out agrees with what was published, and its words are right.
const assert = require('assert'), W = require('../assets/wtc-core.js'), P = require('../assets/wtc.js'), D = require('../data/wtc/live.json');
const near = (a, b, d) => a.forEach((v, i) => assert(Math.abs(v - b[i]) < d, `${D.C.sides[i]} ${v} ${b[i]}`));
near(W.play(D.C, 30000, 5, {}).final, D.say.final, .015);
if (D.tests.length) {                                                                  // a result set by hand gives what the published plays with that result gave
  const t = D.tests.reduce((x, y) => (W.matters(D.say.final, y) > W.matters(D.say.final, x) ? y : x));
  [1, .5, 0].forEach((r, g) => { if (t.p[g] > .02) near(W.play(D.C, 30000, 7, { [t.k]: r }).final, t.go[g], .02); });
  const S = P.series(D, W);
  assert(S.every((s, i) => !i || s.matters <= S[i - 1].matters));
  assert.strictEqual(S.reduce((n, s) => n + s.tests.length, 0), D.tests.length);
}
assert.deepStrictEqual(W.table(D.C).map((t) => t.side), D.table.map((t) => t.side));
assert.deepStrictEqual([0, .004, .5, .996, 1].map(P.pct), ['none', 'under 1%', '50%', 'over 99%', 'certain']);
assert.deepStrictEqual(P.change(.364, .5), ['+14', 'wt-up']);
assert.deepStrictEqual(P.change(.5, .364), ['−14', 'wt-down']);
assert.deepStrictEqual([1, 2, 3, 4].map(P.nth), ['1st', '2nd', '3rd', '4th']);
