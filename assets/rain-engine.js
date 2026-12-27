/* The Rain Rule's arithmetic, no page needed. Numbers from data/rain/rain.json (scripts/rain_build.py); the same formulas as
   scripts/rain_rule.py and scripts/rain_dl.py, checked against them by scripts/test_rain.py. Overs are given in balls. */
(function (root) {
  'use strict';
  const FULL = 120;

  function area(z) {                                   // under the bell curve, good to 1e-7
    const t = 1 / (1 + .2316419 * Math.abs(z));
    const p = Math.exp(-z * z / 2) / Math.sqrt(2 * Math.PI) * t * (.31938153 + t * (-.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
    return z > 0 ? 1 - p : p;
  }

  function make(data) {
    const R = data.rule, I = data.first, T = data.table, P = data.dls;

    // ---- ours ----
    function toCome(balls, down, target) {             // runs a chase still holds
      if (down >= 10 || balls <= 0) return 0;
      const e = Math.pow(target / R.usual, R.a), F = R.F[down];
      return R.Z * F * e * (1 - Math.exp(-R.b * balls / 6 / (F * Math.pow(e, R.n))));
    }
    function parts(balls, down, target) {
      const m = toCome(balls, down, target), f = balls / FULL;
      return { m, s: Math.sqrt(R.c0 * m + R.c1 * m * m + 1), d: R.d[0] * f + R.d[1] * f * f };
    }
    function z(balls, down, need, target) {
      const p = parts(balls, down, target);
      return (p.m + .5 - need) / p.s + p.d;
    }
    // target = first side's full-length score plus one, which says what sort of day it is
    const chance = (balls, down, need, target) => need <= 0 ? 1 : balls <= 0 || down >= 10 ? 0 : area(z(balls, down, need, target));
    function needAfter(balls, down, need, target, left) {
      const was = z(balls, down, need, target), p = parts(left, down, target);
      return Math.max(1, Math.round(p.m + .5 - p.s * (was - p.d)));
    }
    function parNeed(balls, down, target) {            // runs still wanted that make it one in two
      const p = parts(balls, down, target);
      return p.m + .5 + p.d * p.s;
    }
    const share = (balls, down, target) => parNeed(balls, down, target) / parNeed(FULL, 0, target);

    function heading(balls, down, score) {             // full-length score of a first innings stopped with `balls` left
      const run = (u, w) => w >= 10 ? 0 : I.Z * I.F[w] * (1 - Math.exp(-I.b * u / 6 / I.F[w]));
      const m = run(balls, down), usual = Math.max(run(FULL, 0) - m, 1);
      return score + Math.pow((score + I.K) / (usual + I.K), I.power) * m;
    }

    // ---- Duckworth-Lewis: the published table, and our rebuild of the later editions ----
    const curve = (u, F, b) => F * (1 - Math.exp(-b * u / F));
    const table = (balls, down) => down >= 10 ? 0 : curve(balls / 6, T.F[down], T.b) / curve(FULL / 6, 1, T.b);
    function later(balls, down, lam) {
      if (down >= 10) return 0;
      const F = down ? P[3 + down] : 1, n = Math.max(P[13] - P[14] * down, 0);
      return P[0] * F * Math.pow(lam, n + 1) * (1 - Math.exp(-P[1] * balls / 6 / (F * Math.pow(lam, n))));
    }
    function solve(f, s) {
      let lo = .1, hi = 8;
      for (let i = 0; i < 50; i++) { const mid = (lo + hi) / 2; if (f(mid) < s) lo = mid; else hi = mid; }
      return (lo + hi) / 2;
    }

    /* A match so far. `lost` keeps what each rule has taken off for overs lost; for D/L that is a share of the innings. */
    function begin(first) {
      const s = first.runs, unused = first.stopped ? FULL - first.balls : 0, down = first.stopped ? first.down : 10;
      const full = unused ? heading(unused, down, s) : s;
      const lam = solve((x) => later(FULL, 0, x) - (unused ? later(unused, down, x) : 0), s);
      const r1 = 1 - (unused ? table(unused, down) : 0);
      return { s, full, day: full + 1, lam, r1, average: I.average, faced: FULL - unused, due: FULL, target: full + 1, table: 1, later: later(FULL, 0, lam) };
    }
    function targets(m) {
      const f = (x) => Math.floor(x + 1e-9) + 1;
      return {
        ours: Math.max(1, Math.round(m.target)), dls: f(m.later),
        table: f(m.table <= m.r1 ? m.s * m.table / m.r1 : m.s + m.average * (m.table - m.r1)), rate: f(m.s * m.due / m.faced)
      };
    }
    function lose(m, at) {                             // at: {bowled, score, down, lost} in balls; a new match state
      const left = m.due - at.bowled, now = left - at.lost;
      const need = needAfter(left, at.down, m.target - at.score, m.day, now);
      return Object.assign({}, m, {
        due: m.due - at.lost, target: at.score + need,
        table: m.table - table(left, at.down) + table(now, at.down), later: m.later - later(left, at.down, m.lam) + later(now, at.down, m.lam)
      });
    }
    function stop(m, at) {                             // the runs each rule wants on the board to win if it ends here
      const left = m.due - at.bowled, end = lose(m, Object.assign({}, at, { lost: left })), t = targets(end);
      let ours = 0;
      while (chance(left, at.down, m.target - ours, m.day) <= .5 && ours < m.target) ours++;
      return Object.assign(t, { ours });
    }
    return { FULL, toCome, chance, needAfter, parNeed, share, heading, table, later, begin, targets, lose, stop };
  }

  const api = { make, area };
  if (typeof module !== 'undefined') module.exports = api; else root.RainRule = api;
})(typeof window === 'undefined' ? globalThis : window);
