// The sums behind the Greatest Sides page, kept apart from the page so Node can test them (scripts/test_sides.js).
// data/sides/odi.json and leagues.json hold every side's strength with its doubt; scripts/sides.py makes both.
(function (root) {
  'use strict';
  const Z = 1.645, ZERO = [0, 0];                                             // ranges hold nine times in ten
  const LEAGUES = {IPL: 'IPL', BBL: 'Big Bash', PSL: 'PSL', CPL: 'CPL', NTB: 'T20 Blast', SAT: 'SA20', ILT: 'ILT20', MLC: 'Major League Cricket', BPL: 'BPL', LPL: 'Lanka Premier League', SMA: 'Syed Mushtaq Ali Trophy'};
  const SHORT = {'Royal Challengers Bangalore': 'Royal Challengers Bengaluru', 'United Arab Emirates': 'UAE', 'United States of America': 'USA', 'Papua New Guinea': 'PNG'};
  const short = (s) => SHORT[s] || s;

  // A strength is a lead over the average of the sides it is set against; the odds of winning follow from it.
  const chance = (c, lead) => 1 / (1 + Math.exp(-c * lead));
  const spread = (c, lead, doubt) => ({p: chance(c, lead), lo: chance(c, lead - Z * doubt), hi: chance(c, lead + Z * doubt)});

  // Points of one side: {x: year, p, lo, hi}. ODIs have one for each quarter, leagues one for each season.
  function line(g, side) {
    if (g.line) return (g.line[side] || []).map(([q, v, e]) => ({x: g.from_ + q / 4, k: q, v, e, ...spread(g.c, v, e)}));
    return (g.sides[side] || []).map(([s, v, e, n, won]) => ({x: s, k: s, v, e, n, won, ...spread(g.c, v, e)}));
  }
  // A side that stopped playing for a while has a gap: its line is drawn in pieces.
  function pieces(pts) {
    const out = [];
    pts.forEach((p, i) => { if (i && p.k - pts[i - 1].k === 1) out.at(-1).push(p); else out.push([p]); });
    return out;
  }
  // The records call the IPL of 2008 '2007/08', and so on; everyone else goes by the year it was played.
  const IPL = {'2007/08': '2008', '2009/10': '2010', '2020/21': '2020'};
  const league = (d, k) => ({...d.comps[k], seasons: d.comps[k].seasons.map((s) => (k === 'IPL' && IPL[s]) || s), c: d.c, home: d.home, key: k});
  const sides = (g) => Object.keys(g.line || g.sides).sort((a, b) => a.localeCompare(b));

  // The best each side has been. In a league it is a season, and the league's first is left out: nobody had a record yet.
  function peaks(g) {
    if (g.line) return Object.entries(g.peak).map(([t, q]) => ({t, when: q.d, ...spread(g.c, q.v, q.e), n: g.record[t][0], won: g.record[t][1]})).sort((a, b) => b.p - a.p);
    return Object.keys(g.sides).flatMap((t) => line(g, t).filter((p) => p.k > 0).map((p) => ({t, when: g.seasons[p.k], ...p}))).sort((a, b) => b.p - a.p);
  }

  // The sides that can be set against each other at one moment, strongest first.
  const present = (g, k) => sides(g).map((t) => ({t, pt: line(g, t).find((p) => p.k === k)})).filter((x) => x.pt).sort((a, b) => b.pt.v - a.pt.v);
  function moments(g) {
    const n = new Map();
    for (const t of sides(g)) for (const p of line(g, t)) n.set(p.k, (n.get(p.k) || 0) + 1);
    return [...n].filter(([, m]) => m > 1).map(([k]) => k).sort((a, b) => a - b);
  }
  const edge = (g, side) => (Array.isArray(g.home) ? g.home : g.home[side] || g.home.common || ZERO);
  // a against b at moment k; at: '' for a neutral ground, or the side at home.
  function meet(g, a, b, k, at) {
    const A = line(g, a).find((p) => p.k === k), B = line(g, b).find((p) => p.k === k);
    if (!A || !B || a === b) return null;
    const h = at ? edge(g, at) : ZERO, way = at === a ? 1 : -1;
    return spread(g.c, A.v - B.v + way * h[0], Math.hypot(A.e, B.e, h[1]));
  }
  // The chance of winning most of n matches, each at the same odds.
  function most(p, n) {
    let sum = 0, ways = 1;
    for (let k = 0; k <= n; k++) { if (k > n / 2) sum += ways * p ** k * (1 - p) ** (n - k); ways = ways * (n - k) / (k + 1); }
    return sum;
  }

  const api = {LEAGUES, short, chance, spread, line, pieces, league, sides, peaks, present, moments, edge, meet, most};
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.SidesCore = api;
})(typeof self !== 'undefined' ? self : this);
