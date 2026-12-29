// The Second Screen: whole past matches played through assets/watch-core.js, every step held to the source formulas (scripts/watch_replay.py), and what a reader may type.
//   python scripts/test_watch.py         works out what a few matches should say, then runs this
'use strict';
const fs = require('fs'), path = require('path'), assert = require('assert');
const at = (p) => path.join(__dirname, '..', p), json = (p) => JSON.parse(fs.readFileSync(at(p), 'utf8'));
const C = require('../assets/watch-core.js'), E = require('../assets/echoes-core.js'), Long = require('../assets/long-game-core.js'), Rain = require('../assets/rain-engine.js');
const L = { ask: Long.table(json('data/long-game/table.json')), R: Rain.make(json('data/rain/rain.json')), K: json('data/watch/check.json') };
const file = process.argv[2] ? path.resolve(process.argv[2]) : at('data/watch/replays.json'), all = JSON.parse(fs.readFileSync(file, 'utf8'));
const near = (a, b, by, what) => assert(Math.abs(a - b) <= by, `${what}: ${a} against ${b}`);

let steps = 0, sums = 0, echoes = 0, short = 0;
for (const m of all) {
  const start = C.unpack(m.f, m.start), run = C.play(start, m.log), who = `${m.f} ${m.id}`;
  assert.strictEqual(run.log.join(''), m.log, `${who}: a ball was refused`);
  for (const [j, [i, inn, bat, r, w, n, x]] of m.steps.entries()) {
    const s = run.at[i], want = m.want ? m.want[j] : null;
    assert.deepStrictEqual([s.inn, s.bat, s.r, s.w, m.f === 'TEST' ? s.left : s.n], [inn, bat, r, w, n], `${who} step ${i}`);
    assert.strictEqual(m.f === 'TEST' ? s.lead : s.t || 0, x, `${who} step ${i}: target or lead`);
    steps++;
    if (m.f === 'TEST' && want && want.length) { const p = C.test(L.ask, s); [p.bat, p.draw, p.bowl].forEach((v, k) => near(v, want[k], 2e-6, `${who} step ${i}`)); sums++; }
    if (m.f === 'T20' && want) {
      const g = C.t20(L.R, L.K, s);
      assert.strictEqual(!!g, want.length > 0, `${who} step ${i}: when it speaks`);
      if (g) { near(inn ? g.lead : g.total, want[0], 2e-4, `${who} step ${i}`); assert.strictEqual(g.chance !== undefined, want.length > 1); if (want.length > 1) near(g.chance, want[1], 2e-6, who); sums++; }
    }
    // Echoes' own page, asked in its own words, is asked the same thing
    const q = C.echo(m, s);
    if (q && !(i % 5)) {
      const words = C.ask(q), p = E.parse(words);
      assert.deepStrictEqual([p.fmt, p.comp, p.inn, p.runs, p.down, p.over, p.target], [q.fmt, q.comp, q.inn, q.runs, q.down, q.over, q.target], words);
      echoes++;
    }
    for (const [what, a, b] of C.swings(L, s)) assert(Number.isFinite(a) && Number.isFinite(b), `${who} step ${i} ${what}`);
  }
  let end = C.over(run.at[run.at.length - 1]);
  if (!end && !m.drawn) { const s = run.at[run.at.length - 1]; assert(C.may(s, 'E'), `${who}: not over at ${s.r}/${s.w}`); end = C.over(C.next(s, 'E')); short++; }
  if (m.drawn) assert(!end || end.won === null, `${who}: drawn`); else assert.strictEqual(end && end.won, m.won, `${who}: who won`);
  // kept, shared and opened again it is the same match
  const again = C.open(C.write({ ...m, start, log: run.log }));
  assert.deepStrictEqual(C.play(again.start, again.log.join('')).at, run.at, `${who}: kept`);
  const last = run.at[run.at.length - 1], sent = C.open(C.link({ ...m, start, log: run.log }, last)), there = C.play(sent.start, sent.log.join('')).at;
  assert.deepStrictEqual(there[there.length - 1], last, `${who}: shared`);
}

