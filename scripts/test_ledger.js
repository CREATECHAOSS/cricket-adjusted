// The Ledger page's own sums (assets/ledger.js) against ledger_model.py's, sent by test_ledger.py.
const assert = require('assert'), fs = require('fs'), path = require('path');
const {chances, percents, pct, find, current, name, COMPS} = require('../assets/ledger.js');
const M = JSON.parse(fs.readFileSync(path.join(__dirname, '../data/ledger/frozen/2027Q1-matches.json'), 'utf8'));
for (const [g, a, b, at, ours, guess] of JSON.parse(fs.readFileSync(0, 'utf8'))) {
  const got = chances(g, M.groups[g], a, b, at);
  [ours, guess].forEach((p, k) => p.forEach((v, i) => assert(Math.abs(v - got[k][i]) < 1e-9, `${g} ${a} ${b}`)));
}
assert.deepStrictEqual(percents([1 / 3, 1 / 3, 1 / 3]).reduce((x, y) => x + y), 100);
assert.deepStrictEqual(percents([.599, 0, .401]), [60, 0, 40]);
assert.deepStrictEqual([.004, .5, .996].map(pct), ['under 1%', '50%', 'over 99%']);
assert.strictEqual(find([{find: 'JE Root Joe Root'}, {find: 'MP Kuhnemann'}], 'joe roó').length, 1);
const E = [{kind: 'matches', first: '2027-04-01', last: '2027-06-30'}, {kind: 'matches', first: '2027-01-01', last: '2027-03-31'}, {kind: 'men'}];
assert.deepStrictEqual(['2026-12-28', '2027-03-31', '2027-04-01', '2028-01-01'].map((d) => current(E, d).first), ['2027-01-01', '2027-01-01', '2027-04-01', '2027-04-01']);
assert.strictEqual(name('IPL|Royal Challengers Bangalore'), 'Royal Challengers Bengaluru');
Object.keys(M.groups.LEAGUES.sides).forEach((k) => assert(COMPS[k.split('|')[0]], k));
