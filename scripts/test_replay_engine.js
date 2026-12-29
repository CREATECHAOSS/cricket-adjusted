// Checks for assets/replay-engine.js on every published match. Run by test_draft_engine.py, or: node scripts/test_replay_engine.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const {Engine, random} = require(path.join(root, 'assets', 'draft-engine.js')), {Replay, CHANGES} = require(path.join(root, 'assets', 'replay-engine.js'));
const read = (f) => JSON.parse(fs.readFileSync(path.join(root, 'data', 'replay', f), 'utf8'));
const data = read('matches.json'), E = Engine(data.tables), R = Replay(E, data), sum = (l) => l.reduce((a, b) => a + b, 0), files = {};
const game = (m) => R.open(m, (files[m.year] = files[m.year] || read(`${m.year}.json`))[m.id]);
const tests = {
  'every match adds up to its real score and result'() {
    for (const m of data.matches) {
      const g = game(m);
      g.ends.forEach((x, k) => {
        assert.deepStrictEqual([x.runs, x.wickets], m.totals[k].slice(0, 2), m.id);
        assert.strictEqual(sum(x.made) + x.extras, x.runs, m.id);
        assert.strictEqual(sum(x.bowled), m.totals[k][2], m.id);
        assert.strictEqual(x.out.filter((o) => o != null).length, x.wickets, m.id);
      });
      const w = E.winner(...g.ends);
      assert.strictEqual(w, m.tie ? null : m.won, `${m.id}: wrong winner`);
      assert(m.key >= 0 && m.key < g.balls.length);
    }
  },
  'every innings has a bowler for all twenty overs'() {
    for (const m of data.matches) for (const s of game(m).sides) { assert.strictEqual(s.plan.length, 20, m.id); assert(s.plan.every((i) => s.bowl[i] && s.bowl[i].bowlf), m.id); }
  },
  'any change leaves a match that finishes properly'() {
    const rng = random(4);
    for (let j = 0; j < 3000; j++) {
      const m = data.matches[Math.floor(rng() * data.matches.length)], g = game(m), n = Math.floor(rng() * g.balls.length), c = CHANGES[Math.floor(rng() * CHANGES.length)];
      const was = JSON.stringify(g.balls[n].before), live = R.after(g, n, c), r = R.rest(g, n, live, rng);
      assert.strictEqual(JSON.stringify(g.balls[n].before), was, 'the real match was altered');
      r.innings.forEach((x, k) => {                          // a real innings can have had a seven-ball over
        assert(x.wickets <= 10 && x.balls <= Math.max(120, m.totals[k][2]), `${m.id} ${n} ${c}`);
        assert.strictEqual(sum(x.made) + x.extras, x.runs, `${m.id} ${n} ${c}`);
      });
    }
  },
  'the last ball of the 2019 final'() {                      // Malinga to Thakur, two to win
    const m = data.matches.find((x) => x.date === '2019-05-12'), g = game(m), n = g.balls.length - 1, p = (c) => R.odds(g, n, R.after(g, n, c), 50, random(1)).first;
    assert.deepStrictEqual([p(null), p('0'), p('1'), p('2'), p('4'), p('W')], [1, 1, 0.5, 0, 0, 1]);
    const wide = p('wd');
    assert(wide > 0 && wide < 1);
  },
  'better balls for the batting side never hurt it'() {
    const rng = random(6);
    let six = 0, dot = 0, out = 0;
    for (let j = 0; j < 40; j++) {
      const g = game(data.matches[Math.floor(rng() * data.matches.length)]), n = Math.floor(rng() * g.balls.length), k = g.balls[n].inn;
      const p = (c) => { const f = R.odds(g, n, R.after(g, n, c), 200, random(j)).first; return k ? 1 - f : f; };
      six += p('6') / 40; dot += p('0') / 40; out += p('W') / 40;
    }
    assert(six > dot + 0.02 && dot > out + 0.01, `${six} ${dot} ${out}`);
  },
};
let failed = 0;
for (const [name, run] of Object.entries(tests)) { try { run(); console.log(`ok  ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}: ${e.message}`); } }
process.exit(failed ? 1 : 0);
