// Higher or Lower: the rules, with no page code. The questions come packed from data/higher/ (scripts/higher.py).
(function (root, make) { if (typeof module === 'object' && module.exports) module.exports = make(); else root.HigherCore = make(); })(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const DAY = 86400000, TEN = 10;
  // a question: [what is asked, kind, how often a sensible guess is wrong, level, link, the line under the answer, name, its line, its figure, the other's three, which is right]
  const Q = {ASK: 0, KIND: 1, WRONG: 2, LEVEL: 3, LINK: 4, WHY: 5, RIGHT: 12};
  const side = (q, i) => ({name: q[6 + 3 * i], sub: q[7 + 3 * i], figure: q[8 + 3 * i]});
  const id = (q) => [q[0], q[6], q[7], q[9], q[10]].join('|');
  const SURPRISE = 0.55;

  async function unpack(text) {
    const raw = Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
    return JSON.parse(await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text());
  }
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const utc = (s) => { const [y, m, d] = s.split('-').map(Number); return Date.UTC(y, m - 1, d); };
  // Day 1 is the first in the file; the day changes at the reader's own midnight
  const dayNo = (first, day) => Math.max(1, Math.round((utc(day) - utc(first)) / DAY) + 1);

  function dice(seed) {
    let a = 2166136261;
    for (const c of seed) a = Math.imul(a ^ c.charCodeAt(0), 16777619);
    return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  const clash = (q, seen) => seen.has(q[6]) || seen.has(q[9]);
  // The next one in endless play: easier men first, harder ones later, and nobody from the last few questions. pool: rows not yet asked, changed in place
  function next(pool, run, recent, rnd) {
    const level = run < 3 ? 1 : run < 8 ? 2 : 3, hard = run > 1 && rnd() < .5, seen = new Set(recent);
    for (const ok of [(q) => q[Q.LEVEL] <= level && (q[Q.WRONG] >= SURPRISE) === hard && !clash(q, seen), (q) => q[Q.LEVEL] <= level && !clash(q, seen), () => true]) {
      const at = pool.map((q, i) => (ok(q) ? i : -1)).filter((i) => i >= 0);
      if (at.length) return pool.splice(at[Math.floor(rnd() * at.length)], 1)[0];
    }
    return null;
  }
  // If no new days have come for five weeks, the day's ten are drawn here from the endless questions, by the date: still the same for everyone
  function draw(pool, day) {
    const rnd = dice(`higher ${day}`), left = pool.slice(), out = [], recent = [];
    while (out.length < TEN && left.length) { const q = next(left, out.length, recent, rnd); out.push(q); recent.push(q[6], q[9]); }
    return out;
  }
  // marks: true for each right answer, false for the miss that ended it
  const score = (marks) => marks.filter(Boolean).length;
  const over = (marks, all = TEN) => marks.includes(false) || marks.length >= all;
  const share = (no, marks, url) => [`Higher or Lower ${no}: ${score(marks)} of ${TEN}`, marks.map((m) => (m ? '🟩' : '⬛')).join(''), url].join('\n');
  // Your record: days played in a row, whatever the score; best is the best of the daily tens, endless the longest run in endless play
  function tally(old, no, got) {
    const s = {played: 0, days: 0, most: 0, best: 0, tens: 0, last: 0, endless: 0, ...old};
    if (s.last >= no) return s;
    const days = s.last === no - 1 ? s.days + 1 : 1;
    return {...s, played: s.played + 1, days, most: Math.max(s.most, days), best: Math.max(s.best, got), tens: s.tens + (got === TEN ? 1 : 0), last: no};
  }
  return {Q, id, TEN, SURPRISE, side, unpack, iso, dayNo, dice, next, draw, score, over, share, tally};
});
