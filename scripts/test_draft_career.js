// Checks for assets/draft-career.js on the published players. Run by test_draft_engine.py, or: node scripts/test_draft_career.js
// node scripts/test_draft_career.js part 0 3 runs a third of them, so that the three thirds can run side by side.
// node scripts/test_draft_career.js measure [careers] [seasons] [first seed] plays whole careers and prints who wins the titles.
'use strict';
const assert = require('assert'), path = require('path');
const at = (...p) => path.join(__dirname, '..', ...p);
const {Engine, random} = require(at('assets', 'draft-engine.js')), {Season, form, SQUAD, PICKS} = require(at('assets', 'draft-season.js'));
const {Career, PURSE, MIN, KEEP, DEALS} = require(at('assets', 'draft-career.js')), data = require(at('data', 'draft', 'profiles.json'));
const E = Engine(data.tables), L = Season(E, data), C = Career(E, data, L);
E.weigh(data.players);                            // as the page does
const copy = (x) => JSON.parse(JSON.stringify(x)), same = assert.deepStrictEqual, sum = (l) => l.reduce((a, b) => a + b, 0), teams = [...Array(8).keys()];

function drafted(seed, o) {
  const rng = random(seed), s = L.create(Object.assign({name: 'Mine', ground: 'MCG', pool: 'now'}, o), rng);
  while (s.stage === 'draft') L.take(s, L.choose(s, rng, L.turn(s) ? null : 0), rng);
  return {c: C.start(s), rng};
}
function season(c, rng) {                            // plays the season out with the user's best eleven each time
  const s = c.season;
  while (s.stage !== 'done') { if (s.stage === 'window') L.closeWindow(s, rng); else { if (L.yours(s)) s.xi = L.pickXI(s, 0); L.play(s, rng); } }
  return C.close(c);
}
function auto(c, rng) { C.next(c, rng); C.keep(c, C.chooseKeep(c.season, 0), rng); C.buy(c); C.settle(c, rng, true); }
const between = (seed, o) => { const x = drafted(seed, o); season(x.c, x.rng); C.next(x.c, x.rng); return x; };
const auction = (seed, ids) => { const x = between(seed); assert(C.keep(x.c, ids || C.chooseKeep(x.c.season, 0), x.rng)); return x; };
const ready = (seed) => { const x = auction(seed); C.buy(x.c); C.settle(x.c, x.rng, true); return x; };
function lawful(s) {
  same(new Set(s.squads.flat()).size, PICKS, 'nobody is in two squads');
  s.squads.forEach((l, t) => assert(l.length === SQUAD && l.every(L.get) && L.legal(L.men(l)), `team ${t}`));
}
function solvent(c) {                                // every purse can still fill its squad, and every squad can still be legal
  const s = c.season;
  teams.forEach((t) => {
    const n = E.needs(L.men(s.squads[t]), SQUAD);
    assert(Number.isInteger(c.off.purse[t]) && c.off.purse[t] >= MIN * C.open(s, t), `team ${t} has ${c.off.purse[t]} for ${C.open(s, t)} places`);
    assert(n.left >= n.bowlers + n.keeper, `team ${t} can’t be made legal`);
  });
  same(new Set(s.squads.flat()).size, s.squads.flat().length);
}

