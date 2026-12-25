// The Draft's season mode: eight squads of 15, a home-and-away league, a swap window and play-offs, on draft-engine.js.
// Or a real IPL (`s.real` is its year): ten clubs with their own squads from data/draft/ipl.json, no draft and no swaps.
// No page code in here, so scripts/test_draft_season.js can test it. assets/draft-season-page.js draws it.
//
// A season is one plain object `s` that holds player ids, never players, so saving it is JSON.stringify(s).
// Tiredness, knocks and (from a career's second season) form are invented: nothing in the ball data supports them. They are mild and
// share one switch. assets/draft-career.js carries the clubs from one season to the next.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(require('./draft-engine.js')); else root.DraftSeason = make(root.DraftEngine);
})(typeof self !== 'undefined' ? self : this, function (Dice) {
  'use strict';
  const random = Dice.random;
  const TEAMS = 8, SQUAD = 15, PICKS = TEAMS * SQUAD, ROUNDS = 2 * (TEAMS - 1), VERSION = 1;
  const SKILL = {analyst: 0, selector: 1.2, fan: 3.5};               // how loosely a computer team picks (runs a match)
  const RIVALS = ['analyst', 'analyst', 'selector', 'selector', 'selector', 'fan', 'fan'];
  const FINALS = ['q1', 'el', 'q2', 'final'];
  // Invented: matches tire a player and a match off rests him. At his most tired he is worth about 2 runs a match less.
  const LOAD = {match: 10, ball: 0.5, rest: 45, fresh: 45, full: 100, worst: 0.012}, KNOCK = {fresh: 0.02, tired: 0.03};
  // Invented: form drifts from season to season and fades back. One step is worth about a run a match, and nobody goes beyond two.
  const FORM = {step: 0.006, keep: 0.6, most: 2};
  const NAMES = {
    'Wankhede Stadium': 'Mumbai Tides', 'Chinnaswamy Stadium': 'Bengaluru Monsoons', Chepauk: 'Chennai Mariners', 'Eden Gardens': 'Kolkata Trams',
    'Narendra Modi Stadium': 'Ahmedabad Kites', 'Arun Jaitley Stadium': 'Delhi Lanterns', MCG: 'Melbourne Larrikins', SCG: 'Sydney Ferries',
    'Perth Stadium': 'Perth Swans', 'Adelaide Oval': 'Adelaide Vines', 'Lord’s': 'St John’s Wood Owls', 'The Oval': 'Kennington Gasholders',
    Edgbaston: 'Birmingham Anvils', Newlands: 'Cape Town Southeasters', 'The Wanderers': 'Johannesburg Miners', 'Dubai International Stadium': 'Dubai Falcons',
    'Sharjah Cricket Stadium': 'Sharjah Dhows', 'Gaddafi Stadium': 'Lahore Minarets', 'Providence Stadium': 'Guyana Rivers', 'Warner Park': 'St Kitts Volcanoes',
    'Premadasa Stadium': 'Colombo Catamarans', 'Shere Bangla Stadium': 'Dhaka Rickshaws', 'Grand Prairie Stadium': 'Dallas Drovers',
  };

  // The same small random number every time for the same words: form needs no saving, only the career's seed.
  function dice(text) {
    let h = 2166136261;
    for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
    const rng = random(h);
    return Math.sqrt(-2 * Math.log(1 - rng())) * Math.cos(2 * Math.PI * rng());
  }
  // A player's form in season `no`: 0 in the first, then 0.6 of last season's plus a fresh draw, with a spread of about one step.
  function form(seed, id, no) {
    let f = 0;
    for (let k = Math.max(2, no - 12); k <= no; k++) f = FORM.keep * f + 0.8 * dice(`${seed}:${id}:${k}`);
    return Math.max(-FORM.most, Math.min(FORM.most, f));
  }

  function shuffle(list, rng) {
    const l = list.slice();
    for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(rng() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; }
    return l;
  }
  // A double round robin by the circle method: ROUNDS lists of [home, away]. The second half repeats the first, grounds swapped.
  function fixtures(order) {
    const n = order.length, ring = order.slice(1), half = [];
    for (let r = 0; r < n - 1; r++) {
      const row = [order[0], ...ring], games = [];
      for (let i = 0; i < n / 2; i++) { const pair = [row[i], row[n - 1 - i]]; games.push((i ? i % 2 : r % 2) ? pair.reverse() : pair); }
      half.push(games);
      ring.unshift(ring.pop());
    }
    return half.concat(half.map((games) => games.map(([h, a]) => [a, h])));
  }
  // Fourteen rounds for ten clubs, as in the IPL: two groups of five. A club meets its own group and one club of the other twice, the rest once,
  // and is at home seven times. First everybody plays everybody, then come the return matches. order: the two groups, one after the other.
  function iplFixtures(order) {
    const n = 5, side = (t) => Math.floor(order.indexOf(t) / n), at = (t) => order.indexOf(t) % n, met = [];
    const first = fixtures(order).slice(0, 9).map((games) => games.map(([h, a]) => {
      if (side(h) === side(a) || at(h) === at(a)) { met.push([h, a]); return [h, a]; }
      const [x, y] = side(h) ? [a, h] : [h, a], d = (at(y) - at(x) + n) % n;      // x is in the first group
      return d < 3 ? [x, y] : [y, x];
    }));
    const back = (x, y) => (met.some(([h, a]) => h === x && a === y) ? [y, x] : [x, y]);
    return first.concat(Array.from({length: n}, (_, r) => {
      const games = [back(order[r], order[n + r])];
      for (let i = 0; i < n; i++) { const j = (2 * r - i + 2 * n) % n; if (i < j) games.push(back(order[i], order[j]), back(order[n + i], order[n + j])); }
      return games;
    }));
  }
  // League points and net run rate. games: {h, a, won, inn: [[runs, wickets, balls], ...]}, home side's innings first.
  // Two points for a win and one each for a tie; a side bowled out is charged its full 20 overs. Level on points: wins, then net run rate.
  function table(games, teams) {
    const rows = Array.from({length: teams}, (_, t) => ({team: t, p: 0, w: 0, l: 0, t: 0, pts: 0, rf: 0, bf: 0, ra: 0, ba: 0, form: []}));
    for (const g of games) {
      if (!g.inn) continue;
      [[g.h, 0], [g.a, 1]].forEach(([t, i]) => {
        const x = rows[t], mine = g.inn[i], yours = g.inn[1 - i], balls = (inn) => (inn[1] >= 10 ? 120 : inn[2]);
        x.p++; x.rf += mine[0]; x.bf += balls(mine); x.ra += yours[0]; x.ba += balls(yours);
        const r = g.won == null ? 't' : g.won === t ? 'w' : 'l';
        x[r]++; x.pts += {w: 2, t: 1, l: 0}[r]; x.form.push(r);
      });
    }
    rows.forEach((x) => { x.nrr = x.p ? 6 * x.rf / x.bf - 6 * x.ra / x.ba : 0; });
    return rows.sort((a, b) => b.pts - a.pts || b.w - a.w || b.nrr - a.nrr || a.team - b.team);
  }
  // Whose turn pick n is, in snake order: 0-7, then 7-0, ...
  const snake = (order, n) => { const r = Math.floor(n / order.length), i = n % order.length; return order[r % 2 ? order.length - 1 - i : i]; };

  function Season(E, data) {
    const REAL = data.real || null, far = new Set(REAL ? REAL.clubs.flatMap((x) => x.abroad) : []), ABROAD = 4;      // an IPL eleven has at most four men from overseas
    const byId = new Map(data.players.concat(REAL ? REAL.players : []).map((q) => [q.id, q])), year = +data.meta.last.slice(0, 4), value = data.tables.value;
    const get = (id) => byId.get(id), men = (l) => l.map(get);
    const POOLS = {now: (q) => q.last >= year - 1, all: () => true, ipl: (q) => q.lg.includes(0)};
    const groundOf = (s, t) => Math.max(0, data.grounds.findIndex((g) => g.name === s.homes[t]));      // 0 is the neutral ground
    const picked = (s) => s.squads.reduce((n, l) => n + l.length, 0);
    const legal = (l) => { const n = E.needs(l); return l.length >= 11 && !n.bowlers && !n.keeper; };

    // ---------- the draft ----------
    // o: {name, ground (its name), pool, knocks}. Team 0 is the user.
    function create(o, rng) {
      const others = shuffle(data.grounds.filter((g) => g.city && g.name !== o.ground), rng).slice(0, TEAMS - 1);
      return {v: VERSION, stage: 'draft', pool: o.pool, knocks: o.knocks !== false, names: [o.name, ...others.map((g) => NAMES[g.name] || g.city)],
        homes: [o.ground, ...others.map((g) => g.name)], skill: [null, ...shuffle(RIVALS, rng)], order: shuffle([...Array(TEAMS).keys()], rng),
        squads: Array.from({length: TEAMS}, () => []), called: {}, xi: [], round: 0, league: [], finals: [], stats: {}, load: {}, out: {}, swaps: [], news: [], best: null};
    }
    // The real IPL. code: the user's club ("MI"), which becomes team 0. Which clubs share a group is drawn at random.
    function real(code, knocks, rng) {
      const mine = REAL.clubs.find((x) => x.code === code), clubs = [mine, ...REAL.clubs.filter((x) => x !== mine)], n = clubs.length;
      const s = {v: VERSION, stage: 'league', real: REAL.season, pool: 'now', knocks: knocks !== false, names: clubs.map((x) => x.name), codes: clubs.map((x) => x.code), homes: clubs.map((x) => x.ground),
        skill: clubs.map((x, t) => (t ? 'analyst' : null)), order: shuffle([...Array(n).keys()], rng), squads: clubs.map((x) => x.squad.slice()), called: {}, xi: [], round: 0, league: [], finals: [],
        stats: {}, load: {}, out: {}, swaps: [], news: [], best: null};
      s.squads.flat().forEach((id) => { s.called[id] = get(id).name; });
      s.league = iplFixtures(s.order).map((games) => games.map(([h, a]) => ({h, a})));
      s.xi = pickXI(s, 0);
      return s;
    }
    const overseas = (s, id) => !!s.real && far.has(id), many = (s, l) => l.filter((id) => overseas(s, id)).length;
    // The best eleven these men can make, tired or not; null if they can't.
    const field = (s, ids) => { const l = ids.map((id) => today(s, id)); return s.real ? E.bestOf(l, (q) => far.has(q.id), ABROAD) : E.bestXI(l); };
    const enough = (s, ids) => (s.real ? !!field(s, ids) : legal(men(ids)));
    const turn = (s) => (s.stage === 'draft' ? snake(s.order, picked(s)) : null);
    function wait(s) {                              // picks the others make before this team comes round again
      const n = picked(s), t = snake(s.order, n);
      let w = 0;
      while (n + 1 + w < PICKS && snake(s.order, n + 1 + w) !== t) w++;
      return w;
    }
    function pool(s) {
      const gone = new Set(s.squads.flat());
      return data.players.filter((q) => !gone.has(q.id) && POOLS[s.pool](q));
    }
    const everyone = (s) => data.players.filter(POOLS[s.pool]);
    const mayTake = (s, t, q) => E.allowed(men(s.squads[t]), q, SQUAD);
    function take(s, q, rng) {
      const t = turn(s);
      if (t == null || s.squads.some((l) => l.includes(q.id)) || !mayTake(s, t, q)) return false;
      s.squads[t].push(q.id);
      s.called[q.id] = q.name;
      if (picked(s) === PICKS) kickOff(s, rng);
      return true;
    }
    function choose(s, rng, looseness) {            // the player the computer would take for the team whose turn it is
      const t = turn(s);
      return E.pick(men(s.squads[t]), pool(s), wait(s), rng, looseness == null ? SKILL[s.skill[t]] || 0 : looseness, SQUAD);
    }
    // The next season of a career: the same clubs, their squads still whole. The career trims and refills them, then calls kickOff.
    function next(s, rng) {
      const n = {v: VERSION, stage: 'keep', pool: s.pool, knocks: s.knocks, names: s.names.slice(), homes: s.homes.slice(), skill: s.skill.slice(), order: shuffle(s.order, rng),
        squads: s.squads.map((l) => l.slice()), called: {}, xi: [], round: 0, league: [], finals: [], stats: {}, load: {}, out: {}, swaps: [], news: [], best: null,
        no: (s.no || 1) + 1, seed: s.seed == null ? Math.floor(rng() * 1e9) : s.seed};
      n.squads.flat().forEach((id) => { n.called[id] = s.called[id]; });
      return n;
    }
    function kickOff(s, rng) {
      s.stage = 'league';
      s.league = fixtures(shuffle(s.order, rng)).map((games) => games.map(([h, a]) => ({h, a})));
      s.xi = pickXI(s, 0);
    }

    // ---------- fitness (invented) ----------
    const tired = (s, id) => (s.knocks ? Math.min(1, Math.max(0, ((s.load[id] || 0) - LOAD.fresh) / (LOAD.full - LOAD.fresh))) : 0);
    const missing = (s, id) => (s.knocks ? s.out[id] || 0 : 0);
    const ready = (s, t) => s.squads[t].filter((id) => !missing(s, id));
    // Every ending of a ball tilted against a player by its value; a negative x helps him.
    function tilted(q, x) {
      const tilt = (f, by) => f.map((v, k) => v + by * value[k]);
      return Object.assign({}, q, {ready: false, batf: q.batf && q.batf.map((f, i) => (i < 3 ? tilt(f, -x) : f)), bowlf: q.bowlf && q.bowlf.map((f) => tilt(f, x))});
    }
    const formOf = (s, id) => (s.knocks && s.no > 1 ? form(s.seed, id, s.no) : 0);
    // The player this season, with his form but rested; and as he is today, tired or not. His file entry itself if neither changes him.
    let kept = new Map(), keptFor = '';
    function fresh(s, id) {
      if (!s.knocks || !(s.no > 1)) return get(id);
      if (keptFor !== `${s.seed}:${s.no}`) { kept = new Map(); keptFor = `${s.seed}:${s.no}`; }
      if (!kept.has(id)) kept.set(id, tilted(get(id), -100 * FORM.step * formOf(s, id)));
      return kept.get(id);
    }
    function today(s, id) {
      const x = 100 * LOAD.worst * tired(s, id);
      return x ? tilted(get(id), x - 100 * FORM.step * formOf(s, id)) : fresh(s, id);
    }
    function setKnocks(s, on) { s.knocks = on; s.load = {}; s.out = {}; }
    function afterMatch(s, games, rng) {            // games: [{teams, innings}] just played
      const played = new Map(), was = Object.assign({}, s.out);
      for (const g of games) for (const inn of g.innings) inn.bowlers.forEach((q, i) => played.set(q.id, inn.bowled[i]));
      for (const id of Object.keys(s.out)) if (--s.out[id] <= 0) delete s.out[id];
      s.squads.forEach((squad, t) => squad.forEach((id) => {
        const balls = played.get(id), risk = KNOCK.fresh + (KNOCK.tired - KNOCK.fresh) * tired(s, id);
        s.load[id] = balls == null ? Math.max(0, (s.load[id] || 0) - LOAD.rest) : Math.min(LOAD.full, (s.load[id] || 0) + LOAD.match + LOAD.ball * balls);
        if (balls == null || was[id] || rng() >= risk) return;
        s.out[id] = 1 + Math.floor(3 * rng());
        if (!enough(s, ready(s, t))) { delete s.out[id]; return; }        // never one that leaves a team without a side
        if (t === 0) s.news.push(`${get(id).name} has picked up a knock and misses ${s.out[id] === 1 ? 'the next match' : `the next ${s.out[id]} matches`}.`);
      }));
    }

    // ---------- selection ----------
    // The strongest eleven of those fit, tired men marked down, in batting order.
    function pickXI(s, t) {
      return E.battingOrder(field(s, ready(s, t))).map((q) => q.id);
    }
    // What is wrong with the user's eleven, in words; null if it can play.
    function fault(s) {
      const l = men(s.xi), n = E.needs(l), hurt = s.xi.find((id) => missing(s, id));
      if (s.xi.length !== 11) return s.xi.length < 11 ? `Pick ${11 - s.xi.length} more.` : 'That is more than eleven.';
      if (hurt) return `${get(hurt).name} is out.`;
      if (many(s, s.xi) > ABROAD) return `You have ${many(s, s.xi)} overseas players, and an IPL eleven may have ${ABROAD}.`;
      return n.bowlers ? `You need ${n.bowlers} more who can bowl.` : n.keeper ? 'You need someone who keeps wicket.' : null;
    }
    // After a knock or a swap: keeps the user's eleven and its order as far as possible and fills the gaps from the bench.
    function mend(s) {
      const stay = s.xi.filter((id) => s.squads[0].includes(id) && !missing(s, id)), bench = ready(s, 0).filter((id) => !stay.includes(id));
      if (s.xi.length !== 11 || stay.length === 11) { s.xi = stay; return; }      // a gap the user left is his to fill
      const xi = stay.slice(), now = (l) => l.map((id) => today(s, id));
      while (xi.length < 11) {
        const fits = bench.filter((id) => !xi.includes(id) && E.allowed(men(xi), get(id)) && many(s, xi.concat([id])) <= ABROAD);
        if (!fits.length) { s.xi = pickXI(s, 0); return; }
        const worth = (id) => { const w = E.teamWorth(now(xi.concat([id]))); return w.bat + w.bowl; };
        const id = fits.reduce((a, b) => (worth(b) > worth(a) ? b : a));
        xi.splice(E.battingOrder(men(xi.concat([id]))).indexOf(get(id)), 0, id);
        s.news.push(`${get(id).name} comes into your eleven.`);
      }
      s.xi = xi;
    }
    // Both sides of a fixture, home first, as they would walk out today.
    const eleven = (s, t) => (t === 0 && !fault(s) ? s.xi : pickXI(s, t)).map((id) => today(s, id));
    const sides = (s, g) => [eleven(s, g.h), eleven(s, g.a)];
    const env = (s, g) => data.grounds[groundOf(s, g.h)].env;

    // ---------- playing ----------
    const games = (s) => (s.stage === 'league' ? s.league[s.round] : s.stage === 'finals' ? s.finals.filter((g) => !g.inn) : []);
    const yours = (s) => games(s).find((g) => g.h === 0 || g.a === 0) || null;
    // Writes a finished match into its fixture and the season's figures. innings: [first, second]; homeFirst: the home side batted first.
    function record(s, g, innings, homeFirst, rng) {
      const w = E.winner(innings[0], innings[1]), first = homeFirst ? g.h : g.a, second = homeFirst ? g.a : g.h, line = (i) => [i.runs, i.wickets, i.balls];
      g.first = first;
      g.inn = homeFirst ? innings.map(line) : innings.map(line).reverse();
      g.won = w == null ? null : w ? second : first;
      if (g.won == null && g.k) {                    // a tied play-off goes to a super over, whose runs count for nobody
        const o = E.superOver(innings[1].bat, innings[0].bat, env(s, g), rng);
        g.won = o.winner ? first : second; g.tied = true; g.so = first === g.h ? o.runs.slice().reverse() : o.runs;
      }
      const worth = new Map(), add = (q, x) => worth.set(q.id, (worth.get(q.id) || 0) + x);
      innings.forEach((inn, n) => {
        inn.bat.forEach((q, i) => {
          const x = figures(s, q.id), faced = inn.faced[i] || inn.out[i] != null || i === inn.striker || i === inn.partner;
          x.m++; add(q, inn.batValue[i]);
          if (!faced) return;
          x.inns++; x.r += inn.made[i]; x.b += inn.faced[i]; x.f += inn.fours[i]; x.x += inn.sixes[i];
          if (inn.out[i] != null) x.o++;
          if (!x.hs || inn.made[i] > x.hs[0] || (inn.made[i] === x.hs[0] && inn.out[i] == null)) x.hs = [inn.made[i], inn.out[i] == null ? 1 : 0, inn.faced[i], n ? first : second];
        });
        inn.bowlers.forEach((q, i) => {
          add(q, inn.bowlValue[i]);
          if (!inn.bowled[i] && !inn.conceded[i]) return;
          const x = figures(s, q.id);
          x.bb += inn.bowled[i]; x.c += inn.conceded[i]; x.w += inn.took[i];
          if (!x.bf || inn.took[i] > x.bf[0] || (inn.took[i] === x.bf[0] && inn.conceded[i] < x.bf[1])) x.bf = [inn.took[i], inn.conceded[i], n ? second : first];
        });
      });
      worth.forEach((x, id) => { figures(s, id).v += x; });
      const star = [...worth].sort((a, b) => b[1] - a[1])[0][0];
      g.star = star; g.starFor = doing(innings, star);
      // The user's best win: the one his men were worth most in.
      if (g.won === 0) {
        const mine = innings[first === 0 ? 0 : 1].bat.reduce((n, q) => n + worth.get(q.id), 0);
        if (!s.best || mine > s.best.v) s.best = {v: mine, h: g.h, a: g.a, k: g.k || null, round: s.round, first, inn: innings.map(pack)};
      }
    }
    const figures = (s, id) => s.stats[id] || (s.stats[id] = {m: 0, inns: 0, r: 0, b: 0, f: 0, x: 0, o: 0, hs: null, bb: 0, c: 0, w: 0, bf: null, v: 0});
    function doing(innings, id) {                    // "71 (38) and 2/24"
      const out = [];
      for (const inn of innings) {
        const i = inn.bat.findIndex((q) => q.id === id), j = inn.bowlers.findIndex((q) => q.id === id);
        if (i >= 0 && inn.faced[i]) out.push(`${inn.made[i]}${inn.out[i] == null ? '*' : ''} (${inn.faced[i]})`);
        if (j >= 0 && inn.bowled[j]) out.push(`${inn.took[j]}/${inn.conceded[j]}`);
      }
      return out.join(' and ');
    }
    // An innings with ids and names in place of players, enough for its scorecard.
    const CARD = ['runs', 'wickets', 'balls', 'extras', 'striker', 'partner', 'made', 'faced', 'fours', 'sixes', 'out', 'bowled', 'conceded', 'took', 'dots'];
    function pack(inn) {
      const c = {bat: inn.bat.map((q) => ({name: q.name})), bowlers: inn.bowlers.map((q) => ({name: q.name}))};
      CARD.forEach((k) => { c[k] = Array.isArray(inn[k]) ? inn[k].slice() : inn[k]; });
      return c;
    }
    // Plays the whole round. mine: the user's own match if he played it on the page, {innings, homeFirst}.
    function play(s, rng, mine) {
      const list = games(s), own = yours(s), done = [];
      s.news = [];
      for (const g of list) {
        let innings, homeFirst;
        if (g === own && mine) ({innings, homeFirst} = mine);
        else {
          const [h, a] = sides(s, g).map((l) => E.side(l, true));
          homeFirst = rng() < 0.5;
          innings = E.match(homeFirst ? h : a, homeFirst ? a : h, env(s, g), rng).innings;
        }
        record(s, g, innings, homeFirst, rng);
        done.push({innings});
      }
      if (s.knocks) afterMatch(s, done, rng);
      mend(s);
      s.round++;
      if (s.stage === 'league' && s.round === ROUNDS / 2 && !s.real) openWindow(s, rng);
      else if (s.stage === 'league' && s.round === ROUNDS) startFinals(s);
      else if (s.stage === 'finals') nextFinal(s);
      return list;
    }

    // Everyone's place after each league round so far: race(s)[round][team] = 1 to 8, or 10.
    function race(s) {
      const played = s.league.findIndex((l) => !l.length || l.some((g) => !g.inn)), n = played < 0 ? s.league.length : played;
      return Array.from({length: n}, (_, i) => { const at = []; table(s.league.slice(0, i + 1).flat(), s.names.length).forEach((r, j) => { at[r.team] = j + 1; }); return at; });
    }
    // What people are talking about after a league round: at most three lines, the biggest first, each true of matches that were played.
    function headlines(s) {
      const n = s.round, out = [], add = (size, text) => out.push({size, text});
      if (n < 1 || n > ROUNDS || s.finals.some((g) => g.inn)) return [];
      const was = table(s.league.slice(0, n - 1).flat(), s.names.length).map((r) => r.team), is = standings(s), You = (t) => (t ? s.names[t] : 'You'), you = (t) => (t ? s.names[t] : 'you');
      if (n > 2 && was[0] !== is[0].team) add(60, `${You(is[0].team)} go top of the table.`);
      for (const {team, form} of is) {
        const last = form[form.length - 1], run = form.length - 1 - form.findLastIndex((x) => x !== last);
        if (run >= 4 && last !== 't') add((last === 'w' ? 40 : 34) + 5 * run, `${You(team)} have ${last === 'w' ? 'won' : 'lost'} ${run} in a row.`);
      }
      let star = null;
      for (const g of s.league[n - 1]) {
        if (!g.inn) continue;
        const beaten = g.won == null ? null : lost(g);
        if (g.won == null) add(48, `${You(g.h)} and ${you(g.a)} tied on ${g.inn[0][0]}.`);
        else if (n > 5 && beaten === was[0] && g.won === was[was.length - 1]) add(75, `Bottom of the table, ${you(g.won)} beat the leaders, ${you(beaten)}.`);
        [[g.h, g.a, g.inn[0]], [g.a, g.h, g.inn[1]]].forEach(([t, them, [runs, wickets]]) => {
          if (runs >= 225) add(40 + (runs - 225) / 2, `${You(t)} made ${runs}${wickets < 10 ? `/${wickets}` : ''} against ${you(them)}.`);
          if (wickets === 10 && runs <= 95) add(40 + (95 - runs), `${You(t)} were bowled out for ${runs} by ${you(them)}.`);
        });
        const [, made] = /^(\d+)\*? \(/.exec(g.starFor) || [0, 0], [, took] = /(\d+)\/\d+$/.exec(g.starFor) || [0, 0], size = Math.max(+made, 22 * took);
        if (size >= 80 && (!star || size > star.size)) star = {size, g};
      }
      if (star) {
        const id = star.g.star, t = s.squads.findIndex((l) => l.includes(id));
        add(20 + star.size / 3, `${s.called[id]} starred with ${star.g.starFor}${t < 0 ? '' : ` for ${you(t)}`}.`);
      }
      return out.sort((a, b) => b.size - a.size).slice(0, 3).map((x) => x.text);
    }

    // ---------- play-offs: 1 v 2 (winner to the final), 3 v 4, loser v winner, final ----------
    const standings = (s) => table(s.league.flat(), s.names.length);
    const seed = (s, t) => standings(s).findIndex((r) => r.team === t);
    function startFinals(s) {
      const t = standings(s).map((r) => r.team);
      s.stage = 'finals';
      s.finals = [{k: 'q1', h: t[0], a: t[1]}, {k: 'el', h: t[2], a: t[3]}];
    }
    const lost = (g) => (g.won === g.h ? g.a : g.h);
    function nextFinal(s) {                          // the side that finished higher in the league has the ground
      const [q1, el, q2, final] = s.finals, meet = (k, a, b) => s.finals.push(seed(s, a) < seed(s, b) ? {k, h: a, a: b} : {k, h: b, a});
      if (final) s.stage = 'done';
      else if (q2) meet('final', q1.won, q2.won);
      else meet('q2', lost(q1), el.won);
    }
    const champion = (s) => (s.stage === 'done' ? s.finals[3].won : null);
    // Where a team ended: 1 champion, 2 runner-up, 3 lost the second qualifier, 4 lost the eliminator, then its league place.
    function finish(s, t) {
      if (s.stage !== 'done') return null;
      const [, el, q2, final] = s.finals;
      return final.won === t ? 1 : lost(final) === t ? 2 : lost(q2) === t ? 3 : lost(el) === t ? 4 : seed(s, t) + 1;
    }

    // ---------- the swap window: half-way, every team may trade one man for an undrafted one, bottom of the table first ----------
    function openWindow(s, rng) {
      s.stage = 'window';
      const order = standings(s).map((r) => r.team).reverse(), me = order.indexOf(0);
      order.slice(0, me).forEach((t) => computerSwap(s, t, rng));
      s.after = order.slice(me + 1);
    }
    // Why the swap can't be made, or null. Both the squad and the men fit today must still make an eleven.
    function swapFault(s, t, out, q) {
      const squad = s.squads[t].filter((id) => id !== out).concat([q.id]);
      if (!s.squads[t].includes(out) || s.squads.some((l) => l.includes(q.id)) || !POOLS[s.pool](q)) return 'He isn’t available.';
      return legal(men(squad)) && legal(men(squad.filter((id) => !missing(s, id)))) ? null : 'You would be short of five bowlers or a keeper.';
    }
    // What a man who changes teams half-way had done for the one he leaves, so a club's records stay its own.
    function leave(s, t, id) {
      const x = s.stats[id];
      s.half = s.half || {};
      if (x && !s.half[id]) s.half[id] = {t, m: x.m, r: x.r, w: x.w, v: x.v};
    }
    // What each man did for team t this season: [{id, m, r, w, v}].
    function doneFor(s, t) {
      const ids = new Set([...s.squads[t], ...s.swaps.filter((x) => x.t === t).map((x) => x.out), ...Object.keys(s.half || {})]), where = new Map();
      s.squads.forEach((l, i) => l.forEach((id) => where.set(id, i)));
      return [...ids].map((id) => {
        const x = s.stats[id] || {m: 0, r: 0, w: 0, v: 0}, h = (s.half || {})[id], now = where.has(id) ? where.get(id) === t : !h, row = {id, m: 0, r: 0, w: 0, v: 0};
        for (const k of ['m', 'r', 'w', 'v']) row[k] = (h && h.t === t ? h[k] : 0) + (now ? x[k] - (h ? h[k] : 0) : 0);
        return row;
      }).filter((x) => x.m || where.get(x.id) === t);
    }
    // Two clubs exchange men, as many each way. The caller has checked that both may (draft-career.js).
    function trade(s, t, give, get_) {
      const change = (team, from, to) => { from.forEach((id) => leave(s, team, id)); s.squads[team] = s.squads[team].map((id) => (from.includes(id) ? to[from.indexOf(id)] : id)); };
      change(0, give, get_); change(t, get_, give);
      if (s.xi.length) mend(s);
    }
    function swap(s, t, out, q) {
      if (swapFault(s, t, out, q)) return false;
      leave(s, t, out);
      s.squads[t][s.squads[t].indexOf(out)] = q.id;
      s.called[q.id] = q.name;
      s.swaps.push({t, out, in: q.id});
      delete s.out[out]; delete s.load[out];
      if (t === 0) mend(s);
      return true;
    }
    function computerSwap(s, t, rng) {               // lets go of whoever is missed least, if the pool has better
      const now = (id) => fresh(s, id), squad = s.squads[t].map(now), worth = (l) => { const w = E.teamWorth(l); return w.bat + w.bowl; }, xi = E.bestXI(squad), bench = squad.filter((q) => !xi.includes(q));
      const out = bench.reduce((a, b) => (worth([b]) < worth([a]) ? b : a)), left = squad.filter((q) => q !== out);
      const q = E.pick(left, pool(s).map((x) => now(x.id)), 0, rng, SKILL[s.skill[t]] || 0, SQUAD);
      if (q && worth([q]) > worth([out]) + 0.5) swap(s, t, out.id, q);
    }
    function closeWindow(s, rng) { (s.after || []).forEach((t) => computerSwap(s, t, rng)); delete s.after; s.stage = 'league'; }

    // ---------- figures ----------
    // The season's best by a figure: 'r' runs, 'w' wickets, 'v' runs above an average player.
    function leaders(s, k, n) {
      const team = new Map(Object.entries(s.half || {}).map(([id, h]) => [id, h.t]));
      s.swaps.forEach((x) => team.set(x.out, x.t));
      s.squads.forEach((l, t) => l.forEach((id) => team.set(id, t)));
      const tie = {r: (x) => -x.b, w: (x) => -x.c, v: () => 0}[k];
      return Object.entries(s.stats).filter(([, x]) => x[k] > 0).map(([id, x]) => ({id, name: s.called[id] || 'Unknown', team: team.get(id), x}))
        .sort((a, b) => b.x[k] - a.x[k] || tie(b.x) - tie(a.x)).slice(0, n);
    }
    // The season's best eleven by runs above average, with five bowlers and a keeper.
    function dreamTeam(s) {
      const l = [];
      for (const r of leaders(s, 'v', PICKS * 2)) { const q = get(r.id); if (q && l.length < 11 && E.allowed(l.map((x) => get(x.id)), q)) l.push(r); }
      const order = E.battingOrder(l.map((r) => get(r.id)));
      return order.map((q) => l.find((r) => r.id === q.id));
    }
    function best(s, k) {                            // the highest score ('hs') or best bowling ('bf') of the season
      const better = k === 'hs' ? (a, b) => a[0] - b[0] || b[2] - a[2] : (a, b) => a[0] - b[0] || b[1] - a[1];
      const l = Object.entries(s.stats).filter(([, x]) => x[k]);
      return l.length ? l.reduce((a, b) => (better(b[1][k], a[1][k]) > 0 ? b : a)) : null;
    }

    // ---------- saving ----------
    // A saved season, checked and repaired, or null if it can't be used. A player who has left the data file is replaced by
    // the best man nobody drafted; what he did stays in the figures under his name.
    function restore(v, rng) {
      try {
        const s = JSON.parse(JSON.stringify(v)), TEAMS = s.real ? REAL.clubs.length : 8, whole = (l, n) => Array.isArray(l) && l.length === n;
        if (s.v !== VERSION || !['draft', 'keep', 'auction', 'league', 'window', 'finals', 'done'].includes(s.stage) || !POOLS[s.pool] || !whole(s.squads, TEAMS) || !whole(s.names, TEAMS) || !whole(s.homes, TEAMS) || !whole(s.skill, TEAMS)) return null;
        if (!whole(s.order, TEAMS) || new Set(s.order).size !== TEAMS || s.order.some((t) => !(t >= 0 && t < TEAMS))) return null;
        const all = s.squads.flat();
        if (new Set(all).size !== all.length || !['called', 'stats', 'load', 'out'].every((k) => s[k] && typeof s[k] === 'object') || !['news', 'swaps', 'finals', 'xi'].every((k) => Array.isArray(s[k]))) return null;
        const early = ['draft', 'keep', 'auction'].includes(s.stage);
        if (s.real && (s.real !== REAL.season || !whole(s.codes, TEAMS) || early || s.stage === 'window')) return null;
        if (s.no != null && !(s.no >= 1 && Number.isFinite(s.seed))) return null;
        if ((!early && !whole(s.league, ROUNDS)) || s.squads.some((l) => (early && s.stage !== 'keep' ? l.length > SQUAD : s.real ? l.length < 11 : l.length !== SQUAD))) return null;
        if (all.some((id) => !get(id))) s.news = [];
        s.squads.forEach((l, t) => {
          const lost = l.filter((id) => !get(id));
          if (s.real) { s.squads[t] = l.filter((id) => get(id)); return; }      // nobody replaces a man in a real squad
          for (const id of lost) {
            const at = l.indexOf(id), left = men(l.filter((x) => get(x))), q = E.pick(left, pool(s), 0, rng, 0, SQUAD);
            if (s.stats[id]) leave(s, t, id);
            l[at] = q.id; s.called[q.id] = q.name;
            delete s.out[id]; delete s.load[id];
            if (t === 0) s.news.push(`${s.called[id] || 'One of your players'} is no longer in the player file. ${q.name} takes his place.`);
          }
        });
        if (!early && s.stage !== 'done') {
          mend(s);
          if (s.squads.some((l, t) => !enough(s, ready(s, t)))) s.out = {};
        }
        if ((s.stage === 'finals' && !games(s).length) || (s.stage === 'done' && s.finals.length !== FINALS.length)) return null;
        if (!early) standings(s);
        return s;
      } catch (e) { return null; }
    }

    return {create, real, overseas, field, turn, wait, pool, mayTake, take, choose, picked, get, men, today, fresh, formOf, everyone, next, kickOff, mend, trade, doneFor, tired, missing, setKnocks, pickXI, fault, sides, env, groundOf, games, yours, play, standings,
      champion, finish, race, headlines, swapFault, swap, closeWindow, leaders, dreamTeam, best, restore, legal};
  }
  return {Season, fixtures, iplFixtures, table, snake, form, dice, shuffle, SKILL, TEAMS, SQUAD, PICKS, ROUNDS, FINALS};
});
