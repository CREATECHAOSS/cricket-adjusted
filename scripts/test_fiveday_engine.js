// Checks for assets/test-engine.js on invented tables and players. Run by test_fiveday_engine.py, or: node scripts/test_fiveday_engine.js
'use strict';
const assert = require('assert'), path = require('path');
const {Engine, random, DRAW, TIE} = require(path.join(__dirname, '..', 'assets', 'test-engine.js'));

const none = [0, 0, 0, 0, 0, 0, 0], rows = (n) => Array.from({length: n}, () => none), sum = (l) => l.reduce((a, b) => a + b, 0);
const T = {
  base: [0.729, 0.145, 0.036, 0.009, 0.061, 0.004, 0.016].map(Math.log),
  cuts: {age: [6, 12, 20, 30, 45, 60, 70], wear: [90, 180, 270, 360], set: [5, 10, 20, 35, 60, 100, 150], spell: [2, 4, 6, 8, 11], load: [5, 10, 15, 20, 30]},
  stateCuts: {left1: [240, 330], lead2: [-100, 50], left2: [120, 240], lead3: [-150, -50, 50, 150, 250, 350], left3: [100, 160], rate4: [0.75, 1.5, 2.5, 3.5, 4.5, 6, 9], down4: [4, 7]},
  age: rows(16), inn: rows(8), wear: rows(20), set: rows(8), wickets: rows(10), state: rows(57), home: rows(3), spell: rows(12), load: rows(12),
  sd: {wicket: [0.03, 0.145], runs: [0.015, 0.047]},
  rare: {wide: 0.004, wide_runs: [0.87, 0.02, 0.01, 0, 0.1], no_ball: [0.006, 0.001], bye: [0.01, 0.007], bye_four: 0.27, run_out: 0.0004, run_out_striker: 0.55},
  captain: {
    declare: [[-12.3, 1.12, -0.73, 1.02, 1.43, 2.25, 1.31, -0.51], [-5.2, 0.06, 1.13, 0.2, 1.18, 2.18, -3.65, 0.61], [-19.4, 1.72, -0.69, 3.54, -0.89, 0.28, 2.09, 0.74, 0.13]],
    follow: [1.85, 1.01, -1.18, -3.02],
    bowl: [0.77, 3.8, 0.9, 0.13, 0.2, -0.2, 0.2, 4, -5, 1.6, 1.8, -0.4, 0.1, 0.15, 0, 0.7, 0.2, -0.1, 0.1],
  },
};
// better: how much more often his wickets come, or how much less often he is out
const player = (i, better) => ({
  id: `p${i}`, name: `Player ${i}`, pos: i + 1, bat: 0, bowl: 0, opens: i === 9 || i === 10 ? 0.9 : 0, spin: i === 7 ? 1 : 0, share: Math.log(i > 6 ? 0.22 : i > 4 ? 0.05 : 0.004),
  batf: [0, 1].map(() => [0, 0, 0, 0, 0, 0, (i > 6 ? 60 : -25) - 100 * better]), bowlf: [0, 0, 0, 0, 0, 0, 100 * better],
});
const side = (better) => Array.from({length: 11}, (_, i) => player(i, better || 0));
const dry = Array(46).fill(0); dry[44] = 1;       // 440 to 449 overs
const at = (o) => { const c = Array(46).fill(0); c[Math.floor(o / 10)] = 1; return c; };
const place = (o) => Object.assign({env: [none, none], clock: dry, asia: 0, home: 0}, o);
const E = Engine(T), sides = [side(), side()];