const tests = {
  'keeping: a fee each, five at most, and enough left to fill the squad'() {
    const {c, rng} = between(1), s = c.season, by = s.squads[0].filter((id) => !L.retired(s, id)).sort((a, b) => C.fee(s, b) - C.fee(s, a));
    same([s.stage, s.no, s.squads.flat().length], ['keep', 2, PICKS]);
    assert(C.keepFault(s, 0, by.slice(0, KEEP + 1)) && C.keepFault(s, 0, [by[0], by[0]]) && C.keepFault(s, 0, [s.squads[1][0]]));
    assert(!C.keep(c, by.slice(0, KEEP + 1), rng) && s.stage === 'keep');
    const ids = by.slice(1, 4), before = copy(s.squads);
    assert(ids.every((id) => C.fee(s, id) >= C.price(s, id) && C.price(s, id) >= MIN));
    assert(C.keep(c, ids, rng));
    same(c.off.purse[0], PURSE - sum(ids.map((id) => C.fee(s, id))));
    teams.forEach((t) => { assert(s.squads[t].length <= KEEP && s.squads[t].every((id) => before[t].includes(id))); same(c.off.purse[t], PURSE - C.fees(s, s.squads[t])); });
    solvent(c);
  },
  'purses add up through the auction, and no team spends what it needs for its last places'() {
    for (const seed of [2, 3]) {
      const {c, rng} = auction(seed), s = c.season, off = c.off, start = off.purse.slice(), dice = random(seed);
      while (C.call(c)) {
        const lot = off.lot;
        assert(lot.by !== 0 && !s.squads.flat().includes(lot.id));
        if (lot.by) assert(lot.price <= C.most(c, lot.by) && lot.price <= lot.max[lot.by]);
        for (let n = Math.floor(dice() * 12); n > 0 && off.lot; n--) {     // a reckless user
          const fault = C.bidFault(c, 0, lot.id), next = C.nextBid(lot);
          same(C.bid(c), !fault);
          if (fault) break;
          assert(next <= PURSE);
        }
        C.pass(c);
        solvent(c);
        teams.forEach((t) => same(start[t] - off.purse[t], sum(off.sales.filter((x) => x.t === t).map((x) => x.p))));
      }
      const spent = off.purse.slice(), had = s.squads.map((l) => l.length);
      C.settle(c, rng, true);
      same([s.stage, c.off, L.fault(s)], ['league', null, null]);
      same(off.purse, spent.map((p, t) => p - MIN * (SQUAD - had[t])));
      lawful(s);
    }
  },
  'a user who throws his money away, or never bids, still gets a legal squad'() {
    for (const mad of [true, false]) {
      const {c, rng} = auction(4, []), s = c.season;
      while (C.call(c)) { while (mad && c.off.lot && C.bid(c)); C.pass(c); solvent(c); }
      if (mad) assert(c.off.purse[0] - MIN * C.open(s, 0) < 12);
      if (mad) { C.settle(c, rng); lawful(s); continue; }
      assert(!C.settle(c, rng) && C.turn(c) === 0);
      const taken = s.squads[1][0];
      assert(!C.fill(c, taken) && !C.fill(c, 'nobody'));
      while (!C.settle(c, rng)) {                      // batters only, for as long as the rules let him
        const pool = L.pool(s).filter((q) => L.mayTake(s, 0, q));
        assert(C.fill(c, (pool.find((q) => !q.bowlf && !q.keep) || pool[0]).id));
      }
      lawful(s);
    }
  },
  'a first season can start at an auction: full purses, legal squads, and no club left behind'() {
    const spread = [];
    for (const seed of [21, 22, 23]) for (const pool of ['now', 'ipl']) {
      const rng = random(seed), c = C.opening(L.create({name: 'Mine', ground: 'MCG', pool}, rng), rng), s = c.season;
      same(c.off.purse, teams.map(() => PURSE)); same(s.squads.map((l) => l.length), teams.map(() => 0));
      for (let i = 0; i < 30 && C.call(c); i++) C.pass(c);
      const d = C.restore(copy(c), rng); same(d.off, c.off);
      C.buy(d); solvent(d); C.settle(d, rng, true); lawful(d.season); same(d.season.stage, 'league');
      const w = d.season.squads.map((l) => C.strength(L.men(l))); spread.push(Math.max(...w) - Math.min(...w));
      if (seed === 21) { season(d, rng); assert(C.next(d, rng) && d.season.no === 2); assert(C.keep(d, C.chooseKeep(d.season, 0), rng)); }
    }
    assert(sum(spread) / spread.length < 30, `strongest to weakest: ${spread.map((x) => x.toFixed(1))} runs`);
  },
  'live bidding: one paddle at a time, nobody past his limit, and the user can come in at any moment'() {
    const {c, rng} = auction(6, []), s = c.season;
    let raised = 0;
    for (let n = 0; n < 40 && C.call(c, true); n++) {
      const lot = c.off.lot, able = !C.bidFault(c, 0, lot.id);
      same([lot.by, lot.price], [null, MIN]);
      for (let at = 0; ; at++) {
        const price = lot.price, by = lot.by;
        if (n % 4 === 0 && at === 1 && able && lot.by !== 0 && !C.bidFault(c, 0, lot.id)) { assert(C.bid(c, true)); same(lot.by, 0); same(c.off.lot, lot); assert(!C.bid(c, true)); continue; }
        if (!C.rival(c, rng)) break;
        assert(lot.by !== by && lot.by !== 0 && lot.price <= lot.max[lot.by] && (by == null || lot.price > price)); raised++;
      }
      const by = lot.by, price = lot.price, purse = by == null ? 0 : c.off.purse[by];
      C.pass(c);                                       // nobody was left to bid, so the hammer changes nothing
      same(c.off.sales[c.off.sales.length - 1], {id: lot.id, t: by, p: by == null ? 0 : price});
      if (by != null) same(c.off.purse[by], purse - price);
      solvent(c);
    }
    assert(raised > 60); assert(s.squads.some((l) => l.length > 2));
  },
  'skipping stops at a marked player, who can be brought forward'() {
    const {c} = auction(5), s = c.season, late = c.off.lots[60], outside = L.pool(s).find((q) => !c.off.lots.includes(q.id)).id;
    C.mark(c, late); C.mark(c, outside); C.summon(c);
    same(c.off.lots[0], outside);
    const want = (id) => c.off.marks.includes(id);
    assert(C.skip(c, want)); same(c.off.lot.id, outside);
    C.summon(c); assert(!c.off.lots.includes(outside));
    C.pass(c);
    assert(C.skip(c, want)); same(c.off.lot.id, late);
    C.mark(c, late); same(c.off.marks, [outside]);
  },
  'trades: refused with a reason unless they help the other side'() {
    const {c} = ready(6), s = c.season, w = (id) => C.worth(s, id), by = (t) => s.squads[t].slice().sort((a, b) => w(b) - w(a)), mine = by(0), before = copy(s);
    assert(C.trading(s));
    let agreed = 0, asked = 0;
    for (const t of teams.slice(1)) {
      const theirs = by(t);
      if (w(theirs[0]) > w(mine[14])) assert(C.tradeFault(s, t, [mine[14]], [theirs[0]]).includes('They rate'));
      assert(C.tradeFault(s, t, [mine[0]], []) && C.tradeFault(s, t, [mine[0], mine[0]], theirs.slice(0, 2)) && C.tradeFault(s, t, [theirs[0]], [mine[0]]) && C.tradeFault(s, t, mine.slice(0, 3), theirs.slice(0, 3)));
      for (const g of mine) for (const h of theirs) {
        const fault = C.tradeFault(s, t, [g], [h]), l = s.squads[t].filter((id) => id !== h).concat([g]);
        asked++;
        if (fault) continue;
        agreed++;
        assert(w(g) >= w(h) && C.view(s, t, l) > C.view(s, t, s.squads[t]) && L.legal(L.men(l)));
      }
    }
    assert(agreed > 0 && agreed < asked / 2, `${agreed} of ${asked}`);
    assert(C.tradeFault(s, 0, [mine[0]], [mine[1]]));
    const keeper = s.squads[0].filter((id) => L.get(id).keep);
    if (keeper.length === 1) for (const t of teams.slice(1)) for (const h of s.squads[t]) if (!L.get(h).keep) assert(C.tradeFault(s, t, keeper, [h]));
    same(s, before);
  },
  'no run of trades adds to what the user’s players are worth, and a trade can’t be undone for gain'() {
    const {c} = ready(7), dice = random(70);
    let made = 0;
    for (let run = 0; run < 6; run++) {
      const s = copy(c.season), worth = () => sum(s.squads[0].map((id) => C.worth(s, id))), first = worth(), seen = new Set([JSON.stringify(s.squads.map((l) => l.slice().sort()))]);
      const pick = (l) => l[Math.floor(dice() * l.length)];
      for (let n = 0; n < 3000; n++) {
        const t = 1 + Math.floor(dice() * 7), two = dice() < 0.3, give = [pick(s.squads[0])], get = [pick(s.squads[t])], now = worth(), theirs = C.view(s, t, s.squads[t]);
        if (two) { give.push(pick(s.squads[0])); get.push(pick(s.squads[t])); }
        s.deals = [];                                 // without the limit of three
        if (!C.trade(s, t, give, get)) continue;
        made++;
        assert(worth() <= now + 1e-9 && C.view(s, t, s.squads[t]) > theirs);
        assert(C.tradeFault(s, t, get, give), 'the way back is refused');
        const key = JSON.stringify(s.squads.map((l) => l.slice().sort()));
        assert(!seen.has(key), 'the squads are never back where they were');
        seen.add(key);
      }
      assert(worth() <= first + 1e-9 && !L.fault(s));
      lawful(s);
    }
    assert(made > 20, `only ${made} trades`);
  },
  'three trades a window, before the first match and half-way, and at no other time'() {
    const {c, rng} = ready(8), s = c.season;
    const deal = () => { for (const t of teams.slice(1)) for (const g of s.squads[0]) for (const h of s.squads[t]) if (!C.tradeFault(s, t, [g], [h])) return C.trade(s, t, [g], [h]); return false; };
    let n = 0;
    while (deal()) n++;
    assert(n > 0 && n <= DEALS); same(C.dealsLeft(s), DEALS - n);
    lawful(s);
    L.play(s, rng);
    assert(!C.trading(s) && !deal());
    while (s.stage !== 'window') L.play(s, rng);
    same(C.dealsLeft(s), DEALS);
    const hurt = s.squads[0].find((id) => !L.missing(s, id));
    s.out[hurt] = 2;
    assert(teams.slice(1).every((t) => s.squads[t].every((h) => C.tradeFault(s, t, [hurt], [h]))));
    delete s.out[hurt];
    if (deal()) {                                    // his runs up to now stay with the club he leaves
      const d = s.deals[s.deals.length - 1], had = copy(s.stats[d.give[0]] || {r: 0}), theirs = copy(s.stats[d.get[0]] || {r: 0});
      L.closeWindow(s, rng);
      while (s.stage !== 'done') L.play(s, rng);
      const of = (t, x) => L.doneFor(s, t).find((r) => r.id === x) || {r: 0};
      same(of(0, d.give[0]).r, had.r); same(of(d.t, d.get[0]).r, theirs.r);
      same(of(0, d.get[0]).r, (s.stats[d.get[0]] || {r: 0}).r - theirs.r);
    }
    lawful(s);
  },
  'five seasons: legal squads, one line each, and club totals that match the scorebooks'() {
    const {c, rng} = drafted(9), book = {}, all = {};
    for (let y = 1; y <= 5; y++) {
      season(c, rng);
      const s = c.season;
      same([c.log.length, C.close(c).log.length, c.log[y - 1].no], [y, y, y]);
      same(c.log[y - 1].at.slice().sort(), [1, 2, 3, 4, 5, 6, 7, 8]);
      lawful(s);
      for (const k of ['m', 'r', 'w']) {
        same(sum(teams.map((t) => sum(L.doneFor(s, t).map((x) => x[k])))), sum(Object.values(s.stats).map((x) => x[k])), `every ${k} belongs to one club`);
        book[k] = (book[k] || 0) + sum(L.doneFor(s, 0).map((x) => x[k]));
        same(sum(Object.values(c.club).map((x) => x[k])), book[k]);
      }
      L.doneFor(s, 0).forEach((x) => { all[x.id] = (all[x.id] || 0) + 1; });
      if (y < 5) { assert(C.next(c, rng)); assert(!C.next(c, rng)); C.keep(c, C.chooseKeep(c.season, 0), rng); C.buy(c); C.settle(c, rng, true); }
    }
    const r = C.records(c);
    same(sum(r.champions), 5); same(r.titles, r.champions[0]);
    same(r.served.s, Math.max(...Object.values(all)));
    assert(r.runs.every((x, i) => !i || r.runs[i - 1].r >= x.r) && r.wickets[0].w > 0 && c.best.no >= 1);
    same(r.runs[0].r, Math.max(...Object.values(c.club).map((x) => x.r)));
  },
  'the owner: one target a season, judged once, and never the sack before two seasons'() {
    const {c, rng} = drafted(21);
    assert(!C.target({season: Object.assign(L.create({name: 'M', ground: 'MCG', pool: 'now'}, random(1)))}));
    const goal = copy(C.target(c));
    assert([4, 6, 7].includes(goal.place) && goal.no === 1);
    c.season.squads[0].reverse(); same(C.target(c), goal);
    c.owner.trust = 1; c.owner.goal.place = 0;             // nothing is good enough
    season(c, rng);
    same([c.owner.trust, c.owner.terms, c.owner.sacked, c.owner.last.was], [0, 1, false, 1]);
    assert(!C.pleased(c.owner));
    const once = copy(c.owner); C.close(c); same(c.owner, once);
    same(copy(C.restore(copy(c), rng).owner), once);
    C.next(c, rng); assert(C.target(c) === null); C.keep(c, [], rng); C.buy(c); C.settle(c, rng, true);
    same([C.target(c).no, c.owner.trust], [2, 0]);
    c.owner.trust = 100; c.owner.goal.place = 8;           // anything will do, and trust can't rise
    season(c, rng);
    same([c.owner.trust, c.owner.last.was, C.pleased(c.owner)], [100, 100, true]);
  },
  'a sacked manager changes clubs: seats swapped, histories intact, or he stays without an owner'() {
    const x = drafted(22), {c, rng} = x;
    for (let y = 1; y <= 2; y++) { season(c, rng); if (y < 2) auto(c, rng); }
    c.owner.sacked = true;
    const stay = C.restore(copy(c), rng), s = c.season, was = copy({names: s.names, homes: s.homes}), titles = C.records(c).titles, by = Object.fromEntries(C.records(c).champions.map((n, t) => [s.names[t], n])), at = c.log.map((l) => l.at[0]);
    const job = C.jobs(c)[1], men = L.fresh && s.squads[job].slice();
    assert(C.jobs(c).length === 3 && !C.jobs(c).includes(0));
    const best = c.best && was.names[c.best.h === 0 ? c.best.a : c.best.h];
    assert(C.next(c, rng, job));
    const n = c.season;
    same([n.names[0], n.names[job], n.homes[0], n.homes[job]], [was.names[job], was.names[0], was.homes[job], was.homes[0]]);
    same(n.squads[0].slice().sort(), men.sort()); same(new Set(n.order).size, 8);
    same([c.owner.trust > 0, c.owner.sacked, Object.keys(c.club).length], [true, false, 0]);
    same(C.records(c).titles, titles); same(Object.fromEntries(C.records(c).champions.map((k, t) => [n.names[t], k])), by);
    same(c.log.map((l) => l.at[l.me]), at); assert(c.log.every((l) => l.club === was.names[0]));
    if (c.best) same(c.best.them, best);
    const back = C.restore(copy(c), rng); same(copy(back), copy(c));
    assert(C.keep(c, C.chooseKeep(n, 0), rng)); C.buy(c); C.settle(c, rng, true); season(c, rng); lawful(c.season);
    same(c.log.length, 3); same(c.log[2].me, undefined);
    assert(C.next(stay, rng, 0)); same([stay.season.names, stay.owner], [was.names, {off: true}]);
    C.keep(stay, [], rng); C.buy(stay); C.settle(stay, rng, true); assert(C.target(stay) === null); season(stay, rng); same(C.restore(copy(stay), rng).owner, {off: true});
  },
  'form: nothing in the first season, mild after it, the same when asked again, gone when switched off'() {
    const {c, rng} = drafted(10, {blood: false}), id = c.season.squads[0][0];
    same([L.formOf(c.season, id), L.fresh(c.season, id) === L.get(id)], [0, true]);
    season(c, rng); C.next(c, rng);
    const s = c.season, l = L.everyone(s).map((q) => q.id), f = l.map((x) => L.formOf(s, x)), bare = Object.assign(copy(s), {knocks: false});
    same(f, l.map((x) => form(s.seed, x, 2)));
    assert(Math.abs(sum(f) / f.length) < 0.12 && Math.max(...f.map(Math.abs)) <= 2);
    const change = l.map((x) => C.worth(s, x)), plain = l.map((x) => C.worth(bare, x)), d = change.map((x, i) => x - plain[i]);
    assert(Math.sqrt(sum(d.map((x) => x * x)) / d.length) < 1.2 && Math.max(...d.map(Math.abs)) < 4, 'form is worth about a run a match');
    d.forEach((x, i) => assert(x * f[i] >= -1e-9));
    l.forEach((x) => assert(L.fresh(bare, x) === L.get(x)));
    const later = [...Array(30).keys()].map((y) => form(5, id, y + 1));
    assert(new Set(later).size > 25);
  },
  'an old season save opens as a career’s first season, at every stage'() {
    let {s, rng} = {s: drafted(11).c.season, rng: random(12)};
    const half = L.create({name: 'Mine', ground: 'MCG', pool: 'now'}, rng);
    for (let n = 0; n < 40; n++) L.take(half, L.choose(half, rng), rng);
    same(C.restore(copy(half), rng), C.start(copy(half)));
    const seen = new Set();
    for (;;) {
      seen.add(s.stage);
      const c = C.restore(copy(s), rng);
      same([c.season, c.log.length], [copy(s), s.stage === 'done' ? 1 : 0]);
      if (s.stage === 'done') { auto(c, rng); season(c, rng); same(c.log.length, 2); break; }
      if (s.stage === 'window') L.closeWindow(s, rng); else L.play(s, rng);
    }
    same([...seen], ['league', 'window', 'finals', 'done']);
  },
  'a career saves and carries on at every step, mid-auction too'() {
    let {c, rng} = drafted(13);
    const again = () => { const text = JSON.stringify(c); c = C.restore(JSON.parse(text), rng); assert(JSON.stringify(c) === text, `changed by a save in ${c.season.stage}`); };
    season(c, rng); again();
    C.next(c, rng); again();
    C.keep(c, C.chooseKeep(c.season, 0), rng); C.mark(c, c.off.lots[9]); again();
    for (let n = 0; n < 40 && C.call(c); n++) { again(); if (n % 3) C.bid(c); if (c.off.lot) C.pass(c); again(); }
    C.skip(c); again();
    C.settle(c, rng); again();
    C.settle(c, rng, true); again();
    season(c, rng); again();
    same([c.log.length, c.season.stage], [2, 'done']);
    lawful(c.season);
  },
  'players who have left the file, and damaged saves'() {
    const {c, rng} = auction(14), s = c.season;
    for (let n = 0; n < 30; n++) { C.call(c); C.bid(c); C.pass(c); }
    C.call(c);
    const gone = [s.squads[0][0], s.squads[2][0], c.off.lot.id, c.off.lots[0]], text = gone.reduce((x, id, i) => x.split(id).join(`gone-${i}`), JSON.stringify(c)), back = C.restore(JSON.parse(text), rng);
    assert(back && back.season.squads.flat().every(L.get) && !back.off.lot && !back.off.lots.includes('gone-3'));
    solvent(back);
    assert(Object.values(back.club).some((x) => x.n === s.called[gone[0]] || x.n === L.get(gone[0]).name), 'his figures stay in the records');
    C.buy(back); C.settle(back, rng, true); season(back, rng);
    lawful(back.season);
    same(back.log.length, 2);
    for (const off of [null, {}, {purse: [1]}, Object.assign(copy(c.off), {purse: Array(8).fill(-5)}), Object.assign(copy(c.off), {lot: {id: 1}}), Object.assign(copy(c.off), {order: 7, turn: 'x', sales: [null], marks: 3})]) {
      const x = C.restore(Object.assign(copy(c), {off}), rng);
      solvent(x); C.buy(x); C.settle(x, rng, true); lawful(x.season);
    }
    const hurt = C.restore(Object.assign(copy(c), {log: 'x', club: {a: 1, b: {n: 'B'}}, best: {v: 'x'}}), rng);
    same([hurt.log, hurt.club, hurt.best], [[], {}, null]);
    [null, 7, 'x', {}, {v: 1}, {v: 3, season: copy(s)}, {v: 2}, {v: 2, season: {}}, {v: 2, season: Object.assign(copy(s), {no: 'x'})}].forEach((v, i) => same(C.restore(v, rng), null, `bad save ${i}`));
    const l = season(...Object.values(drafted(15))), mid = copy(l.season), top = L.doneFor(l.season, 0).sort((a, b) => b.r - a.r)[0], left = C.restore(JSON.parse(JSON.stringify(mid).split(top.id).join('gone-9')), rng);
    same(left.club['gone-9'].r, top.r, 'a man who left the file mid-career keeps his runs');
  },
  'the club’s best score, best bowling and best player of each season are kept, and an old save opens without them'() {
    const {c, rng} = drafted(17), seen = [];
    for (let y = 1; y <= 4; y++) {
      season(c, rng);
      const s = c.season, mine = s.squads[0].map((id) => s.stats[id]).filter(Boolean), hs = mine.map((x) => x.hs).filter(Boolean), bf = mine.map((x) => x.bf).filter(Boolean), l = L.doneFor(s, 0).filter((x) => x.m);
      seen.push({hs: hs.reduce((a, b) => (b[0] > a[0] || (b[0] === a[0] && b[2] < a[2]) ? b : a)), bf: bf.reduce((a, b) => (b[0] > a[0] || (b[0] === a[0] && b[1] < a[1]) ? b : a))});
      same([s.tops.hs[0], s.tops.hs[2], s.tops.bf.slice(0, 2)], [seen[y - 1].hs[0], seen[y - 1].hs[2], seen[y - 1].bf.slice(0, 2)]);
      assert(s.names.slice(1).includes(s.tops.hs[4]) && s.names.slice(1).includes(s.tops.bf[3]));
      same(c.log[y - 1].star, s.called[l.sort((a, b) => b.v - a.v)[0].id]);
      if (y < 4) auto(c, rng);
    }
    same([c.tops.since, c.tops.hs.x[0], c.tops.bf.x[0]], [1, Math.max(...seen.map((x) => x.hs[0])), Math.max(...seen.map((x) => x.bf[0]))]);
    same(C.titles(c).map((x) => x.no), c.log.filter((x) => x.at[0] === 1).map((x) => x.no)); same(C.titles(c).length, C.records(c).titles);
    same(copy(C.restore(copy(c), rng).tops), copy(c.tops));
    const old = copy(c); delete old.tops; delete old.season.tops; old.log.forEach((x) => { delete x.star; }); old.log[1].at[0] = 1; old.log[2].star = 5;
    const back = C.restore(old, rng);
    same([back.tops, back.log.length, back.log[2].star], [undefined, 4, undefined]);
    assert(C.titles(back).some((x) => x.no === 2 && x.star === ''));
    auto(back, rng); season(back, rng); same([back.tops.since, !!back.log[4].star], [5, true]);
    const hurt = C.restore(Object.assign(copy(c), {tops: {since: 1, hs: {no: 1}, bf: 'x'}}), rng);
    same(copy(hurt.tops), {since: 1});
  },
  'a long career stays small'() {
    const {c, rng} = drafted(16), size = [];
    for (let y = 1; y <= 12; y++) { season(c, rng); size.push(JSON.stringify(c).length); if (y < 12) auto(c, rng); }
    assert((size[11] - size[1]) / 10 < 2500 && size[11] < 90000, size.join(' '));
  },
};

