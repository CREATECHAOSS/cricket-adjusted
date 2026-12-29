// The Eternal Cup: a knockout of 32 one-day sides from every era, played from Greatest Sides' odds (data/eternal/cup.json, scripts/eternal.py).
// No page code, so the 20,000 cups on the page (scripts/eternal_cups.js) and the reader's own run on this same file.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.EternalCore = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const ROUNDS = ['Round of 32', 'Round of 16', 'Quarter-finals', 'Semi-finals', 'Final'], POINTS = [1, 2, 4, 8, 16], UPSET = 1 / 3;
  const LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';                          // no I, O, 0 or 1: a code is read out to friends
  function random(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = Math.imul(a ^ (a >>> 15), a | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  const normal = (r) => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r()), expit = (x) => 1 / (1 + Math.exp(-x));
  const seedOf = (text) => { let h = 2166136261; for (const c of String(text)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
  const newCode = (r) => Array.from({length: 5}, () => LETTERS[Math.floor(r() * LETTERS.length)]).join('');
  const clean = (text) => { const t = String(text || '').toUpperCase().trim(); return t.length === 5 && [...t].every((c) => LETTERS.includes(c)) ? t : null; };
  const shuffle = (l, r) => { for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; } return l; };

  // file: cup.json. rise: how much further ahead of its own time a side of ten years earlier must have been to be level, in log odds (0: not at all).
  function Cup(file, rise = 0) {
    const n = file.sides.length, now = Math.max(...file.sides.map((s) => s.year));
    const mid = file.sides.map((s) => file.unit * s.v - rise * (now - s.year) / 10), doubt = file.sides.map((s) => file.unit * s.e);
    // Odds beforehand already allow for not knowing the sides exactly. A cup that draws each side's true strength must stretch the gap a little to leave them there.
    const wide = (a, b) => Math.sqrt(1 + .346 * (doubt[a] ** 2 + doubt[b] ** 2));
    const chance = (a, b) => expit(mid[a] - mid[b]);
    // Never two sides of one country in a quarter of the draw, so they can't meet before the semi-finals. Each goes to the emptiest quarter its country isn't in.
    function draw(r) {
      const lands = {}; file.sides.forEach((s, i) => (lands[s.team] = lands[s.team] || []).push(i));
      const quarters = [[], [], [], []];
      for (const l of Object.values(lands).sort((a, b) => b.length - a.length)) { const free = shuffle([0, 1, 2, 3], r).sort((a, b) => quarters[a].length - quarters[b].length); shuffle(l, r).forEach((s, i) => quarters[free[i]].push(s)); }
      return quarters.flatMap((q) => shuffle(q, r));
    }
    const strengths = (r) => doubt.map((d) => d * normal(r));                    // how much better or worse than its rating each side really was
    const real = (a, b, off) => expit((mid[a] - mid[b]) * wide(a, b) + off[a] - off[b]);
    // The whole cup. -> rounds: [[{a, b, p (a's chance beforehand), won, upset}]]
    function play(order, r) {
      const off = strengths(r), rounds = []; let left = order;
      while (left.length > 1) {
        const ties = []; for (let i = 0; i < left.length; i += 2) { const [a, b] = [left[i], left[i + 1]], won = r() < real(a, b, off) ? a : b, p = chance(a, b); ties.push({a, b, p, won, upset: (won === a ? p : 1 - p) < UPSET}); }
        rounds.push(ties); left = ties.map((t) => t.won);
      }
      return {order, rounds, winner: left[0]};
    }
    // Every side's chance of winning from this draw, worked out exactly for known strengths.
    function exact(order, off) {
      let p = order.map(() => 1);
      for (let size = 1; size < n; size *= 2) p = order.map((a, i) => { const from = (Math.floor(i / size) ^ 1) * size; let s = 0; for (let j = from; j < from + size; j++) s += p[j] * real(a, order[j], off); return p[i] * s; });
      const out = new Array(n); order.forEach((a, i) => { out[a] = p[i]; }); return out;
    }
    const fromCode = (code) => { const c = seedOf(`${file.edition}/${code}`); return play(draw(random(c)), random(c ^ 0x5bd1e995)); };
    // Points for a filled-in bracket: the sides named to win each tie of each round, scored on how many of a round's winners were named.
    const score = (cup, picks) => cup.rounds.map((ties, i) => ties.filter((t) => picks[i].includes(t.won)).length * POINTS[i]);
    // The bracket of somebody who always takes the favourite.
    function favourites(order) { const out = []; let left = order; while (left.length > 1) { left = left.filter((_, i) => i % 2 === 0).map((a, i) => { const b = left[2 * i + 1]; return chance(a, b) >= .5 ? a : b; }); out.push(left); } return out; }
    return {n, chance, draw, play, exact, strengths, fromCode, score, favourites, sides: file.sides};
  }
  return {Cup, random, newCode, clean, seedOf, expit, ROUNDS, POINTS, UPSET, MOST: 80};
});
