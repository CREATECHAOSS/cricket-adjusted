// What the Myth Lab page says and asks, on the published results. Run by test_myths_words.py, or: node scripts/test_myths.js
const assert = require('assert'), fs = require('fs'), path = require('path');
const C = require('../assets/myths-core.js'), data = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'myths', 'results.json'), 'utf8'));
const M = C.Myths(data);

// Words
for (const t of M.trials) {
  assert(C.VERDICTS[t.verdict], t.verdict);
  const said = [C.size(t), C.range(t), M.why(t)].join(' ');
  assert(!/undefined|NaN|null|\{/.test(said), `${t.claim}: ${said}`);
  if (t.win != null && Math.abs(t.win) >= .05) assert(C.size(t).includes(C.num(t.win)), t.claim);
  assert(C.settled(t) || /guess/.test(C.size(t)) || t.win == null, `${t.claim}: an unsettled size must say so`);
}
assert.deepStrictEqual([C.num(9.96), C.num(-0.04), C.signed(-3.21), C.signed(12.6), C.signed(.01)], ['10', '0.0', '−3.2', '+13', '0']);

// Drawings: the result sits on the side its sign says, the grey middle ends where "too small to matter" does, and nothing leaves the frame
for (const t of M.trials) {
  const at = C.place(t.est, t.tiny);
  assert(at >= 0 && at <= 100 && Math.sign(at - 50) === Math.sign(t.est), t.claim);
  const s = C.slices(t);
  assert.strictEqual(!s, !t.bars.length);
  if (!s) continue;
  for (const r of s.rows) {
    assert([r.at, r.lo, r.hi, r.before ?? 50].every((x) => x >= 0 && x <= 100) && r.lo <= r.at && r.at <= r.hi, `${t.claim} ${r.name}`);
    assert(r.at > 0 && r.at < 100 || s.rows.length > 1, t.claim);
  }
  assert(s.ticks.length >= 2 && s.ticks.length <= 8, `${t.claim}: ${s.ticks.length} ticks`);
  const order = t.bars.map((b, i) => [b[1], s.rows[i].at]).sort((a, b) => a[0] - b[0]).map((x) => x[1]);
  assert.deepStrictEqual(order, order.slice().sort((a, b) => a - b), `${t.claim}: out of order`);
}
assert.strictEqual(C.place(1, 1), 60);

const known = data.claims.find((c) => c.id === 'chemistry').trials;
assert(known.every((t) => /^Chance covers (all )?\d/.test(C.lucky(t))));
assert.strictEqual(C.lucky({pairs: [['a', 1, 40, 30, 9], ['b', 1, 40, 35, 9]]}), 'Chance covers 1 of these 2.');

// Questions: ten different sayings with a clear answer, a mix of all three, the same for the same seed, none given away at the top of the page
const seen = new Set();
for (let seed = 1; seed <= 300; seed++) {
  const l = M.ask(seed, 10), n = (v) => l.filter((t) => t.verdict === v).length;
  assert.strictEqual(new Set(l.map((t) => t.claim)).size, 10);
  assert.deepStrictEqual([n('true'), n('false'), n('backwards')], [4, 3, 3]);
  assert(!l.some((t) => M.costly.some((c) => c.claim === t.claim)));
  l.forEach((t) => seen.add(`${t.claim} ${t.fmt}`));
}
assert.strictEqual(seen.size, M.askable.length, 'every question can come up');
assert.deepStrictEqual(M.ask(7, 10).map((t) => t.claim), M.ask(7, 10).map((t) => t.claim));

// The wall
assert.strictEqual(M.wall({}).length, data.claims.length);
assert.strictEqual(M.wall({fmt: 'ODI'}).reduce((n, x) => n + x.trials.length, 0), M.trials.filter((t) => t.fmt === 'ODI').length);
for (const v of Object.keys(C.VERDICTS)) assert.strictEqual(M.wall({verdict: v}).reduce((n, x) => n + x.trials.length, 0), data.counts[v]);
assert(M.wall({least: 1}).every((x) => x.trials.every((t) => C.settled(t) && Math.abs(t.win) >= 1)));
const tops = M.wall({}).filter((x) => x.clear).map((x) => x.top);
assert.deepStrictEqual(tops, tops.slice().sort((a, b) => b - a));
assert.deepStrictEqual(M.wall({text: "he's his bunny"}).map((x) => x.claim.id), ['bunnies']);
assert(M.heard.every((t) => t.verdict === 'backwards') && M.worth.every((t) => t.verdict === 'true') && M.wasted.every((t) => t.verdict === 'false' && t.of.act));
assert.strictEqual(C.share([true, false, true], 'u').split('\n')[1], '🟩🟥🟩');
