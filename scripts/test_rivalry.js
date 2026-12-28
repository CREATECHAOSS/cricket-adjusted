// The Rivalry Engine's sums and words, on the page's own files.
const assert = require('node:assert'), fs = require('node:fs'), path = require('node:path');
const C = require('../assets/rivalry-core.js'), F = {}, met = {};
for (const [f] of C.FORMATS) for (const [k, n] of [[F, f], [met, `met-${f}`]]) k[f] = JSON.parse(fs.readFileSync(path.join(__dirname, '../data/rivalry', `${n}.json`), 'utf8'));
const go = (f, a, b, y, n = 100) => { const d = F[f], A = d.men[C.man(d, a, C.BAT)], B = d.men[C.man(d, b, C.BOWL)]; assert(A && B, `${a} ${b}`); return [C.meet(d, A, B, y, n), A, B]; };

// the count's range: 80% of it is inside, and it closes on a plain Poisson count as the doubt goes
assert.equal(C.quantile(.5, 10, 1e6), 10);
assert.equal(C.quantile(.1, 10, 1e6), 6);
assert.equal(C.quantile(.9, 10, 1e6), 14);
assert(C.quantile(.9, 10, 2) > 18);
assert.equal(C.quantile(.9, 0, 5), 0);

// old players known from scorecards must be much less certain than men we have ball by ball
const [old] = go('TEST', 'donald-bradman', 'shane-warne', 2000), [now] = go('TEST', 'virat-kohli', 'james-anderson', 2018);
const wide = (m) => Math.log(m.average.high / m.average.low);
assert(wide(old) > 1.4 * wide(now), `${wide(old)} ${wide(now)}`);
assert(old.average.rate > now.average.rate && old.average.rate > 1.5 * old.average.usual);

// every pair in every format gives sane numbers, and more balls bring more of both
for (const [f] of C.FORMATS) {
  const d = F[f], bats = d.men.filter((m) => m[C.BAT]), bowls = d.men.filter((m) => m[C.BOWL]), y = d.years[d.years.length - 1][0];
  for (let k = 0; k < 4000; k += 1) {
    const a = bats[(k * 7919) % bats.length], b = bowls[(k * 104729) % bowls.length], m = C.meet(d, a, b, y, 100);
    assert(m.runs.mu > 5 && m.runs.mu < 330, `${f} ${a[0]} ${b[0]} ${m.runs.mu}`);
    assert(m.wickets.mu > .2 && m.wickets.mu < 25, `${f} ${a[0]} ${b[0]} ${m.wickets.mu}`);
    assert(m.runs.from <= m.runs.mu && m.runs.mu <= m.runs.to + 1 && m.average.low < m.average.rate && m.average.rate < m.average.high);
    for (const t of C.basis(d, a, b, f)) assert(!/\b(undefined|NaN|null)\b/.test(t), t);
  }
  assert.equal(new Set(d.men.map((m) => m[1])).size, d.men.length, 'two men at one address');
  for (const [i, rows] of Object.entries(met[f])) for (const r of rows) assert(d.men[i][C.BAT] && d.men[r[0]][C.BOWL] && r[1] >= d.least);
}
// in ODIs the test left the bowler out of dismissals
const [x, , B1] = go('ODI', 'virat-kohli', 'mitchell-starc', 2020), [y, , B2] = go('ODI', 'virat-kohli', 'james-anderson', 2020);
assert.equal(x.wickets.mu, y.wickets.mu); assert.notEqual(B1[1], B2[1]);

// real meetings
const said = (f, a, b) => { const d = F[f], i = C.man(d, a, C.BAT), j = C.man(d, b, C.BOWL); return C.met(d, (met[f][i] || []).find((r) => r[0] === j), d.men[i], d.men[j], f).join(' '); };
assert.match(said('TEST', 'virat-kohli', 'james-anderson'), /710 balls .* 305 runs and was out 7 times/);
assert.match(said('TEST', 'donald-bradman', 'shane-warne'), /never played at the same time/);

// addresses go there and back
const s = {fmt: 'ODI', bat: 'viv-richards', bowl: '~some-one', year: 1986, balls: 300};
assert.deepEqual(C.parse(C.address(s)), s);
assert.deepEqual(C.parse('#joe-root+pat-cummins'), {fmt: null, bat: 'joe-root', bowl: 'pat-cummins', year: null, balls: 100});
assert.equal(C.parse('#test+joe-root'), null);
assert.equal(C.parse(''), null);
console.log('rivalry: all good');
