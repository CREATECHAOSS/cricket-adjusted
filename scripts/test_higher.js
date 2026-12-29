// The rules of Higher or Lower: node scripts/test_higher.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), C = require('../assets/higher-core.js');
const read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data/higher', f), 'utf8'));
(async () => {
  const D = read('days.json');
  assert.equal(C.dayNo('2026-12-29', '2026-12-29'), 1);
  assert.equal(C.dayNo('2026-12-29', '2027-03-29'), 91);          // over a change of the clocks
  assert.equal(C.iso(new Date(2027, 0, 5, 23, 59)), '2027-01-05');
  const [day, text] = Object.entries(D.days)[0], ten = await C.unpack(text);
  assert.equal(ten.length, 10);
  assert.ok(ten.every((q) => q.length === 13 && (q[12] === 0 || q[12] === 1)));
  assert.equal(C.side(ten[0], 1).name, ten[0][9]);

  const pool = [];
  for (const f of fs.readdirSync(path.join(__dirname, '../data/higher')).filter((x) => x.startsWith('pool'))) pool.push(...await C.unpack(read(f).q));
  const names = (l) => l.map((q) => q[0] + q[6] + q[9]).join();
  const a = C.draw(pool, '2028-02-01'), b = C.draw(pool, '2028-02-01');
  assert.equal(names(a), names(b));                               // the same for everyone when the file has run out
  assert.notEqual(names(a), names(C.draw(pool, '2028-02-02')));
  assert.equal(a.length, 10);
  assert.ok(a.slice(0, 3).every((q) => q[2] < 9 && q[3] === 1));

  // a long endless run: nothing twice, nobody from the six questions before, easier men first
  const rows = pool.slice(), rnd = C.dice('run'), seen = new Set(), recent = [];
  for (let i = 0; i < 400; i++) {
    const q = C.next(rows, i, recent.slice(-12), rnd), id = C.id(q);
    assert.ok(!seen.has(id)); seen.add(id);
    assert.ok(!recent.slice(-12).includes(q[6]) && !recent.slice(-12).includes(q[9]));
    if (i < 3) assert.equal(q[3], 1);
    recent.push(q[6], q[9]);
  }
  assert.equal(rows.length, pool.length - 400);

  assert.ok(!C.over([true, true]) && C.over([true, false]) && C.over(Array(10).fill(true)));
  const say = C.share(4, [true, true, false], 'https://x/higher/');
  assert.equal(say, 'Higher or Lower 4: 2 of 10\n🟩🟩⬛\nhttps://x/higher/');
  for (const q of ten) assert.ok(!say.includes(q[6]) && !say.includes(q[9]));

  let r = C.tally(undefined, 1, 3);
  r = C.tally(r, 2, 10);
  assert.deepEqual([r.played, r.days, r.best, r.tens, r.most], [2, 2, 10, 1, 2]);
  assert.deepEqual(C.tally(r, 2, 4), r);                          // a day counts once
  r = C.tally(r, 5, 0);
  assert.deepEqual([r.played, r.days, r.most], [3, 1, 2]);        // a missed day ends the row, a bad score doesn't
  console.log('ok');
})().catch((e) => { console.error(e); process.exit(1); });
