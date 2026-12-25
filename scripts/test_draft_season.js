// Checks for assets/draft-season.js on the published players. Run by test_draft_engine.py, or: node scripts/test_draft_season.js
'use strict';
const assert = require('assert'), path = require('path');
const at = (...p) => path.join(__dirname, '..', ...p);
const {Engine, random} = require(at('assets', 'draft-engine.js')), {Season, fixtures, table, snake, ...N} = require(at('assets', 'draft-season.js'));
const data = require(at('data', 'draft', 'profiles.json'));
data.real = require(at('data', 'draft', 'ipl.json'));
const E = Engine(data.tables), L = Season(E, data);
[data.players, data.real.players].forEach(E.weigh);                            // as the page does
const copy = (x) => JSON.parse(JSON.stringify(x)), same = assert.deepStrictEqual;

function drafted(seed, o) {
  const rng = random(seed), s = L.create(Object.assign({name: 'Mine', ground: 'MCG', pool: 'now'}, o), rng);
  while (s.stage === 'draft') assert(L.take(s, L.choose(s, rng), rng), 'a computer pick was refused');
  return {s, rng};
}
const step = (s, rng) => (s.stage === 'window' ? L.closeWindow(s, rng) : L.play(s, rng));
function played(seed, o) { const {s, rng} = drafted(seed, o); while (s.stage !== 'done') step(s, rng); return {s, rng}; }
const lawful = (s, t) => { const l = L.men(s.squads[t]); return l.length === N.SQUAD && l.every(Boolean) && L.legal(l); };
const g = (h, a, home, away, won) => ({h, a, inn: [home, away], won});

