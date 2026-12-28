// The Greatest, Your Way: node scripts/test_greatest.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path');
const root = path.join(__dirname, '..'), G = require('../assets/greatest-core.js'), {grid, LEVELS} = require('./greatest_mixes.js');
const read = (f) => JSON.parse(fs.readFileSync(path.join(root, f), 'utf8')), near = (a, b, e, m) => assert(Math.abs(a - b) <= e, `${m || ''} ${a} v ${b}`);

// ---- made-up men, worked out by hand
const F = (cells) => ({cells, var: [.01, .004, .001]}), pull = {TEST: [0, 10], ODI: [0, 10], T20I: [0, 10]}, sides = {TEST: {1950: .5, 2000: 1, 2010: 1}, ODI: {2000: 1}, T20I: {}};
const made = {pull, sides, wide: 1, men: [
  {name: 'Home bat', f: {TEST: F([[2000, 7, 10, 2, 0]])}}, {name: 'Away bowler', f: {TEST: F([[2000, 6, 10, 0, 1]])}},
  {name: 'Old hand', f: {TEST: F([[1950, 6, 10, 1.5, 0]])}}, {name: 'Two halves', f: {TEST: F([[2000, 7, 10, 3, 0], [2010, 7, 10, 1, 0]]), ODI: F([[2000, 0, 10, 1, 1]])}},
  ...Array.from({length: 10}, (_, i) => ({name: `Man ${i}`, f: {TEST: F([[2000, 7, 10, .1, .1]]), ODI: F([[2000, 7, 10, .1, .1]])}}))]};
const M = G.load(made), fig = (o) => G.figures(M, {...G.MIDDLE, ...o}).X;
assert.deepStrictEqual([0, 1, 2, 3].map((i) => +fig({})[0][i].toFixed(6)), [2, 1, 1.5, 4]);
assert.strictEqual(fig({home: 0})[0][0], 0); assert.strictEqual(fig({home: 0})[0][1], 1);
assert.strictEqual(fig({side: 1})[0][0], 0); assert.strictEqual(fig({side: -1})[0][1], 0); near(fig({side: .5})[0][0], 1, 1e-9);
near(fig({era: 1})[0][2], .75, 1e-9); near(fig({era: 1})[0][0], 2, 1e-9);
near(fig({})[1][3], .2 + (.3 - .2) * 10 / 20, 1e-9, 'best years pulled to his usual');
near(fig({plain: .5, weak: .5})[0][0], .5, 1e-9);
{ // judged on Tests alone if he came before one-day cricket
  const a = G.score(M, G.MIDDLE), b = G.score(M, {...G.MIDDLE, fair: 0});
  near(a.t[2], 1, 1e-9); near(b.t[2], .5, 1e-9); near(a.score[2], 2 * b.score[2], 1e-9);
}
{ // the doubt: a plain career of n matches is n times one match's variance
  const S = {...G.MIDDLE, test: 1, long: 1}, R = G.score(M, S);
  near(G.doubt(M, S, R, 0), 100 / R.d[0] * Math.sqrt(10 * (.01 + .004 + .002)), 1e-9, 'doubt');
  near(G.doubt(M, {...S, side: -1}, G.score(M, {...S, side: -1}), 0), 100 / G.score(M, {...S, side: -1}).d[0] * Math.sqrt(10 * .01), 1e-9);
}
{ // and for best years, against 4,000 careers made up by luck
  const S = {...G.MIDDLE, test: 1, long: .4}, R = G.score(M, S), d = R.d, from = R.G.Q.from[6];
  assert.strictEqual(from, 2000);
  let seed = 5; const u = () => (seed = seed * 16807 % 2147483647) / 2147483647, z = () => Math.sqrt(-2 * Math.log(u())) * Math.cos(2 * Math.PI * u());
  const v = [], sd = Math.sqrt(10 * .016);
  for (let i = 0; i < 4000; i++) { const a = 3 + sd * z(), b = 1 + sd * z(), c = (a + b) / 20; v.push(100 * (.4 * (a + b) / d[0] + .6 * (c + (a / 10 - c) * .5) / d[1])); }
  const m = v.reduce((x, y) => x + y) / 4000; near(m, R.score[3], 1); near(Math.sqrt(v.reduce((x, y) => x + (y - m) ** 2, 0) / 4000) / G.doubt(M, S, R, 3), 1, .05, 'best years');
}

// ---- links
for (const S of [G.MIDDLE, {long: .25, test: 1, side: -.5, home: .2, weak: 0, plain: .5, era: 1, fair: 0}]) { const T = G.read(G.write(S)); G.KEYS.forEach((k) => near(T[k], S[k], 1e-9, k)); }
for (const bad of ['', 'x', '1.2.3', '50.50.50.100.100.100.0.101', '50.50.50.100.100.100.0.-1', '50.50.50.100.100.100.0.1.5']) assert.strictEqual(G.read(bad), null, bad);
assert.deepStrictEqual(G.beliefs(G.MIDDLE), []);
for (const S of grid()) assert(!/undefined|NaN/.test(G.beliefs(S).join()));

// ---- the page's files
const D = G.unpack(read('data/greatest/men.json')), P = read('data/greatest/page.json'), K = G.load(D);
assert.strictEqual(grid().length, P.mixes); assert.strictEqual(Object.values(LEVELS).reduce((a, v) => a * v.length, 1), P.mixes); assert.strictEqual(P.men.length, D.men.length);
[[1, 0], [5, 1], [10, 2]].forEach(([n, j]) => near(P.men.reduce((s, x) => s + (x ? x[0][j] : 0), 0), n, .02, `top ${n}`));
P.men.forEach((x, i) => {
  if (!x) return;
  const name = D.men[i].name;
  assert(x[0][0] <= x[0][1] && x[0][1] <= x[0][2] && x[1] >= x[0][0] - 1e-9, name);
  if (x[3]) assert.strictEqual(G.order(G.score(K, G.read(x[3])).score)[0], i, `${name} is first where the page says so`);
  else { assert(x[0][0] === 0, name); if (x[5]) assert.notStrictEqual(G.order(G.score(K, G.read(x[5])).score)[0], i, name); }
});
// a slice of the mixes counted again from the page's own file
const every = grid().filter((_, i) => i * 7919 % 12150 < 1350), seen = new Float64Array(K.N);
every.forEach((S) => G.order(G.score(K, S).score).slice(0, 10).forEach((i) => { seen[i]++; }));
P.men.forEach((x, i) => near(seen[i] / every.length, x ? x[0][2] : 0, .05, D.men[i].name));
// every view the page can show has a full list
for (const o of [{side: -1}, {side: 1}, {plain: 0, weak: 0, home: 0}, {test: 0, era: 1}]) { const S = {...G.MIDDLE, ...o}, R = G.score(K, S); G.order(R.score).slice(0, 30).forEach((i) => { assert(R.score[i] > 0 && G.doubt(K, S, R, i) > 0); }); }
console.log('ok');
