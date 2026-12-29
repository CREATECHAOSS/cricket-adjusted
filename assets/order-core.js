// The runs still to come in a T20 innings for any batting order, worked out exactly ball by ball, last ball first. Tables: scripts/order_fit.py. No page code.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.OrderCore = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const K = 7, W = 6, RUNS = [0, 1, 2, 3, 4, 6, 0], Q = 4, FINE = [6, 11, 15, 17, 19], PH = [6, 15];
  const cut = (c, x) => { let i = 0; while (i < c.length && x >= c[i]) i++; return i; };
  const phase = Array.from({length: 20}, (_, o) => cut(PH, o)), fine = Array.from({length: 20}, (_, o) => cut(FINE, o));
  const seat = (tables, balls) => { let i = 0, s = 0; while (i < Q - 1 && balls >= (s += tables.width[i])) i++; return i; };   // how settled a man is: 0-4, 5-14, 15-29, 30 or more balls
  // f: each man's factors by phase, in batting order; the first two are in. s: {balls gone, down, strike: 0 or 1, seen: [balls faced by the two]}. env: what the day adds.
  function runs(T, env, f, s) {
    const wmax = 10 - s.down, N = Math.min(f.length, wmax + 1), size = 2 * Q * Q, at = (n, a) => ((n - 1) * n / 2 + a) * size;    // n: the newest man; a: the one with him
    let next = new Float64Array(at(N, 0)), now = new Float64Array(at(N, 0)); const P = new Float64Array(N * N * Q * K);
    const stay = T.width.map((w) => (w ? 1 - 1 / w : 1));
    for (let b = 119; b >= s.balls; b--) {
      const o = Math.floor(b / 6), ph = phase[o], end = b % 6 === 5, extra = T.wide[ph] * T.wideRuns + T.bye, ro = T.runOut[fine[o]];
      if (b === 119 || end) for (let n = 1; n < N; n++) for (let x = 0; x <= n; x++) for (let q = 0; q < Q; q++) {
        const i = ((n * N + x) * Q + q) * K, t = T.T[o][Math.min(s.down + n - 1, 9)]; let z = 0;
        for (let k = 0; k < K; k++) z += P[i + k] = Math.exp(t[k] + T.S[q][ph][k] + env[k] + f[x][ph][k]);
        for (let k = 0; k < K; k++) P[i + k] /= z;
      }
      const swap = end ? 1 : 0;
      for (let n = 1; n < N; n++) for (let a = 0; a < n; a++) {
        const base = at(n, a), more = n + 1 < N, newA = more ? at(n + 1, a) : 0, newN = more ? at(n + 1, n) : 0;
        for (let on = 0; on < 2; on++) for (let qa = 0; qa < Q; qa++) for (let qn = 0; qn < Q; qn++) {
          const i = ((n * N + (on ? n : a)) * Q + (on ? qn : qa)) * K, q = on ? qn : qa, keep = stay[q], qa2 = on ? qa : Math.min(qa + 1, Q - 1), qn2 = on ? Math.min(qn + 1, Q - 1) : qn;
          // the value with the same man on strike next, and with the other
          const val = (st) => { const e = st ^ swap, c = base + e * Q * Q; return keep * next[c + qa * Q + qn] + (1 - keep) * next[c + qa2 * Q + qn2]; };
          const same = val(on), other = val(on ^ 1);
          // a wicket: the new man has the newest place and the strike, unless the over is up
          let outOn = 0, outOff = 0;
          if (more) { const e = (1 ^ swap) * Q * Q; outOn = on ? next[newA + e + qa * Q] : next[newN + e + qn * Q]; outOff = on ? next[newN + e + qn * Q] : next[newA + e + qa * Q]; }
          const live = P[i] * same + P[i + 1] * (1 + other) + P[i + 2] * (2 + same) + P[i + 3] * (3 + other) + P[i + 4] * (4 + same) + P[i + 5] * (6 + same) + P[i + W] * outOn;
          now[base + on * Q * Q + qa * Q + qn] = extra + (1 - ro) * live + ro * (.6 + .5 * outOn + .5 * outOff);
        }
      }
      const t = next; next = now; now = t;
    }
    return next[at(1, 0) + (s.strike * Q + seat(T, s.seen[0])) * Q + seat(T, s.seen[1])];
  }
  return {runs, seat, RUNS};
});
