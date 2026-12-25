// The Draft's career mode: the same eight clubs from season to season. Between seasons each keeps a few players for a fee, the rest go
// back to the pool, and an auction refills the squads to 15. Trades run before the first round and at the half-way window.
// No page code in here, so scripts/test_draft_career.js can test it. assets/draft-career-page.js draws it.
//
// A career is one plain object `c` = {v, season, off, log, club, best, owner, tops}: the season being played (draft-season.js), the auction while
// it runs, one line for each season finished, the club's totals by player id, and what the owner thinks of the user. Saving it is JSON.stringify(c). A save from before
// careers is a season on its own, and open() takes it as the career's first.
//
// Money is in whole units of $0.1m, so purses add up exactly.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(require('./draft-season.js')); else root.DraftCareer = make(root.DraftSeason);
})(typeof self !== 'undefined' ? self : this, function (Rules) {
  'use strict';
  const {TEAMS, SQUAD, PICKS, SKILL, dice, shuffle} = Rules, VERSION = 2;
  const PURSE = 100, MIN = 1, KEEP = 5, DEALS = 3;         // a purse of $10.0m, bids from $0.1m, five kept at most, three trades a window
  const FEE = 1.15;                                        // keeping a man costs this much of his price
  const TUNE = {loyal: 1.3, taste: 0.5, lots: 1, pow: 1.3, lean: 0.75, flush: 2, bench: 0.1, gain: 0.3};
  // The owner. By how his squad ranks among the eight when the season starts, he asks for a place in the first four, six or seven. Trust starts
  // at `start`; meeting the target adds `met`, missing it costs `miss` and `each` for every place short, and a title or an unexpected
  // play-off place adds more. At nothing he sacks you, but never before `grace` seasons with him.
  const OWNER = {asks: [4, 4, 6, 6, 6, 7, 7, 7], start: 50, met: 12, miss: 18, each: 6, title: 30, extra: 10, grace: 2};
  const step = (p) => (p < 10 ? 1 : p < 20 ? 2 : 3);       // how much the next bid adds

  function Career(E, data, L, options) {
    const O = Object.assign({}, TUNE, {fee: FEE, keep: KEEP}, options), none = E.teamWorth([]);
    const total = (l) => { const w = E.teamWorth(l); return w.bat + w.bowl; }, base = none.bat + none.bowl;
    const solo = (q) => total([q]) - base;                 // runs a match he adds to an average side
    const no = (s) => s.no || 1, sum = (l) => l.reduce((a, b) => a + b, 0);
    const open = (s, t) => SQUAD - s.squads[t].length;

    // ---------- what players are worth ----------
    // A youngster is worth what a club thinks he is until the auction is over (New Blood, draft-season.js): eye(s, id, t) is the man team t sees,
    // and with no team the one everybody sees, who sets the prices.
    const eye = (s, id, t) => L.seen(s, id, t);
    // Prices share out the money the eight purses have to spare among the best 120 in the pool, by runs above the next man.
    let tag = null, rate = null;
    function market(s) {
      const key = `${s.pool}:${s.knocks}:${s.seed}:${no(s)}:${s.since}:${s.time}:${!!s.blood}:${early(s)}`;
      if (tag !== key) {
        const w = L.everyone(s).map((q) => solo(eye(s, q.id))).sort((a, b) => b - a), floor = w[PICKS] || 0;
        rate = {floor, per: TEAMS * (PURSE - SQUAD * MIN) / sum(w.slice(0, PICKS).map((x) => Math.pow(x - floor, O.pow)))};
        tag = key;
      }
      return rate;
    }
    const early = (s) => s.stage === 'keep' || s.stage === 'auction';
    const worth = (s, id) => solo(eye(s, id));
    const cost = (s, x) => { const m = market(s); return m.per * Math.pow(Math.max(0, x - m.floor), O.pow); };
    const price = (s, id) => MIN + Math.round(cost(s, worth(s, id)));
    const fee = (s, id) => MIN + Math.round(O.fee * cost(s, worth(s, id)));
    // How strong a squad is: its best eleven, found by leaving out whoever is missed least, and a little for the bench.
    function strength(l) {
      let xi = l, all = 0;
      const bench = [];
      if (l.length <= 11) return total(l);
      while (xi.length > 11) {
        let top = -Infinity, at = 0;
        for (let i = 0; i < xi.length; i++) { const v = xi.length === 12 ? total(xi.filter((q, j) => j !== i)) : lean(xi, i); if (v > top) { top = v; at = i; } }
        all = top; bench.push(xi[at]); xi = xi.filter((q, j) => j !== at);
      }
      return all + O.bench * sum(bench.map(solo));
    }
    // With more than eleven, teamWorth has no batting place for the extra men, so only the best eleven batters count.
    function lean(xi, out) {
      const l = xi.filter((q, j) => j !== out), order = l.slice().sort((a, b) => E.batScore(b) - E.batScore(a)), keep = order.slice(0, 11);
      const bowl = l.filter(E.canBowl).sort((a, b) => E.bowlScore(b) - E.bowlScore(a)).slice(0, 6);
      return E.teamWorth(keep).bat + 24 * sum(bowl.slice(0, 5).map(E.bowlScore));
    }
    const looseness = (s, t) => SKILL[s.skill[t]] || 0;
    // What a computer team wrongly thinks of a player, in runs: the same all season, so it can't be asked until it changes its mind.
    const taste = (s, t, id) => (looseness(s, t) ? O.taste * looseness(s, t) * dice(`${s.seed}:${s.names[t]}:${id}:${no(s)}`) : 0);
    // The most a team would pay for him, given who it has. heat: how much money is chasing the men still to come.
    function limit(s, t, id, squad, heat) {
      const l = squad.map((x) => eye(s, x, t)), gain = strength(l.concat([eye(s, id, t)])) - strength(l) + taste(s, t, id);
      return MIN + Math.floor(heat * cost(s, gain));
    }

    // ---------- from one season to the next ----------
    const start = (season) => Object.assign({v: VERSION, season, off: null, log: [], club: {}, best: null}, season.real ? {owner: {off: true}} : null);      // a real IPL is one season, with no owner
    // Writes a finished season into the records, once.
    function close(c) {
      const s = c.season, n = no(s);
      if (s.stage !== 'done' || c.log.some((x) => x.no === n)) return c;
      judge(c);
      const row = L.standings(s).find((r) => r.team === 0);
      const star = L.doneFor(s, 0).reduce((a, b) => (b.m && (!a || b.v > a.v) ? b : a), null);      // the club's best player of the season, by runs above average for it
      c.log.push(Object.assign({no: n, at: s.names.map((x, t) => L.finish(s, t)), won: row.w, lost: row.l, tied: row.t}, star && {star: s.called[star.id] || 'Unknown'}));
      if (s.tops) {                                        // the highest score and the best bowling, kept since the first season that recorded them
        const o = c.tops || (c.tops = {since: n}), {hs, bf} = s.tops, x = hs && {no: n, n: s.called[hs[3]] || 'Unknown', x: hs.slice(0, 3), them: hs[4]}, y = bf && {no: n, n: s.called[bf[2]] || 'Unknown', x: bf.slice(0, 2), them: bf[3]};
        if (x && Rules.higher(x.x, o.hs && o.hs.x)) o.hs = x;
        if (y && Rules.tighter(y.x, o.bf && o.bf.x)) o.bf = y;
      }
      L.doneFor(s, 0).forEach((x) => {
        const k = c.club[x.id] || (c.club[x.id] = {n: '', s: 0, m: 0, r: 0, w: 0, v: 0});
        k.n = s.called[x.id] || k.n || 'Unknown'; k.s++; k.last = n;
        k.m += x.m; k.r += x.r; k.w += x.w; k.v = Math.round(10 * (k.v + x.v)) / 10;
        if (s.paid && s.paid[x.id] && s.squads[0].includes(x.id)) { k.p = s.paid[x.id]; k.y = n; if ((s.trips || {})[x.id]) k.t = 1; }      // a youngster in his first season here
      });
      if (s.best && (!c.best || s.best.v > c.best.v)) c.best = Object.assign({no: n}, s.best);
      return c;
    }
    // job: the club that takes a sacked manager on. Without one he stays, and there is no owner any more.
    function next(c, rng, job) {
      if (c.season.stage !== 'done') return false;
      close(c);
      const sacked = c.owner && c.owner.sacked, move = sacked && jobs(c).includes(job);
      if (sacked && !move) c.owner = {off: true};
      const was = {};                                      // last season's figures, to help choose who stays
      L.doneFor(c.season, 0).forEach((x) => { was[x.id] = [x.m, x.r, x.w]; });
      c.season = Object.assign(L.next(c.season, rng), {was});
      c.off = null;
      if (move) change(c, job);
      return true;
    }

    // ---------- the owner ----------
    // What he wants this season: {no, place}. Set once, when the squads are full, so trades and luck don't move it.
    function target(c) {
      const s = c.season, o = c.owner || (c.owner = {trust: OWNER.start, terms: 0, goal: null, sacked: false});
      if (o.off || ['draft', 'keep', 'auction'].includes(s.stage)) return null;
      if (!o.goal || o.goal.no !== no(s)) {
        const w = s.squads.map((l) => strength(l.map((id) => L.fresh(s, id))));
        o.goal = {no: no(s), place: OWNER.asks[w.filter((x) => x > w[0]).length]};
      }
      return o.goal;
    }
    function judge(c) {
      const goal = target(c), o = c.owner;
      if (!goal) return;
      const at = L.finish(c.season, 0), miss = at - goal.place, was = o.trust;
      const add = miss > 0 ? -OWNER.miss - OWNER.each * (miss - 1) : OWNER.met + (at === 1 ? OWNER.title : at <= 4 && goal.place > 4 ? OWNER.extra : 0);
      o.trust = Math.max(0, Math.min(100, was + add)); o.terms++;
      o.last = {no: goal.no, place: goal.place, at, was};
      o.sacked = !o.trust && o.terms >= OWNER.grace;
    }
    // Did he get the finish he asked for? Trust can't say: at 100 it has nowhere to go.
    const pleased = (o) => o.last.at <= o.last.place;
    // Who would have a sacked manager: the three other clubs that finished lowest.
    const jobs = (c) => { const x = c.log[c.log.length - 1]; return x ? x.at.map((p, t) => t).filter((t) => t).sort((a, b) => x.at[b] - x.at[a]).slice(0, 3) : []; };
    // The user is always team 0, so he and club t change seats: players, name, ground and past finishes. The computer runs his old club.
    function change(c, t) {
      const s = c.season, swap = (l) => { [l[0], l[t]] = [l[t], l[0]]; }, seat = (x) => (x === 0 ? t : x === t ? 0 : x);
      if (c.best && !c.best.them) c.best.them = s.names[c.best.h === 0 ? c.best.a : c.best.h];
      c.log.forEach((x) => { if (!x.club) x.club = s.names[0]; swap(x.at); x.me = seat(x.me || 0); });
      [s.squads, s.names, s.homes].forEach(swap);
      s.order = s.order.map(seat);
      s.was = {};
      c.club = {};
      c.owner = {trust: OWNER.start, terms: 0, goal: null, sacked: false};
    }

    // ---------- keeping players ----------
    const fees = (s, ids) => sum(ids.map((id) => fee(s, id)));
    function keepFault(s, t, ids) {
      if (new Set(ids).size !== ids.length || ids.some((id) => !s.squads[t].includes(id))) return 'He isn’t in the squad.';
      if (ids.some((id) => L.retired(s, id))) return 'He has retired.';
      if (ids.length > O.keep) return `You can keep ${O.keep} at most.`;
      return PURSE - fees(s, ids) < MIN * (SQUAD - ids.length) ? 'That leaves too little to fill the squad.' : null;
    }
    // Whom a computer team keeps: whoever is worth most to it over his fee, one after another. Also the page's advice to the user.
    function chooseKeep(s, t) {
      const ids = [];
      while (ids.length < O.keep) {
        const l = s.squads[t].filter((id) => !ids.includes(id) && !keepFault(s, t, ids.concat([id]))).map((id) => ({id, x: O.loyal * limit(s, t, id, ids, 1) - fee(s, id)})).sort((a, b) => b.x - a.x);
        if (!l.length || l[0].x < 0 || fee(s, l[0].id) <= MIN) break;
        ids.push(l[0].id);
      }
      return ids;
    }
    // Lets everybody else go and opens the auction. ids: the user's.
    function keep(c, ids, rng) {
      const s = c.season;
      if (s.stage !== 'keep' || keepFault(s, 0, ids)) return false;
      openRoom(c, s.squads.map((l, t) => (t ? chooseKeep(s, t) : ids.slice())), rng);
      return true;
    }
    // A career whose first squads are bought, not drafted: every club starts with nobody and a full purse.
    function opening(season, rng) {
      const c = start(season);
      season.seed = Math.floor(rng() * 1e9);
      openRoom(c, season.squads.map(() => []), rng);
      return c;
    }
    function openRoom(c, kept, rng) {
      const s = c.season;
      c.off = {purse: kept.map((l) => PURSE - fees(s, l)), kept: kept.map((l) => l.length), lots: [], lot: null, marks: Object.keys(s.trips || {}), sales: [], order: ranks(c), turn: 0};
      s.squads = kept;
      s.stage = 'auction';
      delete s.was;
      s.called = {};
      s.squads.flat().forEach((id) => { s.called[id] = L.get(id).name; });
      c.off.lots = lots(s, rng);
      c.off.lots.push(...c.off.marks.filter((id) => !c.off.lots.includes(id)));      // whoever the user scouted starts marked, and comes up
    }
    const ranks = (c) => { const last = c.log[c.log.length - 1]; return last ? last.at.map((x, t) => t).sort((a, b) => last.at[b] - last.at[a]) : c.season.order.slice(); };
    // Who comes up, best first in groups of 16, shuffled inside each group. Keepers and bowlers are always among them.
    function lots(s, rng) {
      const l = L.pool(s).map((q) => ({id: q.id, x: worth(s, q.id), q})).sort((a, b) => b.x - a.x), n = Math.ceil(O.lots * sum(s.squads.map((x, t) => open(s, t)))), out = [];
      const list = l.slice(0, n).concat(l.slice(n).filter((r) => r.q.keep).slice(0, 4));
      for (let i = 0; i < list.length; i += 16) out.push(...shuffle(list.slice(i, i + 16), rng).map((r) => r.id));
      return out;
    }

    // ---------- the auction ----------
    // The most a team may bid now: it must keep the lowest bid back for every other place it has to fill.
    const most = (c, t) => (open(c.season, t) ? c.off.purse[t] - MIN * (open(c.season, t) - 1) : 0);
    const nextBid = (lot) => (lot.by == null ? lot.price : lot.price + step(lot.price));
    // Why team t can't bid on the man who is up (or could come up), or null.
    function bidFault(c, t, id) {
      const s = c.season, lot = c.off.lot, at = lot && lot.id === id ? nextBid(lot) : MIN;
      if (!open(s, t)) return 'Your squad is full.';
      if (!L.mayTake(s, t, L.get(id))) return 'You must leave room for five bowlers and a keeper.';
      return at > most(c, t) ? 'You can’t afford it.' : null;
    }
    // Money still to spend against the men still to come: over 1, bids go above the usual prices.
    function heats(c) {
      const s = c.season, places = sum(s.squads.map((l, t) => open(s, t))), spare = s.squads.map((l, t) => c.off.purse[t] - MIN * open(s, t));
      const rest = [c.off.lot.id, ...c.off.lots].map((id) => cost(s, worth(s, id))).sort((a, b) => b - a).slice(0, places), all = sum(spare);
      const heat = Math.min(3, all / Math.max(1, sum(rest)));
      return s.squads.map((l, t) => (open(s, t) ? heat * Math.max(O.lean, Math.min(O.flush, (spare[t] / open(s, t)) / Math.max(0.01, all / places))) : 0));
    }
    // Brings up the next player and lets the computer teams bid. False when nobody is left or every squad is full.
    // live: they don't bid yet; rival() makes one bid at a time.
    function call(c, live) {
      const s = c.season, o = c.off;
      if (s.stage !== 'auction' || o.lot) return !!o.lot;
      if (!o.lots.length || s.squads.every((l, t) => !open(s, t))) return false;
      const id = o.lots.shift();
      o.lot = {id, price: MIN, by: null, max: []};
      const heat = heats(c);
      o.lot.max = s.squads.map((l, t) => (t && open(s, t) && L.mayTake(s, t, L.get(id)) ? Math.min(most(c, t), limit(s, t, id, l, heat[t])) : 0));
      o.lot.max = o.lot.max.map((x) => (x > MIN ? x : 0));      // nobody bids on a man he could have for the lowest bid later
      if (!live) contest(o.lot);
      return true;
    }
    // The computer teams outbid each other, and the user, until only one is willing to go on.
    function contest(lot) {
      while (raise(lot, (who) => who.reduce((a, b) => (lot.max[b] > lot.max[a] ? b : a))));
    }
    function raise(lot, which) {                           // one more bid, by which of those still willing
      const p = nextBid(lot), who = lot.max.map((x, t) => t).filter((t) => t !== lot.by && lot.max[t] >= p);
      if (!who.length) return false;
      lot.by = which(who); lot.price = p;
      return true;
    }
    const rival = (c, rng) => !!c.off.lot && raise(c.off.lot, (who) => who[Math.floor(rng() * who.length)]);
    const rest = (c) => { if (c.off.lot) contest(c.off.lot); };       // the bids still to come, at once
    function bid(c, live) {                                // the user's bid, at the next price
      const lot = c.off.lot;
      if (!lot || lot.by === 0 || bidFault(c, 0, lot.id)) return false;
      lot.price = nextBid(lot); lot.by = 0;
      if (live) return true;
      contest(lot);
      if (lot.by === 0) sell(c);
      return true;
    }
    function pass(c) { rest(c); if (c.off.lot) sell(c); }
    // Ends the bidding: whoever holds the last bid pays it. Returns {id, t, p}, t null if nobody bid.
    function sell(c) {
      const {id, by, price: p} = c.off.lot, sale = {id, t: by, p: by == null ? 0 : p};
      c.off.lot = null;
      if (by != null) sign(c, by, id, p);
      c.off.sales.push(sale);
      return sale;
    }
    function sign(c, t, id, p) {
      const s = c.season;
      s.squads[t].push(id);
      s.called[id] = L.get(id).name;
      c.off.purse[t] -= p;
      c.off.marks = c.off.marks.filter((x) => x !== id);
    }
    // Runs the auction on, passing for the user, until want(id) says to stop at the man who is up. Returns whether one is.
    function skip(c, want, live) {
      while (call(c, true)) {
        if (want && want(c.off.lot.id)) { if (!live) rest(c); return true; }
        pass(c);
      }
      return false;
    }
    // Bids for the user as the best computer team would, to the end.
    function buy(c) {
      const s = c.season;
      while (call(c)) {
        const lot = c.off.lot;
        rest(c);
        if (open(s, 0) && L.mayTake(s, 0, L.get(lot.id))) {
          const max = Math.min(most(c, 0), limit(s, 0, lot.id, s.squads[0], heats(c)[0]));
          while (c.off.lot && max > MIN && nextBid(lot) <= max && bid(c));
        }
        pass(c);
      }
    }
    function mark(c, id) { const m = c.off.marks, i = m.indexOf(id); if (i < 0) m.push(id); else m.splice(i, 1); }
    // A marked player who wasn't due comes up next.
    function summon(c) {
      const o = c.off, free = new Set(L.pool(c.season).map((q) => q.id)), done = new Set(o.sales.map((x) => x.id).concat(o.lot ? [o.lot.id] : [], o.lots));
      o.lots.unshift(...o.marks.filter((id) => free.has(id) && !done.has(id)));
    }

    // ---------- the last places: anybody unsold, for the lowest bid, last season's bottom club first ----------
    const filling = (c) => c.season.stage === 'auction' && !c.off.lot && (!c.off.lots.length || c.season.squads.every((l, t) => !open(c.season, t)));
    function turn(c) {
      const o = c.off;
      if (!filling(c)) return null;
      for (let i = 0; i < TEAMS; i++) { const t = o.order[(o.turn + i) % TEAMS]; if (open(c.season, t)) return t; }
      return null;
    }
    function fill(c, id) {                                 // team turn(c) signs him
      const t = turn(c), q = L.get(id);
      if (t == null || !q || c.season.squads.some((l) => l.includes(id)) || !L.mayTake(c.season, t, q)) return false;
      sign(c, t, id, MIN);
      c.off.turn = (c.off.order.indexOf(t) + 1) % TEAMS;
      return true;
    }
    function suggest(c, rng) {
      const s = c.season, t = turn(c), now = (l) => l.map((id) => eye(s, id, t));
      return E.pick(now(s.squads[t]), now(L.pool(s).map((q) => q.id)), 0, rng, looseness(s, t), SQUAD).id;
    }
    // Computer teams sign until it is the user's turn, or to the end if all. When every squad is full the season begins.
    function settle(c, rng, all) {
      let t;
      while ((t = turn(c)) != null && (all || t !== 0)) fill(c, suggest(c, rng));
      if (t == null && filling(c)) begin(c, rng);
      return c.season.stage !== 'auction';
    }
    function begin(c, rng) {
      const s = c.season, o = c.off;
      const dear = o.sales.filter((x) => x.t != null).sort((a, b) => b.p - a.p).slice(0, 3);
      const young = o.sales.filter((x) => x.t != null && L.isNew(s, x.id)), last = s.squads.flat().filter((id) => L.isNew(s, id) && !young.some((x) => x.id === id));
      if (s.time) s.paid = Object.fromEntries(young.map((x) => [x.id, x.p]).concat(last.map((id) => [id, MIN])));      // what each youngster cost, for the stories
      L.kickOff(s, rng);
      s.news = dear.map((x) => `${s.names[x.t]} paid ${money(x.p)} for ${s.called[x.id]}.`);
      c.off = null;
    }
    const money = (p) => `$${(p / 10).toFixed(1)}m`;

    // ---------- trades ----------
    // A computer team agrees only if its own figures say the squad gets better, and never gives more solo worth than it gets. The first
    // rule means it can't be led round in a circle; the second, that the user's players can't add up to more after any run of trades.
    const trading = (s) => s.stage === 'window' || (s.stage === 'league' && no(s) > 1 && !s.round);
    const dealsLeft = (s) => DEALS - (s.deals || []).filter((d) => d.round === s.round).length;
    const view = (s, t, ids) => strength(ids.map((id) => L.fresh(s, id))) + sum(ids.map((id) => 0.3 * taste(s, t, id)));
    // Why the trade is off, or null. give: the user's men; get: team t's.
    function tradeFault(s, t, give, get) {
      const name = (id) => L.get(id).name, mine = s.squads[0], theirs = s.squads[t], all = give.concat(get);
      if (!trading(s)) return 'The trade window is shut.';
      if (dealsLeft(s) < 1) return `That was your last trade: ${DEALS} a window.`;
      if (!(t > 0 && t < TEAMS) || give.length !== get.length || give.length < 1 || give.length > 2 || new Set(all).size !== all.length) return 'Trades are one for one or two for two.';
      if (give.some((id) => !mine.includes(id)) || get.some((id) => !theirs.includes(id))) return 'He isn’t in the squad.';
      const hurt = give.find((id) => L.missing(s, id));
      if (hurt) return `They won’t take ${name(hurt)} while he is out.`;
      const after = (l, out, in_) => l.filter((id) => !out.includes(id)).concat(in_), ok = (l) => L.legal(L.men(l)) && L.legal(L.men(l.filter((id) => !L.missing(s, id))));
      const me = after(mine, give, get), them = after(theirs, get, give);
      if (!ok(me)) return 'You would be short of five bowlers or a keeper.';
      if (!ok(them)) return 'They would be short of five bowlers or a keeper.';
      const best = (l) => l.reduce((a, b) => (worth(s, b) > worth(s, a) ? b : a));
      if (sum(give.map((id) => worth(s, id))) < sum(get.map((id) => worth(s, id)))) return give.length === 1 ? `They rate ${name(get[0])} above ${name(give[0])}.` : `They want more for ${name(best(get))}.`;
      const gain = view(s, t, them) - view(s, t, theirs);
      return gain < 0 ? 'It would weaken their side.' : gain < O.gain ? 'It does too little for their side.' : null;
    }
    function trade(s, t, give, get) {
      if (tradeFault(s, t, give, get)) return false;
      (s.deals = s.deals || []).push({t, give: give.slice(), get: get.slice(), round: s.round});
      L.trade(s, t, give, get);
      return true;
    }

    // ---------- the records ----------
    // The seasons the user has won, oldest first: [{no, star, club}]. club only where it isn't the one he has now; star is missing from old saves.
    const titles = (c) => c.log.filter((x) => x.at[x.me || 0] === 1).map((x) => ({no: x.no, star: x.star || '', club: x.club || ''}));
    // The best side the club could have put out from everybody who has played for it, by runs above average for the club, in batting order.
    function eleven(all) {
      const l = [];
      for (const x of all.filter((r) => L.get(r.id) && r.m).sort((a, b) => b.v - a.v)) if (l.length < 11 && E.allowed(l.map((r) => L.get(r.id)), L.get(x.id))) l.push(x);
      return l.length < 11 ? null : E.battingOrder(l.map((x) => L.get(x.id))).map((q) => l.find((x) => x.id === q.id));
    }
    // His age when he retired, or now; null where no birth date is known.
    function ageOf(s, id) { const q = L.get(id), end = L.retired(s, id); return q.born || q.young ? L.age(s, id) - (end ? s.time - end : 0) : null; }
    function records(c) {
      const l = Object.entries(c.club).map(([id, k]) => Object.assign({id}, k)), top = (k, n) => l.filter((x) => x[k] > 0).sort((a, b) => b[k] - a[k] || b.m - a.m).slice(0, n);
      return {seasons: c.log.length, titles: titles(c).length, runs: top('r', 8), wickets: top('w', 8),
        eleven: c.log.length > 2 ? eleven(l) : null, finds: l.filter((x) => x.p && x.v > 0).sort((a, b) => b.v - a.v).slice(0, 6),
        gone: l.filter((x) => L.get(x.id) && L.retired(c.season, x.id)).map((x) => Object.assign(x, {age: ageOf(c.season, x.id)})).sort((a, b) => L.retired(c.season, b.id) - L.retired(c.season, a.id) || b.v - a.v).slice(0, 10),
        served: l.slice().sort((a, b) => b.s - a.s || b.m - a.m)[0] || null,
        champions: c.season.names.map((x, t) => c.log.filter((y) => y.at[t] === 1).length)};
    }

    // ---------- saving ----------
    // A saved career, checked and repaired, or null if its season can't be used. Damaged records are dropped and the season kept.
    function restore(v, rng) {
      if (!v || typeof v !== 'object') return null;
      if (v.squads) { const s = L.restore(v, rng); return s && close(start(s)); }          // a season saved before there were careers
      if (v.v !== VERSION) return null;
      const s = L.restore(v.season, rng);
      if (!s) return null;
      const c = start(s), copy = JSON.parse(JSON.stringify(v)), n = (x) => typeof x === 'number' && Number.isFinite(x);
      if (Array.isArray(copy.log)) c.log = copy.log.filter((x) => x && n(x.no) && Array.isArray(x.at) && x.at.length === s.names.length && x.at.every(n) && [x.won, x.lost, x.tied].every(n));
      for (const [id, k] of Object.entries(copy.club && typeof copy.club === 'object' ? copy.club : {})) if (k && typeof k.n === 'string' && [k.s, k.m, k.r, k.w, k.v, k.last].every(n)) c.club[id] = k;
      if (c.log.some((x) => x.me != null && !(Number.isInteger(x.me) && x.me >= 0 && x.me < TEAMS))) c.log = [];
      const o = copy.owner;
      if (o && o.off) c.owner = {off: true};
      else if (o && n(o.trust) && n(o.terms) && (!o.goal || (n(o.goal.no) && n(o.goal.place))) && (!o.last || [o.last.no, o.last.place, o.last.at, o.last.was].every(n))) c.owner = o;
      if (copy.best && n(copy.best.v) && Array.isArray(copy.best.inn) && copy.best.inn.length === 2) c.best = copy.best;
      c.log.forEach((x) => { if (x.star != null && typeof x.star !== 'string') delete x.star; });
      const top = copy.tops, good = (x, k) => x && n(x.no) && typeof x.n === 'string' && typeof x.them === 'string' && Array.isArray(x.x) && x.x.length === k && x.x.every(n);
      if (top && n(top.since)) c.tops = Object.assign({since: top.since}, good(top.hs, 3) && {hs: top.hs}, good(top.bf, 2) && {bf: top.bf});
      if (s.tops && !(s.tops && typeof s.tops === 'object' && [s.tops.hs, s.tops.bf].every((x) => x === null || Array.isArray(x)))) delete s.tops;
      if (s.stage === 'auction') c.off = auction(s, copy.off, n);
      return close(c);
    }
    function auction(s, o, n) {
      const free = new Set(L.pool(s).map((q) => q.id)), ids = (l) => (Array.isArray(l) ? [...new Set(l)].filter((id) => free.has(id)) : []);
      const bad = !o || !Array.isArray(o.purse) || o.purse.length !== TEAMS || !o.purse.every((p, t) => Number.isInteger(p) && p >= MIN * open(s, t) && p <= PURSE);
      const purse = bad ? s.squads.map((l, t) => Math.max(MIN * open(s, t), PURSE - fees(s, l))) : o.purse;
      o = o || {};
      const l = o.lot, lot = !bad && l && free.has(l.id) && Number.isInteger(l.price) && l.price >= MIN && (l.by === null || (l.by >= 0 && l.by < TEAMS)) && Array.isArray(l.max) && l.max.length === TEAMS && l.max.every(n) ? l : null;
      const order = Array.isArray(o.order) && o.order.length === TEAMS && new Set(o.order).size === TEAMS && o.order.every((t) => t >= 0 && t < TEAMS) ? o.order : s.order.slice();
      return {purse, kept: Array.isArray(o.kept) && o.kept.length === TEAMS ? o.kept : s.squads.map(() => 0), lots: ids(o.lots).filter((id) => !lot || id !== lot.id), lot, marks: ids(o.marks),
        sales: Array.isArray(o.sales) ? o.sales.filter((x) => x && L.get(x.id) && n(x.p) && (x.t === null || s.names[x.t])) : [], order, turn: n(o.turn) ? o.turn % TEAMS : 0};
    }

    return {start, opening, close, next, worth, price, fee, fees, keepFault, chooseKeep, keep, open, most, nextBid, bidFault, call, rival, rest, bid, pass, skip, buy, mark, summon, filling, turn, fill, suggest, settle,
      money, trading, dealsLeft, tradeFault, trade, strength, view, titles, records, target, pleased, jobs, restore, no, ageOf};
  }
  return {Career, PURSE, MIN, KEEP, DEALS, OWNER, VERSION};
});
