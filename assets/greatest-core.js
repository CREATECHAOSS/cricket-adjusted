/* The Greatest, Your Way: the sums, with no page in here. The page, scripts/greatest_mixes.js and the tests all run this one copy.
   A man is his cells: [year, kind, matches, batting wins, bowling wins] for each format. kind: 1 at home, +2 against a weaker side, +4 an ordinary match. */
(function (root) {
  'use strict';
  const SPAN = 5, FORMATS = ['TEST', 'ODI', 'T20I'];
  /** What a reader can value. long: 0 his best years, 1 the whole career. test: 1 Tests only. side: -1 batting only, 1 bowling only. home, weak, plain: how much
      such matches count (1 in full, 0 not at all). era: 0 as he stood in his own time, 1 marked down by how few sides there were. fair: judge men from before
      one-day cricket on Tests alone. */
  const MIDDLE = {long: .5, test: .5, side: 0, home: 1, weak: 1, plain: 1, era: 0, fair: 1};
  const RANGE = {long: [0, 1], test: [0, 1], side: [-1, 1], home: [0, 1], weak: [0, 1], plain: [0, 1], era: [0, 1], fair: [0, 1]};

  /** D: {men: [{name, f: {TEST: {cells, var: [bat, bowl, both]}}}], sides: {TEST: {year: share of today's}}, pull: {TEST: [rate, best years]}, wide} */
  function load(D) {
    const N = D.men.length, year = [], kind = [], n = [], b = [], w = [], depth = [], vb = [], vw = [], vc = [], start = new Int32Array(2 * N + 1), chance = new Float64Array(N), first = [], last = [];
    D.men.forEach((m, i) => {
      let lo = 9999, hi = 0;
      for (let g = 0; g < 2; g++) {
        const rows = [];
        FORMATS.forEach((f, k) => { if ((k > 0) === (g > 0) && m.f[f]) m.f[f].cells.forEach((c) => rows.push([...c, D.sides[f][c[0]], ...m.f[f].var])); });
        rows.sort((x, y) => x[0] - y[0]);
        rows.forEach((r) => { year.push(r[0]); kind.push(r[1]); n.push(r[2]); b.push(r[3]); w.push(r[4]); depth.push(r[5]); vb.push(r[6]); vw.push(r[7]); vc.push(r[8]); lo = Math.min(lo, r[0]); hi = Math.max(hi, r[0]); });
        start[2 * i + g + 1] = year.length;
      }
      first.push(lo); last.push(hi);
      let on = 0;
      for (let y = lo; y <= hi; y++) on += y >= 1975;
      chance[i] = on / (hi - lo + 1);
    });
    const F = (v) => Float64Array.from(v);
    return {D, N, start, chance, first, last, year: Int32Array.from(year), kind: Uint8Array.from(kind), n: F(n), b: F(b), w: F(w), depth: F(depth), vb: F(vb), vw: F(vw), vc: F(vc), pull: [D.pull.TEST, D.pull.ODI], wide: D.wide};
  }

  /** The four figures of every man under these values: Tests in all, Tests at his best, white ball in all, white ball at his best. */
  function figures(M, S) {
    const B = Math.min(1, 1 - S.side), W = Math.min(1, 1 + S.side), X = [0, 1, 2, 3].map(() => new Float64Array(M.N)), Q = {from: new Int32Array(2 * M.N), all: new Float64Array(2 * M.N), win: new Float64Array(2 * M.N)};
    const by = Array.from({length: 8}, (_, k) => (k & 1 ? S.home : 1) * (k & 2 ? S.weak : 1) * (k & 4 ? S.plain : 1));
    for (let i = 0; i < M.N; i++) {
      for (let g = 0; g < 2; g++) {
        const a = M.start[2 * i + g], z = M.start[2 * i + g + 1];
        if (a === z) continue;
        const ys = [], sum = [], num = [];
        let C = 0, N = 0, y = -1;
        for (let j = a; j < z; j++) {
          const k = by[M.kind[j]], v = k * (B * M.b[j] + W * M.w[j]) * (S.era ? Math.pow(M.depth[j], S.era) : 1);
          if (M.year[j] !== y) { y = M.year[j]; ys.push(y); sum.push(0); num.push(0); }
          sum[sum.length - 1] += v; num[num.length - 1] += k * M.n[j]; C += v; N += k * M.n[j];
        }
        if (N <= 0) continue;
        const [slow, still] = M.pull[g];
        let top = 0, s = 0, m = 0, h = 0;
        for (let l = 0; l < ys.length; l++) {                                       // the run of five years that starts with ys[l]
          while (h < ys.length && ys[h] < ys[l] + SPAN) { s += sum[h]; m += num[h]; h++; }
          const up = m > 0 ? (s / m - C / N) * m / (m + still) : 0;
          if (up > top) { top = up; Q.from[2 * i + g] = ys[l]; Q.win[2 * i + g] = m; }
          s -= sum[l]; m -= num[l];
        }
        Q.all[2 * i + g] = N;
        X[2 * g][i] = C;
        X[2 * g + 1][i] = (C / N) * N / (N + slow) + top;
      }
    }
    return {X, Q, B, W, by};
  }

  const best = (v, n = 10) => { const t = Float64Array.from(v).sort(); let s = 0; for (let i = 1; i <= n; i++) s += t[t.length - i]; return s / n; };
  const spread = (v) => { let s = 0, q = 0, n = 0; for (const x of v) if (x) { s += x; q += x * x; n++; } return n ? Math.sqrt(q / n - (s / n) ** 2) : 1; };
  /** How the four figures are put on one scale. top: the ten best at each average 100 (the page). spread: by how far men differ. win: a win is a win in any
      format. place: points for places, 100 for first down to 1 for a hundredth. */
  const HOW = {
    top: (X) => X.map((v) => best(v)),
    spread: (X) => X.map((v) => 5 * spread(v)),
    win: (X) => { const add = (a, b) => a.map((v, i) => v + b[i]); const c = best(add(X[0], X[2])), r = best(add(X[1], X[3])); return [c, r, c, r]; },
  };
  const places = (v) => { const o = Array.from(v, (_, i) => i).filter((i) => v[i] > 0).sort((a, b) => v[b] - v[a]), out = new Float64Array(v.length); o.slice(0, 100).forEach((i, k) => { out[i] = 1 - k / 100; }); return out; };

  /** Every man's score under these values, 100 for a man level with the ten best at everything asked for; `share`: how the four figures are weighed for him. */
  function score(M, S, how = 'top', G = figures(M, S)) {
    const X = how === 'place' ? G.X.map(places) : G.X, d = how === 'place' ? [1, 1, 1, 1] : HOW[how](X), out = new Float64Array(M.N), t = new Float64Array(M.N);
    for (let i = 0; i < M.N; i++) {
      t[i] = S.fair && S.test > 0 ? S.test / (S.test + (1 - S.test) * M.chance[i]) : S.test;
      out[i] = 100 * (t[i] * (S.long * X[0][i] / d[0] + (1 - S.long) * X[1][i] / d[1]) + (1 - t[i]) * (S.long * X[2][i] / d[2] + (1 - S.long) * X[3][i] / d[3]));
    }
    return {score: out, G, d, t};
  }

  /** How unsure one man's score is (a standard error): his matches vary by so much, and each counts by this much here. */
  function doubt(M, S, R, i) {
    const {G, d, t} = R;
    let v = 0;
    for (let g = 0; g < 2; g++) {
      const a = M.start[2 * i + g], z = M.start[2 * i + g + 1], N = G.Q.all[2 * i + g], share = 100 * (g ? 1 - t[i] : t[i]);
      if (a === z || !N || !share) continue;
      const [slow, still] = M.pull[g], from = G.Q.from[2 * i + g], m = G.Q.win[2 * i + g], whole = S.long / d[2 * g], rate = (1 - S.long) / d[2 * g + 1];
      for (let j = a; j < z; j++) {
        const inside = from && M.year[j] >= from && M.year[j] < from + SPAN;
        const c = share * G.by[M.kind[j]] * (S.era ? Math.pow(M.depth[j], S.era) : 1) * (whole + rate * (1 / (N + slow) + (from ? m / (m + still) * ((inside ? 1 / m : 0) - 1 / N) : 0)));
        v += M.n[j] * c * c * (G.B * G.B * M.vb[j] + G.W * G.W * M.vw[j] + 2 * G.B * G.W * M.vc[j]);
      }
    }
    return M.wide * Math.sqrt(Math.max(v, 0));
  }

  const order = (v) => Array.from(v, (_, i) => i).sort((a, b) => v[b] - v[a]);
  /** Can the man ahead be told from the other? Yes when the odds are at least 9 in 10 that he really is ahead. */
  const apart = (gap, a, b) => gap > 1.2816 * Math.hypot(a, b);

  // ---- values in a link: one number out of a hundred for each, in this order
  const KEYS = ['long', 'test', 'side', 'home', 'weak', 'plain', 'era', 'fair'];
  const write = (S) => KEYS.map((k) => Math.round(100 * (S[k] - RANGE[k][0]) / (RANGE[k][1] - RANGE[k][0]))).join('.');
  function read(text) {
    const v = String(text || '').split('.').map(Number);
    if (v.length !== KEYS.length || v.some((x) => !Number.isInteger(x) || x < 0 || x > 100)) return null;
    return Object.fromEntries(KEYS.map((k, i) => [k, k === 'fair' ? +(v[i] >= 50) : RANGE[k][0] + v[i] / 100 * (RANGE[k][1] - RANGE[k][0])]));
  }
  /** How far one set of values is from another: 1 for a slider moved over its whole length. */
  const far = (S, T = MIDDLE) => KEYS.reduce((s, k) => s + Math.abs(S[k] - T[k]) / (RANGE[k][1] - RANGE[k][0]), 0);

  /** men.json as it travels -> what load() takes. */
  const unpack = (P) => ({...P, men: P.men.map(([id, name, teams, f]) => ({id, name, teams: teams.map((t) => P.teams[t]), f: Object.fromEntries(Object.entries(f).map(([k, [cells, v]]) => [k, {cells: cells.split(';').map((c) => { const x = c.split(',').map(Number); x[3] /= 1e4; x[4] /= 1e4; return x; }), var: v}]))}))});

  const part = (v) => (v <= .004 ? 'nothing' : v >= .996 ? 'as much as any other' : `${Math.round(100 * v)}% of any other`);
  /** One slider's setting in words. */
  const SAY = {
    long: (v) => (v <= .004 ? 'His best years only' : v >= .996 ? 'His whole career only' : Math.abs(v - .5) < .004 ? 'Best years and whole career count the same' : v < .5 ? `Best years ${Math.round(100 - 100 * v)}%, whole career ${Math.round(100 * v)}%` : `Whole career ${Math.round(100 * v)}%, best years ${Math.round(100 - 100 * v)}%`),
    test: (v) => (v <= .004 ? 'White ball only' : v >= .996 ? 'Tests only' : Math.abs(v - .5) < .004 ? 'Tests and white ball count the same' : v > .5 ? `Tests ${Math.round(100 * v)}%, white ball ${Math.round(100 - 100 * v)}%` : `White ball ${Math.round(100 - 100 * v)}%, Tests ${Math.round(100 * v)}%`),
    side: (v) => (v <= -.99 ? 'Batting only' : v >= .99 ? 'Bowling only' : Math.abs(v) < .01 ? 'Batting and bowling both count in full' : v < 0 ? `Batting in full, bowling for ${Math.round(100 + 100 * v)}%` : `Bowling in full, batting for ${Math.round(100 - 100 * v)}%`),
    home: (v) => `A match at home counts for ${part(v)}`,
    weak: (v) => `A match against a weaker side counts for ${part(v)}`,
    plain: (v) => `A match that wasn’t big counts for ${part(v)}`,
    era: (v) => (v <= .004 ? 'Every era is taken as it was' : v >= .996 ? 'Eras with few sides are marked down in full' : `Eras with few sides are marked down, ${Math.round(100 * v)}% of the way`),
    fair: (v) => (v ? 'Men from before one-day cricket are judged on Tests alone' : 'Never having played one-day cricket counts against a man, whatever his era'),
  };
  /** What these values ask for beyond the middle, most unusual first. */
  const beliefs = (S) => KEYS.filter((k) => Math.abs(S[k] - MIDDLE[k]) / (RANGE[k][1] - RANGE[k][0]) > .004).sort((a, b) => Math.abs(S[b] - MIDDLE[b]) / (RANGE[b][1] - RANGE[b][0]) - Math.abs(S[a] - MIDDLE[a]) / (RANGE[a][1] - RANGE[a][0])).map((k) => SAY[k](S[k]));

  root.Greatest = {unpack, SAY, beliefs, load, figures, score, doubt, order, apart, write, read, far, MIDDLE, RANGE, KEYS, FORMATS, SPAN};
  if (typeof module !== 'undefined') module.exports = root.Greatest;
})(typeof window === 'undefined' ? globalThis : window);
