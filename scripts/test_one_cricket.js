// One Cricket's page logic, on the published file. Run by test_one_cricket.py, or: node scripts/test_one_cricket.js
const assert = require('assert'), fs = require('fs'), path = require('path');
const C = require('../assets/one-cricket-core.js'), file = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'one-cricket', 'bowlers.json')));
const O = C.OneCricket(file), T = file.meta.comps.length;
const bumrah = O.named('JJ Bumrah'), rashid = O.named('Rashid Khan');

for (const p of O.men) {
  assert(p.name && p.side && p.comp.length === 5 * T && p.phase.length === 5 * file.meta.phases.length && p.print.length === 9 && p.print.every((x) => x > 0), p.name);
  for (const v of ['comp', 'phase']) for (const c of O.cells(p, v)) {
    assert(c.f > .4 && c.f < 2 && c.lo < c.f && c.f < c.hi && c.cost > 2, `${p.name} ${c.name}`);
    assert.strictEqual(c.real !== null, c.balls >= file.meta.played, `${p.name} ${c.name}`);
  }
}
assert.strictEqual(O.cells(bumrah, 'comp').length, T);
assert.strictEqual(O.cells(bumrah, 'phase').length, 8);

// Four men in five inside their range, everywhere there are enough of them
for (let t = 0; t < T; t++) {
  const z = O.men.map((p) => O.cells(p, 'comp')[t]).filter((c) => c.real !== null).map((c) => Math.abs(c.z) < C.FOUR_IN_FIVE);
  if (z.length >= 100) assert(z.filter(Boolean).length / z.length > .785, `${file.meta.comps[t]} ${z.filter(Boolean).length / z.length}`);
}

// Nobody is listed as never having bowled somewhere he has, even in a match this data lacks
assert(rashid.seen.every(Boolean) && O.cells(rashid, 'comp').slice(0, 3).every((c) => c.elsewhere));
for (let t = 0; t < T; t++) {
  const l = O.never(t, false, 50);
  assert(l.length >= 10 && l.every(({p, c}, i) => c.balls === 0 && p.balls >= C.ENOUGH && !(t < 3 && p.seen[t]) && (!i || c.f >= l[i - 1].c.f)));
  assert(O.never(t, true, 50).every(({p}) => p.last >= C.RECENT));
}
for (const [t, way] of [[0, -1], [0, 1], [1, -1], [3, -1]]) assert(O.odd(t, way).every(({c}) => c.balls >= C.STEADY && c.z * way > C.FOUR_IN_FIVE));
assert(O.odd(0, -1).length > 3);

const l = O.twins(bumrah);
assert(l.length === 5 && l.every((x, i) => x.p !== bumrah && (!i || x.d >= l[i - 1].d)));
assert.strictEqual(O.find('bumrah')[0], bumrah);
assert.deepStrictEqual(O.find('  '), []);
assert.deepStrictEqual(O.find('zzzz'), []);
const s = O.surprise(bumrah);
assert(s === null || Math.abs(s.z) > C.FOUR_IN_FIVE);
console.log(`ok, ${O.men.length} bowlers`);
