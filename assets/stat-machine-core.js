// The Stat Machine: the sums and the wording, with no page code. Numbers come from data/stat-machine/ (scripts/stat_machine_page.py).
(function (root, make) { if (typeof module === 'object' && module.exports) module.exports = make(); else root.StatMachineCore = make(); })(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const NINETY = 1.645;
  const fold = (s) => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  const whole = (n) => Math.round(n).toLocaleString('en-GB');

  // Names that match what was typed: every word must start a word of the name. The men with the most balls come first.
  function find(men, typed, most = 8) {
    const words = fold(typed).split(' ').filter(Boolean);
    if (!words.length) return [];
    return men.names.map((n, i) => i).filter((i) => { const at = fold(men.names[i]).split(' '); return words.every((w) => at.some((a) => a.startsWith(w))); })
      .sort((a, b) => men.balls[b] - men.balls[a]).slice(0, most);
  }

  // The normal curve's area to the left of z (Abramowitz and Stegun 26.2.17).
  function below(z) {
    const t = 1 / (1 + .2316419 * Math.abs(z)), tail = Math.exp(-z * z / 2) / Math.sqrt(2 * Math.PI) * t * (.31938153 + t * (-.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
    return z > 0 ? 1 - tail : tail;
  }

  // One man on every confirmed stat. e and s are in hundredths of the spread between players: 100 is one step from the middle.
  function profile(men, rungs, i) {
    return rungs.map((r, j) => {
      const e = men.e[j][i] / 100, w = NINETY * men.s[j][i] / 100, clear = Math.abs(e) > w, more = Math.min(99, Math.max(1, Math.round(100 * below(Math.abs(e)))));
      const v = r.usual + e * r.sd, floor = (x) => (r.rate ? Math.max(0, x) : x);
      return {name: r.name, e, lo: e - w, hi: e + w, clear, value: floor(v), from: floor(v - w * r.sd), to: floor(v + w * r.sd),
        says: clear ? `${e > 0 ? r.top : r.bottom}: further that way than about ${more} in 100` : 'Too close to the usual to say'};
    });
  }

  // Enough decimals to tell players apart. A rate stands alone; anything else is so much more or less than usual.
  function show(r, v) {
    const text = Math.abs(v).toFixed(r.sd < 1 ? 2 : 1), zero = !Number(text);
    return r.rate ? text : zero ? text : (v > 0 ? '+' : '−') + text;
  }

  // Dots in columns: each stat goes in the column of its balls (a log scale), and they pile up from the bottom, the best explained first.
  function piles(rows, columns, from, to) {
    const high = new Array(columns).fill(0);
    return rows.map((r, i) => ({r, i})).sort((a, b) => b.r[3] - a.r[3] || a.r[1] - b.r[1]).map(({r}) => {
      const x = Math.max(0, Math.min(columns - 1, Math.floor((r[0] / 100 - from) / (to - from) * columns)));
      return {x, y: high[x]++, balls: Math.pow(10, r[0] / 100), left: r[1], name: r[2], kept: !!r[3]};
    });
  }

  // What was seen of a saying in one format. Two halves of the men, each a t: strong in both and again next year is real; strong together only is faint.
  const verdict = (c) => (c.ok ? 'real' : (c.t[0] + c.t[1]) / Math.SQRT2 > 3 && Math.min(...c.t) > 0 ? 'faint' : 'nothing');
  return {find, fold, below, profile, show, piles, verdict, whole, NINETY};
});
