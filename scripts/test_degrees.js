// The search and the puzzle's rules, on the page's own file: node scripts/test_degrees.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path');
const C = require('../assets/degrees-core.js');
(async () => {
  const w = await C.unpack(fs.readFileSync(path.join(__dirname, '../data/degrees/web.bin')));
  const one = (s) => C.search(w, s, 1)[0];
  const kohli = one('virat kohli'), don = one('don bradman');
  assert.equal(w.names[don], 'Donald Bradman');
  assert.match(w.names[one('wg grace')], /Grace/);
  assert.match(w.names[one('KALLIS')], /Kallis/);
  assert.deepEqual(C.search(w, '  '), []);
  assert.deepEqual(C.search(w, 'zzzz'), []);
  for (const opp of [false, true]) {
    const c = C.chain(w, kohli, don, opp), back = C.chain(w, don, kohli, opp);
    assert.equal(c.steps, back.steps); assert.equal(c.ways, back.ways);
    c.links.forEach((x, i) => { assert(x.length); assert(opp || x.every((y) => y.same)); assert(C.near(w, c.men[i], opp).get(c.men[i + 1]) >= x.length); });
    assert.equal(new Set(c.men).size, c.steps + 1);
    assert.equal(C.far(w, don, opp)[kohli], c.steps);
  }
  assert.equal(C.chain(w, kohli, kohli, false).steps, 0);
  // two men with no chain of teammates, though opponents join them
  const d = C.far(w, don, false), lost = d.indexOf(-1);
  assert.equal(C.chain(w, lost, don, false), null);
  assert(C.chain(w, lost, don, true).steps > 0);
  // every puzzle can be done, and isn't given away by the first man
  w.puzzles.forEach(([a, b]) => { const n = C.far(w, a, false)[b]; assert(n >= 2 && n <= 8, `${w.names[a]} ${w.names[b]} ${n}`); });
  assert.equal(C.dayNo('2026-12-30', '2026-12-30'), 1);
  assert.equal(C.dayNo('2026-12-30', '2027-01-02'), 4);
  assert.equal(C.dayNo('2026-12-30', '2026-12-29'), 1);
  assert.deepEqual(C.puzzle(w, w.puzzles.length + 1), w.puzzles[0]);
  assert.equal(C.share(3, 4, {steps: 5, wrong: 2, hints: 0}, 'u'), 'Six Degrees of Bradman 3: 5 steps, fewest 4\n🟩🟩🟩🟩🟨 ✖2\nu');
  let r = C.tally(undefined, 1, 4, {steps: 4, hints: 0});
  r = C.tally(r, 2, 4, {steps: 4, hints: 1});
  assert.deepEqual([r.played, r.days, r.perfect], [2, 2, 1]);
  assert.deepEqual(C.tally(r, 2, 4, {steps: 4, hints: 0}), r);
  assert.equal(C.tally(r, 5, 4, {steps: 6, hints: 0}).days, 1);
  console.log('ok');
})().catch((e) => { console.error(e); process.exit(1); });
