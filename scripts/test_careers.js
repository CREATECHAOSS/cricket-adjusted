// Career Forecasts' page logic, on the published files. Run by test_careers.py, or: node scripts/test_careers.js
const assert = require('assert'), fs = require('fs'), path = require('path');
const {Careers, about, ticks} = require('../assets/careers-core.js'), read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'careers', `${f}.json`)));

for (const f of ['test', 'odi', 't20i']) {
  const C = Careers(read(f)), cut = C.meta.cut;
  assert(C.men.length === C.meta.men && C.men.length > 200);
  for (const p of C.men) {
    assert(p.name && p.side && p.now === p.history[p.history.length - 1] && p.debut + p.history.length - 1 === cut, p.name);
    p.fan.forEach((q, i) => assert(q.every((v, j) => v >= p.now && (!j || v >= q[j - 1]) && (!i || v >= p.fan[i - 1][j])), `${f} ${p.name}`));
    assert(p.until[0] >= cut && p.until[0] <= p.until[1] && p.until[1] <= p.until[2] && p.last <= C.meta.through, p.name);
    // Odds only for a mark he is a quarter of the way to, and none in T20Is
    assert(f === 't20i' ? !p.marks.length : p.marks.every(([k, q], i) => k > p.now && k <= 4 * p.now && q > 0 && q <= 1 && (!i || q <= p.marks[i - 1][1])), p.name);
    assert.strictEqual(C.at(p, cut).real, p.now);
    assert.strictEqual(C.at(p, cut + 50).mid, p.finish.mid);
  }
  const l = C.list('', 'finish'), m = C.list('India', 'more');
  assert(l.every((p, i) => !i || p.finish.mid <= l[i - 1].finish.mid) && m.length > 10 && m.every((p, i) => p.side === 'India' && (!i || p.more <= m[i - 1].more)));
}
const C = Careers(read('test'));
assert.strictEqual(C.find('root')[0].name, 'Joe Root');
assert.strictEqual(C.find('').length, 0);
assert.deepStrictEqual([about(16202), about(1234), about(87)], [16200, 1250, 90]);
assert.deepStrictEqual(ticks(18000), [0, 5000, 10000, 15000]);
assert.deepStrictEqual(ticks(53), [0, 20, 40]);

for (const [f, side, , mark, , p, men] of read('records').records) assert(['test', 'odi'].includes(f) && side && p >= 0 && p <= 1 && men.every((m) => m[1] <= p && 4 * m[2] >= mark), side);
for (const d of Object.values(read('past'))) for (const r of [...d.great, ...d.missed]) assert(r[3] <= r[4] && r[4] <= r[5] && r[5] <= r[6] && r[7] >= r[3], r[0]);