// Plays a match and checks every rule as it goes. captain(m) returns opts for the next ball.
function watch(m, rng, captain) {
  let over = null, before = null, legal = 0;
  while (m.result === null) {
    const inn = E.live(m), n = m.innings.length;
    const e = E.ball(m, rng, captain && captain(m));
    if (!e) { assert(inn.declared && inn.done, 'an over vanished without a declaration'); over = null; continue; }
    if (n !== before) { before = n; over = null; }
    if (over && e.over !== over.over) { assert(e.bowler !== over.bowler, 'two overs running'); assert.strictEqual(legal, 6, 'a short over'); assert.strictEqual(e.over, over.over + 1); legal = 0; }
    if (!over) legal = 0;
    if (over && e.over === over.over) assert.strictEqual(e.bowler, over.bowler, 'a change of bowler in mid-over');
    legal += e.legal; over = e;
    assert(inn.striker !== inn.partner || inn.wickets === 10, 'one man at both ends');
  }
  return m;
}
function check(m) {
  const total = [0, 0];
  m.innings.forEach((i, n) => {
    total[i.team] += i.runs;
    assert.strictEqual(sum(i.made) + i.extras, i.runs, 'runs do not add up');
    assert.strictEqual(i.out.filter((x) => x !== null).length, i.wickets);
    assert.strictEqual(sum(i.took) + i.out.filter((x) => x === -1).length, i.wickets);
    assert.strictEqual(sum(i.load), i.over, 'overs do not add up');
    const short = 6 * i.over - sum(i.balls);        // the last over: cut short by a win or the last wicket, perhaps off a wide or no-ball
    assert(short === 0 || (short > 0 && short <= 6 && (i.wickets === 10 || (n === 3 && m.result === i.team))), 'balls do not add up');
    const free = i.runs - sum(i.conceded);          // byes and leg byes aren't charged to the bowler
    assert(free >= 0 && free <= i.extras);
    i.made.forEach((r, j) => assert(r >= 4 * i.fours[j] + 6 * i.sixes[j]));
    assert(i.done && i.wickets <= 10);
    const last = n === m.innings.length - 1;
    assert(i.wickets === 10 || i.declared || (last && (m.result === DRAW || m.innings.length === 4)), 'an innings stopped for no reason');
    if (i.declared) assert(n < 3 && i.wickets < 10);
  });
  assert.deepStrictEqual(total, m.totals);
  assert.strictEqual(sum(m.innings.map((i) => i.over)), m.spent);
  assert(m.spent <= m.overs, 'played on after time');
  const l = m.innings.map((i) => i.team), end = m.innings[m.innings.length - 1];
  if (l.length > 1) assert.notStrictEqual(l[0], l[1]);
  if (l.length > 2) assert.strictEqual(l[2] === l[1], m.followOn);
  if (l.length > 3) assert.notStrictEqual(l[3], l[2]);
  if (m.followOn) assert(m.innings[0].runs - m.innings[1].runs >= 200, 'follow-on enforced under 200');
  if (m.result === DRAW) assert.strictEqual(m.spent, m.overs, 'drawn with time left');
  else if (m.result === TIE) assert(total[0] === total[1] && l.length === 4 && end.wickets === 10);
  else {
    assert(total[m.result] > total[1 - m.result]);
    if (m.margin.wickets) assert(end.team === m.result && m.margin.wickets === 10 - end.wickets);
    else { assert(end.team !== m.result && end.wickets === 10); assert.strictEqual(m.margin.runs, total[m.result] - total[1 - m.result]); }
    assert.strictEqual(!!m.margin.innings, l.length === 3);
  }
}
const tests = {
  'overs are legal and scorecards add up'() {
    const rng = random(1), seen = [0, 0, 0, 0];
    for (let j = 0; j < 400; j++) { const m = watch(E.start(sides, place({clock: j % 4 ? dry : at(10 * (j % 40))}), j % 2, rng), rng); check(m); seen[m.result]++; }
    assert(seen[0] && seen[1] && seen[2], `results ${seen}`);
  },
  'the clock runs out into a draw'() {
    const rng = random(2);
    for (let j = 0; j < 50; j++) { const m = E.match(sides, place({clock: at(30)}), 0, rng); assert(m.overs >= 30 && m.overs < 40); if (m.innings.length < 3) assert.strictEqual(m.result, DRAW); check(m); }
  },
  'any man may bowl except the last one, and there is no quota'() {
    const rng = random(3), m = E.start(sides, place(), 0, rng);
    for (let o = 0; o < 60 && m.innings.length === 1; o++) {
      const may = E.mayBowl(E.live(m)), i = o % 2 ? 10 : 9;
      assert.strictEqual(may.length, o ? 10 : 11);
      assert(may.includes(i));
      do E.ball(m, rng, {bowler: i, declare: false}); while (m.innings.length === 1 && E.live(m).bowler !== null);
    }
    assert(m.innings[0].load[9] > 11, 'a bowler was held to a quota');
    const n = E.start(sides, place(), 0, rng);
    do E.ball(n, rng, {bowler: 9, declare: false}); while (E.live(n).bowler !== null);
    assert.throws(() => E.ball(n, rng, {bowler: 9, declare: false}), /two overs running/);
  },
  'spells end, and the regular bowlers do the work'() {
    const rng = random(4);
    let most = 0, regular = 0, all = 0, spinEarly = 0, early = 0;
    for (let j = 0; j < 60; j++) {
      const m = E.start(sides, place(), 0, rng);
      while (m.result === null) { const i = E.live(m), e = E.ball(m, rng); if (e && e.end) { most = Math.max(most, i.spell[e.bowler]); all++; regular += e.bowler > 6; if (e.over < 6) { early++; spinEarly += e.bowler === 7; } } }
    }
    assert(regular / all > 0.75, `regular bowlers had ${regular / all}`);
    assert(spinEarly / early < 0.2, `spin had ${spinEarly / early} of the new ball`);
    assert(most > 5);
  },
  'declarations: the captain decides, but not in a chase or when behind in the third innings'() {
    const rng = random(5), m = E.start(sides, place(), 0, rng);
    while (E.live(m).runs < 150 && m.innings.length === 1) E.ball(m, rng, {declare: false});
    while (E.live(m).bowler !== null) E.ball(m, rng, {declare: false});
    if (m.innings.length === 1) {
      assert.strictEqual(E.ball(m, rng, {declare: true}), null);
      assert(m.innings[0].declared && m.innings.length === 2 && E.live(m).team === 1);
    }
    let behind = 0, chase = 0;
    for (let j = 0; j < 80; j++) {
      watch(E.start(sides, place(), 0, rng), rng, (x) => {
        if (x.innings.length === 3 && E.lead(x) <= 0) { behind++; assert.strictEqual(E.declareChance(x), 0); assert(!E.mayDeclare(x)); }
        if (x.innings.length === 4) { chase++; assert.strictEqual(E.declareChance(x), 0); assert(!E.mayDeclare(x)); }
      });
    }
    assert(behind && chase);
  },
  'a captain declares sooner with more runs, and hardly ever with few'() {
    const rng = random(6), m = E.start(sides, place(), 0, rng), i = E.live(m), at = (runs, w) => { i.runs = m.totals[0] = runs; i.wickets = w; i.over = m.spent = 150; return E.declareChance(m); };
    assert(at(600, 7) > at(450, 7) && at(450, 7) > at(300, 7));
    assert(at(250, 5) < 0.02);
    assert.strictEqual(at(60, 5), 0);
  },
  'follow-on: only from 200 behind, and only if the captain wants it'() {
    const rng = random(7), uneven = [side(0.25), side(-0.05)];
    let could = 0, small = 0;
    for (let j = 0; j < 150; j++) {
      const ask = j % 2 === 0, m = watch(E.start(uneven, place(), 0, rng), rng, () => ({followOn: ask}));
      check(m);
      if (m.innings.length < 3) continue;
      const by = m.innings[0].runs - m.innings[1].runs;
      if (by >= 200) { could++; assert.strictEqual(m.followOn, ask); } else { small++; assert(!m.followOn); }
    }
    assert(could > 20 && small > 20, `${could} and ${small}`);
  },
  'the same seed plays the same match'() {
    const run = (s) => { const r = random(s), m = E.match(sides, place(), 0, r); return JSON.stringify([m.result, m.innings.map((i) => [i.runs, i.made, i.took, i.load])]); };
    assert.strictEqual(run(77), run(77));
    assert.notStrictEqual(run(77), run(78));
  },
  'the better side wins more, and a match can be tied'() {
    const rng = random(8);
    let won = 0;
    for (let j = 0; j < 300; j++) won += E.match([side(0.2), side()], place({home: -1}), j % 2, rng).result === 0;
    assert(won > 200, `won ${won} of 300`);
    const m = E.start(sides, place(), 0, rng);     // a fourth innings with the scores level and one wicket left
    while (m.innings.length < 4 && m.result === null) E.ball(m, rng, {followOn: false});
    if (m.result === null) {
      const i = E.live(m);
      let tied = false;
      for (let j = 0; j < 400 && !tied; j++) {
        const c = structuredClone(m), d = E.live(c);
        c.totals[d.team] += 0 - E.lead(c); d.wickets = 9; d.next = 11; c.overs = c.spent + 50;
        while (c.result === null) E.ball(c, rng);
        tied = c.result === TIE;
      }
      assert(tied && i, 'no tie in 400 tries');
    }
  },
};
// For test_fiveday_engine.py: match states from real play, with what the engine makes of them.
if (process.argv[2] === 'states') {
  const rng = random(11), out = [];
  for (let j = 0; j < 60; j++) {
    const m = E.start(sides, place({asia: j % 2}), 0, rng);
    while (m.result === null) {
      const i = E.live(m), n = m.innings.length - 1;
      if (i.bowler === null && i.over && rng() < 0.2) {
        const b = E.bowlerOdds(m);
        out.push({inn: n, runs: i.runs, lead: E.lead(m), left: E.left(m), down: i.wickets, over: i.over, spent: m.spent, asia: j % 2, state: E.state(m), declare: E.declareChance(m), men: b.men, odds: b.odds,
          last: i.last.slice(), spell: i.spell.slice(), load: i.load.slice(), took: i.took.slice()});
      }
      E.ball(m, rng);
    }
  }
  console.log(JSON.stringify({T, players: sides[0], states: out}));
} else {                                         // not process.exit(): it would cut long output short on Linux
  let failed = 0;
  for (const [name, run] of Object.entries(tests)) { try { run(); console.log(`ok  ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}: ${e.stack}`); } }
  process.exit(failed ? 1 : 0);
}
