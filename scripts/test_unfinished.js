// Unfinished Business: the page's words and lists, on the real file.  node scripts/test_unfinished.js
const assert = require('assert'), U = require('../assets/unfinished.js'), D = require('../data/unfinished/page.json');
const all = D.rows.map((_, i) => { const t = U.open(D, i); t.text = U.text(t); return t; });
const famous = Object.fromEntries(D.famous.map(([n, i]) => [n, all[i]]));

const ot = famous['Old Trafford 2005'];
assert.strictEqual(U.score(ot), 'Australia needed 52 more runs to win, with one wicket left.');
assert.strictEqual(ot.fav, 'England');
assert(ot.top > 90 && U.verdict(ot).startsWith('England'));
assert.strictEqual(U.score(famous['Mumbai 2011']), 'The scores were level: India needed one more run, with one wicket left.');
assert.strictEqual(U.score(famous['Cardiff 2009']), 'England were 13 runs ahead in their second innings, with one wicket left.');
assert(U.series(D, famous['Cardiff 2009']).startsWith('England won the series 2–1, with 2 draws.'));

for (const t of all) {
  const words = U.score(t) + U.verdict(t) + U.series(D, t);
  assert(!/undefined|NaN|null/.test(words), words);
  assert(t.lo <= t.p && t.p <= t.hi, t.date);
  assert(t.top >= 50 && t.down >= 0 && t.down < 10);
}
assert(U.find(all, 'england v australia 2005').some((t) => t.i === ot.i));
assert(U.find(all, 'lords').length > 10 && U.find(all, "Lord's").length === U.find(all, 'lords').length);
assert.strictEqual(U.find(all, '  ').length, 0);
assert.strictEqual(U.find(all, 'zzz').length, 0);

const lists = [0, 1, 2].map((k) => U.stolen(all, k));
assert.strictEqual(lists.flat().length, all.filter((t) => t.top >= 90).length);          // every one-sided draw in one list, once
assert.strictEqual(new Set(lists.flat().map((t) => t.i)).size, lists.flat().length);
const F = U.flips(D);
assert(F.length > 20 && F.every((x) => x.s[4] !== x.s[5]));
F.forEach((x) => assert(!/undefined|NaN/.test(Object.values(U.flip(D, x)).join())));
console.log(`${all.length} drawn Tests, ${F.length} series turned: all read well`);
