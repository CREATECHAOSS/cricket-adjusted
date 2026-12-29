// The Unluckiest Cricketers' words, on made-up men and on every real one. Run by test_unlucky.py.
const assert = require('assert'), U = require('../assets/unlucky.js'), P = require('../data/unlucky/page.json'), M = require('../data/unlucky/men.json');
const F = {a: .5, b: 2, quarter: 10, chance: {unlucky: [[4, 1.2, 3]], lucky: [[2, 1.2, 3]]}};
const r = U.man([50, 10, 10, 2.5, -40, -20, 1990, 2000, 0, 95, 0], F);
assert.deepStrictEqual([r.lost, r.share, Math.round(r.usual)], [30, 30, 60]);
assert.strictEqual(U.story(r), 'He gave 2.5 wins more than a stand-in would: more a match than 95 in 100 regulars. His side won 10, drew or tied 10 and lost 30. Men who gave as much a match win about 60%. He was 20 to 40 points short of that.');
assert.strictEqual(U.gap({lo: -3, hi: 4}), 'That’s too close to call: he could be anywhere from 3 points short to 4 above.');
assert.strictEqual(U.gap({lo: 2, hi: 9}), 'He was 2 to 9 points above that.');
assert(/^Of the 10 Test regulars who gave most a match, 4 won .* about 1 would, and rarely over 3\. That’s more than luck/.test(U.chance(F, 'unlucky', 'Test regulars')));
assert(/could explain them all\.$/.test(U.chance(F, 'lucky', 'Test regulars')));
assert.strictEqual(U.figures(1, 2, 30), '1 run and 2 for 30'); assert.strictEqual(U.figures(null, 2, 30), '2 for 30');
for (const [, n, v] of M.men) for (const [k] of U.FORMATS) if (v[k]) {
  const x = U.man(v[k], P.formats[k]), s = U.story(x);
  assert(!/\b(undefined|null|NaN|Infinity)\b|--|-\d/.test(s), n + s);
  assert(x.lost >= 0 && x.won + x.drew + x.lost === x.n, n);
}
for (const [k, , one] of U.FORMATS) {
  const f = P.formats[k];
  for (const p of f.unlucky) assert(/points short of that/.test(U.story(U.man(P.people[p][1][k], f))));
  for (const p of f.lucky) assert(/points above that/.test(U.story(U.man(P.people[p][1][k], f))));
  console.error(U.chance(f, 'unlucky', `${one} regulars`), '\n', U.chance(f, 'lucky', `${one} regulars`));
}
console.log('ok');
