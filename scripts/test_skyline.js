// Checks for assets/skyline-plan.js on every published match. Run by test_skyline.py, or: node scripts/test_skyline.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const asset = (f) => require(path.join(root, 'assets', f)), read = (f) => JSON.parse(fs.readFileSync(path.join(root, 'data', 'replay', f), 'utf8'));
const {Engine, random} = asset('draft-engine.js'), {Replay} = asset('replay-engine.js'), P = asset('skyline-plan.js'), {CITY} = P;
const data = read('matches.json'), E = Engine(data.tables), R = Replay(E, data), sum = (l) => l.reduce((a, b) => a + b, 0), files = {};
const city = (m) => P.plan(R.open(m, (files[m.year] = files[m.year] || read(`${m.year}.json`))[m.id]));
const close = (a, b, why) => assert(Math.abs(a - b) < 1e-6, `${why}: ${a}, not ${b}`);
const tests = {
  'every city adds up to its real scores and wickets'() {
    assert(data.matches.length >= 1201);
    for (const m of data.matches) {
      const p = city(m);
      [0, 1].forEach((k) => {
        const l = p.balls.filter((b) => b.inn === k), standing = l.filter((b) => b.look !== 'wicket');
        assert.strictEqual(sum(l.map((b) => b.runs)), m.totals[k][0], m.id);
        assert.strictEqual(l.filter((b) => b.look === 'wicket').length, m.totals[k][1], m.id);
        assert.deepStrictEqual(l[l.length - 1].score, m.totals[k].slice(0, 2), m.id);
        assert.strictEqual(sum(p.overs[k].map((o) => o.legal)), m.totals[k][2], m.id);
        assert.strictEqual(sum(p.overs[k].map((o) => o.runs)), m.totals[k][0], m.id);
        // and by what is drawn: runs read back off the heights, plus those run while a wicket fell
        close(sum(standing.map((b) => (b.h - CITY.base) / CITY.run)) + sum(l.filter((b) => b.out).map((b) => b.runs)), m.totals[k][0], m.id);
        assert(l.every((b) => (b.look === 'six') === (b.bat === 6 && !b.out) && (b.look === 'four') === (b.bat === 4 && !b.out)), m.id);
      });
      assert.deepStrictEqual(P.scores(p, p.balls.length), m.totals.map((t) => t.slice(0, 2)), m.id);
    }
  },
  'no two buildings touch, and each stands on its own bank and block'() {
    for (const m of data.matches) {
      const p = city(m), seen = new Set();
      for (const b of p.balls) {
        const at = `${b.x.toFixed(2)},${b.z.toFixed(2)}`, x = b.x - P.START - b.over * CITY.pitch;
        assert(!seen.has(at), `${m.id}: two at ${at}`);
        seen.add(at);
        assert(b.inn ? b.z - b.w / 2 > CITY.river : b.z + b.w / 2 < -CITY.river, `${m.id}: in the river`);
        assert(x - b.w / 2 > 0.5 && x + b.w / 2 < CITY.pitch - 0.5, `${m.id}: in the street`);
        assert(b.over < 20 && b.h > 0 && b.ball >= 1, m.id);
      }
      for (const [k, o] of p.overs.entries()) o.forEach((v) => assert(v && v.balls.length && v.balls.every((b) => b.inn === k), m.id));
    }
    assert(CITY.col > CITY.wide && CITY.row > CITY.wide);
  },
  'time runs forward and converts both ways'() {
    for (const m of data.matches.filter((_, i) => i % 40 === 0)) {
      const p = city(m), n = p.balls.length;
      assert.strictEqual(P.ballAt(p, 0), 0);
      close(P.ballAt(p, p.time), n, m.id);
      for (let now = 0; now <= n; now += 0.37) close(P.ballAt(p, P.beatAt(p, now)), now, m.id);
    }
  },
  'every ball has a name'() {
    for (const m of data.matches) for (const b of city(m).balls) assert(!/\b(undefined|null|NaN)\b/.test(P.name(b) + P.mark(b)), `${m.id}: ${P.name(b)}`);
    const p = city(data.matches.find((m) => m.date === '2019-05-12')), l = p.balls[p.balls.length - 1];
    assert.strictEqual(P.name(l), 'Over 20, ball 6: SL Malinga to SN Thakur, SN Thakur is out');
    assert.deepStrictEqual(l.score, [148, 7]);
    assert.strictEqual(p.result, 'Mumbai Indians won by 1 run');
  },
  'the famous matches are what they say'() {
    const l = Object.fromEntries(P.FAMOUS.map(([id]) => [id, city(data.matches.find((m) => m.id === id))])), t = (id) => l[id].row.totals, f = (id) => l[id].balls;
    assert(P.FAMOUS.every(([id, why]) => why.startsWith(l[id].row.date.slice(0, 4)) && (l[id].row.stage === 'Final') === why.includes('final')));
    assert(l['1181768'].row.by[0] === 1 && t('336040')[1][2] === 120 && l['336040'].row.won === 1);
    assert(f('1359487').slice(-5).every((b) => b.look === 'six' && b.batter === 'RK Singh'));
    assert.strictEqual(f('1426280').filter((b) => b.look === 'six').length, 42);
    assert.deepStrictEqual(t('1426268').map((x) => x[0]), [287, 262]);
    assert.strictEqual(sum(f('598027').filter((b) => b.batter === 'CH Gayle').map((b) => b.bat)), 175);
    assert(t('1473468')[0][0] === 111 && l['1473468'].row.won === 0 && t('1082617')[1][0] === 49 && t('1082617')[1][1] === 10);
  },
  'the two sides never share a light'() {
    for (const m of data.matches) { const [a, b] = P.lights(m.sides); assert(P.apart(a, b) >= 120, `${m.sides}: ${a} ${b}`); }
  },
  'a tap finds the building it hits'() {
    const p = city(data.matches[5]), n = p.balls.length;
    for (const b of p.balls) {
      assert.strictEqual(P.pick(p, [b.x, 60, b.z], [0, -1, 0], n), b);
      assert.strictEqual(P.pick(p, [b.x, 60, b.z], [0, -1, 0], b.n), null);          // not built yet
    }
    assert.strictEqual(P.pick(p, [0, 60, 0], [0, -1, 0], n), null);                  // the river
    const [near, far] = p.balls.filter((b) => b.inn && b.over === 3).slice(0, 2);
    assert.strictEqual(P.pick(p, [near.x - 1.2, 0.2, near.z], [1, 0, 0], n), near);  // the one in front
    assert(far.x > near.x);
  },
  'the ribbon starts and ends where the odds do'() {
    for (const m of data.matches.filter((_, i) => i % 60 === 0).concat(data.matches.filter((x) => x.tie).slice(0, 2))) {
      const g = R.open(m, files[m.year] ? files[m.year][m.id] : (files[m.year] = read(`${m.year}.json`))[m.id]), p = P.plan(g), rng = random(3), stops = P.stops(p), n = p.balls.length;
      const odds = stops.map((s) => R.odds(g, Math.max(0, s.after - 1), s.after ? R.after(g, s.after - 1, null) : E.copy(g.balls[0].before), 20, rng).first);
      assert.strictEqual(stops[stops.length - 1].after, n);
      assert.strictEqual(odds[odds.length - 1], m.tie ? 0.5 : m.won ? 0 : 1, m.id);
      const two = P.ribbon(stops, odds, 6);
      two.forEach((l, k) => {
        assert(l.length > 30 && l.every((q) => q.first >= 0 && q.first <= 1 && q.x >= P.START && q.x <= P.END + 1e-9 && Math.abs(q.z) <= CITY.sway), m.id);
        for (let i = 1; i < l.length; i++) assert(l[i].x >= l[i - 1].x && l[i].after >= l[i - 1].after, `${m.id}: strand ${k} turns back`);
      });
      const end = two[1][two[1].length - 1];
      close(end.z, m.tie ? 0 : m.won ? CITY.sway : -CITY.sway, m.id);                // over the winner's bank
    }
  },
};
let failed = 0;
for (const [name, run] of Object.entries(tests)) { try { run(); console.log(`ok  ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}: ${e.message}`); } }
process.exit(failed ? 1 : 0);
