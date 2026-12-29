// Against All Odds: the page's words and lists, on the real files.  node scripts/test_odds.js
const assert = require('assert'), O = require('../assets/odds.js'), D = require('../data/odds/page.json'), M = require('../data/odds/men.json');
const shard = (i) => require(`../data/odds/men/${(i % 64).toString(16).padStart(2, '0')}.json`)[i];
const T = M.men.map(O.text), man = (n) => M.men.findIndex((m) => m[0] === n);
const bad = /undefined|NaN|null|Infinity/;

const a = O.own(D, shard(man('Ashton Agar')))[0];
assert.strictEqual(O.feat(a), '98');
assert.strictEqual(O.odds(a), 'Rarer than 1 in 5,000');
assert.strictEqual(O.where(a), 'Australia v England, Test, 10 July 2013');
assert(O.usual(a).startsWith('He came in last.'));
assert.strictEqual(O.luck({n: 0, cap: 5000, job: 'bat'}, 3), 'Give him 3 innings, and the chance of at least one day this rare is less than 1%.');
assert.strictEqual(O.luck({n: 200, cap: 5000, job: 'bat'}, 200), 'Give him 200 innings, and the chance of at least one day this rare is about 63%.');
assert.strictEqual(O.luck({n: 1, job: 'bat'}, 9), '');

let days = 0;
M.men.forEach((m, i) => {
  const rows = O.own(D, shard(i));
  assert(rows.length, m[0]);
  rows.forEach((d) => {
    days += 1;
    const w = [O.feat(d), O.odds(d), O.where(d), O.usual(d), O.luck(d, d.days)].join(' ');
    assert(!bad.test(w), `${m[0]}: ${w}`);
    assert(d.cap && d.n <= d.cap, m[0]);                                      // nothing rarer than was checked
  });
  for (let k = 1; k < rows.length; k++) assert((rows[k - 1].n || rows[k - 1].cap * 1.1) >= (rows[k].n || rows[k].cap));
});
for (const key of Object.keys(D.lists)) {
  const all = O.top(D, key, -1), E = O.eras(D, key.split('_')[0]);
  assert(!bad.test(O.balance(D, key)) && all.length >= 25);
  all.forEach((d) => assert(O.LEAGUES[d.comp] || d.form !== 'LEAGUE') || assert.strictEqual(d.name.split(' ').pop(), M.men[d.man][0].split(' ').pop()));
  for (let e = 0; e < E.length - 1; e++) O.top(D, key, e).forEach((d) => assert(+d.date.slice(0, 4) > E[e] && +d.date.slice(0, 4) <= E[e + 1]));
}
assert.deepStrictEqual(O.eras(D, 'TEST').slice(1).map((_, i) => O.years(D.eras.TEST, i)), ['Up to 1945', '1946–1979', '1980–1999', '2000 on']);
assert(O.find(T, 'botham').includes(man('Ian Botham')) && O.find(T, 'ian both').length === 1);
assert.strictEqual(O.find(T, ' ').length + O.find(T, 'zzzz').length, 0);
for (const n of ['Ashton Agar', 'Ian Botham', 'VVS Laxman', 'Jim Laker', 'Donald Bradman', 'Rohit Sharma']) assert(man(n) >= 0, n);
console.log(`${M.men.length} men, ${days} days: all read well`);
