// Beat the Model's sums: the score, how well a reader's confidence matches what happened, and whether a lead could be luck. No page here, so Node can test it.
(function (root, make) {
  if (typeof module === 'object') module.exports = make(); else root.BeatCore = make();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const NEED = 30, LEVEL = .05, DAY = 864e5;
  const mean = (v) => v.reduce((a, b) => a + b, 0) / v.length;

  /** Out of 100 (the Brier score turned round). p: chances of [first side, draw, second side], adding to 1; k: which one happened. */
  const score = (p, k) => 100 * (1 - p.reduce((s, v, i) => s + (v - (i === k)) ** 2, 0) / 2);
  /** The sliders' whole percentages: a draw's, and the second side's part of the rest. */
  const split = (share, draw) => { const b = Math.round((100 - draw) * share / 100); return [100 - draw - b, draw, b]; };
  /** The result he thought likeliest, or -1 if two were level. */
  function favourite(p) { const top = Math.max(...p); return p.filter((v) => v > top - 1e-9).length > 1 ? -1 : p.indexOf(top); }

  /** A 90% range on a share: n of them, y came true (Wilson). */
  function range(y, n, z = 1.645) {
    const p = y / n, c = (p + z * z / 2 / n) / (1 + z * z / n), h = z * Math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n);
    return [Math.max(0, c - h), Math.min(1, c + h)];
  }
  /** An average with a 95% range that holds however often he looks: a normal-mixture confidence sequence (Robbins 1970), tightest near 100 matches. */
  function honest(v) {
    const n = v.length, m = mean(v), sd = Math.sqrt(v.reduce((s, x) => s + (x - m) ** 2, 0) / Math.max(1, n - 1)), rho = .0793;
    const w = sd * Math.sqrt(2 * (n * rho + 1) / (n * n * rho) * Math.log(Math.sqrt(n * rho + 1) / LEVEL));
    return [m, m - w, m + w];
  }

  /** Every settled pick is {p, k, ours}. How sure he was of the result he thought likeliest, against how often it came. */
  const BANDS = [[0, .5], [.5, .6], [.6, .7], [.7, .8], [.8, .9], [.9, 1.01]];
  function confidence(picks) {
    const sure = picks.map((x) => ({f: favourite(x.p), x})).filter((o) => o.f >= 0).map(({f, x}) => ({said: x.p[f], yes: +(x.k === f)}));
    const bands = BANDS.map(([lo, hi]) => sure.filter((s) => s.said >= lo - 1e-9 && s.said < hi - 1e-9)).filter((b) => b.length)
      .map((b) => { const yes = b.reduce((s, x) => s + x.yes, 0); return {n: b.length, yes, said: mean(b.map((x) => x.said)), range: range(yes, b.length)}; });
    const out = {n: sure.length, bands, verdict: 'early'};
    if (sure.length) { out.said = mean(sure.map((s) => s.said)); out.happened = mean(sure.map((s) => s.yes)); }
    if (sure.length >= NEED) { const h = honest(sure.map((s) => s.said - s.yes)); out.verdict = h[1] > 0 ? 'over' : h[2] < 0 ? 'under' : 'fits'; }
    return out;
  }
  /** Him against us, match by match. */
  function duel(picks) {
    const n = picks.length;
    if (!n) return {n, verdict: 'early'};
    const you = picks.map((x) => score(x.p, x.k)), us = picks.map((x) => score(x.ours, x.k)), out = {n, you: mean(you), us: mean(us), verdict: 'early'};
    if (n >= NEED) { out.lead = honest(you.map((v, i) => v - us[i])); out.verdict = out.lead[1] > 0 ? 'ahead' : out.lead[2] < 0 ? 'behind' : 'luck'; }
    return out;
  }

  // ---- coming matches
  /** The first moment that date begins anywhere on earth (UTC+14). No pick can be made or changed after it. */
  const lock = (date) => Date.parse(`${date}T00:00:00Z`) - 14 * 36e5;
  const open = (date, now) => now < lock(date);
  const next = (date, n = 1) => new Date(Date.parse(`${date}T00:00:00Z`) + n * DAY).toISOString().slice(0, 10);
  const SAME = {'Royal Challengers Bengaluru': 'Royal Challengers Bangalore', 'Kings XI Punjab': 'Punjab Kings', 'Delhi Daredevils': 'Delhi Capitals', 'Rising Pune Supergiants': 'Rising Pune Supergiant'};
  const plain = (t) => { const s = t.slice(t.indexOf('|') + 1); return SAME[s] || s; };
  /** What became of a pick {g, comp, a, b, date, p, made}: open, locked, void, or settled with the result and the odds we froze.
      marks: the rows of The Ledger's marked file; last: the last day of play it has seen. A match may start a day late. */
  function settle(pick, marks, last, now) {
    if (!(pick.made < lock(pick.date))) return {state: 'void'};
    const a = plain(pick.a), b = plain(pick.b);
    const own = marks.filter((m) => m.group === pick.g && (pick.g !== 'LEAGUES' || m.comp === pick.comp)).map((m) => {
      const [x, y] = m.what.split(' v ').map(plain);
      return x === a && y === b ? {m, turned: false} : x === b && y === a ? {m, turned: true} : null;
    }).filter(Boolean);
    const hit = own.find((o) => o.m.when === pick.date) || own.find((o) => o.m.when === next(pick.date));
    if (hit) {
      const c = hit.m.chances, three = c.length === 3 ? c : [c[0], [0, 0], c[1]], v = hit.turned ? [...three].reverse() : three;
      return {state: 'settled', k: v.findIndex((x) => x[1]), ours: v.map((x) => x[0]), when: hit.m.when, result: hit.m.result};
    }
    if (last >= next(pick.date, 14)) return {state: 'void'};
    return {state: open(pick.date, now) ? 'open' : 'locked'};
  }
  /** Our frozen chances for a against b, exactly as assets/ledger.js has them (test_beat.js compares the two). */
  function chances(name, G, a, b, where) {
    const x = G.sides[a], y = G.sides[b], league = name === 'LEAGUES', expit = (v) => 1 / (1 + Math.exp(-v));
    const home = league ? (x.at[where] || 0) - (y.at[where] || 0) : (where === a) - (where === b);
    if (name !== 'TEST') { const p = expit(G.scale[0] * (x.s - y.s + home * ((G.home[league ? a.split('|')[0] : name] || 0) + (G.land[where] || 0)))); return [p, 0, 1 - p]; }
    const c = G.scale, d = c[0] * (x.r - y.r + G.elo_home * home), e = Math.exp(Math.min(3, Math.max(-3, c[1] + G.draw * c[2] + (G.draw_land[where] || 0) * c[3])));
    const p = expit(d - e), q = expit(-d - e);
    return [p, Math.max(1 - p - q, 1e-9), q];
  }

  return {score, split, favourite, range, honest, confidence, duel, lock, open, next, settle, chances, NEED};
}));
