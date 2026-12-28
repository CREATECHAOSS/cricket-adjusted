// The Stat Machine's sums and wording, on the published files. Run by test_stat_machine.py, or: node scripts/test_stat_machine.js
const assert = require('assert'), fs = require('fs'), path = require('path');
const C = require('../assets/stat-machine-core.js'), read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'stat-machine', f + '.json')));
const page = read('page'), map = read('map');
const near = (a, b, d) => assert(Math.abs(a - b) <= d, `${a} is not within ${d} of ${b}`);

near(C.below(0), .5, 1e-6); near(C.below(1.645), .95, 1e-4); near(C.below(-1), .1587, 1e-4);

for (const [k, g] of Object.entries(page.groups)) {
  const men = read('men-' + k);
  // A profile gives the same number as the lists of leaders
  g.rungs.forEach((r, j) => {
    for (const q of [...r.most, ...r.least]) {
      const p = C.profile(men, g.rungs, q.p)[j];
      near(p.value, r.rate ? Math.max(0, q.v) : q.v, .02 + .006 * r.sd); near(p.from, q.lo, .03 + .012 * r.sd); near(p.to, q.hi, .03 + .012 * r.sd);
      assert(p.lo <= p.e && p.e <= p.hi);
      if (p.clear) assert(p.says.startsWith(p.e > 0 ? r.top : r.bottom)); else assert(p.says.startsWith('Too close'));
      if (r.rate) assert(p.from >= 0);
    }
  });
  // A man is found by his surname, and typing nothing finds nobody
  const i = men.balls.indexOf(Math.max(...men.balls)), last = men.names[i].split(' ').pop();
  assert(C.find(men, last.toUpperCase()).includes(i), last);
  assert.deepStrictEqual(C.find(men, '  '), []);
  // Every dot is on the chart once, none on top of another
  const dots = C.piles(map[k], 60, 2, 5);
  assert.strictEqual(dots.length, map[k].length);
  assert.strictEqual(new Set(dots.map((d) => `${d.x} ${d.y}`)).size, dots.length);
  assert(dots.every((d) => d.x >= 0 && d.x < 60));
  assert(map[k].every((r) => r[0] >= 200 && r[0] <= 500), 'the axis runs from 100 to 100,000 balls');
  assert(page.known[k].every((x) => (x.ok ? x.half : x.least) >= 100 && (x.ok ? x.half : x.least) <= 100000));
}
const {rungs} = page.groups['T20-bat'], rate = rungs.find((r) => r.rate), gap = rungs.find((r) => !r.rate);
assert(!/[+−]/.test(C.show(rate, 5))); assert.strictEqual(C.show(gap, 5)[0], '+'); assert.strictEqual(C.show(gap, -5)[0], '−'); assert.strictEqual(C.show(gap, 0), C.show(gap, -.001));

assert.strictEqual(C.verdict({ok: true, t: [5, 5]}), 'real'); assert.strictEqual(C.verdict({ok: false, t: [3, 3]}), 'faint');
assert.strictEqual(C.verdict({ok: false, t: [5, -1]}), 'nothing'); assert.strictEqual(C.verdict({ok: false, t: [1, 1]}), 'nothing');
const joke = page.famous.find((f) => /Tuesday/.test(f.words));
assert(Object.values(joke.cells).every((c) => C.verdict(c) === 'nothing'), 'the joke found something');
