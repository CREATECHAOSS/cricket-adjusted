// Career Forecasts: reads data/careers/*.json (scripts/careers_page.py). No drawing here, so Node can test it.
(function (root) {
  'use strict';
  const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(), QUIET = 270;
  const days = (a, b) => (Date.parse(b) - Date.parse(a)) / 864e5;
  // A forecast isn't known to the run: to the nearest 100 above 2,000, 50 above 500, 10 below
  const about = (n) => { const s = n >= 2000 ? 100 : n >= 500 ? 50 : 10; return Math.round(n / s) * s; };

  function Careers(file) {
    const {meta} = file;
    const men = file.men.map((a, i) => {
      const [name, side, age, last, debut, history, fan, over, until, marks, matches] = a, end = fan[fan.length - 1], now = history[history.length - 1];
      return {i, name, side, age, last, debut, history, fan, over, until, marks, matches, now, key: plain(name),
        finish: {lo: end[0], q1: end[1], mid: end[2], q3: end[3], hi: end[4]}, more: end[2] - now, quiet: days(last, meta.through) > QUIET};
    });
    const sides = [...new Set(men.map((p) => p.side))].sort();
    // The page's list: likely finish first, or most still to come
    const list = (side, by) => men.filter((p) => !side || p.side === side).sort((a, b) => (by === 'more' ? b.more - a.more : b.finish.mid - a.finish.mid) || a.i - b.i);
    function find(q, n = 8) {
      const words = plain(q).split(/[\s.]+/).filter(Boolean), end = words[words.length - 1];
      return words.length ? men.filter((p) => words.every((w) => p.key.includes(w))).sort((a, b) => (b.key.split(' ').pop() === end) - (a.key.split(' ').pop() === end) || b.now - a.now).slice(0, n) : [];
    }
    // What the forecast says for the end of a year: his real total before the cut, the fan after it
    function at(p, year) {
      if (year <= meta.cut) return {year, real: p.history[Math.max(0, Math.min(p.history.length - 1, year - p.debut))]};
      const f = p.fan[Math.min(p.fan.length, year - meta.cut) - 1];
      return {year, lo: f[0], q1: f[1], mid: f[2], q3: f[3], hi: f[4]};
    }
    return {meta, men, sides, list, find, at, named: (n) => men.find((p) => p.name === n), lastYear: (p) => meta.cut + p.fan.length};
  }
  // Round ticks for an axis from 0 to `top`
  function ticks(top, n = 4) {
    const raw = top / n, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((k) => k * p).find((s) => s >= raw);
    return Array.from({length: Math.floor(top / step + 1e-9) + 1}, (_, i) => i * step);
  }
  const api = {Careers, about, ticks};
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.CareersCore = api;
}(typeof self !== 'undefined' ? self : this));
