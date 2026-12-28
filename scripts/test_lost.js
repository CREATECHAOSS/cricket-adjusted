// The Lost Years page's own sums (assets/lost-years.js) on the published files. Run by test_lost.py.
const assert = require('assert'), fs = require('fs'), path = require('path');
const read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'lost-years', f + '.json'), 'utf8'));
const {record, losses, lines, KINDS} = require('../assets/lost-years.js'), {gaps} = read('lost'), top = read('top');
const r = record(top.R, gaps, 'R', 20);
assert(r.every((x, i) => !i || r[i - 1].range[1] >= x.range[1]));
assert.strictEqual(new Set(r.map((x) => x.id)).size, 20);
assert.strictEqual(r[0].name, 'Sachin Tendulkar');
for (const x of r) assert(x.g ? x.range[0] >= x.real : x.range[0] === x.real && x.range[2] === x.real);
for (const k of Object.keys(KINDS)) assert(losses(gaps, k, 'R', 10).length >= 5, k);
const kinds = Object.values(KINDS).flatMap((k) => k[1]);
assert(gaps.every((g) => kinds.includes(g.kind)));
for (const g of gaps) for (const k of ['R', 'W']) {
  if (!g[k]) continue;
  const l = lines(g, k);
  assert.strictEqual(l.total, g.tot[k === 'R' ? 1 : 2], g.n);
  l.fan.forEach((f, i) => assert.strictEqual(f[f.length - 1][1], l.total + g[k].v[i], g.n));
  assert(l.real.every((p, i) => !i || (p[0] >= l.real[i - 1][0] && p[1] >= l.real[i - 1][1])), g.n);
}
console.log('ok');
