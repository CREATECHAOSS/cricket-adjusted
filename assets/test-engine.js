// Plays a five-day Test ball by ball from the tables of scripts/fiveday_profiles.py. No page code in here, so
// scripts/fiveday_play.js runs the very same file against real matches. It failed that test (README, "Test engine"), so no page uses it.
//
// A ball that isn't a wide ends in 0, 1, 2, 3, 4, 6 or a wicket. The chance of each is proportional to
//   base x ball age x innings x wear x how long he has been in x wickets down x state of the match x home x the bowler's spell
//   x overs he has bowled x ground x day x batter x bowler
// Each match has a number of overs that rain, bad light and slow over rates leave it, drawn from the host country's real ones.
// Captains choose bowlers, declare and enforce the follow-on as real ones did. Results: 0 or 1 (the side that won), DRAW, TIE.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.TestEngine = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const K = 7, W = 6, RUNS = [0, 1, 2, 3, 4, 6, 0], DRAW = 2, TIE = 3;
  const NEW_BALL = 80, FOLLOW_ON = 200;
  const REGULAR = Math.log(0.01);                 // a man with less than 1% of his side's overs bowls only if there is nobody else

  // A small seeded generator (mulberry32), as in draft-engine.js, so a match can be replayed from its seed.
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
  const chance = (c, x) => { let z = 0; for (let i = 0; i < c.length; i++) z += c[i] * x[i]; return 1 / (1 + Math.exp(-z)); };
  const clip = (x, a, b) => Math.min(b, Math.max(a, x));
  const zeros = (l) => l.map(() => 0);

  function Engine(tables, options) {
    // swing: how much innings and matches vary beyond luck, times what the tables say
    const T = tables, C = T.cuts, Q = T.stateCuts, R = T.rare, cap = T.captain, opt = Object.assign({swing: 1}, options);
    const p = new Float64Array(K);

    // ---------- the match ----------
    // sides: two elevens in batting order. place: {env: log factors against pace and spin, clock: chances of 0-9, 10-19... overs,
    // asia, home: 0, 1 or -1}. first: the side batting first.
    function start(sides, place, first, rng) {
      let r = rng(), n = 0;
      while (n < place.clock.length - 1 && r >= place.clock[n]) r -= place.clock[n++];
      const m = {
        sides, place, overs: Math.max(1, 10 * n + Math.floor(10 * rng())), spent: 0, innings: [], totals: [0, 0], followOn: false, result: null, margin: null,
        day: {wicket: opt.swing * T.sd.wicket[0] * normal(rng), runs: opt.swing * T.sd.runs[0] * normal(rng)},
      };
      open(m, first, rng);
      return m;
    }
    function open(m, team, rng) {
      const bat = m.sides[team], bowl = m.sides[1 - team];
      m.innings.push({
        team, bat, bowlers: bowl, runs: 0, wickets: 0, over: 0, legal: 0, extras: 0, striker: 0, partner: 1, next: 2, declared: false, done: false,
        bowler: null, lastBowler: null, thisOver: 0,
        day: {wicket: m.day.wicket + opt.swing * T.sd.wicket[1] * normal(rng), runs: m.day.runs + opt.swing * T.sd.runs[1] * normal(rng)},
        made: zeros(bat), faced: zeros(bat), fours: zeros(bat), sixes: zeros(bat), out: bat.map(() => null),
        balls: zeros(bowl), conceded: zeros(bowl), took: zeros(bowl), maidens: zeros(bowl), spell: zeros(bowl), load: zeros(bowl), last: bowl.map(() => -1),
      });
    }
    const live = (m) => m.innings[m.innings.length - 1];
    const left = (m) => Math.max(m.overs - m.spent, 1);
    const lead = (m) => { const t = live(m).team; return m.totals[t] - m.totals[1 - t]; };

    // ---------- captains ----------
    // What he looks at before declaring; the same sums as declare_features() in fiveday_profiles.py.
    function declareChance(m) {
      const n = m.innings.length - 1, inn = live(m), l = lead(m), t = left(m), w = Math.min(inn.wickets, 9) / 10;
      if (!mayDeclare(m) || !inn.over || !(inn.runs >= 100 || l > 100)) return 0;
      if (n < 2) {
        const x = Math.min((n ? l : inn.runs) / 100, 5);
        return chance(cap.declare[n], [1, Math.min(inn.runs, 700) / 100, x, x * x / 5, w, w * w, t / 100, (t / 100) ** 2]);
      }
      const need = clip((l + 1) / Math.max(t, 10), 0, 12), x = clip(l / 100, 0, 6), a = Math.min(need, 4);
      return chance(cap.declare[2], [1, x, x * x / 5, a, a * a / 4, need / 4, w, t / 100, (t / 100) ** 2]);
    }
    const mayDeclare = (m) => m.result === null && (m.innings.length < 3 || (m.innings.length === 3 && lead(m) > 0));
    function declare(m, rng, opts) {
      if (!mayDeclare(m)) throw new Error('No declaration possible here');
      live(m).declared = true;
      close(m, rng, opts);
    }
    const mayEnforce = (m) => m.innings.length === 2 && live(m).done && -lead(m) >= FOLLOW_ON;
    const enforceChance = (m) => chance(cap.follow, [1, -lead(m) / 100, (m.overs - m.spent) / 100, live(m).over / 100]);

    // Who may bowl the next over: anyone but the man who bowled the last one.
    const mayBowl = (inn) => inn.bowlers.map((q, i) => i).filter((i) => i !== inn.lastBowler);
    // How likely each man is to bowl the next over, from the model of real captains; the same sums as choice_features() in fiveday_profiles.py.
    function bowlerOdds(m) {
      const inn = live(m), c = cap.bowl, o = inn.over, age = o % NEW_BALL, fresh = age < 12 ? 1 : 0, wear = m.spent / 100, asia = m.place.asia ? 1 : 0;
      let men = mayBowl(inn).filter((i) => inn.bowlers[i].share > REGULAR);
      if (men.length < 2) men = mayBowl(inn);
      let sum = 0;
      const w = men.map((i) => {
        const q = inn.bowlers[i], s = q.spin ? 1 : 0, last = inn.last[i], on = last >= 0 && last === o - 2 ? 1 : 0, t = Math.min(inn.took[i], 5) / 5;
        const sp = on * Math.min(inn.spell[i], 20) / 10, l = Math.min(inn.load[i], 60) / 10;
        const z = c[0] * q.share + c[1] * (age < 2 ? q.opens : 0) + c[2] * (1 - s) * fresh + c[3] * s * wear + c[4] * s * asia + c[5] * (last < 0 ? 1 : 0)
          + c[6] * (last >= 0 && !on ? Math.min(o - last, 30) / 10 : 0) + c[7] * on + c[8] * sp + c[9] * sp * sp + c[10] * sp * s + c[11] * l + c[12] * l * l / 5
          + c[13] * l * s + c[14] * q.bowl + c[15] * t + c[16] * t * on + c[17] * (s && age >= 25 ? 1 : 0) + c[18] * q.share * fresh;
        const x = Math.exp(z);
        sum += x;
        return x;
      });
      return {men, odds: w.map((x) => x / sum)};
    }
    function chooseBowler(m, rng) {
      const {men, odds} = bowlerOdds(m);
      let r = rng(), j = 0;
      while (j < men.length - 1 && r >= odds[j]) r -= odds[j++];
      return men[j];
    }

    // ---------- one ball ----------
    function startOver(m, i) {
      const inn = live(m), q = inn.bowlers[i], s = q.spin ? 1 : 0, n = m.innings.length - 1;
      if (i === inn.lastBowler) throw new Error('Nobody bowls two overs running');
      inn.bowler = i;
      inn.thisOver = 0; inn.legal = 0;
      inn.spell[i] = inn.last[i] >= 0 && inn.last[i] === inn.over - 2 ? inn.spell[i] : 0;
      const home = m.place.home, h = home < 0 ? 1 : home === inn.team ? 0 : 2;
      const parts = [T.base, T.age[bucket(C.age, inn.over % NEW_BALL) * 2 + s], T.inn[n * 2 + s], T.wear[(bucket(C.wear, m.spent) * 2 + s) * 2 + (m.place.asia ? 1 : 0)],
        T.home[h], T.spell[bucket(C.spell, inn.spell[i]) * 2 + s], T.load[bucket(C.load, inn.load[i]) * 2 + s], m.place.env[s]];
      inn.still = new Float64Array(K);
      for (let k = 0; k < K; k++) {
        let x = q.bowlf[k] / 100 + (k === W ? inn.day.wicket : inn.day.runs * RUNS[k]);
        for (const f of parts) x += f[k];
        inn.still[k] = x;
      }
    }
    function state(m) {                           // which row of the state table; the same as state_index() in fiveday_profiles.py
      const inn = live(m), n = m.innings.length - 1, t = left(m);
      if (n === 0) return bucket(Q.left1, t);
      const l = lead(m);
      if (n === 1) return 3 + bucket(Q.lead2, l) * 3 + bucket(Q.left2, t);
      if (n === 2) return 12 + bucket(Q.lead3, l) * 3 + bucket(Q.left3, t);
      return 33 + bucket(Q.rate4, Math.max(1 - l, 1) / t) * 3 + bucket(Q.down4, inn.wickets);
    }
    function chances(m, inn) {                    // fills p
      const q = inn.bat[inn.striker], f = q.batf[inn.bowlers[inn.bowler].spin ? 1 : 0], g = inn.still;
      const a = T.set[bucket(C.set, inn.faced[inn.striker])], b = T.wickets[inn.wickets], c = T.state[state(m)];
      let sum = 0;
      for (let k = 0; k < K; k++) { p[k] = Math.exp(g[k] + a[k] + b[k] + c[k] + f[k] / 100); sum += p[k]; }
      for (let k = 0; k < K; k++) p[k] /= sum;
    }
    const swap = (inn) => { const x = inn.striker; inn.striker = inn.partner; inn.partner = x; };

    // Plays one delivery and returns what happened. Before an over the captains have their say: opts.bowler (who bowls it) and
    // opts.declare (true or false) overrule the model, and so does opts.followOn (true or false) at the end of the second innings.
    // Returns null if the over never started, because of a declaration.
    function ball(m, rng, opts) {
      if (m.result !== null) throw new Error('The match is over');
      const inn = live(m), o = opts || {};
      if (inn.bowler === null) {
        if (o.declare === true || (o.declare === undefined && rng() < declareChance(m))) { declare(m, rng, o); return null; }
        startOver(m, o.bowler === undefined ? chooseBowler(m, rng) : o.bowler);
      }
      const i = inn.bowler, s = inn.striker, sp = inn.bowlers[i].spin ? 1 : 0;
      const e = {innings: m.innings.length - 1, over: inn.over, bowler: i, striker: s, runs: 0, bat: 0, kind: 'run', legal: true, out: null};
      let charged = 0;
      if (rng() < R.wide) {
        let r = rng(), n = 0;
        while (n < 4 && r >= R.wide_runs[n]) r -= R.wide_runs[n++];
        e.kind = 'wide'; e.legal = false; e.runs = charged = n + 1; inn.extras += e.runs;
        if (n % 2) swap(inn);
      } else {
        const noBall = rng() < R.no_ball[sp], runOut = rng() < R.run_out;
        chances(m, inn);
        let r = rng(), k = 0;
        while (k < W && r >= p[k]) r -= p[k++];
        if (runOut || (noBall && k === W)) k = 0;  // no bowler's wicket off a no-ball, no completed run on a run-out
        inn.faced[s]++;
        if (noBall) { e.kind = 'noball'; e.legal = false; e.runs = charged = 1; inn.extras++; }
        e.bat = RUNS[k]; e.runs += e.bat; charged += e.bat;
        inn.made[s] += e.bat;
        if (k === 4) inn.fours[s]++; else if (k === 5) inn.sixes[s]++;
        if (k === W) { e.kind = 'wicket'; e.out = s; inn.took[i]++; fall(inn, 'striker', i); }
        else if (runOut) {
          const end = rng() < R.run_out_striker ? 'striker' : 'partner';
          e.kind = 'runout'; e.out = inn[end]; fall(inn, end, -1);
        } else if (k === 0) {
          if (rng() < R.bye[sp] / Math.exp(T.base[0])) {     // byes and leg byes: off balls that miss the bat
            const n = rng() < R.bye_four ? 4 : 1;
            if (!noBall) e.kind = 'bye';
            e.runs += n; inn.extras += n;
            if (n % 2) swap(inn);
          }
        } else if (e.bat % 2) swap(inn);
      }
      inn.runs += e.runs; m.totals[inn.team] += e.runs;
      inn.conceded[i] += charged; inn.thisOver += charged;
      if (e.legal) { inn.balls[i]++; inn.legal++; }
      const won = m.innings.length === 4 && lead(m) > 0;
      if (inn.wickets === 10 || won || inn.legal === 6) endOver(m, inn);
      if (inn.wickets === 10 || won) close(m, rng, o);
      else if (inn.bowler === null) { e.end = true; if (m.spent >= m.overs) { inn.done = true; m.result = DRAW; } }
      return e;
    }
    function fall(inn, end, by) {
      inn.out[inn[end]] = by; inn.wickets++;
      if (inn.wickets < 10) inn[end] = inn.next++;
    }
    function endOver(m, inn) {                    // a part over counts as an over off the clock
      const i = inn.bowler;
      if (inn.legal === 6 && inn.thisOver === 0) inn.maidens[i]++;
      inn.spell[i]++; inn.load[i]++; inn.last[i] = inn.over; inn.lastBowler = i; inn.bowler = null;
      inn.over++; m.spent++;
      swap(inn);
    }
    // An innings is over: is the match, and if not, who bats?
    function close(m, rng, opts) {
      const inn = live(m), n = m.innings.length, t = inn.team, by = lead(m);
      inn.done = true;
      if (n === 4) {
        m.result = by > 0 ? t : by < 0 ? 1 - t : TIE;
        if (by > 0) m.margin = {wickets: 10 - inn.wickets}; else if (by < 0) m.margin = {runs: -by};
      } else if (n === 3 && by < 0) { m.result = 1 - t; m.margin = {innings: true, runs: -by}; }
      else if (m.spent >= m.overs) m.result = DRAW;
      else if (n === 2) {
        const ask = opts && opts.followOn;
        m.followOn = mayEnforce(m) && (ask === undefined ? rng() < enforceChance(m) : !!ask);
        open(m, m.followOn ? t : 1 - t, rng);
      } else open(m, 1 - t, rng);
    }

    // ---------- whole matches ----------
    function finish(m, rng) { while (m.result === null) ball(m, rng); return m; }
    const match = (sides, place, first, rng) => finish(start(sides, place, first, rng), rng);
    // Batting order: where each man has usually batted.
    const battingOrder = (xi) => xi.slice().sort((a, b) => (a.pos || 8) - (b.pos || 8));

    return {start, ball, finish, match, live, lead, left, mayBowl, mayDeclare, declareChance, mayEnforce, enforceChance, bowlerOdds, chooseBowler, battingOrder, state};
  }

  return {Engine, random, RUNS, DRAW, TIE};
});
