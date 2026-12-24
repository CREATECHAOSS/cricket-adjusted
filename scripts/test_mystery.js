// Rules of Mystery Cricketer, on the published files. Run by test_mystery.py, or: node scripts/test_mystery.js
const assert = require('assert'), fs = require('fs'), path = require('path');
const C = require('../assets/mystery-core.js'), read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', f)));
const answers = read('mystery/answers.json'), M = C.Mystery(read('timeless/players.json'), answers), KEYS = C.CLUES.map((c) => c.key);
const named = (n) => M.find(n)[0];

// Days
assert.strictEqual(M.dayNo(new Date(2026, 11, 25, 0, 1)), 1);
assert.strictEqual(M.dayNo(new Date(2026, 11, 25, 23, 59)), 1);
assert.strictEqual(M.dayNo(new Date(2026, 11, 26, 0, 1)), 2);
assert.strictEqual(M.dayNo(new Date(2027, 11, 25)), 366);
assert.strictEqual(M.dayNo(new Date(2020, 0, 1)), 1);
assert.strictEqual(M.pool.length, answers.order.length);
assert.strictEqual(M.answer(1), M.answer(1 + M.pool.length));

// Clues: the right man is right on all six, arrows point from the guess to the answer, and no two answers look the same
for (const q of M.pool) assert(M.compare(q, q).every((c) => c.is === 'hit' && c.way === 0));
assert.strictEqual(new Set(M.pool.map((q) => KEYS.map((k) => q[k]).join())).size, M.pool.length);
const c = Object.fromEntries(M.compare(named('Shane Warne'), named('Sachin Tendulkar')).map((x) => [x.key, x]));
assert.deepStrictEqual([c.country.is, c.first.is, c.first.way, c.tests.way, c.pos.way, c.rBat.way, c.bowls.is], ['miss', 'near', -1, 1, -1, 1, 'miss']);
assert(M.players.every((q) => q.teams.every((t) => t >= 0) && q.pos >= 1 && q.pos <= 11));

// A careful player who never leaves the clues always finishes inside eight, even if he considers everyone with ten Tests
const sign = (g, w) => M.compare(g, w).map((x) => x.is[0] + x.way).join();
const wide = M.players.filter((q) => q.tests >= 10), open = named('Ian Botham');
let worst = 0;
for (const who of M.pool) {
  let left = wide, g = open, n = 1;
  for (; g !== who; n++) { const s = sign(g, who), was = g; left = left.filter((q) => q !== was && sign(was, q) === s); assert(left.includes(who)); g = left[(n * 7) % left.length]; }
  worst = Math.max(worst, n);
}
assert(worst <= C.GUESSES, `took ${worst}`);

// Finding, finishing and sharing
assert.deepStrictEqual(M.find(''), []);
assert(!M.find('warne', [named('Shane Warne').pid]).includes(named('Shane Warne')));
const who = M.answer(3), wrong = M.pool.filter((q) => q !== who).slice(0, 8).map((q) => q.pid);
assert.strictEqual(M.over(wrong.slice(0, 7), who), null);
assert.strictEqual(M.over(wrong, who), 'lost');
assert.strictEqual(M.over([...wrong.slice(0, 7), who.pid], who), 'won');
const text = M.share(3, [...wrong.slice(0, 2), who.pid], who, true, 'https://x/');
assert(text.startsWith('Mystery Cricketer 3: 3/8 with a hint\n') && text.includes('🟩'.repeat(6)) && !text.includes(who.name));
assert(M.share(3, wrong, who, false, '').startsWith('Mystery Cricketer 3: X/8\n'));

// The record
let r = C.tally(undefined, 5, 3); r = C.tally(r, 6, 8);
assert.deepStrictEqual([r.played, r.won, r.run, r.best, r.by[2], r.by[7]], [2, 2, 2, 2, 1, 1]);
assert.strictEqual(C.tally(r, 6, 1), r);
assert.deepStrictEqual([C.tally(r, 8, 2).run, C.tally(r, 8, 2).best, C.tally(r, 7, 0).run, C.tally(r, 7, 0).won], [1, 2, 0, 2]);
console.log(`ok, ${M.pool.length} answers, worst ${worst} guesses`);
