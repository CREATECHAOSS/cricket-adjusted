// Checks for New Blood, the ageing, retirements, youngsters and scouting of the Draft's career mode (assets/draft-season.js and draft-career.js).
// Run by test_draft_engine.py, or: node scripts/test_draft_blood.js
// node scripts/test_draft_blood.js pool [careers] [seasons] [first seed] [now|ipl|all]: how big and how strong the pool stays, season by season.
// node scripts/test_draft_blood.js trips [careers] [seasons] [first seed]: what scouting adds to the user's squad.
// node scripts/test_draft_blood.js titles [careers] [seasons] [first seed] [scout|blind|off]: who wins, with the user scouting, not scouting, or New Blood off.
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path');
const at = (...p) => path.join(__dirname, '..', ...p);
const {Engine, random} = require(at('assets', 'draft-engine.js')), {Season, BLOOD, PEOPLE, SQUAD, PICKS} = require(at('assets', 'draft-season.js'));
const {Career} = require(at('assets', 'draft-career.js')), data = require(at('data', 'draft', 'profiles.json'));
const E = Engine(data.tables), L = Season(E, data), C = Career(E, data, L);
E.weigh(data.players);
const copy = (x) => JSON.parse(JSON.stringify(x)), same = assert.deepStrictEqual, sum = (l) => l.reduce((a, b) => a + b, 0), mean = (l) => sum(l) / l.length, teams = [...Array(8).keys()];
const none = E.teamWorth([]), solo = (q) => { const w = E.teamWorth([q]); return w.bat + w.bowl - none.bat - none.bowl; };

function drafted(seed, o) {
  const rng = random(seed), s = L.create(Object.assign({name: 'Mine', ground: 'MCG', pool: 'now'}, o), rng);
  while (s.stage === 'draft') L.take(s, L.choose(s, rng, L.turn(s) ? null : 0), rng);
  return {c: C.start(s), rng};
}
function season(c, rng) {
  const s = c.season;
  while (s.stage !== 'done') { if (s.stage === 'window') L.closeWindow(s, rng); else { if (L.yours(s)) s.xi = L.pickXI(s, 0); L.play(s, rng); } }
  return C.close(c);
}
// A careful scout: one look at each of the six youngsters the clubs are likely to pay most for.
function look(s) { if (s.blood) for (const q of L.arrivals(s, s.time).slice().sort((a, b) => C.price(s, b.id) - C.price(s, a.id))) if (L.tripsLeft(s)) L.scout(s, q.id); }
function summer(c, rng, scouting) { C.next(c, rng); if (scouting) look(c.season); C.keep(c, C.chooseKeep(c.season, 0), rng); C.buy(c); C.settle(c, rng, true); }
// A season that wasn't played: only who is about and how old they are matters.
function idle(c) { const s = c.season; s.stage = 'done'; s.finals = [{}, {}, {}, {}]; c.log.push({no: C.no(s), at: [1, 2, 3, 4, 5, 6, 7, 8], won: 0, lost: 0, tied: 0}); }
const later = (time, o) => Object.assign(L.create(Object.assign({name: 'Mine', ground: 'MCG', pool: 'now'}, o), random(1)), {seed: 77, no: time + 1, time, trips: {}, stage: 'keep'});
function lawful(s) {
  same(new Set(s.squads.flat()).size, PICKS, 'nobody is in two squads');
  s.squads.forEach((l, t) => assert(l.length === SQUAD && l.every(L.get) && L.legal(L.men(l)) && !l.some((id) => L.retired(s, id)), `team ${t}`));
}
// How strong the pool and the squads are: {n, top: the best 120 in runs a match, squad: the clubs' average strength}.
function standard(s) {
  const l = L.everyone(s).map((q) => solo(L.fresh(s, q.id))).sort((a, b) => b - a);
  return {n: l.length, top: mean(l.slice(0, PICKS)), best: l[0], squad: mean(s.squads.map((x) => C.strength(x.map((id) => L.fresh(s, id)))))};
}

