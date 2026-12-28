// Checks for the sums and words in assets/arms.js: node scripts/test_arms.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), C = require('../assets/arms.js');
const read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', f), 'utf8'));
assert.deepStrictEqual([C.num(-1.25), C.signed(.04), C.signed(2), C.num(176.4, 0)], ['−1.3', '0.0', '+2.0', '176']);
const S = read('data/arms-race/seasons.json'), F = read('data/ledger/frozen/t20-pace-2026.json'), K = read('data/arms-race/check.json'), R = read('data/arms-race/race.json');
for (const [m] of C.MEASURES) {
  const L = C.lines(S, F, m);
  assert(Object.keys(L).length >= 10, m);
  assert.strictEqual(Object.values(L).some((c) => c.next.length), K.forecast[m].passed, m);
  for (const c of Object.values(L)) assert(c.past.length && c.past.every((p, i) => !i || p[0] > c.past[i - 1][0]));
}
const P = C.parts(K.why);
assert(Math.abs(P.reduce((a, p) => a + p.size, 0) - 20 * K.why.parts.all.size) < .3, 'the parts add up to the rise');
assert.match(C.story('six', [2010, 7, 4, 2024, 1]), /7\.0 balls in 100 for six.*It got there in 2024/);
assert.match(C.story('power', [2010, 140, 110, null, 1]), /140 a 100 balls.*hasn’t got there yet/);
assert.match(C.story('six', [2010, 3, 4, null, 0]), /never ahead/);
for (const m of R.ahead.all) assert(!/undefined|NaN|null/.test(C.story('six', m[2]) + C.story('power', m[3])), m[0]);
assert(C.search(R.ahead.all, 'gayle').some((m) => /Gayle/.test(m[0])));
for (const i of R.ideas) assert(C.FATE[i.word] && i.line.length === i.seasons.length);
console.log('ok');
