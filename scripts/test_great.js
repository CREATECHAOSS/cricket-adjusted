// The Greatest Matches page's own reading of its files (assets/greatest-matches.js). Run by test_great.py.
const assert = require('assert'), fs = require('fs'), path = require('path');
const read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'greatest-matches', f + '.json'), 'utf8'));
const {row, file, pick, decode, pct, SORTS} = require('../assets/greatest-matches.js'), D = read('index'), rows = D.rows.map(row), T = D.names.team;
assert.deepStrictEqual([0, .4, 2.4, 99.6, 100].map(pct), ['0%', 'under 1%', '2%', 'over 99%', '100%']);
assert.strictEqual(new Set(rows.map((r) => r.id)).size, rows.length);
const all = {sort: 'swing', format: '', team: -1, event: -1, year: ''};
for (const s of Object.keys(SORTS)) {
  const l = pick(rows, {...all, sort: s});
  assert(l.length > 8000 && l.every((r, i) => !i || SORTS[s][2](l[i - 1], r) <= 0), s);
}
const wc = pick(rows, {...all, event: D.names.event.indexOf('World Cup 2019')});
assert(wc.length > 25 && wc.length <= 48 && wc.filter((r) => D.names.round[r.round] === 'final').length === 1);
const cup = rows.find((r) => r.id === 'ODI-1144530');
assert(cup.won === 2 && cup.text === 'Tied; England won the tie-break');

// every match opens, and what its file says agrees with its row
const miscounted = [], sets = new Map(), short = {TEST: 0, ODI: 0, T20: 0};
for (const r of rows) {
  const k = file(r);
  if (!sets.has(k)) sets.set(k, read(k));
  const rec = sets.get(k)[r.id.slice(r.id.indexOf('-') + 1)], P = decode(rec, r), n = rec.n.reduce((a, b) => a + b);
  assert.strictEqual(P.length, n + 1, r.id);
  assert.strictEqual(Buffer.from(rec.o, 'base64').length, n * (r.g === 'TEST' ? 4 : 2), r.id);
  assert(P.every((p) => p.a >= 0 && p.d >= 0 && p.a + p.d <= 100.9 && (p.end || (p.out >= 0 && p.out <= 10))), r.id);
  assert(rec.big.every((b) => b[0] < n && b[7] >= 0 && b[8] <= 100.1), r.id);
  if (r.g !== 'TEST') {                                                  // the score read off the balls must give the result in words
    const at = rec.n[0], s = [at - 1, n - 1].map((i) => P[i].runs + (Buffer.from(rec.o, 'base64')[i * 2 + 1] & 15)), m = r.text.match(/won by (\d+) run/);
    if (m ? s[0] - s[1] !== +m[1] : false) miscounted.push(r.id);
    else if (!m) assert(r.won === 2 ? s[0] === s[1] : s[1] > s[0], r.id);
    if (r.won < 2) assert(Math.abs(Math.min(...P.slice(0, -1).map((p) => (r.won ? 100 - p.a : p.a))) - r.low / 10) < .5, r.id);
  }
  short[r.g]++;
}
assert(miscounted.length <= 12, miscounted.join(' '));                    // an umpire let a seventh ball be bowled at the end; it isn't read
assert(short.TEST > 900 && short.ODI > 1700 && short.T20 > 6700);
for (const who of ['bat', 'bowl']) for (const b of D.balls[who]) {
  const r = rows.find((x) => x.id === b[2]);
  assert(r && Math.abs(b[8] - b[7] - b[0]) < .2 && b[9] < decode(sets.get(file(r))[r.id.slice(r.id.indexOf('-') + 1)], r).length, b[2]);
}
assert(D.old.every((o) => T.includes(o[1]) && T.includes(o[2])));
console.log('ok');
