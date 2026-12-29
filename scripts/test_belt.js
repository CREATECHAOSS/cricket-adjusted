// The Belt's words, on a made-up belt and on the real one. Run by test_belt.py.
const assert = require('assert'), B = require('../assets/belt.js'), D = require('../data/belt/page.json');
const F = {last: '2001-01-31', teams: ['A', 'B'], reigns: [[0, '2001-01-01', 2, 1, '5 runs', 'at X', 0, 0, 0], [1, '2001-01-11', 0, 0, '1 wicket', 'in Y', 0, 3, 0]], champions: [['2001-01-01', 'A', 1, 'A']]};
const R = B.reigns(F);
assert.deepStrictEqual(R.map((r) => [r.side, r.days, r.until]), [['A', 10, '2001-01-11'], ['B', 20, null]]);
assert.strictEqual(B.on(R, '2001-01-10').side, 'A'); assert.strictEqual(B.on(R, '2001-01-11').side, 'B');
assert.strictEqual(B.how(R[0], 'Test'), 'They won the first Test of all, beating B by 5 runs at X. They kept it in 2 matches, then lost it on 11 January 2001, to B.');
assert.strictEqual(B.how(R[1], 'Test'), 'They took it on 11 January 2001, beating A by 1 wicket in Y. They haven’t played for it since.');
for (const [k, , one] of B.FORMATS) {
  const f = D.formats[k], r = B.reigns(f);
  assert.strictEqual(r.reduce((s, x) => s + x.days, 0), B.day(f.last) - B.day(r[0].from));
  for (const x of r) assert(!/\b(undefined|null|NaN|nan)\b/.test(B.how(x, one)), B.how(x, one));
  for (const t of B.tales(r, one)) assert(!/undefined|NaN/.test(t.join()), t.join());
  assert(B.champions(f, one).length > 20);
}
console.log('ok');
