// Tests for assets/timeless-core.js on the published data. Run by test_timeless.py, or: node scripts/test_timeless.js
'use strict';
const assert = require('assert/strict'), fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const C = require(path.join(root, 'assets', 'timeless-core.js')), {RUNS} = require(path.join(root, 'assets', 'test-engine.js'));
const read = (f) => JSON.parse(fs.readFileSync(path.join(root, 'data', 'timeless', f), 'utf8')), file = read('players.json'), tables = read('tables.json'), T = C.Timeless(file, tables);
const side = (team, date) => { const g = T.games.find((x) => x.date === date && x.teams.includes(T.teams.indexOf(team))); return g.xi[g.teams.indexOf(T.teams.indexOf(team))].map((i) => T.players[i]); };
const inv = () => side('Australia', '1948-08-14'), windies = () => side('West Indies', '1984-06-14');
const share = (xi, opt, n, seed) => { const rng = C.random(seed); let w = 0; for (let i = 0; i < n; i++) { const m = T.match(xi, {...opt, first: i % 2}, rng); w += m.result === 0 ? 1 : m.result === C.TIE ? 0.5 : 0; } return w / n; };

const tests = {
  'endings() gives the runs and wickets asked for'() {
    for (const [runs, wicket] of [[1, 1], [1.5, 0.4], [0.6, 2.5], [1, 0.3]]) {
      const f = C.endings(tables.base, runs, wicket), p = tables.base.map(Math.exp), q = p.map((x, k) => x * Math.exp(f[k] / 100)), sum = (l) => l.reduce((a, b) => a + b, 0), mean = (l) => l.reduce((s, x, k) => s + x * RUNS[k], 0) / sum(l);
      assert(Math.abs(mean(q) / mean(p) - runs) < 0.01, `runs ${runs}`); assert(Math.abs(q[6] / sum(q) / (p[6] / sum(p)) - wicket) < 0.01, `wickets ${wicket}`);
    }
  },
  'every famous side is there'() { for (const [team, date] of C.FAMOUS) assert.equal(side(team, date).length, 11, `${team} ${date}`); },
  'every real eleven can play'() { for (const g of T.games) for (const x of g.xi) if (x) assert.equal(T.wrong(x.map((i) => T.players[i])), null, g.date); },
  'nobody draws, and the book balances'() {
    const rng = C.random(5);
    for (let i = 0; i < 120; i++) {
      const m = T.match([inv(), windies()], {first: i % 2}, rng), total = [0, 0];
      assert([0, 1, C.TIE].includes(m.result));
      for (const n of m.innings) {
        total[n.team] += n.runs; assert(!n.declared);
        assert.equal(n.runs, n.made.reduce((a, b) => a + b, 0) + n.extras); assert.equal(n.wickets, n.out.filter((x) => x !== null).length);
        assert(n.wickets === 10 || n === m.innings[m.innings.length - 1], 'an innings ended early');
      }
      assert.deepEqual(total, m.totals);
      if (m.result < 2) assert(total[m.result] > total[1 - m.result]); else assert.equal(total[0], total[1]);
    }
  },
  'a side against itself wins half'() { const p = share([inv(), inv()], {}, 1500, 8); assert(Math.abs(p - 0.5) < 0.05, String(p)); },
  'a better standard helps the later side, harder pitches lower the scores'() {
    assert(share([inv(), windies()], {rise: 0}, 700, 2) > share([inv(), windies()], {rise: 0.5}, 700, 2) + 0.1);
    const mean = (level) => { const rng = C.random(4); let s = 0; for (let i = 0; i < 200; i++) s += T.match([inv(), windies()], {level, first: i % 2}, rng).innings[0].runs; return s / 200; };
    assert(mean(18) < 0.8 * mean(T.modern));
  },
  'best elevens are elevens'() {
    for (const team of [null, 'Australia', 'England', 'India', 'Zimbabwe', 'Bangladesh', 'Ireland']) { const xi = T.best({team: team && T.teams.indexOf(team), tests: team === 'Ireland' ? 1 : 20}); assert.equal(T.wrong(xi), null, String(team)); }
    assert(T.best({}).some((q) => q.name === 'Donald Bradman')); assert(T.best({team: T.teams.indexOf('India')}).every((q) => q.team === 'India'));
  },
  'a cup of sixteen: one winner, nobody through on a tie, and better sides win more'() {
    const xis = C.FAMOUS.map(([team, date]) => side(team, date)), rng = C.random(12), won = xis.map(() => 0);
    assert.equal(xis.length, 16);
    let now = xis;
    for (const n of [8, 4, 2, 1]) { const g = T.round(now, {}, rng); assert.equal(g.length, n); g.forEach((x, i) => assert(x.won >> 1 === i && x.m.result < 2 && x.m.totals[x.won % 2] > x.m.totals[1 - x.won % 2])); now = g.map((x) => now[x.won]); }
    const weak = T.best({team: T.teams.indexOf('Zimbabwe')}), strong = T.best({}), field = [strong, ...xis.slice(1, 15), weak];
    for (let i = 0; i < 80; i++) won[T.champion(field, {}, rng)]++;
    assert(won[0] > 20 && won[0] > 4 * won[15], won.join(' '));
  },
  'search finds people'() { assert.equal(T.find('bradman')[0].name, 'Donald Bradman'); assert.equal(T.find('viv rich')[0].name, 'Viv Richards'); assert.deepEqual(T.find('   '), []); assert.deepEqual(T.find('zzzz'), []); },
  'links open the same match-up, and bad ones are refused'() {
    const o = {rise: 0.25, decade: 1930}, p = T.unpack(T.pack([inv(), windies()], o));
    assert.deepEqual(p.xi.map((l) => l.map((q) => q.id)), [inv(), windies()].map((l) => l.map((q) => q.id))); assert.equal(p.rise, 0.25); assert.equal(p.decade, 1930);
    const xi = T.best({team: T.teams.indexOf('India')}); assert.deepEqual(T.unpack(T.pack([xi, inv()], {})).xi[0], xi);                  // some have Cricsheet ids
    for (const bad of ['', '~', 'x~y~0~0', T.pack([inv().slice(1), windies()], o), T.pack([inv().fill(inv()[0]), windies()], o), '__proto__~constructor~0~0']) assert.equal(T.unpack(bad), null, bad);
    assert.equal(T.unpack(T.pack([inv(), windies()], {rise: 9, decade: 1931})).rise, 1);
    assert.equal(T.unpack(T.pack([inv(), windies()], {decade: 1931})).decade, 0);
  },
};
let failed = 0;
for (const [name, run] of Object.entries(tests)) { try { run(); console.log(`ok  ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}: ${e.stack}`); } }
process.exitCode = failed ? 1 : 0;