const tests = {
  'the invented names belong to nobody in any data file'() {
    const last = new Set(PEOPLE.flatMap((l) => l[1].map((x) => x.toLowerCase()))), real = new Set();
    const add = (name) => { if (typeof name === 'string') real.add(name.toLowerCase()); }, read = (...p) => JSON.parse(fs.readFileSync(at('data', ...p), 'utf8'));
    data.players.forEach((q) => add(q.name)); read('draft', 'ipl.json').players.forEach((q) => add(q.name));
    for (const f of fs.readdirSync(at('data', 'leagues')).filter((x) => x.startsWith('lg_'))) { const d = read('leagues', f); d.bat.concat(d.bowl).forEach((r) => add(r[1])); }
    for (const f of ['IPL', 'ODI', 'T20I']) read('white-ball', `wb_ml_${f}.json`).players.forEach(add);
    const all = read('tests', 'hist_tests_careers.json').rows.all, [full, short] = ['name', 'cs'].map((k) => all.cols.indexOf(k));
    all.data.forEach((r) => { add(r[full]); add(r[short]); });
    const odi = read('white-ball', 'hist_odi_careers.json').rows.all;
    if (odi && odi.cols) odi.data.forEach((r) => ['name', 'cs'].forEach((k) => add(r[odi.cols.indexOf(k)])));
    assert(real.size > 4000, `only ${real.size} real names read`);
    same([...real].filter((name) => name.split(/[\s-]+/).some((word) => last.has(word))), []);
    const names = PEOPLE.flatMap(([a, b]) => a.flatMap((x) => b.map((y) => `${x} ${y}`)));
    same(new Set(names).size, names.length);
    const s = later(40), seen = Array.from({length: 40}, (_, k) => L.arrivals(s, k + 1).map((q) => q.name)).flat();
    same(new Set(seen).size, seen.length); assert(seen.every((x) => names.includes(x)));
  },
  'a youngster is the same whenever he is asked for, and can play'() {
    const s = later(3), l = [1, 2, 3].flatMap((k) => L.arrivals(s, k)), again = Season(E, data);
    same(l.length, 72); same(new Set(l.map((q) => q.id)).size, 72);
    for (const q of l) {
      const p = again.get(q.id);
      same([p.name, p.batf, p.bowlf, p.role, p.age], [q.name, q.batf, q.bowlf, q.role, q.age]);
      assert(q.young && q.batf.length === 5 && q.batf.concat(q.bowlf || []).every((f) => f.length === 7 && f.every(Number.isFinite)) && q.age >= 19 && q.age <= 25);
      assert(!q.bowlf || q.bowlf.length === 3); assert(Number.isFinite(q.bat) && q.pos >= 1 && q.pos <= 12);
      assert((q.role === 'Keeper') === !!q.keep && (q.role === 'Bowler' || q.role === 'All-rounder') === !!q.bowlf);
    }
    for (const id of ['y', 'yn1.0.0', 'yn1.1.24', 'yq1.1.1', 'yn1.501.1', '', null, undefined, 7, 'gone-1']) same(L.get(id), undefined);
    const xi = E.bestXI(l.slice(0, 24)), out = E.match(E.side(xi), E.side(E.bestXI(l.slice(24, 48))), data.grounds[0].env, random(5));
    assert(out.innings[0].balls > 0);
  },
  'nothing changes in a first season, or ever with it switched off'() {
    const a = drafted(31), b = drafted(31, {blood: false});
    same(a.c.season.squads, b.c.season.squads);
    season(a.c, a.rng); season(b.c, b.rng);
    same(a.c.season.finals, b.c.season.finals); same(a.c.season.stats, b.c.season.stats);
    C.next(b.c, b.rng);
    const s = b.c.season, bare = Object.assign(copy(s), {knocks: false});
    same([s.time, L.everyone(s).length, s.squads.flat().filter((id) => L.retired(s, id))], [undefined, data.players.filter((q) => q.last >= +data.meta.last.slice(0, 4) - 1).length, []]);
    assert(s.squads.flat().every((id) => L.fresh(bare, id) === L.get(id) && !L.foggy(s, id)));
    const real = data.real; same(real, undefined);
  },
  'the young improve, the old fade, and only the old retire'() {
    const s = later(1), l = L.everyone(Object.assign({}, s, {time: 0})).map((q) => q.id), by = (lo, hi) => mean(l.filter((id) => L.age(s, id) >= lo && L.age(s, id) <= hi).map((id) => L.trend(s, id)));
    assert(by(24, 25) > 0.1 && Math.abs(by(27, 32)) < 0.08 && by(37, 50) < -0.45, `${by(24, 25)}, ${by(27, 32)}, ${by(37, 50)}`);
    const gone = l.filter((id) => L.retired(s, id));
    assert(gone.length > 5 && gone.every((id) => L.age(s, id) >= 36)); assert(gone.every((id) => !L.everyone(s).some((q) => q.id === id)));
    const far = later(25), old = L.everyone(far).filter((q) => !q.young);
    assert(old.length < 20 && old.every((q) => L.age(far, q.id) < 47), `${old.length} real players left after 25 off-seasons`);
    const born = data.players.find((q) => q.name === 'JJ Bumrah'), first = data.players.find((q) => !q.born && q.first === 2020 && q.last === s.since);
    same([L.age(s, born.id), L.age(s, first.id)], [s.since + 2 - 1993, s.since + 2 - 1997]);
    assert(C.ageOf(s, born.id) > 0); same(C.ageOf(s, first.id), null);      // his age isn't known, so it is never shown
    const past = data.players.find((q) => q.born && q.last < s.since - 5), a = later(1, {pool: 'all'}); same(L.age(a, past.id), past.last + 2 - past.born);
  },
  'years add up: what a man was last season is where this one starts'() {
    const five = later(5), four = Object.assign({}, five, {time: 4, no: 5}), l = data.players.slice(0, 300).map((q) => q.id);
    const bare = (s) => Object.assign({}, s, {knocks: false});
    for (const id of l) { const d = solo(L.fresh(bare(five), id)) - solo(L.fresh(bare(four), id)), x = L.trend(five, id); assert(Math.abs(x) < 0.05 || Math.sign(d) === Math.sign(x), `${id}: ${d}, ${x}`); }
    for (const id of l) { const was = L.retired(four, id); if (was) same(L.retired(five, id), was); }
  },
  'scouting: a range that holds the truth and only ever narrows, six trips, two at most for a man'() {
    const s = later(2), ids = L.arrivals(s, 2).map((q) => q.id), truth = (id) => E.batScore(L.fresh(s, id)), wide = (id) => { const [a, b] = L.ends(s, id).map(E.batScore); assert(a <= truth(id) && truth(id) <= b); return [a, b]; };
    assert(!L.scout(s, L.arrivals(s, 1)[0].id) && !L.scout(s, s.squads[0][0]) && !L.scout(s, data.players[0].id));
    for (const id of ids.slice(0, 3)) {
      const zero = wide(id), price = C.price(s, id); assert(L.scout(s, id)); const one = wide(id); assert(L.scout(s, id)); const two = wide(id);
      assert(zero[0] < one[0] && one[0] < two[0] && two[1] < one[1] && one[1] < zero[1] && (two[1] - two[0]) < 0.4 * (zero[1] - zero[0]));
      assert(!L.scout(s, id)); same(C.price(s, id), price);                  // the price is what the others think, so it gives nothing away
    }
    same(L.tripsLeft(s), 0); assert(!L.scout(s, ids[5]));
    const err = {analyst: [], selector: [], fan: []};
    for (let k = 1; k <= 12; k++) { const x = Object.assign(later(k), {seed: 100 + k}); L.arrivals(x, k).forEach((q) => teams.slice(1).forEach((t) => err[x.skill[t]].push(Math.abs(E.batScore(L.seen(x, q.id, t)) - E.batScore(L.fresh(x, q.id)))))); }
    assert(mean(err.analyst) < 0.7 * mean(err.selector) && mean(err.selector) < 0.8 * mean(err.fan), JSON.stringify(Object.values(err).map(mean)));
    s.stage = 'league'; assert(!L.foggy(s, ids[0]) && L.seen(s, ids[0], 0) === L.fresh(s, ids[0]) && !L.ends(s, ids[0]) && !L.scout(s, ids[7]));
  },
  'whoever was scouted starts the auction marked, and comes up'() {
    const {c, rng} = drafted(33); season(c, rng); C.next(c, rng);
    const s = c.season, poor = L.arrivals(s, 1).slice().sort((a, b) => C.price(s, a.id) - C.price(s, b.id))[0].id;
    assert(L.scout(s, poor)); assert(C.keep(c, [], rng)); same(c.off.marks, [poor]); assert(c.off.lots.includes(poor));
    assert(C.skip(c, (id) => c.off.marks.includes(id))); same(c.off.lot.id, poor); assert(L.foggy(s, poor));
    C.buy(c); C.settle(c, rng, true); lawful(s);
    const young = s.squads.flat().filter((id) => L.isNew(s, id)); assert(young.length > 1); same(Object.keys(s.paid).sort(), young.sort()); assert(Object.values(s.paid).every((p) => p >= 1));
  },
  'a retired player can’t be kept, and it can all be switched off and on again before the auction'() {
    let found = 0;
    for (const seed of [34, 35]) {
      const {c, rng} = drafted(seed); season(c, rng); C.next(c, rng);
      const s = c.season, was = copy(c), gone = s.squads[0].filter((id) => L.retired(s, id)); found += gone.length;
      if (gone.length) assert(C.keepFault(s, 0, [gone[0]]).includes('retired'));
      teams.forEach((t) => assert(!C.chooseKeep(s, t).some((id) => L.retired(s, id))));
      L.scout(s, L.arrivals(s, 1)[0].id); L.setBlood(s, false);
      same([s.time, s.squads.flat().filter((id) => L.retired(s, id)).length, L.everyone(s).some((q) => q.young)], [0, 0, false]);
      assert(gone.every((id) => !C.keepFault(s, 0, [id])));
      const back = C.restore(copy(c), rng); same(copy(back), copy(c));
      L.setBlood(s, true); same(copy(c), was);
      L.setBlood(s, false); C.keep(c, C.chooseKeep(s, 0), rng); C.buy(c); C.settle(c, rng, true); season(c, rng); lawful(s);
      C.next(c, rng); assert(!c.season.time && !c.season.blood); L.setBlood(c.season, true); same(c.season.time, 1);
      L.setBlood(c.season, true); same(c.season.time, 1);
      C.keep(c, [], rng); L.setBlood(c.season, false); same(c.season.time, 1);      // too late: the auction has begun
    }
    assert(found > 0);
  },
  'a save from before New Blood opens as it was, and can take it up'() {
    const {c, rng} = drafted(36, {blood: false}); season(c, rng); C.next(c, rng); C.keep(c, C.chooseKeep(c.season, 0), rng); C.buy(c); C.settle(c, rng, true); season(c, rng); C.next(c, rng);
    const old = copy(c); for (const k of ['blood', 'since', 'time', 'trips', 'paid']) delete old.season[k];
    const x = C.restore(copy(old), rng); same(copy(x), copy(old));
    assert(!L.everyone(x.season).some((q) => q.young)); L.setBlood(x.season, true);
    same(x.season.time, 1); same(L.arrivals(x.season, 1).length, 24); const y = C.restore(copy(x), rng); same(copy(y), copy(x));
    C.keep(y, C.chooseKeep(y.season, 0), rng); C.buy(y); C.settle(y, rng, true); season(y, rng); lawful(y.season); same(C.records(y).seasons, 3);
    for (const bad of [{time: -1}, {time: 99}, {time: 'x'}, {time: 1.5}, {time: 1, since: 'x'}]) same(C.restore(Object.assign(copy(x), {season: Object.assign(copy(x.season), bad)}), rng), null);
    same(C.restore(Object.assign(copy(x), {season: Object.assign(copy(x.season), {trips: 7, paid: [1]})}), rng).season.trips, {});
  },
  'the stories are true: hits, flops and the cost of each'() {
    let told = 0;
    for (const seed of [37, 38]) {
      const {c, rng} = drafted(seed); season(c, rng); summer(c, rng, true);
      const s = c.season;
      while (s.stage !== 'done') {
        if (s.stage === 'window') { L.closeWindow(s, rng); continue; }
        L.play(s, rng);
        for (const line of L.headlines(s).filter((x) => x.includes('youngster'))) {
          told++;
          const r = L.newcomers(s).find((x) => line.startsWith(x.name)), scouted = r.team === 0 && s.trips[r.id];
          assert(r && line.includes(`the $${(r.price / 10).toFixed(1)}m youngster ${r.team ? `${s.names[r.team]} signed` : scouted ? 'you scouted' : 'you signed'}`), line);
          const runs = /has (?:only )?(\d+) runs/.exec(line), wkts = /(\d+) wickets?(?: after| in)/.exec(line);
          if (runs) same(+runs[1], r.x.r); if (wkts) same(+wkts[1], r.x.w);
        }
      }
    }
    assert(told > 2, `${told} stories in two seasons`);
  },
  'a long memory: the best eleven, the finds and the retired agree with the scorebooks, through every save'() {
    let {c, rng} = drafted(39);
    const again = () => { const text = JSON.stringify(c); c = C.restore(JSON.parse(text), rng); assert(JSON.stringify(c) === text, `changed by a save in ${c.season.stage}`); };
    for (let y = 1; y <= 7; y++) {
      season(c, rng); again(); lawful(c.season);
      const r = C.records(c);
      assert(y < 3 ? !r.eleven : r.eleven.length === 11 && L.legal(r.eleven.map((x) => L.get(x.id))));
      assert(r.finds.every((x) => x.p >= 1 && x.v > 0 && x.y > 1 && L.classOf(x.id) > 0)); assert(r.gone.every((x) => L.retired(c.season, x.id) && c.club[x.id]));
      if (r.eleven) { const top = Object.entries(c.club).filter(([, k]) => k.m).sort((a, b) => b[1].v - a[1].v)[0]; assert(r.eleven.some((x) => x.id === top[0])); }
      if (y < 7) { C.next(c, rng); again(); look(c.season); again(); C.keep(c, C.chooseKeep(c.season, 0), rng); again(); C.buy(c); C.settle(c, rng, true); again(); }
    }
    assert(C.records(c).gone.length > 2 && Object.values(c.club).some((k) => k.p));
    assert(JSON.stringify(c).length < 70000);
  },
  'twenty seasons: the pool stays big and as strong as it began, and every squad is legal'() {
    const {c, rng} = drafted(40), all = [];
    for (let y = 1; y <= 20; y++) { all.push(standard(c.season)); lawful(c.season); idle(c); if (y < 20) summer(c, rng, false); }
    assert(Math.min(...all.map((x) => x.n)) > 300, all.map((x) => x.n).join(' '));
    const top = all.map((x) => x.top), start = top[0];
    assert(top.every((x) => Math.abs(x - start) < 0.9) && Math.abs(mean(top.slice(12)) - start) < 0.6, top.map((x) => x.toFixed(2)).join(' '));
    assert(all.every((x) => Math.abs(x.squad - all[0].squad) < 9), all.map((x) => x.squad.toFixed(1)).join(' '));
  },
};