const tests = {
  'the real IPL: ten whole squads, no man twice, homes that exist, and an eleven for each with four from overseas at most'() {
    const {clubs, players} = data.real, ids = clubs.flatMap((c) => c.squad), old = new Set(data.players.map((q) => q.id));
    same([clubs.length, new Set(ids).size], [10, ids.length]);
    assert(players.every((q) => !old.has(q.id) && ids.includes(q.id)), 'a rating nobody needs');
    clubs.forEach((c, i) => {
      assert(c.squad.length >= 20 && c.squad.length <= 25 && c.squad.every(L.get), c.name);
      assert(data.grounds.some((g) => g.name === c.ground), c.ground); assert(c.abroad.length <= 8 && c.abroad.every((id) => c.squad.includes(id)));
      const s = L.real(c.code, true, random(i)), xi = L.pickXI(s, 0);
      same([s.names[0], new Set(xi).size, L.fault(s)], [c.name, 11, null]);
      assert(L.legal(L.men(xi)) && xi.filter((id) => c.abroad.includes(id)).length <= 4);
    });
  },
  'the real IPL: 14 matches each, seven at home, five rivals met twice, once at each ground'() {
    for (let k = 0; k < 20; k++) {
      const f = N.iplFixtures(N.shuffle([...Array(10).keys()], random(k))), met = {}, home = Array(10).fill(0);
      same(f.length, 14);
      for (const games of f) { same(new Set(games.flat()).size, 10); games.forEach(([h, a]) => { home[h]++; (met[[h, a].sort()] = met[[h, a].sort()] || []).push(h); }); }
      same(home, Array(10).fill(7)); same(Object.keys(met).length, 45);
      const twice = Object.entries(met).filter(([, l]) => l.length === 2);
      same(twice.length, 25); assert(twice.every(([, l]) => l[0] !== l[1]));
      for (let t = 0; t < 10; t++) same(twice.filter(([p]) => p.split(',').includes(String(t))).length, 5);
    }
  },
  'the real IPL: a season from start to finish, with squads unchanged, no swap window, and saved as it was'() {
    const rng = random(8), s = L.real('MI', true, rng), was = copy(s.squads), codes = s.codes.slice();
    while (s.stage !== 'done') {
      assert(s.stage !== 'window'); assert(!L.fault(s), L.fault(s));
      for (const g of L.games(s)) for (const xi of L.sides(s, g)) assert(xi.length === 11 && xi.filter((q) => L.overseas(s, q.id)).length <= 4);
      L.play(s, rng);
      const back = L.restore(s, rng);
      same([back.round, back.squads, back.stage], [s.round, s.squads, s.stage]);
    }
    same([s.squads, s.codes, L.standings(s).length, L.race(s)[13].length], [was, codes, 10, 10]);
    assert(L.standings(s).every((r) => r.p === 14)); assert(L.finish(s, L.champion(s)) === 1);
    const five = copy(L.real('MI', true, random(1))), far = five.squads[0].filter((id) => L.overseas(five, id)), xi = five.xi;
    xi[xi.findIndex((id) => !far.includes(id))] = far.find((id) => !xi.includes(id));
    assert(/overseas/.test(L.fault(five)), 'five men from overseas');
    same(L.restore(Object.assign(copy(s), {real: 2026}), rng), null);
  },
  'each pair meets twice, once at each ground, and everybody plays every round'() {
    const f = fixtures([3, 1, 4, 0, 5, 2, 6, 7]), seen = new Set();
    same(f.length, 14);
    for (const games of f) { same(new Set(games.flat()).size, 8); games.forEach(([h, a]) => { assert(h !== a && !seen.has(`${h}-${a}`)); seen.add(`${h}-${a}`); }); }
    same(seen.size, 56);
    for (let t = 0; t < 8; t++) {                   // no long run of home or away matches
      const run = f.map((games) => (games.some(([h]) => h === t) ? 'h' : 'a')).join('');
      assert(!/hhhh|aaaa/.test(run), `team ${t}: ${run}`);
    }
  },
  'the snake turns at the end of each round'() { same(Array.from({length: 9}, (_, n) => snake([5, 6, 7], n)), [5, 6, 7, 7, 6, 5, 5, 6, 7]); },
  'points, and net run rate with a side bowled out charged 20 overs'() {
    // 0 makes 180 in 20 overs and bowls 1 out for 120 in 15; then 1 chases 150 in 10 overs
    const rows = table([g(0, 1, [180, 5, 120], [120, 10, 90], 0), g(1, 0, [151, 2, 60], [150, 4, 120], 1), {h: 0, a: 1}], 2), of = (t) => rows.find((r) => r.team === t);
    same([of(0).p, of(0).w, of(0).l, of(0).pts], [2, 1, 1, 2]);
    assert(Math.abs(of(0).nrr - ((180 + 150) / 40 - (120 + 151) / 30)) < 1e-9);
    assert(Math.abs(of(0).nrr + of(1).nrr) < 1e-9);
    same(of(1).form, ['l', 'w']);
    same(rows[0].team, 1);
  },
  'a tie is a point each; level on points, wins come before net run rate'() {
    const tie = (h, a) => g(h, a, [150, 5, 120], [150, 7, 120], null);
    let rows = table([tie(0, 1)], 2);
    same(rows.map((r) => [r.pts, r.t, r.nrr]), [[1, 1, 0], [1, 1, 0]]);
    rows = table([tie(0, 1), tie(0, 2), g(1, 2, [151, 5, 120], [150, 7, 120], 1), g(3, 2, [250, 1, 120], [100, 9, 120], 3), g(1, 3, [100, 9, 120], [110, 1, 100], 3)], 4);
    same(rows.map((r) => r.team), [3, 1, 0, 2]);
    rows = table([tie(0, 1), tie(0, 1), g(2, 3, [101, 1, 120], [100, 1, 120], 2), g(3, 2, [190, 1, 120], [100, 1, 120], 3)], 4);
    same(rows.slice(0, 2).map((r) => r.team), [3, 2]);        // one win each beats two ties, although 2's run rate is worst
  },
  'a draft gives eight legal squads of 15 and nobody twice, whatever the pool'() {
    for (const [seed, pool] of [[1, 'now'], [2, 'all'], [3, 'ipl']]) {
      const {s} = drafted(seed, {pool});
      same(new Set(s.squads.flat()).size, N.PICKS);
      for (let t = 0; t < 8; t++) assert(lawful(s, t));
      same(new Set(s.homes).size, 8); same(new Set(s.names).size, 8);
      same([s.stage, s.league.length, L.fault(s)], ['league', 14, null]);
    }
  },
  'a badly drafted squad is still steered to five bowlers and a keeper'() {
    const rng = random(4), s = L.create({name: 'Mine', ground: 'MCG', pool: 'now'}, rng);
    while (s.stage === 'draft') {
      if (L.turn(s)) { L.take(s, L.choose(s, rng), rng); continue; }
      const bat = L.pool(s).filter((q) => !q.bowlf && !q.keep && L.mayTake(s, 0, q))[0];
      const refused = L.pool(s).find((q) => !L.mayTake(s, 0, q));
      if (refused) assert(!L.take(s, refused, rng));
      L.take(s, bat || L.choose(s, rng, 0), rng);
    }
    assert(lawful(s, 0));
    const l = L.men(s.squads[0]);
    same([l.filter((q) => q.bowlf).length, L.fault(s)], [5, null]);
  },
  'the best eleven is legal and nothing beats it'() {
    const {s, rng} = drafted(5), worth = (l) => { const t = E.teamWorth(l); return t.bat + t.bowl; };
    for (const squad of s.squads.map(L.men)) {
      const top = E.bestXI(squad);
      assert(L.legal(top) && top.length === 11);
      for (let j = 0; j < 300; j++) { const l = squad.slice().sort(() => rng() - 0.5).slice(0, 11); if (L.legal(l)) assert(worth(l) <= worth(top) + 1e-9); }
    }
    same(E.bestXI(L.men(s.squads[0]).slice(0, 10)), null);
  },
  'picking for an eleven is what it was before squads'() {
    const {s} = drafted(6), l = L.men(s.squads[1]).slice(0, 8), pool = data.players.filter((q) => !l.includes(q));
    same(E.pick(l, pool, 2, random(1), 1).id, E.pick(l, pool, 2, random(1), 1, 11).id);
    const four = pool.filter((q) => q.bowlf && !q.keep).slice(0, 4), bats = pool.filter((q) => !q.bowlf && !q.keep).slice(0, 7), next = pool.filter((q) => !q.bowlf && !q.keep)[8];
    assert(!E.allowed(four.concat(bats.slice(0, 5)), next) && E.allowed(four.concat(bats.slice(0, 5)), next, 15));
  },
  'whole seasons: the books balance and the play-offs follow the IPL format'() {
    for (let seed = 10; seed < 16; seed++) {
      const {s} = played(seed, {knocks: seed % 3 > 0}), t = L.standings(s), [q1, el, q2, final] = s.finals, seat = t.map((r) => r.team), other = (m) => (m.won === m.h ? m.a : m.h);
      assert(t.every((r) => r.p === 14 && r.w + r.l + r.t === 14));
      same(t.reduce((n, r) => n + r.pts, 0), 112);
      same([[q1.h, q1.a], [el.h, el.a]], [[seat[0], seat[1]], [seat[2], seat[3]]]);
      same([q2.h, q2.a].sort(), [other(q1), el.won].sort());
      same([final.h, final.a].sort(), [q1.won, q2.won].sort());
      for (const m of s.finals) assert(seat.indexOf(m.h) < seat.indexOf(m.a), 'the higher finisher is at home');
      same([L.champion(s), L.finish(s, L.champion(s)), L.finish(s, other(final))], [final.won, 1, 2]);
      same([...Array(8).keys()].map((x) => L.finish(s, x)).sort(), [1, 2, 3, 4, 5, 6, 7, 8]);
      const all = s.league.flat().concat(s.finals), sum = (k) => Object.values(s.stats).reduce((n, x) => n + x[k], 0);
      same(sum('m'), all.length * 22);
      same(sum('b') > 0 && sum('bb'), all.reduce((n, m) => n + m.inn[0][2] + m.inn[1][2], 0));
      assert(sum('r') < all.reduce((n, m) => n + m.inn[0][0] + m.inn[1][0], 0));
      for (let x = 0; x < 8; x++) assert(lawful(s, x));
      same(L.dreamTeam(s).length, 11);
      for (const k of ['r', 'w', 'v']) { const l = L.leaders(s, k, 10); same(l.length, 10); l.forEach((r, i) => assert(r.team >= 0 && (!i || l[i - 1].x[k] >= r.x[k]))); }
      assert(L.best(s, 'hs')[1].hs[0] >= L.leaders(s, 'r', 1)[0].x.hs[0] && L.best(s, 'bf')[1].bf[0] >= 3);
      if (t.find((r) => r.team === 0).w) assert(s.best && s.best.inn.length === 2 && JSON.stringify(s).length < 200000);
    }
  },
  'a tied play-off goes to a super over, and a tied league match to nobody'() {
    const {s, rng} = drafted(20);
    const tie = (m, homeFirst) => {
      const [h, a] = L.sides(s, m).map((l) => E.side(l, true)), i = [E.innings(homeFirst ? h.bat : a.bat, homeFirst ? a.bat : h.bat, L.env(s, m), 0), E.innings(homeFirst ? a.bat : h.bat, homeFirst ? h.bat : a.bat, L.env(s, m), 1)];
      i.forEach((x) => { x.balls = 120; x.runs = 100; x.done = true; });
      return {innings: i, homeFirst};
    };
    const mine = L.yours(s);
    L.play(s, rng, tie(mine, true));
    same([mine.won, mine.tied, mine.first], [null, undefined, mine.h]);
    while (s.stage !== 'finals') step(s, rng);
    const seat = L.standings(s).map((r) => r.team);
    for (const homeFirst of [true, false]) {        // put the user in the first qualifier, then in the eliminator, as the lower side
      const c = copy(s), i = homeFirst ? 0 : 1;
      c.finals.forEach((m) => { if (m.h === 0 || m.a === 0) { const o = seat.find((x) => ![c.finals[0].h, c.finals[0].a, c.finals[1].h, c.finals[1].a].includes(x)); if (m.h === 0) m.h = o; else m.a = o; } });
      c.finals[i].a = 0;
      L.play(c, rng, tie(c.finals[i], homeFirst));
      const g = c.finals[i], [h, a] = g.so;
      same([g.won, g.tied, g.so.length], [h > a ? g.h : g.a, true, 2]);
      assert(h !== a && h >= 0 && a >= 0 && Math.max(h, a) < 40);
    }
  },
  'tiredness and knocks: mild, rested away, never leaving a side short, and gone when switched off'() {
    const {s, rng} = drafted(30), solo = (q) => { const w = E.teamWorth([q]); return w.bat + w.bowl; };
    let knocks = 0, resting = 0;
    while (s.stage !== 'done') {
      step(s, rng);
      knocks += Object.keys(s.out).length;
      s.squads.forEach((l, t) => { assert(L.legal(L.men(l.filter((id) => !L.missing(s, id)))), `team ${t} is short`); same(L.pickXI(s, t).filter((id) => L.missing(s, id)), []); });
      same(L.fault(s), null);
      s.squads.flat().forEach((id) => { const cost = solo(L.get(id)) - solo(L.today(s, id)); assert(cost > -1e-9 && cost < 5, `${L.get(id).name}: ${cost}`); if (cost > 0) resting++; });
    }
    assert(knocks > 20 && resting > 100);
    const id = s.squads[0][0];
    s.load[id] = 100; assert(L.tired(s, id) === 1 && L.today(s, id) !== L.get(id));
    L.setKnocks(s, false);
    same([L.tired(s, id), L.missing(s, id), L.today(s, id) === L.get(id)], [0, 0, true]);
    const off = played(31, {knocks: false}).s;
    same([off.load, off.out], [{}, {}]);
  },
  'the user’s eleven keeps its order when a man drops out, and a gap he leaves stays his'() {
    let s, rng, before;
    for (let seed = 34; !s || s.stage !== 'league'; seed++) {      // about one season in 20 passes without a knock: then the next
      assert(seed < 44, 'nobody dropped out in ten seasons');
      ({s, rng} = drafted(seed));
      s.xi.reverse();
      do { before = s.xi.slice(); L.play(s, rng); if (s.stage === 'window') L.closeWindow(s, rng); } while (s.stage === 'league' && before.every((id) => s.xi.includes(id)));
    }
    assert(before.some((id) => L.missing(s, id)) && s.news.length >= 2 && !L.fault(s));
    const kept = before.filter((id) => s.xi.includes(id));
    same(s.xi.filter((id) => before.includes(id)), kept);
    s.xi.pop();
    assert(L.fault(s));
    const round = s.round;
    L.play(s, rng);
    assert(s.xi.length < 11 && L.fault(s));
    const own = s.league[round].find((m) => m.h === 0 || m.a === 0);
    assert(own.inn, 'the match is played with the strongest side');
  },
  'the swap window opens half-way; swaps are one for one and keep every squad legal'() {
    for (let seed = 40; seed < 44; seed++) {
      const {s, rng} = drafted(seed);
      for (let r = 0; r < 7; r++) { same(s.stage, 'league'); L.play(s, rng); }
      same([s.stage, s.round, L.games(s).length], ['window', 7, 0]);
      const keepers = s.squads[0].filter((id) => L.get(id).keep), rest = L.pool(s), taken = L.get(s.squads[1][0]);
      assert(L.swapFault(s, 0, s.squads[0][0], taken));
      assert(L.swapFault(s, 0, s.squads[1][0], rest[0]));
      if (keepers.length === 1) assert(L.swapFault(s, 0, keepers[0], rest.find((q) => !q.keep)));
      const out = s.squads[0].find((id) => !L.swapFault(s, 0, id, rest[0]));
      assert(L.swap(s, 0, out, rest[0]));
      assert(!s.squads[0].includes(out) && s.squads[0].includes(rest[0].id) && !L.fault(s));
      L.closeWindow(s, rng);
      same([s.stage, s.round], ['league', 7]);
      for (let t = 0; t < 8; t++) { assert(lawful(s, t)); assert(s.swaps.filter((x) => x.t === t).length <= 1); }
      same(new Set(s.squads.flat()).size, N.PICKS);
      while (s.stage !== 'done') step(s, rng);
    }
  },
  'the race: every club has a place after each round, ending with the final table'() {
    const rng = random(31), s = L.create({name: 'Me', ground: 'MCG', pool: 'now'}, rng);
    while (s.stage === 'draft') L.take(s, L.choose(s, rng, 0), rng);
    assert.deepStrictEqual(L.race(s), []);
    while (s.stage !== 'done') {
      if (s.stage === 'window') { L.closeWindow(s, rng); continue; }
      if (L.yours(s)) s.xi = L.pickXI(s, 0);
      const n = s.round, league = s.stage === 'league';
      L.play(s, rng);
      if (league) { const at = L.race(s); assert.strictEqual(at.length, n + 1); L.standings(s).forEach((r, i) => assert.strictEqual(at[n][r.team], i + 1)); }
    }
    assert(L.race(s).length === 14 && L.race(s).every((l) => l.slice().sort().join() === '1,2,3,4,5,6,7,8'));
  },
  'headlines: at most three, and true'() {
    const names = ['Me', 'B', 'C', 'D', 'E', 'F', 'G', 'H'], pair = (h, a, x, y, starFor = '40 (30)', star = 'p') => ({h, a, inn: [x, y], won: x[0] === y[0] ? null : x[0] > y[0] ? h : a, first: h, star, starFor});
    const quiet = () => [pair(0, 1, [160, 5, 120], [150, 6, 120]), pair(2, 3, [160, 5, 120], [150, 6, 120]), pair(4, 5, [160, 5, 120], [150, 6, 120]), pair(6, 7, [160, 5, 120], [150, 6, 120])];
    const s = {names, round: 1, finals: [], league: [quiet(), ...Array(13).fill().map(() => [])], squads: [['x'], ['p'], ...Array(6).fill([])], called: {p: 'P Star', x: 'X Man'}};
    assert.deepStrictEqual(L.headlines(s), []);
    assert.deepStrictEqual(L.headlines(Object.assign({}, s, {round: 0})), []);
    s.league[0][0] = pair(0, 1, [240, 3, 120], [80, 10, 70], '110* (50)', 'x');
    assert.deepStrictEqual(L.headlines(s), ['X Man starred with 110* (50) for you.', 'B were bowled out for 80 by you.', 'You made 240/3 against B.']);
    for (let n = 1; n < 5; n++) s.league[n] = quiet();
    s.round = 5; const l = L.headlines(s);
    assert(l.length === 3 && l[0] === 'You have won 5 in a row.' && l.every((x) => / have (won|lost) 5 in a row\.$/.test(x)));
    assert.deepStrictEqual(L.headlines(Object.assign({}, s, {finals: [{inn: []}]})), []);
  },
  'a saved season carries on where it stopped, at every stage'() {
    let {s, rng} = drafted(50);
    const seen = new Set();
    while (s.stage !== 'done') { seen.add(s.stage); const r = L.restore(copy(s), rng); same(r, copy(s)); s = r; step(s, rng); }
    same([...seen], ['league', 'window', 'finals']);
    same(L.restore(copy(s), rng), copy(s));
    const half = L.create({name: 'Mine', ground: 'MCG', pool: 'now'}, rng);
    for (let n = 0; n < 50; n++) L.take(half, L.choose(half, rng), rng);
    same(L.restore(copy(half), rng), copy(half));
  },
  'players who have left the file are replaced; a broken save is refused'() {
    const rng = random(61);
    for (const rounds of [-1, 3, 7, 14, 99]) {
      let s = rounds < 0 ? L.create({name: 'Mine', ground: 'MCG', pool: 'now'}, rng) : drafted(60).s;
      if (rounds < 0) for (let n = 0; n < 100; n++) L.take(s, L.choose(s, rng), rng);
      for (let r = 0; r < rounds && s.stage !== 'done'; r++) step(s, rng);
      const text = JSON.stringify(s), [a, b, c] = [s.squads[0][0], s.squads[0].find((id) => L.get(id).keep), s.squads[3][2]];
      const back = L.restore(JSON.parse(text.split(a).join('gone-1').split(b).join('gone-2').split(c).join('gone-3')), rng);
      assert(back && back.squads.flat().every(L.get), `after ${rounds}`);
      same(back.squads.map((l) => l.length), s.squads.map((l) => l.length));
      same(new Set(back.squads.flat()).size, s.squads.flat().length);
      assert(back.news.some((x) => x.includes('no longer in the player file')));
      if (rounds < 0) while (back.stage === 'draft') assert(L.take(back, L.choose(back, rng), rng));
      while (back.stage !== 'done') step(back, rng);
      for (let t = 0; t < 8; t++) assert(lawful(back, t));
      assert(L.leaders(back, 'v', 300).every((r) => r.name));
    }
    const {s} = drafted(62), bad = [null, 7, [], {}, {v: 1}, {...s, v: 0}, {...s, stage: 'x'}, {...s, squads: s.squads.slice(1)}, {...s, league: []}, {...s, order: [0, 0, 1, 2, 3, 4, 5, 6]}, {...s, stats: null},
      {...s, pool: 'none'}, {...s, squads: s.squads.map(() => s.squads[0])}, {...s, stage: 'finals'}, {...s, stage: 'done'}];
    bad.forEach((v, i) => same(L.restore(v, rng), null, `bad save ${i}`));
    same(L.groundOf({homes: ['A ground that closed']}, 0), 0);
  },
};
let failed = 0;
for (const [name, run] of Object.entries(tests)) { try { run(); console.log(`ok  ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}: ${e.stack.split('\n').slice(0, 4).join('\n')}`); } }
process.exit(failed ? 1 : 0);
