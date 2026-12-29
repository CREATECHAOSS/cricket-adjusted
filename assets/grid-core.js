/* The Grid: who fits, spelling, and drawing a fair grid. No page code: the page, scripts/grid_days.js and scripts/test_grid.js all run it. */
(function (root) {
  'use strict';
  const GUESSES = 9, FEWEST = 8, KNOWN = 3, DAY = 86400000;
  const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[.'’]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
  const NICK = {don: 'donald', bill: 'william', viv: 'vivian', freddie: 'andrew', bob: 'robert', dick: 'richard'};

  /* D: data/grid/men.json. Adds what the rest needs. Men are numbers, most matches first. */
  function open(D) {
    const w = D;
    w.men = D.names.length;
    w.bits = D.has.map((b) => (typeof atob === 'function' ? Uint8Array.from(atob(b), (c) => c.charCodeAt(0)) : Uint8Array.from(Buffer.from(b, 'base64'))));
    w.at = Object.fromEntries(D.facts.map((f, i) => [f[0], i]));
    w.count = D.played.map((x) => x[0] + x[1] + x[2] + x[3]);
    w.known = D.played.map((x, p) => w.count[p] >= 150 || x[0] >= 50);
    w.words = D.names.map((n, p) => [n, ...(D.also[p] || '').split(' / ')].filter(Boolean).map((s) => ({all: plain(s), parts: plain(s).split(' '), short: s.split(/[\s.-]+/).filter(Boolean).map((x) => /^[A-Z]{1,4}$/.test(x))})));
    const same = {};
    D.names.forEach((n) => { same[plain(n)] = (same[plain(n)] || 0) + 1; });
    w.twin = D.names.map((n) => same[plain(n)] > 1);
    return w;
  }
  const has = (w, f, p) => (w.bits[f][p >> 3] >> (p & 7)) & 1;
  /* Everyone who fits two facts, most matches first. */
  function fits(w, a, b) {
    const out = [];
    for (let i = 0; i < w.bits[a].length; i++) {
      const x = w.bits[a][i] & w.bits[b][i];
      for (let k = 0; x >> k; k++) if ((x >> k) & 1) out.push(i * 8 + k);
    }
    return out;
  }
  const id = (w, p) => `${w.names[p]}|${w.side[p]}|${w.first[p]}`;
  /* A man as a number for one day, so that days.json can say whom not to name (Mystery Cricketer's answer) without naming him. */
  const mark = (w, p, no) => Math.floor(dice(`quiet ${no} ${id(w, p)}`)() * 1e9);
  const span = (w, p) => (w.first[p] === w.last[p] ? `${w.first[p]}` : `${w.first[p]}–${w.last[p]}`);
  /* Years for everyone; his side too if another man has the name. */
  const about = (w, p) => `${w.twin[p] ? `${w.sides[w.side[p]] || 'IPL only'}, ` : ''}${span(w, p)}`;

  /* Letters wrong, missing, extra or swapped between a and b, up to most. */
  function slips(a, b, most) {
    if (Math.abs(a.length - b.length) > most) return most + 1;
    let two = [], one = Array.from({length: b.length + 1}, (_, j) => j);
    for (let i = 1; i <= a.length; i++) {
      const row = [i];
      for (let j = 1; j <= b.length; j++) {
        row[j] = Math.min(one[j] + 1, row[j - 1] + 1, one[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) row[j] = Math.min(row[j], two[j - 2] + 1);
      }
      two = one; one = row;
    }
    return one[b.length];
  }
  /* How badly a typed word fits a word of his name: 0 as typed, 1 by initials or a short form, 2 or 3 misspelt, 9 not at all. */
  function miss(x, y, short) {
    if (y.startsWith(x)) return 0;
    if (NICK[x] === y || NICK[y] === x || (y.length > 2 && x.startsWith(y) && !short)) return 1;
    if (short && x.length > 2 && y[0] === x[0]) return 3;                    // an initial: search() wants another word to fit better
    if (x.length < 4 && y.length > x.length && y[0] === x[0] && !/[aeiou]/.test(x)) return 3;              // SR for Sachin
    const most = x.length >= 7 ? 2 : x.length >= 4 ? 1 : 0;
    if (!most || short || x[0] !== y[0] && x.length < 6) return 9;
    const n = Math.min(slips(x, y, most), y.length > x.length ? slips(x, y.slice(0, x.length), most) : 9);
    return n <= most ? 1 + n : 9;
  }
  /* Men whose names have every word typed, the best spelt first, then those who played most. */
  function search(w, text, most = 8) {
    const typed = plain(text).split(' ').filter(Boolean), whole = typed.join(' '), out = [];
    if (whole.length < 2) return [];
    for (let p = 0; p < w.men; p++) {
      let best = 99;
      for (const n of w.words[p]) {
        if (n.all === whole) { best = -1; break; }
        let sum = 0, real = false;
        for (const x of typed) {
          let one = 9;
          for (let i = 0; i < n.parts.length && one; i++) one = Math.min(one, miss(x, n.parts[i], n.short[i]));
          sum += one; real = real || one < 3;
          if (one === 9) { sum = 99; break; }
        }
        if (real || typed.length === 1 && !n.short[n.parts.length - 1] && n.parts.some((y, i) => !n.short[i] && miss(typed[0], y, false) < 9)) best = Math.min(best, sum);
      }
      if (best < 9) out.push([best, p]);
    }
    return out.sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, most).map((x) => x[1]);
  }

  /* A grid is six keys: three rows, then three columns. */
  const cells = (w, g) => g.slice(0, 3).flatMap((r) => g.slice(3).map((c) => [w.at[r], w.at[c]]));
  const size = (w, k) => (w.size = w.size || {})[k] || (w.size[k] = fits(w, w.at[k], w.at[k]).length);
  const pair = (w, a, b) => {
    const k = `${a}+${b}`;
    w.pairs = w.pairs || {};
    if (!w.pairs[k]) { const x = fits(w, w.at[a], w.at[b]); w.pairs[k] = {n: x.length, known: x.filter((p) => w.known[p])}; }
    return w.pairs[k];
  };
  /* Enough answers, enough of them well known, and neither fact giving the other away. */
  function fair(w, a, b) {
    const x = pair(w, a, b);
    return x.n >= FEWEST && x.known.length >= KNOWN && x.n < .85 * Math.min(size(w, a), size(w, b));
  }
  /* Nine different well-known men, one for each square; null if there aren't. */
  function nine(w, g) {
    const list = g.slice(0, 3).flatMap((r) => g.slice(3).map((c) => pair(w, r, c).known)), who = new Map();
    const place = (i, seen) => list[i].some((p) => { if (seen.has(p)) return false; seen.add(p); if (!who.has(p) || place(who.get(p), seen)) { who.set(p, i); return true; } return false; });
    for (let i = 0; i < 9; i++) if (!place(i, new Set())) return null;
    const out = [];
    who.forEach((i, p) => { out[i] = p; });
    return out;
  }
  const sound = (w, g) => g.every((k) => k in w.at) && g.slice(0, 3).every((r) => g.slice(3).every((c) => fair(w, r, c))) && !!nine(w, g);
  /* rand: 0 to 1. stale: keys not wanted today. */
  function draw(w, rand, stale = new Set()) {
    const kind = (k) => w.facts.filter((f) => f[3] === k && !stale.has(f[0])).map((f) => f[0]), pick = (l) => l[Math.floor(rand() * l.length)];
    const [side, club, deed, time] = ['side', 'club', 'deed', 'time'].map(kind);
    for (let t = 0; t < 20000; t++) {
      const clubs = Math.floor(rand() * 3), g = [];
      for (let i = 0; i < 3; i++) g.push(pick(i < clubs ? club : side));
      if (rand() < .35) g[2] = pick(rand() < .3 ? time : deed);
      g.push(pick(deed), pick(deed), pick(rand() < .25 ? time : rand() < .3 ? club : deed));
      if (new Set(g).size < 6) continue;
      const mix = (l) => { for (let i = 2; i; i--) { const j = Math.floor(rand() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; } return l; };
      const rows = mix(g.slice(0, 3)), cols = mix(g.slice(3)), nested = (l) => l.some((a) => l.some((b) => a !== b && fits(w, w.at[a], w.at[b]).length > .85 * size(w, a)));
      if (nested(cols) || nested(rows)) continue;
      if (sound(w, [...rows, ...cols])) return [...rows, ...cols];
    }
    return null;
  }
  /* The same run of numbers for the same word, anywhere. */
  function dice(word) {
    let h = 1779033703 ^ word.length;
    for (let i = 0; i < word.length; i++) { h = Math.imul(h ^ word.charCodeAt(i), 3432918353); h = (h << 13) | (h >>> 19); }
    return () => { h = (h + 0x6D2B79F5) | 0; let t = Math.imul(h ^ (h >>> 15), 1 | h); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }

  /* How rare an answer is: of the men who fit, how many played fewer matches, and his score, 0 (played most) to 100 (played least). */
  function rare(w, a, b, p) {
    const all = fits(w, a, b), less = all.filter((q) => w.count[q] < w.count[p]).length, more = all.filter((q) => w.count[q] > w.count[p]).length;
    return {fit: all.length, less, more, score: all.length > 1 ? Math.round(100 * more / (all.length - 1)) : 100};
  }
  /* We lack 15 of Afghanistan's ODIs since September 2024 and its seven Tests since March 2024, so its men may have done these there: no guess is charged. */
  const LACK = new Set(['o100', 'o150', 'o5w', 'o200w', 't100', 't200', 't99', 'tpair', 'tdebut', 't5w', 't10w', 't8w', 'tboth', 'd2020']);
  const unsure = (w, f, p) => !has(w, f, p) && w.sides[w.side[p]] === 'Afghanistan' && w.last[p] >= 2024 && LACK.has(w.facts[f][0]);
  /* One guess. G: {grid, got: [man or null, nine], left}. */
  function guess(w, G, cell, p) {
    if (G.left <= 0 || G.got[cell] != null) return 'shut';
    if (G.got.includes(p)) return 'used';
    const [a, b] = cells(w, G.grid)[cell];
    if (unsure(w, a, p) || unsure(w, b, p)) return 'unsure';
    G.left -= 1;
    if (!has(w, a, p) || !has(w, b, p)) return 'no';
    G.got[cell] = p;
    return 'yes';
  }
  const over = (G) => G.left <= 0 || G.got.every((x) => x != null);
  /* Who else would have done: the three who played most and the one who played least, of those not used and not to be named. */
  function others(w, a, b, not) {
    const x = fits(w, a, b).filter((p) => !not(p));
    return {top: x.slice(0, 3), least: x.length > 3 ? x[x.length - 1] : null};
  }
  function total(w, G) {
    const c = cells(w, G.grid);
    return {right: G.got.filter((x) => x != null).length, score: G.got.reduce((s, p, i) => s + (p == null ? 0 : rare(w, ...c[i], p).score), 0)};
  }
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  /* Day 1 is the first; the day changes at the reader's own midnight. After the last day the list goes round again. */
  const dayNo = (first, day) => Math.max(1, Math.round((Date.parse(day) - Date.parse(first)) / DAY) + 1);
  const ofDay = (days, no) => days.grids[(no - 1) % days.grids.length].map((i) => days.keys[i]);
  function share(w, G, no, url) {
    const t = total(w, G), row = (i) => [0, 1, 2].map((j) => (G.got[3 * i + j] == null ? '⬜' : '🟩')).join('');
    return [`The Grid ${no}: ${t.right} of 9, rarity ${t.score} of 900`, row(0), row(1), row(2), url].join('\n');
  }
  function tally(old, no, right) {
    const s = {played: 0, days: 0, most: 0, full: 0, last: 0, ...old};
    if (s.last >= no) return s;
    const days = s.last === no - 1 ? s.days + 1 : 1;
    return {played: s.played + 1, days, most: Math.max(s.most, days), full: s.full + (right === 9 ? 1 : 0), last: no};
  }

  const api = {GUESSES, FEWEST, KNOWN, open, has, fits, id, about, search, slips, cells, pair, fair, nine, sound, draw, dice, rare, guess, over, others, mark, total, iso, dayNo, ofDay, share, tally, plain};
  if (typeof module !== 'undefined') module.exports = api; else root.GridCore = api;
}(typeof window === 'undefined' ? globalThis : window));
