// The Record Book's words and sorting on the published file: node scripts/test_records.js
const assert = require('assert'), fs = require('fs'), path = require('path');
const C = require('../assets/records.js'), D = JSON.parse(fs.readFileSync(path.join(__dirname, '../data/records/records.json'), 'utf8'));
assert.deepStrictEqual([.001, .2, .999].map(C.pct), ['under 1%', '20%', 'over 99%']);
assert.deepStrictEqual([.001, .2, .999].map(C.often), ['under 1 in 100', '20 in 100', 'nearly all']);
assert.strictEqual(C.num('average', 99.94), '99.94');
assert.strictEqual(C.num('runs', 15921), '15,921');
assert.strictEqual(C.label('yruns', 'ipl'), 'Most runs in a season');
for (const f in D.formats) {
  const rows = D.formats[f].records;
  for (const r of rows) {
    assert(C.label(r.key, f) && r.who, r.key);
    const s = C.steps(r, 2026);
    assert.strictEqual(s[s.length - 1][1], r.value);
    if (r.next) C.men(r, 2).named.forEach((m) => assert(m[0] && m[1] <= 1));
  }
  const a = C.order(rows, 'freak').filter((r) => r.freak != null).map((r) => r.freak), b = C.order(rows, 'next').filter((r) => r.next).map((r) => r.next[1].p);
  assert.deepStrictEqual(a, a.slice().sort((x, y) => x - y));
  assert.deepStrictEqual(b, b.slice().sort((x, y) => y - x));
}
const runs = D.formats.odi.records.find((r) => r.key === 'runs');
assert.strictEqual(C.men(runs, 2).named[0][1], runs.theirs['Virat Kohli']);
