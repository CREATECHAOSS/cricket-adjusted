// The Timeless Test's rules: any two elevens since 1877, no time limit, so somebody always wins (or it's a tie). Turns the ratings of
// data/timeless/players.json into players for assets/test-engine.js, whose balls and tables (data/timeless/tables.json) come from
// Tests since 2001. No page code, so Node can test it (scripts/test_timeless.js). The page is assets/timeless.js.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(require('./test-engine.js')); else root.TimelessCore = make(root.TestEngine);
})(typeof self !== 'undefined' ? self : this, function (TestEngine) {
  'use strict';
  const {RUNS} = TestEngine, K = 7, W = 6, NOW = 2026, DAY = 90;
  // The engine's average player isn't quite the scorecards'. These two set runs a wicket and runs a ball of real modern elevens right
  // (scripts/timeless_check.js prints what they should be).
  const LEVEL = {wicket: 0.925, runs: 0.995};
  const log = Math.log, clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  const fold = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

  // Factors x 100 on the seven endings of a ball that make a man score `runs` times and get out (or take wickets) `wicket` times as often a ball.
  function endings(base, runs, wicket) {
    const p = base.map(Math.exp), all = p.reduce((a, b) => a + b, 0), mean = p.reduce((s, x, k) => s + x * RUNS[k], 0) / all * runs, out = Math.min(p[W] / all * wicket, 0.5);
    let tilt = 0, w = log(wicket);
    for (let i = 0; i < 40; i++) {
      const q = p.map((x, k) => x * Math.exp(k === W ? w : tilt * RUNS[k])), n = q.reduce((a, b) => a + b, 0), m = q.reduce((s, x, k) => s + x * RUNS[k], 0) / n, v = q.reduce((s, x, k) => s + x * RUNS[k] ** 2, 0) / n - m * m;
      tilt += clamp((mean - m) / v, -0.3, 0.3); w += log(out / (q[W] / n));
    }
    return p.map((_, k) => 100 * (k === W ? w : tilt * RUNS[k]));
  }

  // file: players.json; tables: tables.json
  function Timeless(file, tables) {
    const E = TestEngine.Engine(tables), at = Object.fromEntries(file.cols.map((c, i) => [c, i]));
    const players = file.players.map((r, i) => {
      const q = Object.fromEntries(file.cols.map((c) => [c, r[at[c]]]));
      q.id = i; q.key = fold(q.name); q.mid = (q.first + q.last) / 2; q.team = file.teams[q.teams[0]];
      // 100 is the average batter, or bowler, of his time; bigger is better at both
      q.rBat = Math.round(100 * q.bat); q.rBowl = q.share >= 0.03 ? Math.round(100 / q.bowl) : null;
      return q;
    });
    // k:10829 is number 10829 of the scorecards to 2024 and c:462411b3 a Cricsheet id; neither changes when the data is refreshed
    const short = (pid) => (pid[0] === 'k' ? (+pid.slice(2)).toString(36) : `-${pid.slice(2)}`), byPid = Object.fromEntries(players.map((q) => [short(q.pid), q]));
    const newest = Math.max(...players.map((q) => q.last || 0)), modern = file.decades.filter(([d]) => d >= 2000).reduce((s, [, x], _, l) => s + x / l.length, 0);
    const name = (i) => file.teams[i];

    // How much better an average player is now than one of year y, if standards rose by `rise` (0.2 is 20%) every hundred years.
    const since = (y, rise) => Math.pow(1 + rise, (NOW - y) / 100);
    // One man as the engine wants him. A share of the bowling under 2% is a man who bowls only if there's nobody else.
    function man(q, rise) {
      const g = since(q.mid, rise), bat = q.bat / g, bowl = q.bowl * g;
      const f = endings(tables.base, q.rate * LEVEL.runs, q.rate * LEVEL.runs / bat / LEVEL.wicket);
      return {id: q.id, q, name: q.name, pos: q.place, batf: [f, f], bowlf: endings(tables.base, q.econ, q.econ / bowl), bowl: 0, share: log(Math.max(q.share, 0.001)), opens: q.opens, spin: q.spin};
    }
    // Conditions: runs a wicket of the time you choose, against the average since 2000.
    const place = (level) => ({env: tables.env.map((l) => l.map((x, k) => x - (k === W ? log(level / modern) : 0))), clock: [1], asia: 0, home: -1});
    const CLOCK = 400;                                       // overs the captains and the table of match states think are left: plenty, always
    const setClock = (m) => { m.overs = m.spent + CLOCK; };

    function start(xi, opt, rng) {                          // xi: two lists of players. opt: {rise, level, first}
      const m = E.start(xi.map((l) => E.battingOrder(l.map((q) => man(q, opt.rise || 0)))), place(opt.level || modern), opt.first || 0, rng);
      setClock(m);
      return m;
    }
    // One ball. followOn: true or false when a captain has decided; the computer's enforces it just over half the time, as real ones do.
    function ball(m, rng, o) {
      if (!E.live(m).bowlers.some((_, i) => i !== E.live(m).lastBowler)) throw new Error('Nobody to bowl');
      const ask = o && o.followOn !== undefined ? o.followOn : rng() < 0.55, e = E.ball(m, rng, {declare: false, followOn: ask, ...(o && o.bowler !== undefined ? {bowler: o.bowler} : {})});
      if (m.result === null) setClock(m);
      return e;
    }
    // A knockout. xis: a power of two of elevens, already drawn: first against second, and so on. Plays one round: who goes through,
    // and the matches. A tie is played again.
    function round(xis, opt, rng) {
      const games = [];
      for (let i = 0; i < xis.length; i += 2) {
        let m;
        do m = match([xis[i], xis[i + 1]], {...opt, first: rng() < 0.5 ? 0 : 1}, rng); while (m.result === TestEngine.TIE);
        games.push({m, won: i + m.result});
      }
      return games;
    }
    function champion(xis, opt, rng) {                     // plays the whole cup; the winner's place in xis
      let at = xis.map((x, i) => i);
      while (at.length > 1) { const now = at; at = round(now.map((i) => xis[i]), opt, rng).map((g) => now[g.won]); }
      return at[0];
    }
    const finish = (m, rng) => { while (m.result === null) ball(m, rng); return m; };
    const match = (xi, opt, rng) => finish(start(xi, opt, rng), rng);

    // ---------- elevens ----------
    const games = file.games.map((g, i) => ({i, date: g[0], year: +g[0].slice(0, 4), teams: [g[1], g[2]], ground: g[3], result: g[4], xi: [g[5], g[6]]}));
    // Is this a side that can play: eleven different men, at least three of whom bowl?
    const bowlers = (l) => l.filter((q) => q.share >= 0.03).length;
    function wrong(l) {
      if (l.length !== 11) return `${l.length} players, not eleven`;
      if (new Set(l.map((q) => q.id)).size !== 11) return 'The same man twice';
      return bowlers(l) < 3 ? 'Too few bowlers: at least three are needed' : null;
    }
    // The best eleven of a team, a span of years, or everyone: five batters, an all-rounder, a keeper and four bowlers.
    function best({team = null, from = 0, to = 9999, tests = 20, rise = 0} = {}) {
      const pool = players.filter((q) => q.tests >= tests && q.last >= from && q.first <= to && (team === null || q.teams[0] === team)), xi = [];
      const lift = (q) => log(since(q.mid, rise)), bat = (q) => log(q.bat) - lift(q), bowl = (q) => -log(q.bowl) - lift(q), take = (l, n) => l.filter((q) => !xi.includes(q)).slice(0, n).forEach((q) => xi.push(q));
      const by = (f) => (a, b) => f(b) - f(a) || a.id - b.id;
      take(pool.filter((q) => q.stumped >= 3 && q.share < 0.03).sort(by(bat)), 1);
      take(pool.filter((q) => q.place < 3 && q.share < 0.1).sort(by(bat)), 2);
      take(pool.filter((q) => q.share >= 0.09 && q.place < 8 && q.bat > 0.9).sort(by((q) => bat(q) + 1.2 * bowl(q))), 1);
      take(pool.filter((q) => q.place >= 2.5 && q.stumped < 3).sort(by(bat)), 3);
      const attack = pool.filter((q) => q.share >= 0.14).sort(by(bowl));
      take(attack.filter((q) => q.spin), 1); take(attack.filter((q) => !q.spin), 3);
      take(pool.slice().sort(by(bat)), 11 - xi.length);
      return xi;
    }
    // Players whose name has every word asked for; those with most Tests first.
    function find(text, most = 8) {
      const words = fold(text).split(' ').filter(Boolean);
      if (!words.length) return [];
      const fits = players.filter((q) => words.every((w) => q.key.split(' ').some((x) => x.startsWith(w))));
      return fits.sort((a, b) => b.tests - a.tests || a.id - b.id).slice(0, most);
    }
    // ---------- links: two elevens as player ids, then the settings ----------
    const pack = (xi, o) => `${xi.map((l) => l.map((q) => short(q.pid)).join('.')).join('~')}~${Math.round(100 * (o.rise || 0))}~${o.decade || 0}`;
    function unpack(text) {
      const p = String(text).split('~'), xi = p.slice(0, 2).map((s) => s.split('.').map((x) => byPid[x]));
      if (xi.length !== 2 || xi.some((l) => l.some((q) => !q) || wrong(l))) return null;
      return {xi, rise: clamp((+p[2] || 0) / 100, 0, 1), decade: file.decades.some(([d]) => d === +p[3]) ? +p[3] : 0};
    }
    return {round, champion, E, players, games, teams: file.teams, name, decades: file.decades, modern, newest, man, start, ball, finish, match, best, find, wrong, pack, unpack, since, bowlers};
  }
  // Elevens people still argue about: team, date of the Test, what to call them.
  const FAMOUS = [
    ['Australia', '1948-08-14', 'The Invincibles, 1948'], ['West Indies', '1984-06-14', 'West Indies, 1984'], ['Australia', '2007-01-02', 'Australia, 2007'], ['England', '1953-08-15', 'England, 1953'],
    ['South Africa', '1970-03-05', 'South Africa, 1970'], ['India', '2018-12-26', 'India, 2018'], ['West Indies', '1950-06-24', 'West Indies, 1950'], ['Pakistan', '1987-02-11', 'Pakistan, 1987'],
    ['Australia', '1921-05-28', 'Australia, 1921'], ['Australia', '1975-01-04', 'Australia, 1975'], ['South Africa', '2012-07-19', 'South Africa, 2012'], ['Sri Lanka', '1998-08-27', 'Sri Lanka, 1998'],
    ['England', '2011-01-03', 'England, 2011'], ['New Zealand', '2021-06-18', 'New Zealand, 2021'], ['Australia', '1902-05-29', 'Australia, 1902'], ['England', '1928-11-30', 'England, 1928'],
  ];
  // The same number for the same words, so a link gives everyone the same answer.
  const seedOf = (text) => { let h = 2166136261; for (const c of text) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
  const dayOf = (m) => Math.floor(m.spent / DAY) + 1;
  return {Timeless, endings, fold, seedOf, dayOf, DAY, LEVEL, FAMOUS, random: TestEngine.random, TIE: TestEngine.TIE};
});
