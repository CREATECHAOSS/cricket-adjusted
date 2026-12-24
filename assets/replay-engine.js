// Change One Ball's engine: takes a real IPL match (data/replay, from scripts/ball_matches.py) to any ball, lets that ball end
// some other way, and has draft-engine.js play the rest. No page code in here, so scripts/replay_check.js can test it.
//
// From the chosen ball on, batters come in as they really did and bowlers keep their real overs. Where the real innings ended
// sooner, the best legal plan fills the overs left.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.ReplayEngine = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const RUN = 0, WIDE = 1, NOBALL = 2, BYE = 3, WICKET = 4, RUNOUT = 5, WIDE_OUT = 6, NOBALL_OUT = 7;
  const CHANGES = ['0', '1', '2', '3', '4', '6', 'W', 'wd'];
  const legal = (kind) => kind !== WIDE && kind !== NOBALL && kind !== WIDE_OUT && kind !== NOBALL_OUT;

  function Replay(E, data, options) {
    // How much conditions differ from day to day beyond the ground and season (chosen with replay_check.js), and how much one
    // ball's value varies, in runs squared.
    const opt = Object.assign({daySd: 0.02}, options), SPREAD = 5;
    const who = new Map(data.players.map((q) => [q.id, q])), value = data.tables.value;
    const expected = (inn) => E.ball(E.copy(inn), () => 0.999).expect;      // 0.999: no wide, no no-ball, so the engine rates the ball

    // game: the match's two innings from its season's file. Every ball gets the state before it.
    function open(row, game) {
      const sides = game.map(([bat, bowl, balls]) => ({bat: bat.map((i) => E.prepare(who.get(i))), bowl: bowl.map((i) => E.prepare(who.get(i))), balls}));
      const match = {row, sides, env: row.env, balls: [], from: [0, 0], ends: []};
      sides.forEach((side, n) => {
        match.from[n] = match.balls.length;
        const inn = E.innings(side.bat, side.bowl, row.env, n ? row.totals[0][0] + 1 : 0, []);
        inn.over = 0; inn.next = 0;
        const bowled = [];
        side.balls.split('|').forEach((text, over) => {
          let count = 0;
          const by = {};
          for (let j = 0; j < text.length; j += 5) {
            const [s, p, b] = [0, 1, 2].map((k) => parseInt(text[j + k], 36)), [bat, extra, kind, out] = data.endings[parseInt(text.slice(j + 3, j + 5), 36)];
            inn.striker = s; inn.partner = p; inn.bowler = b; inn.next = Math.max(inn.next, s + 1, p + 1);
            inn.balls = 6 * over + Math.min(count, 5);
            match.balls.push({n: match.balls.length, inn: n, over, ball: Math.min(count, 5) + 1, bat, extra, kind, out, before: E.copy(inn)});
            by[b] = (by[b] || 0) + 1;
            inn.runs += bat + extra;
            if (kind !== WIDE && kind !== WIDE_OUT) inn.faced[s]++;
            inn.made[s] += bat;
            if (bat === 4) inn.fours[s]++; else if (bat === 6) inn.sixes[s]++;
            inn.extras += extra;
            inn.conceded[b] += bat + (kind === BYE ? 0 : extra);
            if (legal(kind)) { inn.bowled[b]++; count++; if (kind === RUN && !bat) inn.dots[b]++; }
            if (out) { inn.wickets++; inn.out[out === 1 ? s : p] = kind === WICKET || kind === WIDE_OUT ? b : -1; if (kind === WICKET || kind === WIDE_OUT) inn.took[b]++; }
          }
          bowled.push(+Object.keys(by).sort((x, y) => by[y] - by[x])[0]);
          inn.lastBowler = inn.bowler;
        });
        inn.done = true;
        inn.balls = row.totals[n][2];
        match.ends.push(inn);
        // his real overs, then a plan for any the real innings didn't need
        const last = side.balls.split('|').length, used = inn.bowled.slice();
        if (row.totals[n][2] % 6) used[inn.bowler] += 6 - row.totals[n][2] % 6;
        side.plan = bowled.slice(0, 20).concat(last < 20 ? E.bowlingPlan(side.bowl, last, used, inn.bowler) || [] : []);
        for (let o = side.plan.length; o < 20; o++) side.plan.push(side.plan[o - 2]);
      });
      // What the balls so far say about the day: runs above what these players usually make here, shrunk towards none.
      let over = 0, seen = 0;
      match.balls.forEach((b) => {
        b.before.plan = sides[b.inn].plan;
        const spread = 1 / (1 / opt.daySd ** 2 + seen * SPREAD);
        b.day = [over * spread, Math.sqrt(spread)];
        if (b.kind === WIDE || b.kind === WIDE_OUT) return;
        over += (b.kind === WICKET ? value[6] : b.bat) - expected(b.before); seen++;
      });
      return match;
    }

    // The match straight after ball n, ended as `change` (one of CHANGES), or as it really did when change is null.
    function after(match, n, change) {
      const b = match.balls[n];
      if (change == null) {
        const next = match.balls[n + 1];
        if (next && next.inn === b.inn) return E.copy(next.before);
        return E.copy(match.ends[b.inn]);
      }
      const inn = E.copy(b.before), s = inn.striker, i = inn.bowler;
      if (change === 'wd') { inn.runs++; inn.extras++; inn.conceded[i]++; } else {
        inn.faced[s]++; inn.bowled[i]++;
        if (change === 'W') {
          inn.wickets++; inn.out[s] = i; inn.took[i]++;
          if (inn.wickets >= 10 || inn.next >= inn.bat.length) inn.done = true; else inn.striker = inn.next++;
        } else {
          const r = +change;
          inn.runs += r; inn.made[s] += r; inn.conceded[i] += r;
          if (r === 4) inn.fours[s]++; else if (r === 6) inn.sixes[s]++; else if (!r) inn.dots[i]++;
          if (r % 2) [inn.striker, inn.partner] = [inn.partner, inn.striker];
        }
        inn.balls++;
        if (inn.balls % 6 === 0) { inn.lastBowler = i; inn.bowler = null; [inn.striker, inn.partner] = [inn.partner, inn.striker]; }
      }
      if ((inn.target && inn.runs >= inn.target) || inn.balls >= 120) inn.done = true;
      return inn;
    }

    const normal = (rng) => Math.sqrt(-2 * Math.log(1 - rng())) * Math.cos(2 * Math.PI * rng());
    // Plays from a live innings, reached after ball n, to the end of the match. See: called with every ball if given.
    function rest(match, n, live, rng, see) {
      const [m, sd] = match.balls[n].day, x = m + sd * normal(rng), env = match.env.map((e, k) => e + x * value[k]), first = !live.target, a = Object.assign(E.copy(live), {env});
      while (!a.done) { const e = E.ball(a, rng); if (see) see(a, e); }
      if (!first) return {innings: [match.ends[0], a], winner: E.winner(match.ends[0], a)};
      const side = match.sides[1], b = E.innings(side.bat, side.bowl, env, a.runs + 1, side.plan);
      while (!b.done) { const e = E.ball(b, rng); if (see) see(b, e); }
      return {innings: [a, b], winner: E.winner(a, b)};
    }
    // `times` endings from a live innings after ball n: how often the side batting first wins (a tie is half), and the totals reached.
    function odds(match, n, live, times, rng) {
      let won = 0, ties = 0;
      const totals = [[], []];
      if (live.done && live.target) times = 1;
      for (let j = 0; j < times; j++) {
        const r = rest(match, n, live, rng);
        if (r.winner === 0) won++; else if (r.winner === null) ties++;
        r.innings.forEach((x, k) => totals[k].push(x.runs));
      }
      totals.forEach((l) => l.sort((x, y) => x - y));
      return {first: (won + ties / 2) / times, tie: ties / times, totals: totals.map((l) => [0.1, 0.5, 0.9].map((q) => l[Math.round(q * (times - 1))]))};
    }
    return {open, after, rest, odds};
  }
  return {Replay, CHANGES, KIND: {RUN, WIDE, NOBALL, BYE, WICKET, RUNOUT, WIDE_OUT, NOBALL_OUT}};
});
