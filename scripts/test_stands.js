// The Pairs' sums and words, on made-up men and on every pair in its lists. Run by test_stands.py.
const assert = require('assert'), fs = require('fs'), path = require('path'), S = require('../assets/pairs.js');
const read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '../data/stands', f), 'utf8')), P = read('page.json'), men = read('men.json'), kept = {};
const rec = (i) => { const s = men[i][1], k = S.shelf(s); return (kept[k] = kept[k] || read(`${k}.json`))[s]; };
assert.strictEqual(S.when(0), '15 March 1877'); assert.strictEqual(S.mark(241), '120*'); assert.strictEqual(S.mark(240), '120'); assert.strictEqual(S.avg(10, 0), '–');
// man 0 with man 1: 30 out, 20 not out; with others 0 made 100 for 4 wickets and 1 made 10 for 1
const A = [[[[1, 2, 1, 50, 60, 0, 0], [5, 4, 4, 100, 120, 0, 1]], [], []], {1: [[0, 0, 0, 1, 0, 1, 0, 30, 1], [0, 9, 0, 1, 0, 2, 5, 20, 0]]}], B = [[[[0, 2, 1, 50, 60, 0, 0], [6, 1, 1, 10, 20, 0, 0]], [], []], {}];
const p = S.pair(A, B, 0, 1, 0), q = S.pair(B, A, 1, 0, 0);
assert.deepStrictEqual([p.n, p.outs, p.runs, p.a, p.b, p.stands.length], [2, 1, 50, {n: 4, outs: 4, runs: 100}, {n: 1, outs: 1, runs: 10}, 2]);
assert.deepStrictEqual([q.runs, q.a, q.b, q.stands.length], [50, p.b, p.a, 2]);
assert.strictEqual(S.story(p, 'X', 'Y', 'Tests'), '50 runs in 2 stands, 1 of them not ended by a wicket. Their best was 30.');
assert(/^Together they averaged more than either did with everyone else in Tests\. 2 stands are too few/.test(S.against(p, 'X', 'Y', 'Tests')));
assert(/One stand is too few/.test(S.against({...p, n: 1}, 'X', 'Y', 'Tests')));
assert.strictEqual(S.story(S.pair(A, B, 0, 1, 1), 'X', 'Y', 'ODIs'), 'We have no stand between them in ODIs.');
let n = 0;
const check = (i, j, f, row) => {
  const x = S.pair(rec(i), rec(j), i, j, f), y = S.pair(rec(j), rec(i), j, i, f), many = S.FORMATS[f][1], say = `${S.story(x, men[i][0], men[j][0], many)} ${S.against(x, men[i][0], men[j][0], many)}`;
  assert.strictEqual(x.stands.length, x.n); assert.deepStrictEqual(x.stands, y.stands);
  assert.strictEqual(x.stands.reduce((t, s) => t + s[7], 0), x.runs); assert.strictEqual(x.stands.filter((s) => s[8]).length, x.outs);
  assert.strictEqual(Math.max(...x.stands.map((s) => 2 * s[7] + 1 - s[8])), x.top);
  assert(!/undefined|null|NaN|Infinity/.test(say), say); assert(!/lift|chemistry|click|made each other|brought out/.test(say));
  if (row) assert.deepStrictEqual([x.n, x.outs, x.runs, x.top], row);
  n += 1;
};
P.formats.forEach((F, f) => {
  for (const r of F.best[0].avg.concat(F.best[0].runs)) check(r[0], r[1], f, r.slice(2));
  for (let w = 1; w < 11; w += 1) for (const r of F.best[w].high.concat(F.rescues.runs, F.rescues.times)) {
    check(r[0], r[1], f);
    assert(S.pair(rec(r[0]), rec(r[1]), r[0], r[1], f).stands.some((s) => s[7] === r[2] && s[8] === r[3] && s[5] === r[4] && s[6] === r[5] && s[1] === r[9]));
  }
});
men.forEach((m, i) => { if (i % 40 === 0) rec(i)[0].forEach((rows, f) => rows.forEach((r) => check(i, r[0], f, r.slice(1, 5)))); });
assert(n > 3000, String(n));
console.log('ok');