// what a reader types
const T = (o) => C.read({ f: 'T20', inn: 0, bat: 0, r: '87', w: '4', overs: '12', t: '', ...o }), Q = (o) => C.read({ f: 'TEST', inn: 1, bat: 1, r: '120', w: '3', lead: '200', way: 'behind', day: 2, session: 2, gone: '10', ...o });
assert.deepStrictEqual(T({}), { f: 'T20', inn: 0, bat: 0, r: 87, w: 4, n: 72 });
assert.strictEqual(T({ overs: '12.3' }).n, 75);
for (const [q, box] of [[{ r: '' }, 'r'], [{ r: '-4' }, 'r'], [{ r: '8.5' }, 'r'], [{ w: '11' }, 'w'], [{ w: 'x' }, 'w'], [{ overs: '12.7' }, 'overs'], [{ overs: '21' }, 'overs'], [{ overs: '' }, 'overs'], [{ r: '300', overs: '10' }, 'r'], [{ w: '4', overs: '0.2', r: '3' }, 'w'],
  [{ inn: 1 }, 't'], [{ inn: 1, t: '80' }, 't'], [{ inn: 1, t: '180', overs: '20' }, 'overs'], [{ inn: 1, t: '180', w: '10' }, 'w'], [{ inn: 1, t: '9999' }, 't']]) assert.strictEqual(T(q).at, box, JSON.stringify(q));
assert.deepStrictEqual(Q({}), { f: 'TEST', inn: 1, bat: 1, r: 120, w: 3, n: 0, left: 2700 - 6 * 130, lead: -200 });
assert.strictEqual(Q({ inn: 3, lead: '73' }).lead, -72);
for (const [q, box] of [[{ lead: '' }, 'lead'], [{ way: 'ahead' }, 'lead'], [{ inn: 3, lead: '0' }, 'lead'], [{ day: 1, session: 1, gone: '0' }, 'day'], [{ day: 1, session: 1, gone: '3' }, 'day'], [{ gone: '60' }, 'gone'], [{ w: '10' }, 'w'], [{ lead: '1500' }, 'lead']]) assert.strictEqual(Q(q).at, box, JSON.stringify(q));

// buttons that mean nothing do nothing, and bad links open nothing
const s0 = C.unpack('T20', '0.0.0.0.0...');
assert(!C.may(s0, 'N') && !C.may(s0, 'm') && !C.may(s0, 'F') && !C.may(s0, '9'));
assert.strictEqual(C.play(s0, 'WWWWWWWWWWWW4').at.length, 11);
for (const bad of ['', 'x', '1~T20~IPL~A~B~0.0.0.0.0..~', '1~T20~IPL~A~B~0.0.10.11.60...~4', '1~TEST~TEST~A~B~5.0.0.0.0..0.2700~', '1~T20~IPL~%E0%A4%A~B~0.0.0.0.0...~4', '2~T20~IPL~A~B~0.0.0.0.0...~4']) assert.strictEqual(C.open(bad), null, bad);
assert.deepStrictEqual(C.open('1~T20~ZZZ~%3Cb%3EA~~0.0.0.0.0...~4zW').names, ['bA', 'Side two']);

for (let n = 0; n <= L.K.quiet; n++) assert(!C.shown(L.K, n));
// a chance is shown only where it passed its check, and a wicket never helps the side batting
for (const [k, v] of Object.entries(L.K.parts)) { const r = /^(\d+)-(\d+)$/.exec(k); if (r) for (const n of [Math.max(+r[1], L.K.quiet + 1), +r[2]]) assert.strictEqual(C.shown(L.K, n), v.shown, k); }
for (const n of [30, 60, 90, 110]) for (const w of [0, 3, 6, 8]) {
  const c = { f: 'T20', bat: 1, inn: 1, r: n + 10, w, n, t: 175 }, f = { f: 'T20', bat: 0, inn: 0, r: n + 10, w, n };
  assert(C.t20(L.R, L.K, { ...c, w: w + 1 }).lead < C.t20(L.R, L.K, c).lead && C.t20(L.R, L.K, { ...f, w: w + 1 }).total < C.t20(L.R, L.K, f).total);
  const even = C.t20(L.R, L.K, c); near(L.R.chance(120 - n, w, 175 - c.r + even.lead, 175), .5, 1e-6, 'an even match');
}
const v = C.level(L.ask, { f: 'TEST', inn: 2, bat: 0, r: 50, w: 2, n: 0, lead: 60, left: 1080 }), p = L.ask(2, v, 2, 180);
near(p.win, p.lose, .02, 'level');
console.log(`ok: ${all.length} matches, ${steps} steps, ${sums} of them with figures, ${echoes} asked of Echoes, ${short} ended a man short`);
