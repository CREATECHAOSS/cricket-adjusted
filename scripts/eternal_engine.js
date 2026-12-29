// A 50-over match ball by ball, built for the Eternal Cup and not used on the page: it named winners as well as Greatest Sides' odds but got wickets, margins
// and scorecards wrong on matches it hadn't seen (scripts/eternal_check.py, data/eternal/check.json). Its tables are data/eternal/engine.json, from every ball of
// the ODIs between full members from July 2015 to 2020 (scripts/eternal_fit.py). scripts/eternal_play.js runs it.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.EternalCore = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const K = 7, W = 6, RUNS = [0, 1, 2, 3, 4, 6, 0], BALLS = 300, QUOTA = 60;
  function random(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = Math.imul(a ^ (a >>> 15), a | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  const normal = (r) => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
  const seedOf = (text) => { let h = 2166136261; for (const c of String(text)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
  const cut = (c, x) => { let i = 0; while (i < c.length && x >= c[i]) i++; return i; };
  const draw = (l, r) => { let u = r(); for (const [v, p] of l) if ((u -= p) < 0) return v; return l[0][0]; };
  const expit = (x) => 1 / (1 + Math.exp(-x));

  function Engine(T) {
    const C = T.cuts, stageOf = [], overOf = [], NEEDS = C.need.length + 1;
    for (let o = 0; o < 50; o++) { stageOf.push(cut(C.stage, o)); overOf.push(cut(C.over, o)); }
    const seenOf = Array.from({length: BALLS + 1}, (_, n) => cut(C.seen, n)), leftOf = Array.from({length: BALLS + 1}, (_, n) => cut(C.left, n)), spotOf = Array.from({length: 11}, (_, n) => cut(C.spot, n));
    // The usual ball of the middle overs, to turn "scores 10% faster" into the seven endings.
    const usual = T.base.map((b, k) => Math.exp(b + T.over[5][k] + T.wk[12][k] + T.spot[1][k] + T.seen[2][k])), all = usual.reduce((a, b) => a + b, 0), q0 = usual.map((x) => x / all), mean = q0.reduce((s, p, k) => s + p * RUNS[k], 0);
    // What to add to the logs of the endings of a man who scores exp(a) times as fast and is out (or takes wickets) exp(o) times as often a ball.
    function factors(a, o) {
      const want = mean * Math.exp(a), out = Math.min(q0[W] * Math.exp(o), .3); let t = 0, w = o;
      for (let i = 0; i < 12; i++) {
        const q = q0.map((p, k) => p * Math.exp(k === W ? w : t * RUNS[k])), n = q.reduce((x, y) => x + y, 0), m = q.reduce((s, p, k) => s + p * RUNS[k], 0) / n, v = q.reduce((s, p, k) => s + p * RUNS[k] * RUNS[k], 0) / n - m * m;
        t += Math.max(-.3, Math.min(.3, (want - m) / v)); w += Math.log(out / (q[W] / n));
      }
      return RUNS.map((r, k) => (k === W ? w : t * r));
    }
    // An eleven as the engine wants it. xi: [place, runs, outs, balls bowled, conceded, wickets] a man, as eternal_fit.py's Men.eleven gives it. The men share the runs
    // and wickets of a side out among themselves; how strong the side is comes from its rating alone, so their average is taken out.
    function side(xi) {
      const order = xi.map((_, i) => i).sort((a, b) => xi[a][0] - xi[b][0] || a - b), n = order.length;
      const wt = order.map((_, i) => T.share[Math.min(i, 10)]), avg = (j) => order.reduce((s, m, i) => s + wt[i] * xi[m][j], 0) / wt.reduce((a, b) => a + b, 0), A = avg(1), O = avg(2);
      const by = xi.map((_, i) => i).sort((a, b) => xi[b][3] - xi[a][3] || a - b), bowl = by.filter((i, k) => k < 5 || xi[i][3] >= 9).slice(0, 7);
      const want = bowl.map((i) => Math.max(Math.min(xi[i][3], QUOTA), 6)), sum = want.reduce((a, b) => a + b, 0), E = bowl.reduce((s, i, k) => s + want[k] * xi[i][4], 0) / sum, X = bowl.reduce((s, i, k) => s + want[k] * xi[i][5], 0) / sum;
      return {n, order, bat: order.map((m) => factors(xi[m][1] - A, xi[m][2] - O)), bowl, want: want.map((w) => w / sum * 50), ball: bowl.map((i) => factors(xi[i][4] - E, xi[i][5] - X))};
    }
    const p = new Float64Array(K);
    // Who bowls the next over: by how much of his usual share is left, never two running, never over ten, and never so that the rest can't finish.
    function next(S, used, last, over, r) {
      const left = 50 - over; let sum = 0; const w = [];
      for (let i = 0; i < S.bowl.length; i++) {
        let ok = i !== last && used[i] < 10;
        if (ok) {                                             // after this over, can the others and he still share out what is left?
          const n = left - 1; let room = 0; for (let j = 0; j < S.bowl.length; j++) { const free = 10 - used[j] - (j === i ? 1 : 0); room += Math.min(free, j === i ? n >> 1 : (n + 1) >> 1); }
          ok = room >= n;
        }
        w.push(ok ? Math.pow(Math.max(S.want[i] - used[i], .15), 2) : 0); sum += w[i];
      }
      if (!sum) for (let i = 0; i < w.length; i++) { w[i] = i !== last && used[i] < 10 ? 1 : 0; sum += w[i]; }
      if (!sum) for (let i = 0; i < w.length; i++) { w[i] = i !== last ? 1 : 0; sum += w[i]; }
      let u = r() * sum; for (let i = 0; i < w.length; i++) if (w[i] && (u -= w[i]) < 0) return i;
      return w.findIndex((x) => x > 0);
    }
    // One innings. lead: the batting side's, in log odds. target: null, or the runs to win.
    function innings(B, F, lead, target, r) {
      const good = B.order.map(() => normal(r) * T.day.bat), sharp = F.bowl.map(() => normal(r) * T.day.ball);          // some days a man is in form
      const bat = B.order.map(() => [0, 0, 0]), figs = F.bowl.map(() => [0, 0, 0]), used = F.bowl.map(() => 0);   // runs, balls, out; balls, runs, wickets
      const L = new Float64Array(K); for (let k = 0; k < K; k++) L[k] = T.base[k] + T.chase[0][k] * (target === null ? 1 : 0) + T.lead[k] * lead;
      let score = 0, down = 0, n = 0, on = 0, off = 1, next1 = 2, bowler = -1, extras = 0;
      const last = B.n - 1;
      for (let over = 0; over < 50 && down < last && (target === null || score < target); over++) {
        bowler = next(F, used, bowler, over, r); used[bowler]++;
        const fig = figs[bowler], ball = F.ball[bowler], st = stageOf[over], ov = T.over[overOf[over]];
        for (let legal = 0; legal < 6 && down < last && (target === null || score < target);) {
          if (r() < T.wide[st]) { const e = draw(T.wideRuns, r); score += e; extras += e; fig[1] += e; continue; }
          const m = bat[on], wk = T.wk[st * 10 + Math.min(down, 9)], sp = T.spot[spotOf[Math.min(on, 10)]], se = T.seen[seenOf[m[1]]], me = B.bat[on], form = good[on] - sharp[bowler];
          const ch = target === null ? null : T.chase[1 + leftOf[BALLS - n] * NEEDS + cut(C.need, 6 * (target - score) / (BALLS - n))];
          let s = 0; for (let k = 0; k < K; k++) { p[k] = Math.exp(L[k] + ov[k] + wk[k] + sp[k] + se[k] + me[k] + ball[k] + T.lead[k] * form + (ch ? ch[k] : 0)); s += p[k]; }
          let u = r() * s, k = 0; while (k < W && (u -= p[k]) >= 0) k++;
          n++; legal++; m[1]++; fig[0]++;
          if (k === W) {
            down++; m[2] = 1; if (r() >= T.runOut[st]) fig[2]++;
            if (down < last) { on = next1++; }
            continue;
          }
          let run = RUNS[k]; m[0] += run; fig[1] += run; score += run;
          if (!run && r() < T.bye) { const e = draw(T.byeRuns, r); score += e; extras += e; run = e; }
          if (run % 2) { const x = on; on = off; off = x; }
        }
        const x = on; on = off; off = x;
      }
      return {score, down, balls: n, extras, bat, bowl: figs, batted: Math.min(next1, B.n)};
    }
    // A match. sides: two of side(). lead: the first side's over the second. first: who bats first. A tie goes to a coin (cups play a super over).
    function match(sides, lead, first, r) {
      const D = T.day, z = normal(r) * D.pitch, l = lead * D.stretch, a = first, b = 1 - first, of = (i) => (i ? -l : l);
      const one = innings(sides[a], sides[b], of(a) + z + normal(r) * D.innings, null, r), two = innings(sides[b], sides[a], of(b) + z + normal(r) * D.innings, one.score + 1, r);
      const tie = one.score === two.score, won = tie ? (r() < expit(lead) ? 0 : 1) : one.score > two.score ? a : b;
      return {first, inn: [one, two], tie, won};
    }
    return {side, match, innings, factors};
  }
  return {Engine, random, normal, seedOf, expit, RUNS};
});
