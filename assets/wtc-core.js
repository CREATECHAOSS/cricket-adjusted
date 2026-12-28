/* The Road to the Final: the table, and the rest of a World Test Championship played out many times. The page, the frozen forecast and the rewound
   seasons (scripts/wtc.py) all run this same file.
   C = {sides: [name], r: [strength, in 400s of Elo], tests: [{h, a, worth, docked: [[side, points]], res}], final: land or null,
        odds: {scale: [4], home, draw, land: {country: n}, K, hot}}
   h and a are places in sides; res is 1 (h won), .5 or 0, or null if it is still to come. */
(function (root) {
  'use strict';
  const expit = (x) => 1 / (1 + Math.exp(-x));
  const random = (a) => () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const drawn = (worth) => Math.floor(worth / 3);                                      // 4 of 12. The ICC dropped the fraction when a Test was worth 40
  const share = (worth, res) => (res === 1 ? worth : res === .5 ? drawn(worth) : 0);

  /** [win, draw, defeat] for a side with this lead, as sides.odds and The Ledger have it. e: exp of the draw's size there. */
  const size = (O, land) => Math.exp(Math.min(3, Math.max(-3, O.scale[1] + O.draw * O.scale[2] + (O.land[land] || 0) * O.scale[3])));
  function chance(O, lead, e) { const p = expit(O.scale[0] * lead - e), q = expit(-O.scale[0] * lead - e); return [p, Math.max(1 - p - q, 1e-9), q]; }

  /** The table from the Tests with a result: [{side, played, won, drawn, lost, docked, points, contested, pct, series, away}], best first. */
  function table(C, results) {
    const T = C.sides.map((side, i) => ({ side, i, played: 0, won: 0, drawn: 0, lost: 0, docked: 0, points: 0, contested: 0, ap: 0, ac: 0, series: 0 })), S = {};
    C.tests.forEach((t, k) => {
      const res = results ? results[k] : t.res, H = T[t.h], A = T[t.a], s = S[`${t.h}|${t.a}`] = S[`${t.h}|${t.a}`] || { h: t.h, a: t.a, d: 0, open: 0 };
      if (res === null || res === undefined) { s.open++; return; }
      H.points += share(t.worth, res); A.points += share(t.worth, 1 - res); A.ap += share(t.worth, 1 - res);
      H.contested += t.worth; A.contested += t.worth; A.ac += t.worth; H.played++; A.played++;
      if (res === .5) { H.drawn++; A.drawn++; } else { (res ? H : A).won++; (res ? A : H).lost++; s.d += res ? 1 : -1; }
      for (const [i, n] of t.docked || []) { T[i].points -= n; T[i].docked += n; if (i === t.a) A.ap -= n; }
    });
    for (const s of Object.values(S)) if (!s.open && s.d) T[s.d > 0 ? s.h : s.a].series++;
    for (const t of T) { t.pct = t.contested ? 100 * t.points / t.contested : 0; t.away = t.ac ? 100 * t.ap / t.ac : 0; }
    return T.sort((x, y) => y.pct - x.pct || y.series - x.series || y.away - x.away || C.r[y.i] - C.r[x.i]);
  }

  /** Plays what is left n times. final, title, shared: chances by side. range: where the middle 80% of plays left its percentage. each: for every Test to come, how often it went each way and who then
      reached the final. set: {place in tests: result} to hold some results fixed. */
  function play(C, n, seed, set) {
    const O = C.odds, N = C.sides.length, rnd = random(seed || 1), left = [], fixed = C.tests.map((t) => t.res);
    C.tests.forEach((t, k) => {
      if (t.res !== null && t.res !== undefined) return;
      const land = C.sides[t.h];
      left.push({ k, h: t.h, a: t.a, w: t.worth, dr: drawn(t.worth), e: size(O, land), set: set && set[k] !== undefined ? set[k] : null });
    });
    const now = table(C, fixed), P0 = new Float64Array(N), C1 = new Float64Array(N), P = new Float64Array(N), r = new Float64Array(N);
    now.forEach((t) => { P0[t.i] = t.points; C1[t.i] = t.contested; });
    left.forEach((t) => { C1[t.h] += t.w; C1[t.a] += t.w; });
    const fin = new Float64Array(N), title = new Float64Array(N), part = new Float64Array(N), sum = new Float64Array(N), got = new Int8Array(left.length);
    const ends = Array.from({ length: N }, () => new Float32Array(n)), each = left.map(() => ({ n: [0, 0, 0], go: [0, 1, 2].map(() => new Float64Array(N)) })), eF = size(O, C.final), pairs = {};
    let ties = 0;
    for (let s = 0; s < n; s++) {
      P.set(P0); r.set(C.r);
      for (let j = 0; j < left.length; j++) {
        const t = left[j], lead = r[t.h] - r[t.a] + O.home;
        let res = t.set;
        if (res === null) { const u = rnd(), p = expit(O.scale[0] * lead - t.e), q = expit(-O.scale[0] * lead - t.e); res = u < p ? 1 : u < 1 - q ? .5 : 0; }
        P[t.h] += res === 1 ? t.w : res ? t.dr : 0; P[t.a] += res === 0 ? t.w : res === .5 ? t.dr : 0;
        if (O.hot) { const x = O.K * (res - 1 / (1 + Math.pow(10, -lead))); r[t.h] += x; r[t.a] -= x; }
        got[j] = res === 1 ? 0 : res ? 1 : 2;
      }
      let a = -1, b = -1, va = -1, vb = -1, vc = -1;
      for (let i = 0; i < N; i++) {
        const v = C1[i] ? P[i] / C1[i] : 0; sum[i] += v; ends[i][s] = v;
        if (v > va) { vc = vb; b = a; vb = va; a = i; va = v; } else if (v > vb) { vc = vb; b = i; vb = v; } else if (v > vc) vc = v;
      }
      if (vb - vc < 1e-9) {                                                            // level for second place: series won, then away points
        ties++;
        const all = fixed.slice(); left.forEach((t, j) => { all[t.k] = [1, .5, 0][got[j]]; });
        const T = table(C, all); a = T[0].i; b = T[1].i;
      }
      fin[a]++; fin[b]++;
      const key = a < b ? `${a}|${b}` : `${b}|${a}`; pairs[key] = (pairs[key] || 0) + 1;
      for (let j = 0; j < left.length; j++) { const E = each[j], g = got[j]; E.n[g]++; E.go[g][a]++; E.go[g][b]++; }
      const home = (C.sides[a] === C.final) - (C.sides[b] === C.final), p = chance(O, r[a] - r[b] + O.home * home, eF);   // the final, summed not drawn: less noise
      title[a] += p[0]; title[b] += p[2]; part[a] += p[1]; part[b] += p[1];
    }
    const by = (v) => Array.from(v, (x) => x / n);
    return { final: by(fin), title: by(title), shared: by(part), pct: by(sum).map((x) => 100 * x), range: ends.map((v) => { v.sort(); return [.1, .9].map((q) => 100 * v[Math.floor(q * (n - 1))]); }), ties: ties / n, pairs: Object.entries(pairs).map(([k, v]) => [...k.split('|').map(Number), v / n]).sort((x, y) => y[2] - x[2]),
      each: left.map((t, j) => ({ k: t.k, p: each[j].n.map((x) => x / n), go: each[j].go.map((v, g) => Array.from(v, (x) => (each[j].n[g] ? x / each[j].n[g] : null))) })) };
  }

  /** How much a Test matters: how far a side's chance of the final moves on average once its result is known, added over the sides. */
  function matters(final, e) { return final.reduce((s, f, i) => s + e.p.reduce((x, p, g) => x + (p ? p * Math.abs(e.go[g][i] - f) : 0), 0), 0); }

  const api = { table, play, chance, size, matters, random };
  if (typeof module !== 'undefined') module.exports = api; else root.WTC = api;
}(typeof window !== 'undefined' ? window : globalThis));
