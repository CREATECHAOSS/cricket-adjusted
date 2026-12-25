// Checks for assets/draft-engine.js on the published players. Run by test_draft_engine.py, or: node scripts/test_draft_engine.js
'use strict';
const assert = require('assert'), path = require('path');
const {Engine, random} = require(path.join(__dirname, '..', 'assets', 'draft-engine.js'));
const data = require(path.join(__dirname, '..', 'data', 'draft', 'profiles.json'));
const E = Engine(data.tables), env = data.grounds[0].env, sum = (l) => l.reduce((a, b) => a + b, 0);
E.weigh(data.players);                            // as the page does

function draft(seed, looseness) {
  const rng = random(seed), xi = [[], []];
  let pool = data.players;
  for (let n = 0; n < 22; n++) {
    const t = Math.floor(n / 2) % 2 ? 1 - n % 2 : n % 2, q = E.pick(xi[t], pool, 1, rng, looseness);
    xi[t].push(q);
    pool = pool.filter((x) => x !== q);
  }
  return xi;
}
function legal(plan, last) {
  const n = {};
  plan.forEach((i, o) => { n[i] = (n[i] || 0) + 1; assert(n[i] <= 4, 'over the four-over limit'); assert(i !== (o ? plan[o - 1] : last), 'two overs running'); });
}
const tests = {
  'every drafted side has five bowlers and a keeper'() {
    for (let s = 0; s < 15; s++) for (const xi of draft(s, s % 3 * 2)) { const n = E.needs(xi); assert.deepStrictEqual([xi.length, n.bowlers, n.keeper], [11, 0, 0]); }
  },
  'bowling plans are legal'() {
    for (let s = 0; s < 15; s++) for (const xi of draft(s, 3)) { const side = E.side(xi); assert.strictEqual(side.plan.length, 20); legal(side.plan, null); }
  },
  'any bowler offered leaves a legal finish, whatever the captain does'() {
    const rng = random(9);
    for (let s = 0; s < 6; s++) {
      const [a, b] = draft(s, 2).map((x) => E.side(x)), inn = E.innings(a.bat, b.bat, env, 0);
      for (let o = 0; o < 20 && !inn.done; o++) {
        const ok = E.mayBowl(inn);
        assert(ok.length > 0, 'nobody may bowl');
        const i = ok[Math.floor(rng() * ok.length)];
        do E.ball(inn, rng, {bowler: i}); while (!inn.done && inn.bowler != null);
      }
      assert(Math.max(...inn.bowled) <= 24);
    }
  },
  'scorecards add up, and a chase stops when it is won'() {
    const rng = random(3), [a, b] = draft(1, 0).map((x) => E.side(x));
    for (let j = 0; j < 400; j++) {
      const m = E.match(a, b, env, rng);
      for (const i of m.innings) {
        assert.strictEqual(sum(i.made) + i.extras, i.runs);
        assert.strictEqual(sum(i.bowled), i.balls);
        assert.strictEqual(i.out.filter((x) => x != null).length, i.wickets);
        assert.strictEqual(sum(i.took) + i.out.filter((x) => x === -1).length, i.wickets);
        assert(i.balls === 120 || i.wickets === 10 || (i.target && i.runs >= i.target));
        assert(i.balls <= 120 && i.wickets <= 10);
      }
      const [x, y] = m.innings;
      assert.strictEqual(m.winner, y.runs > x.runs ? 1 : y.runs === x.runs ? null : 0);
    }
  },
  'the same seed plays the same match'() {
    const [a, b] = draft(1, 0).map((x) => E.side(x)), play = () => JSON.stringify(E.match(a, b, env, random(77)).innings.map((i) => [i.runs, i.made, i.took]));
    assert.strictEqual(play(), play());
  },
  'better players win more, and scores look like T20'() {
    const rng = random(5), regular = data.players.filter((q) => q.balls[0] > 300 || q.balls[1] > 300).sort((x, y) => E.teamWorth([y]).bat + E.teamWorth([y]).bowl - E.teamWorth([x]).bat - E.teamWorth([x]).bowl);
    const xi = (l) => { const out = []; for (const q of l) if (out.length < 11 && E.allowed(out, q)) out.push(q); return E.side(out); };
    const best = xi(regular), usual = xi(regular.slice(500));
    let won = 0, runs = 0;
    for (let j = 0; j < 600; j++) { const m = j % 2 ? E.match(best, usual, env, rng) : E.match(usual, best, env, rng); won += m.winner === (j % 2 ? 0 : 1); }
    for (let j = 0; j < 600; j++) runs += E.match(usual, usual, env, rng).innings[0].runs;
    assert(won / 600 > 0.75, `the best side won only ${won} of 600`);
    assert(runs / 600 > 140 && runs / 600 < 210, `an average first innings of ${runs / 600}`);
  },
  'overalls: a long career is not outranked by a short one, nobody is marked up, and doing it twice changes nothing'() {
    const raw = JSON.parse(require('fs').readFileSync(path.join(__dirname, '..', 'data', 'draft', 'profiles.json'))).players, was = new Map(raw.map((q) => [q.id, q]));
    for (const q of data.players) for (const [f, i, on] of [[E.batScore, 0, 1], [E.bowlScore, 1, q.bowlf]]) {
      if (!on) continue;
      const a = f(was.get(q.id)), b = f(q);
      assert(b <= a + 1e-6, q.name);
      if (E.balls(q, i) >= 6000) assert(Math.abs(a - b) < 1e-6, `${q.name} has done enough to count in full`);
    }
    for (const [f, i, l] of [[E.batScore, 0, data.players], [E.bowlScore, 1, data.players.filter((q) => q.bowlf)]]) {
      const top = l.slice().sort((a, b) => f(b) - f(a)).slice(0, 40).filter((q) => E.balls(q, i) < 600).map((q) => q.name);
      assert.deepStrictEqual(top, [], 'nobody with under 600 balls is among the best 40');
    }
    const before = data.players.map(E.batScore);
    E.weigh(data.players);
    assert.deepStrictEqual(data.players.map(E.batScore), before);
  },
  'a super over: one winner, sensible scores, and the better side ahead'() {
    const rng = random(77), [a, b] = draft(3, 0), weak = data.players.filter((q) => q.bat != null && q.bat < 0 && q.bowlf).slice(0, 11), N = 1500, made = [];
    let won = 0, again = 0;
    for (let i = 0; i < N; i++) {
      const o = E.superOver(a, b, env, rng);
      assert(o.runs[0] !== o.runs[1] && o.winner === (o.runs[1] > o.runs[0] ? 1 : 0));
      made.push(...o.runs); again += o.overs > 1;
      won += E.superOver(i % 2 ? a : weak, i % 2 ? weak : a, env, rng).winner === (i % 2 ? 0 : 1);
    }
    const mean = sum(made) / made.length;
    assert(mean > 7 && mean < 14, `${mean} runs an over`); assert(Math.max(...made) <= 45);
    assert(again / N > 0.02 && again / N < 0.2, `${again} of ${N} went again`); assert(won / N > 0.6, `the better side won ${won} of ${N}`);
  },
  'the best eleven of a big squad is the one found by trying them all'() {
    const real = require(path.join(__dirname, '..', 'data', 'draft', 'ipl.json')), by = new Map(data.players.concat(E.weigh(real.players)).map((q) => [q.id, q])), rng = random(5);
    const worth = (l) => { const w = E.teamWorth(l); return w.bat + w.bowl; };
    for (const c of real.clubs) {
      const abroad = (q) => c.abroad.includes(q.id), l = c.squad.map((id) => by.get(id)).sort(() => rng() - 0.5).slice(0, 14), found = E.bestOf(l, abroad, 4), free = E.bestOf(l, abroad, 11);
      let top = -Infinity;
      const go = (i, xi) => {
        if (xi.length === 11) { const n = E.needs(xi); if (!n.bowlers && !n.keeper && xi.filter(abroad).length < 5) top = Math.max(top, worth(xi)); return; }
        if (14 - i > 10 - xi.length) { go(i + 1, xi.concat([l[i]])); go(i + 1, xi); }
      };
      go(0, []);
      if (found) assert(Math.abs(worth(found) - top) < 1e-9, `${c.name}: ${worth(found)} against ${top}`); else assert(top === -Infinity, c.name);
      const all = E.bestXI(l);
      if (all) assert(Math.abs(worth(all) - worth(free)) < 1e-9, `${c.name}, no limit`);
    }
  },
  'win chance ends at the result'() {
    const rng = random(8), [a, b] = draft(2, 0).map((x) => E.side(x));
    const inn = E.innings(a.bat, b.bat, env, 60);
    while (!inn.done && inn.runs < 58) E.ball(inn, rng);
    if (!inn.done && inn.balls < 60) assert(E.winChance(inn, b, 200, rng) > 0.95);
    const lost = E.innings(a.bat, b.bat, env, 300);
    assert(E.winChance(lost, b, 200, rng) < 0.03);
  },
};
let failed = 0;
for (const [name, run] of Object.entries(tests)) { try { run(); console.log(`ok  ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}: ${e.message}`); } }
process.exit(failed ? 1 : 0);