function pool(careers, years, first, name) {
  const rows = Array.from({length: years}, () => []);
  for (let k = 0; k < careers; k++) { const {c, rng} = drafted(first + k, {pool: name}); for (let y = 1; y <= years; y++) { const s = c.season; rows[y - 1].push(Object.assign(standard(s), {young: s.squads.flat().filter(L.classOf).length, signed: s.squads.flat().filter((id) => L.isNew(s, id)).length})); idle(c); if (y < years) summer(c, rng, false); } }
  console.log('season  pool  best 120  best man  squads  made up  new');
  rows.forEach((l, y) => console.log(String(y + 1).padStart(6), ...[['n', 0], ['top', 2], ['best', 1], ['squad', 1], ['young', 0], ['signed', 1]].map(([k, d], i) => mean(l.map((x) => x[k])).toFixed(d).padStart([5, 9, 9, 7, 8, 4][i]))));
}
function titles(careers, years, first, how) {
  const won = {}, played = {}, best = [];
  let again = 0, chances = 0, met = 0, judged = 0, sacked = 0;
  for (let k = 0; k < careers; k++) {
    const {c, rng} = drafted(first + k, {blood: how !== 'off'}), who = (t) => c.season.skill[t] || 'user';
    let out = false;
    for (let y = 1; y <= years; y++) {
      season(c, rng); judged++; met += c.owner.last.at <= c.owner.last.place;
      if (c.owner.sacked) { out = out || y <= 8; Object.assign(c.owner, {sacked: false, trust: 50, terms: 0}); }        // counted over the first eight seasons, then he goes on
      if (y < years) summer(c, rng, how === 'scout');
    }
    sacked += out;
    const champs = c.log.map((x) => x.at.indexOf(1));
    champs.forEach((t, y) => { won[who(t)] = (won[who(t)] || 0) + 1; if (y) { chances++; again += t === champs[y - 1]; } });
    teams.forEach((t) => { played[who(t)] = (played[who(t)] || 0) + years; });
    best.push(Math.max(...teams.map((t) => champs.filter((x) => x === t).length)));
  }
  console.log(JSON.stringify({how, careers, years, first, won, played, again, chances, best, met, judged, sacked}));
}
// What scouting is worth: every auction of a career held twice from the same point, with and without it. The user's squad, in runs a match.
function trips(careers, years, first) {
  const gain = [], cost = [];
  for (let k = 0; k < careers; k++) {
    const {c, rng} = drafted(first + k);
    for (let y = 1; y < years; y++) {
      idle(c); C.next(c, rng);
      const [a, b] = [true, false].map((scouted) => {
        const x = copy(c), dice = random(1000 * k + y);
        if (scouted) look(x.season);
        C.keep(x, C.chooseKeep(x.season, 0), dice); C.buy(x); C.settle(x, dice, true);
        const s = x.season; if (!scouted) cost.push(Object.entries(s.paid).filter(([id]) => s.squads[0].includes(id)).length);
        return {x, v: C.strength(s.squads[0].map((id) => L.fresh(s, id)))};
      });
      gain.push(a.v - b.v); Object.assign(c, b.x);
    }
  }
  const m = mean(gain), sd = Math.sqrt(mean(gain.map((x) => (x - m) ** 2)));
  console.log(`${gain.length} auctions: scouting adds ${m.toFixed(2)} runs a match (standard error ${(sd / Math.sqrt(gain.length)).toFixed(2)}); without it the user signs ${mean(cost).toFixed(2)} youngsters a year`);
}
const [, , mode, ...args] = process.argv;
if (mode === 'pool') { pool(+args[0] || 4, +args[1] || 20, +args[2] || 1000, args[3] || 'now'); process.exit(0); }
if (mode === 'titles') { titles(+args[0] || 14, +args[1] || 20, +args[2] || 1000, args[3] || 'scout'); process.exit(0); }
if (mode === 'trips') { trips(+args[0] || 10, +args[1] || 20, +args[2] || 1000); process.exit(0); }
let failed = 0;
for (const [name, run] of Object.entries(tests)) { try { run(); console.log(`ok  ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}: ${e.stack.split('\n').slice(0, 7).join('\n')}`); } }
process.exit(failed ? 1 : 0);
