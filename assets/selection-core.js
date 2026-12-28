// The sums of The Selection Room: what an eleven is worth, the best one a squad allows, and what each man adds. No page code; Node reads it too.
// scripts/sel_model.py and scripts/sel_test.py do the same sums, and are the ones that were tested.
(function (root) {
  'use strict';
  const NEED = 5, OPTION = 6, MOST = 24, SURE = 0.8;      // five men who usually bowl an over or more a match; four overs a man; how sure we must be to say one man is better
  /** Rows of men.json as objects. */
  const men = (club, keys) => club.men.map((r, i) => Object.assign({i}, Object.fromEntries(keys.map((k, j) => [k, r[j]]))));

  /** Balls each man faces and bowls: the order by where he usually bats, the overs by who usually bowls. */
  function shares(xi, faced) {
    const order = xi.map((q, j) => j).sort((a, b) => xi[a].place - xi[b].place || xi[a].i - xi[b].i), bat = xi.map(() => 0);
    order.forEach((j, n) => { bat[j] = faced[n] || 0; });
    let bowl = xi.map((q) => Math.min(q.balls, MOST));
    for (let r = 0; r < 5; r++) { const t = Math.max(bowl.reduce((s, x) => s + x, 0), 1); bowl = bowl.map((x) => Math.min(x * 120 / t, MOST)); }
    return {bat, bowl, order};
  }
  /** What the men are worth together, on the scale the odds are read from. */
  function worth(xi, faced) {
    const s = shares(xi, faced);
    return xi.reduce((t, q, j) => t + s.bat[j] * q.bat + s.bowl[j] * q.bowl, 0) / 1e4;
  }
  const parts = (xi, faced) => { const s = shares(xi, faced); return xi.map((q, j) => ({faces: s.bat[j], bowls: s.bowl[j], doubt: Math.hypot(s.bat[j] * q.batsd, s.bowl[j] * q.bowlsd) / 1e4})); };

  /** What the rules still ask for: men to name, bowling options, a keeper, and overseas men too many. */
  function lacks(xi, C, squad) {
    return {men: C.names - xi.length, bowlers: Math.max(NEED - xi.filter((q) => q.balls >= OPTION).length, 0),
      keeper: squad.some((q) => q.keeper) && !xi.some((q) => q.keeper) ? 1 : 0, abroad: Math.max(xi.filter((q) => q.overseas).length - C.abroad, 0)};
  }
  const legal = (xi, C, squad) => { const n = lacks(xi, C, squad); return !n.men && !n.bowlers && !n.keeper && !n.abroad; };

  /** The best eleven the rules allow: from several starts, one or two men are swapped for as long as that helps. */
  function best(squad, C, faced, must = []) {                // must: men already named, who stay
    const cost = (xi) => { const n = lacks(xi, C, squad); return worth(xi, faced) - 10 * (n.bowlers + n.keeper + n.abroad) - 100 * must.filter((q) => !xi.includes(q)).length; };
    const solo = (q) => 14 * q.bat + Math.min(q.balls, MOST) * q.bowl, starts = [solo, (q) => q.balls >= OPTION ? 1e4 + q.bowl : q.bat, (q) => q.bat, (q) => -q.place];
    let top = -Infinity, out = null;
    for (const f of starts) {
      const l = squad.slice().sort((a, b) => f(b) - f(a));
      let xi = l.slice(0, C.names), off = l.slice(C.names), v = cost(xi);
      for (let more = true; more;) {
        more = false;
        let take = null, high = v + 1e-9;
        const tryIt = (a, b, c, d) => { const y = xi.slice(); y[a] = off[b]; if (c != null) y[c] = off[d]; const w = cost(y); if (w > high) { high = w; take = [a, b, c, d]; } };
        for (let a = 0; a < xi.length; a++) for (let b = 0; b < off.length; b++) tryIt(a, b);
        if (!take) for (let a = 0; a < xi.length; a++) for (let c = a + 1; c < xi.length; c++) for (let b = 0; b < off.length; b++) for (let d = 0; d < off.length; d++) if (b !== d) tryIt(a, b, c, d);
        if (take) { const [a, b, c, d] = take; [xi[a], off[b]] = [off[b], xi[a]]; if (c != null) [xi[c], off[d]] = [off[d], xi[c]]; v = high; more = true; }
      }
      if (v > top + 1e-9) { top = v; out = xi; }
    }
    return out.slice().sort((a, b) => a.place - b.place || a.i - b.i);
  }

  const share = (club, ground) => (club.at && club.at[ground]) || 0;
  /** The first side's lead before a match, and its chance from it. */
  const lead = (C, a, xa, b, xb, ground, faced) => a.s - b.s + C.home * (share(a, ground) - share(b, ground)) + worth(xa, faced) - worth(xb, faced);
  const chance = (C, d) => 1 / (1 + Math.exp(-C.scale * d));

  function phi(z) {                                        // the normal curve's share below z
    const t = 1 / (1 + 0.2316419 * Math.abs(z)), p = Math.exp(-z * z / 2) / 2.5066283 * t * (0.31938153 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
    return z > 0 ? 1 - p : p;
  }
  /** For each man named: the best man who could stand in for him under the rules, the gap between the two elevens, and how sure it is. */
  function against(xi, squad, C, faced) {
    const now = worth(xi, faced), was = parts(xi, faced), off = squad.filter((q) => !xi.includes(q));
    return xi.map((q, j) => {
      let next = null, top = -Infinity;
      for (const r of off) { const y = xi.slice(); y[j] = r; if (legal(y, C, squad)) { const w = worth(y, faced); if (w > top) { top = w; next = r; } } }
      if (!next) return {q, next: null, gap: null, sure: null, toss: false};
      const y = xi.slice(); y[j] = next;
      const doubt = Math.hypot(was[j].doubt, parts(y, faced)[j].doubt), gap = now - top, sure = phi(gap / doubt);
      return {q, next, gap, sure, toss: sure < SURE && sure > 1 - SURE};
    });
  }
  root.SelectionCore = {men, shares, worth, parts, lacks, legal, best, lead, chance, against, share, phi, NEED, OPTION, SURE};
  if (typeof module !== 'undefined') module.exports = root.SelectionCore;
})(typeof window !== 'undefined' ? window : globalThis);
