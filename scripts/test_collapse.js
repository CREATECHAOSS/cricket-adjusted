// The Collapse page's helpers (assets/collapse.js), and that every published innings hangs together.
const assert = require('assert'), fs = require('fs'), path = require('path');
const {oneIn, pct, steps, state} = require('../assets/collapse.js');
assert.deepStrictEqual([oneIn(.0001024), oneIn(1 / 5882), oneIn(.0909)], ['1 in 9,800', '1 in 5,900', '1 in 11']);
assert.strictEqual(oneIn(1 / 10001, 1 / 10001), 'rarer than 1 in 10,000');
assert.deepStrictEqual([-.63, 4.85, 6, 0].map(pct), ['−0.6%', '+4.9%', '+6%', '0%']);
assert.strictEqual(steps([3, 5], 9, (x) => x, (y) => -y), 'M0 0H3V-1H5V-2H9');
const d = path.join(__dirname, '../data/collapse');
const list = JSON.parse(fs.readFileSync(path.join(d, 'innings.json'), 'utf8')), page = JSON.parse(fs.readFileSync(path.join(d, 'page.json'), 'utf8'));
for (const g of list) {
  const a = g.falls[g.first], z = g.falls[g.first + g.n - 1], who = `${g.side} ${g.date}`;
  assert(a && z, who);
  assert(Math.abs(z[0] - a[0] - g.balls) <= 1 && z[1] - a[1] === g.runs, who);          // a run-out off a wide can count to the ball either side
  assert(g.luck.length === 100 && g.chance.length <= 1300 && g.chance.every((v) => v > 0 && v < 500), who);
  assert.strictEqual(state(g, g.chance.length).down, g.falls.filter((f) => f[0] <= g.chance.length).length);
}
assert.strictEqual(state(list[0], 1e6).down, list[0].falls.length);
for (const r of page.worst) assert(r[9] - r[7] === r[6] && r[10] - r[8] + 1 === r[5] && r[11] < .002, r.join());
assert(page.sides.every((s) => s[5] <= s[4] + 1 && s[4] <= s[6] + 1 && s[2] >= 20));
console.log('ok');