// Who wins, over many careers in which the user's club is run by the same rules as the best computer teams.
function measure(careers, years, first) {
  const won = {}, played = {}, best = [];
  let again = 0, chances = 0;
  for (let k = 0; k < careers; k++) {
    const {c, rng} = drafted(first + k), who = (t) => c.season.skill[t] || 'user';
    for (let y = 1; y <= years; y++) { season(c, rng); if (y < years) auto(c, rng); }
    const champs = c.log.map((x) => x.at.indexOf(1));
    champs.forEach((t, y) => { won[who(t)] = (won[who(t)] || 0) + 1; if (y) { chances++; again += t === champs[y - 1]; } });
    teams.forEach((t) => { played[who(t)] = (played[who(t)] || 0) + years; });
    best.push(Math.max(...teams.map((t) => champs.filter((x) => x === t).length)));
  }
  console.log(JSON.stringify({careers, years, first, won, played, again, chances, best}));
}
if (process.argv[2] === 'measure') { measure(+process.argv[3] || 10, +process.argv[4] || 10, +process.argv[5] || 1000); process.exit(0); }
let failed = 0;
const part = process.argv[2] === 'part' ? process.argv.slice(3).map(Number) : [0, 1];     // part 0 3: the first, fourth, seventh ... test
for (const [name, run] of Object.entries(tests).filter((x, i) => i % part[1] === part[0])) { try { run(); console.log(`ok  ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}: ${e.stack.split('\n').slice(0, 6).join('\n')}`); } }
process.exit(failed ? 1 : 0);
