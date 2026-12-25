// The Draft page's match engine: plays T20 matches ball by ball from data/draft/profiles.json (scripts/draft_profiles.py).
// No page code in here, so scripts/draft_backtest.js runs the very same file against real matches.
//
// A ball that isn't a wide ends in 0, 1, 2, 3, 4, 6 or a wicket. The chance of each is proportional to
//   base x over x wickets down x required rate x how long he has been in x ground x day x batter x bowler
// with every factor read from the profiles. Wides, no-balls, byes and run-outs come at their league-wide rates.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.DraftEngine = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const K = 7, W = 6, BALLS = 120, QUOTA = 24;
  const RUNS = [0, 1, 2, 3, 4, 6, 0];
  const ZERO = [0, 0, 0, 0, 0, 0, 0];

  // A small seeded generator (mulberry32), so a match can be replayed from its seed.
  function random(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const normal = (rng) => Math.sqrt(-2 * Math.log(1 - rng())) * Math.cos(2 * Math.PI * rng());
  const bucket = (cuts, x) => { let i = 0; while (i < cuts.length && x >= cuts[i]) i++; return i; };

  function Engine(tables, options) {
    const T = tables, opt = Object.assign({daySd: 0.02}, options);
    const phaseOf = Array.from({length: 20}, (_, o) => bucket(T.cuts.phase, o));
    const fineOf = Array.from({length: 20}, (_, o) => bucket(T.cuts.fine, o));
    const value = T.value;                       // what each ending is worth in runs; a wicket is negative
    const p = new Float64Array(K);

    // ---------- players ----------
    // Average chances in a phase, for rating one player against average opposition.
    const phaseBase = [0, 1, 2].map((ph) => {
      const over = [3, 10, 17][ph];
      const q = T.base.map((b, k) => Math.exp(b + T.over[over][k] + T.wickets[fineOf[over] * 10 + [1, 3, 5][ph]][k]));
      const s = q.reduce((a, b) => a + b, 0);
      return q.map((x) => x / s);
    });
    function worth(factors, ph) {                // runs a ball against the average, in one phase
      const q = phaseBase[ph], f = factors[ph];
      let s = 0, v = 0, ref = 0;
      for (let k = 0; k < K; k++) { const x = q[k] * Math.exp(f[k] / 100); s += x; v += x * value[k]; ref += q[k] * value[k]; }
      return v / s - ref;
    }
    function prepare(player) {
      if (player.ready) return player;
      player.batWorth = [0, 1, 2].map((ph) => worth(player.batf || [ZERO, ZERO, ZERO], ph));
      player.bowlWorth = player.bowlf ? [0, 1, 2].map((ph) => -worth(player.bowlf, ph)) : null;
      player.ready = true;
      return player;
    }
    const canBowl = (player) => !!player.bowlf;

    // ---------- line-ups ----------
    // Batting order: where each man has usually batted, with better batters nudged up.
    function battingOrder(xi) {
      const at = (q) => (q.pos || 11) - 0.045 * (q.bat == null ? -45 : q.bat);
      return xi.slice().sort((a, b) => at(a) - at(b));
    }

    // Who bowls each over from `from` on: at most four overs each, never two running, best total worth. Hill climbing from a
    // legal plan; `used` is balls already bowled per man and `last` the man who bowled the previous over.
    const weight = [1.05, 0.95, 1.15];
    function bowlingPlan(xi, from, used, last) {
      const men = xi.map((q, i) => i).filter((i) => canBowl(xi[i])), n = 20 - from;
      if (n <= 0) return [];
      men.forEach((i) => prepare(xi[i]));
      const left = {};
      men.forEach((i) => { left[i] = Math.floor((QUOTA - ((used && used[i]) || 0)) / 6); });
      const gain = (i, o) => xi[i].bowlWorth[phaseOf[from + o]] * weight[phaseOf[from + o]];
      const total = (i) => gain(i, 0) + gain(i, Math.floor(n / 2)) + gain(i, n - 1);
      const best = men.slice().sort((a, b) => total(b) - total(a));
      const pool = [];
      best.forEach((i) => { for (let j = 0; j < left[i]; j++) pool.push(i); });
      if (pool.length < n) return null;
      const spare = pool.splice(n);
      // a legal start: always the man with most overs left who didn't bowl the last one
      const count = {}, plan = [];
      pool.forEach((i) => { count[i] = (count[i] || 0) + 1; });
      let prev = last == null ? -1 : last;
      for (let o = 0; o < n; o++) {
        const next = best.filter((i) => count[i] > 0 && i !== prev).sort((a, b) => count[b] - count[a])[0];
        if (next == null) return legalSearch(men, left, n, last);
        plan.push(next); count[next]--; prev = next;
      }
      const ok = (o, i) => (o > 0 ? plan[o - 1] !== i : i !== (last == null ? -1 : last)) && (o === n - 1 || plan[o + 1] !== i);
      for (let pass = 0, moved = true; moved && pass < 30; pass++) {
        moved = false;
        for (let a = 0; a < n; a++) {
          for (let b = a + 1; b < n; b++) {
            const x = plan[a], y = plan[b];
            if (x === y || gain(y, a) + gain(x, b) <= gain(x, a) + gain(y, b) + 1e-9) continue;
            plan[a] = y; plan[b] = x;
            if (ok(a, y) && ok(b, x)) moved = true; else { plan[a] = x; plan[b] = y; }
          }
          for (let s = 0; s < spare.length; s++) {
            const x = plan[a], y = spare[s];
            if (x === y || gain(y, a) <= gain(x, a) + 1e-9 || !ok(a, y)) continue;
            plan[a] = y; spare[s] = x; moved = true;
          }
        }
      }
      return plan;
    }
    // Backtracking, for the rare case where the quick start runs into the no-two-overs-running rule.
    function legalSearch(men, left, n, last) {
      const plan = [], count = Object.assign({}, left);
      let tries = 0;
      const go = (o, prev) => {
        if (o === n) return true;
        if (++tries > 20000) return false;
        for (const i of men.slice().sort((a, b) => count[b] - count[a])) {
          if (i === prev || !count[i]) continue;
          count[i]--; plan.push(i);
          if (go(o + 1, i)) return true;
          count[i]++; plan.pop();
        }
        return false;
      };
      return go(0, last == null ? -1 : last) ? plan : null;
    }
    // Men who may bowl the next over and still leave a legal plan for the rest.
    function mayBowl(inn) {
      const o = inn.balls / 6;
      return inn.bowlers.map((q, i) => i).filter((i) => {
        if (!canBowl(inn.bowlers[i]) || i === inn.lastBowler || inn.bowled[i] + 6 > QUOTA) return false;
        const used = inn.bowled.slice();
        used[i] += 6;
        return bowlingPlan(inn.bowlers, o + 1, used, i) !== null;
      });
    }

    // ---------- one innings ----------
    function innings(batting, bowling, env, target, plan) {
      batting.forEach(prepare); bowling.forEach(prepare);
      return {
        bat: batting, bowlers: bowling, env, target: target || 0, plan: plan || bowlingPlan(bowling, 0), over: 0,
        runs: 0, wickets: 0, balls: 0, striker: 0, partner: 1, next: 2, bowler: null, lastBowler: null, done: false,
        faced: batting.map(() => 0), made: batting.map(() => 0), fours: batting.map(() => 0), sixes: batting.map(() => 0), out: batting.map(() => null),
        bowled: bowling.map(() => 0), conceded: bowling.map(() => 0), took: bowling.map(() => 0), dots: bowling.map(() => 0),
        extras: 0, batValue: batting.map(() => 0), bowlValue: bowling.map(() => 0),
      };
    }
    const copy = (inn) => {
      const out = Object.assign({}, inn);
      for (const k of ['faced', 'made', 'fours', 'sixes', 'out', 'bowled', 'conceded', 'took', 'dots', 'batValue', 'bowlValue']) out[k] = inn[k].slice();
      return out;
    };

    function chances(inn) {                       // fills p; returns nothing
      const over = Math.floor(inn.balls / 6), ph = phaseOf[over], fine = fineOf[over], chase = inn.target > 0;
      const batter = inn.bat[inn.striker], bowler = inn.bowlers[inn.bowler];
      const a = T.over[(chase ? 20 : 0) + over], b = T.wickets[fine * 10 + inn.wickets], c = T.set[bucket(T.cuts.set, inn.faced[inn.striker]) * 3 + ph];
      const d = chase ? T.rate[fine * 8 + bucket(T.cuts.rate, 6 * Math.max(inn.target - inn.runs, 1) / (BALLS - inn.balls))] : ZERO;
      const f = batter.batf ? batter.batf[ph] : ZERO, s = batter.batf && bowler.type != null ? batter.batf[3 + bowler.type] : ZERO, g = bowler.bowlf[ph];
      let sum = 0;
      for (let k = 0; k < K; k++) { p[k] = Math.exp(T.base[k] + a[k] + b[k] + c[k] + d[k] + inn.env[k] + (f[k] + s[k] + g[k]) / 100); sum += p[k]; }
      for (let k = 0; k < K; k++) p[k] /= sum;
    }

    function newBatter(inn, end, order) {
      if (inn.wickets >= 10 || inn.next >= inn.bat.length) { inn.done = true; return; }
      if (order != null && order > inn.next) {     // the captain sends someone else in: he moves up the order
        for (const k of ['bat', 'faced', 'made', 'fours', 'sixes', 'out', 'batValue']) { const l = inn[k] = inn[k].slice(); l.splice(inn.next, 0, l.splice(order, 1)[0]); }
      }
      inn[end] = inn.next++;
    }

    // Plays one delivery and returns what happened. opts.bowler: who bowls a new over; opts.next: who comes in after a wicket.
    function ball(inn, rng, opts) {
      const over = Math.floor(inn.balls / 6);
      if (inn.balls % 6 === 0 && inn.bowler == null) inn.bowler = opts && opts.bowler != null ? opts.bowler : inn.plan[over];
      const i = inn.bowler, who = inn.bowlers[i], s = inn.striker, ph = phaseOf[over], R = T.rare;
      const e = {over, ball: inn.balls % 6 + 1, bowler: i, striker: s, runs: 0, bat: 0, kind: 'run', legal: true, out: null};
      if (rng() < R.wide[ph] * (who.wide || 1)) {
        let r = rng(), n = 0;
        while (n < 4 && r >= R.wide_runs[n]) r -= R.wide_runs[n++];
        Object.assign(e, {kind: 'wide', runs: n + 1, legal: false});
        inn.conceded[i] += e.runs; inn.extras += e.runs; inn.bowlValue[i] -= e.runs;
        if (n % 2) swap(inn);
      } else {
        const noBall = rng() < R.no_ball;
        chances(inn);
        let expect = 0;
        for (let k = 0; k < K; k++) expect += p[k] * value[k];
        inn.faced[s]++;
        if (noBall) { e.kind = 'noball'; e.legal = false; e.runs++; inn.extras++; inn.conceded[i]++; inn.bowlValue[i]--; }
        const runOut = rng() < R.run_out[fineOf[over]];
        let r = rng(), k = 0;
        while (k < W && r >= p[k]) r -= p[k++];
        if (noBall && k === W) k = 0;               // no bowler's wicket off a no-ball
        if (runOut) {                               // a run-out: any completed runs count
          let q = rng(), n = 0;
          while (n < 2 && q >= R.run_out_runs[n]) q -= R.run_out_runs[n++];
          k = n;
        }
        e.bat = RUNS[k]; e.runs += e.bat; e.expect = expect;
        inn.made[s] += e.bat; inn.conceded[i] += e.bat;
        const gain = value[k] - expect;
        inn.batValue[s] += gain; inn.bowlValue[i] -= gain;
        if (k === 4) inn.fours[s]++; else if (k === 5) inn.sixes[s]++;
        if (k === W) {
          e.kind = 'wicket'; e.out = s; inn.took[i]++; inn.wickets++; inn.out[s] = i;
          newBatter(inn, 'striker', opts && opts.next);
        } else {
          if (k === 0 && !runOut) {
            if (rng() < R.bye / 0.33) {             // byes and leg byes come almost only off balls that miss the bat
              const n = rng() < R.bye_four ? 4 : 1;
              e.kind = 'bye'; e.runs += n; inn.extras += n;
              if (n % 2) swap(inn);
            } else if (e.legal) inn.dots[i]++;
          }
          if (e.bat % 2) swap(inn);
          if (runOut) {
            const end = rng() < R.run_out_striker ? 'striker' : 'partner';
            e.kind = 'runout'; e.out = inn[end]; inn.out[inn[end]] = -1; inn.wickets++;
            inn.batValue[e.out] += value[W];
            newBatter(inn, end, opts && opts.next);
          }
        }
      }
      inn.runs += e.runs;
      if (e.legal) { inn.balls++; inn.bowled[i]++; }
      if (inn.target && inn.runs >= inn.target) inn.done = true;
      if (inn.balls >= BALLS) inn.done = true;
      if (e.legal && inn.balls % 6 === 0) { e.end = true; inn.lastBowler = i; inn.bowler = null; swap(inn); }
      return e;
    }
    function swap(inn) { const x = inn.striker; inn.striker = inn.partner; inn.partner = x; }

    // How good the pitch is today, the same for both sides: a tilt along the value of each ending.
    function day(env, rng) {
      const x = opt.daySd * normal(rng);
      return env.map((e, k) => e + x * value[k]);
    }

    // ---------- whole matches ----------
    // first and second: {bat: order, bowl: men, plan}. Returns both innings and the winner: 0, 1 or null for a tie.
    function finish(inn, rng) { while (!inn.done) ball(inn, rng); return inn; }
    const winner = (a, b) => (b.runs > a.runs ? 1 : b.runs === a.runs ? null : 0);
    function match(first, second, env, rng) {
      const e = day(env, rng);
      const a = finish(innings(first.bat, second.bat, e, 0, second.plan), rng);
      const b = finish(innings(second.bat, first.bat, e, a.runs + 1, first.plan), rng);
      return {innings: [a, b], winner: winner(a, b)};
    }
    // Settles a tie. a and b: the two elevens; a, who batted second in the match, bats first. An over each, three batters, two wickets, and
    // again if it is level: then nobody already out may bat, the last bowler rests, and the side that chased goes first.
    // Returns {winner: 0 for a or 1 for b, runs: [a's, b's] in the deciding over, overs: how many each side faced}.
    function superOver(a, b, env, rng) {
      const xis = [a, b], gone = [new Set(), new Set()], tired = [null, null], by = (l, f) => l.slice().sort((x, y) => f(y) - f(x));
      xis.forEach((l) => l.forEach(prepare));
      for (let n = 1, first = 0; ; n++, first = 1 - first) {
        const runs = [0, 0];
        for (const s of [first, 1 - first]) {
          const men = by(xis[s].filter((q) => !gone[s].has(q)), (q) => q.batWorth[2]).slice(0, 3), bowler = by(xis[1 - s].filter((q) => canBowl(q) && q !== tired[1 - s]), (q) => q.bowlWorth[2])[0];
          const inn = innings(men, [bowler], env, s === first ? 0 : runs[first] + 1, Array(BALLS / 6).fill(0));
          inn.balls = BALLS - 6; inn.wickets = 3; inn.bowler = 0;      // the last over, with a usual number of wickets down
          finish(inn, rng);
          runs[s] = inn.runs; tired[1 - s] = bowler;
          men.forEach((q, i) => { if (inn.out[i] != null) gone[s].add(q); });
        }
        if (runs[0] !== runs[1] || n === 4) return {winner: runs[1] > runs[0] ? 1 : 0, runs, overs: n};      // four level in a row doesn't happen; the first side keeps it if so
      }
    }
    // A side ready to play: batting order and a bowling plan against it (indices into the same order).
    function side(xi, keepOrder) {
      const bat = (keepOrder ? xi.slice() : battingOrder(xi)).map(prepare);
      return {bat, plan: bowlingPlan(bat, 0)};
    }
    // The chance that the side batting now wins (a tie counts half), by playing the rest n times. waiting: the other side.
    function winChance(live, waiting, n, rng) {
      const start = replan(copy(live)), reply = live.target ? null : bowlingPlan(live.bat, 0);
      let won = 0;
      for (let j = 0; j < n; j++) {
        const inn = finish(copy(start), rng);
        if (inn.target) { won += inn.runs >= inn.target ? 1 : inn.runs === inn.target - 1 ? 0.5 : 0; continue; }
        const b = finish(innings(waiting.bat, live.bat, live.env, inn.runs + 1, reply), rng);
        const w = winner(inn, b);
        won += w === 0 ? 1 : w === null ? 0.5 : 0;
      }
      return won / n;
    }
    // After a captain's change, the overs still to come are planned again.
    function replan(inn) {
      const next = Math.floor(inn.balls / 6) + (inn.bowler != null ? 1 : 0);
      const used = inn.bowled.slice();
      if (inn.bowler != null) used[inn.bowler] += 6 - inn.balls % 6;
      const rest = bowlingPlan(inn.bowlers, next, used, inn.bowler != null ? inn.bowler : inn.lastBowler);
      if (rest) inn.plan = inn.plan.slice(0, next).concat(rest);
      return inn;
    }

    // ---------- drafting ----------
    // Roughly how many balls each place in the order faces, and what a team is worth: runs a match above average.
    const FACED = [21, 20, 18, 16, 13, 10, 7, 5, 3, 2, 2];
    const mean = (w, m) => w[0] * m[0] + w[1] * m[1] + w[2] * m[2];
    const batScore = (q) => mean(prepare(q).batWorth, [0.35, 0.4, 0.25]);
    const bowlScore = (q) => (prepare(q).bowlWorth ? mean(q.bowlWorth, [0.3, 0.45, 0.25]) : null);
    // What the game goes by. A profile is the best guess at how good a player is per ball, so a few hundred fine balls can put a newcomer
    // above a man who has done it for 15 years. For the game each player's worth above DOUBT (runs a ball) counts only as far as his
    // career backs it: fully at `full` balls, league and T20I together, half as much or less for a beginner. Nobody is marked up.
    // His chances are tilted to match, so he plays as well as his overall says. Changes the players, once.
    const DOUBT = -0.05, CAREER = {bat: {half: 2500, full: 6000}, bowl: {half: 1500, full: 4500}};
    const backed = (n, c) => Math.min(1, n / (n + c.half) * (c.full + c.half) / c.full);
    const balls = (q, i) => q.balls[i] + (q.t20i ? q.t20i[i] : 0);
    function weigh(players) {
      const mark = (q, key, score, i, c, sign) => {
        const was = score(q), aim = DOUBT + (was - DOUBT) * backed(balls(q, i), c), f = q[key];
        if (was <= DOUBT || was - aim < 1e-6) return;
        const at = (x) => { q[key] = f.map((l, j) => (key === 'batf' && j > 2 ? l : l.map((v, k) => v - sign * x * value[k]))); q.ready = false; return score(q); };
        let lo = 0, hi = 100;
        for (let n = 0; n < 30; n++) { const x = (lo + hi) / 2; if (at(x) > aim) lo = x; else hi = x; }
        at(hi);
      };
      for (const q of players) {
        if (q.weighed) continue;
        q.weighed = true;
        if (q.batf) mark(q, 'batf', batScore, 0, CAREER.bat, 1);
        if (q.bowlf) mark(q, 'bowlf', bowlScore, 1, CAREER.bowl, -1);
      }
      return players;
    }
    const FILL_BAT = 0.02, FILL_BOWL = 0.03;      // what a late pick usually brings, for places still empty
    function teamWorth(xi) {
      const bat = xi.map(batScore), bowl = xi.map(bowlScore).filter((x) => x != null);
      for (let i = xi.length; i < 11; i++) bat.push(i < 7 ? FILL_BAT : -0.3);
      while (bowl.length < 5) bowl.push(FILL_BOWL);
      bat.sort((a, b) => b - a); bowl.sort((a, b) => b - a);
      return {bat: bat.reduce((s, x, i) => s + x * FACED[i], 0), bowl: bowl.slice(0, 5).reduce((s, x) => s + 24 * x, 0) + (bowl[5] ? 3 * bowl[5] : 0)};
    }
    // What the side still must have: five men who can bowl and one who has kept wicket. size: 11, or a season squad's 15.
    function needs(xi, size) {
      return {bowlers: Math.max(5 - xi.filter(canBowl).length, 0), keeper: xi.some((q) => q.keep) ? 0 : 1, left: (size || 11) - xi.length};
    }
    // Can he be picked and still leave room for what is missing? One man may fill both needs, but don't count on it.
    function allowed(xi, q, size) {
      const n = needs(xi.concat([q]), size);
      return n.left >= n.bowlers + n.keeper;
    }
    // The strongest legal eleven in a squad of up to 15, by trying them all (1,365 at most). Null if there isn't one.
    function bestXI(squad) {
      const l = squad.map((q) => ({q, bat: batScore(q), bowl: bowlScore(q), out: false})).sort((a, b) => b.bat - a.bat);
      const bowl = l.filter((r) => r.bowl != null).sort((a, b) => b.bowl - a.bowl);
      let top = -Infinity, best = null;
      const go = (from, drop) => {
        if (drop) { for (let i = from; i <= l.length - drop; i++) { l[i].out = true; go(i + 1, drop - 1); l[i].out = false; } return; }
        let v = 0, n = 0, m = 0, keep = false;
        for (const r of l) if (!r.out) { v += r.bat * FACED[n++]; keep = keep || !!r.q.keep; }
        for (const r of bowl) if (!r.out) { v += m < 5 ? 24 * r.bowl : m === 5 ? 3 * r.bowl : 0; m++; }
        if (keep && m >= 5 && v > top) { top = v; best = l.filter((r) => !r.out).map((r) => r.q); }
      };
      if (l.length >= 11) go(0, l.length - 11);
      return best;
    }
    // The strongest eleven in a squad too big to try them all, with at most `most` of the men abroad(q) says are from overseas. Starts from
    // the eleven best and changes one man, then two at a time, for as long as that helps. Null if no legal eleven is found.
    function bestOf(squad, abroad, most) {
      const l = squad.map((q) => ({bat: batScore(q), bowl: bowlScore(q), keep: !!q.keep, far: abroad(q), q})).sort((a, b) => b.bat - a.bat), n = l.length;
      if (n < 11) return null;
      const deep = l.map((r, i) => i).filter((i) => l[i].bowl != null).sort((a, b) => l[b].bowl - l[a].bowl), on = l.map(() => false);
      const value = () => {
        let v = 0, bats = 0, balls = 0, far = 0, keep = false;
        for (let i = 0; i < n; i++) if (on[i]) { v += l[i].bat * FACED[bats++]; keep = keep || l[i].keep; if (l[i].far) far++; }
        for (const i of deep) if (on[i]) { v += balls < 5 ? 24 * l[i].bowl : balls === 5 ? 3 * l[i].bowl : 0; balls++; }
        return v - 1000 * (Math.max(0, 5 - balls) + (keep ? 0 : 1) + Math.max(0, far - most));
      };
      l.map((r, i) => i).sort((a, b) => solo(l[b].q) - solo(l[a].q)).slice(0, 11).forEach((i) => { on[i] = true; });
      let top = value();
      const flip = (...ids) => ids.forEach((i) => { on[i] = !on[i]; });
      const better = (pairs) => {                   // the best change of that size, made if it helps
        let at = null;
        const ins = [], outs = [];
        on.forEach((x, i) => (x ? ins : outs).push(i));
        const look = (...ids) => { flip(...ids); const v = value(); if (v > top + 1e-9) { top = v; at = ids; } flip(...ids); };
        if (!pairs) for (const a of ins) for (const b of outs) look(a, b);
        else for (let i = 0; i < 11; i++) for (let j = i + 1; j < 11; j++) for (let x = 0; x < outs.length; x++) for (let y = x + 1; y < outs.length; y++) look(ins[i], ins[j], outs[x], outs[y]);
        if (at) flip(...at);
        return !!at;
      };
      while (better(false) || better(true));
      return top > -500 ? l.filter((r, i) => on[i]).map((r) => r.q) : null;
    }
    // Picks 12 to 15 of a squad: does he improve the eleven, or cover for a regular better than those already on the bench?
    function benchPick(squad, pool, rng, looseness, size) {
      const xi = bestXI(squad), n = needs(squad), fits = pool.filter((q) => allowed(squad, q, size));
      if (!xi) return fits.filter((q) => (n.bowlers && canBowl(q)) || (n.keeper && q.keep)).sort((a, b) => solo(b) - solo(a))[0] || fits[0];
      const top = (l, score, k) => l.slice().sort((a, b) => score(b) - score(a)).slice(0, k);
      const some = new Set([...top(fits, batScore, 40), ...top(fits.filter(canBowl), bowlScore, 40), ...top(fits.filter((q) => q.keep), batScore, 15)]);
      const whole = (l) => { const m = needs(l), t = teamWorth(l); return m.bowlers || m.keeper ? -Infinity : t.bat + t.bowl; };
      const now = whole(xi), bench = squad.filter((q) => !xi.includes(q)), short = xi.map((q) => xi.filter((x) => x !== q));
      const cover = short.map((l) => Math.max(now - 12, ...bench.map((q) => whole(l.concat([q])))));     // a hole costs 12 runs
      return [...some].map((q) => {
        const with_ = short.map((l) => whole(l.concat([q])));
        return {q, score: Math.max(0, Math.max(...with_) - now) + 0.3 * with_.reduce((s, w, i) => s + Math.max(0, w - cover[i]), 0) / 11 + 0.3 * (looseness || 0) * normal(rng)};
      }).sort((a, b) => b.score - a.score)[0].q;
    }
    const solo = (q) => { const t = teamWorth([q]); return t.bat + t.bowl; };
    // The rival's pick: the biggest gain in team worth, over how good a man for the same job will still be there next time.
    // For a squad (size 15) the first eleven are picked as a side, then the bench.
    function pick(xi, pool, wait, rng, looseness, size) {
      if (xi.length >= 11) return benchPick(xi, pool, rng, looseness, size);
      let fits = pool.filter((q) => allowed(xi, q));
      if (!fits.length) fits = pool.filter((q) => allowed(xi, q, size));      // a squad can still put this right on the bench
      const now = teamWorth(xi), total = now.bat + now.bowl;
      const rows = fits.map((q) => {
        const t = teamWorth(xi.concat([q]));
        return {q, gain: t.bat + t.bowl - total, job: canBowl(q) ? (batScore(q) > 0.05 ? 'both' : 'bowl') : q.keep ? 'keep' : 'bat'};
      }).sort((a, b) => b.gain - a.gain);
      const seen = {};
      rows.forEach((r) => { (seen[r.job] = seen[r.job] || []).push(r.gain); });
      rows.forEach((r) => { const l = seen[r.job]; r.score = r.gain - 0.6 * l[Math.min(wait + 1, l.length - 1)] + (looseness || 0) * normal(rng); });
      if (needs(xi).keeper && xi.length < 7) rows.forEach((r) => { if (r.q.keep) r.score += 0.4; });
      return rows.sort((a, b) => b.score - a.score)[0].q;
    }

    return {innings, ball, match, superOver, side, day, finish, winChance, replan, mayBowl, bowlingPlan, battingOrder, copy, winner, prepare, teamWorth, needs, allowed,
      bestXI, bestOf, pick, weigh, balls, batScore, bowlScore, canBowl, phaseOf};
  }

  return {Engine, random, RUNS};
});
