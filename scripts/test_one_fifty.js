// node scripts/test_one_fifty.js: the words and the axis of One Hundred and Fifty
const assert = require('assert');
const T = require('../assets/one-fifty.js');
const D = JSON.parse(require('fs').readFileSync(require('path').join(__dirname, '../data/one-fifty/page.json'), 'utf8'));
const last = D.years[D.years.length - 1][0];
assert.deepStrictEqual(T.span(1880, last), [1877, 1889]);
assert.deepStrictEqual(T.span(2020, 2026), [2020, 2026]);
// every year of every Test is in exactly one chapter, and the chapters add up
const sums = D.chapters.map((c) => { const [a, b] = T.span(c.d, last); return D.years.reduce((s, r) => s + (r[0] >= a && r[0] <= b ? r[1] : 0), 0); });
assert.deepStrictEqual(sums, D.chapters.map((c) => c.tests));
assert.strictEqual(sums.reduce((a, b) => a + b), D.tests);
for (const bad of ['', '18', '1876', String(last + 1), 'abcd', '19 9', null]) assert.strictEqual(T.born(bad, D.years), null);
assert.match(T.born('1943', D.years).words, /^No Test was played in 1943\. There have been [\d,]+ since: \d\d in every 100 ever played\.$/);
assert.strictEqual(T.born(String(last), D.years).words.endsWith('That’s the latest year we have.'), true);
for (let y = 1877; y <= last; y++) {
  const b = T.born(String(y), D.years), n = (D.years.find((r) => r[0] === y) || [0, 0])[1], since = D.years.filter((r) => r[0] > y).reduce((s, r) => s + r[1], 0);
  assert.strictEqual(b.y, y);
  assert(b.words.startsWith(n ? `${n} Test` : 'No Test'));
  if (since) assert(b.words.includes(` ${since.toLocaleString('en-GB')} since`));
}
for (const [k, m] of Object.entries(D.measures)) {
  assert.strictEqual(m.decades.length, D.chapters.length);
  const t = T.ticks(Math.max(...m.decades, ...m.years.map((r) => r[1])) * 1.04);
  assert(t.length >= 3 && t.length <= 5, `${k}: ${t}`);
}
assert.strictEqual(T.say(47.3, {dp: 0, unit: '%'}), '47%');
assert.strictEqual(T.say(3.04, {dp: 1, unit: 'runs'}), '3.0');
console.log('one-fifty: all right');
