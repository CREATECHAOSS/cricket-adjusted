// The Long Game's sums: reading the files, putting a position into words, and odds for any position. No page here, so Node can test it.
(function (root, make) {
  if (typeof module === 'object') module.exports = make(); else root.LongGameCore = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const bytes = (s) => (typeof Buffer !== 'undefined' ? Uint8Array.from(Buffer.from(s, 'base64')) : Uint8Array.from(atob(s), (c) => c.charCodeAt(0)));

  /** One Test: the position before every over, then the result. test: a row of index.json; d: its entry in the year's file. */
  function match(test, d) {
    const [id, date, first, second, ground, result, end] = test, b = bytes(d.odds), n = b.length / 4, at = [], names = [first, second], made = [0, 0];
    let t = 0;
    const innings = d.inns.map(([side, overs, runs, wkts, declared], i) => {
      const from = t, before = made[side], again = i > 0 && d.inns[i - 1][0] === side;
      let r = 0, w = 0;
      for (let k = 0; k < overs; k++, t++) {
        const a = b[4 * t] / 250, dr = b[4 * t + 1] / 250;
        at.push({t, inn: i, over: k, side, runs: r, wkts: w, lead: made[side] - made[1 - side], a, d: dr, b: Math.max(0, 1 - a - dr), again});
        r += b[4 * t + 2]; w += b[4 * t + 3]; made[side] += b[4 * t + 2];
      }
      return {side, name: names[side], from, to: t, runs, wkts, declared: !!declared, again, before};
    });
    at.push({t, inn: innings.length - 1, done: true, a: +(end === 0), d: +(end === 1), b: +(end === 2)});
    return {id, date, names, ground, result, end, n, at, innings, stars: d.stars};
  }

  const pct = (p) => (p > 0 && p < .01 ? '<1%' : p < 1 && p > .99 ? '>99%' : `${Math.round(100 * p)}%`);

  /** "England 286/9, need 73 to win" */
  function position(m, i) {
    const s = m.at[i];
    if (s.done) return m.result === 'Drawn' ? 'Match drawn' : m.result;
    const score = `${m.names[s.side]} ${s.runs}/${s.wkts}`;
    if (s.inn === 0) return score;
    if (s.inn === 3) return `${score}, need ${1 - s.lead} to win`;
    const gap = s.lead > 0 ? `lead by ${s.lead}` : s.lead < 0 ? `trail by ${-s.lead}` : 'scores level';
    return `${score}, ${s.inn === 2 && s.again ? 'following on, ' : ''}${gap}`;
  }

  /** What an innings came to: "353", "322/8d", "120/3" */
  const total = (x) => (x.wkts >= 10 ? `${x.runs}` : `${x.runs}/${x.wkts}${x.declared ? 'd' : ''}`);

  const when = (date) => { const [y, m, d] = date.split('-').map(Number); return `${d} ${'January February March April May June July August September October November December'.split(' ')[m - 1]} ${y}`; };
  const title = (t) => `${t[2]} v ${t[3]}, ${t[4]} ${t[1].slice(0, 4)}`;

  /** Tests whose sides, ground, year or result hold every word typed, newest first. */
  function search(tests, q, n = 8) {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) return [];
    return tests.filter((t) => { const s = `${t[2]} ${t[3]} ${t[4]} ${t[1]} ${t[5]}`.toLowerCase(); return words.every((w) => s.includes(w)); }).reverse().slice(0, n);
  }

  /** Odds for any position between equal sides: inn 0-3, lead and wickets of the side batting, overs left on paper. Straight lines between the table's points. */
  function table(d) {
    const b = bytes(d.odds), L = d.lead.length, W = d.wkts.length, T = d.left.length;
    const place = (axis, x) => { const v = Math.min(axis[axis.length - 1], Math.max(axis[0], x)); let i = 0; while (i < axis.length - 2 && axis[i + 1] <= v) i++; return [i, (v - axis[i]) / (axis[i + 1] - axis[i])]; };
    return (inn, lead, wkts, left) => {
      if (inn === 3 && lead > 0) return {win: 1, draw: 0, lose: 0};
      if (left <= 0) return {win: 0, draw: 1, lose: 0};
      const [l, lf] = place(d.lead, lead), [t, tf] = place(d.left, left), out = [0, 0];
      for (const [i, x] of [[l, 1 - lf], [l + 1, lf]]) for (const [j, y] of [[t, 1 - tf], [t + 1, tf]]) {
        const k = 2 * (((inn * L + i) * W + wkts) * T + j);
        for (const c of [0, 1]) out[c] += x * y * b[k + c] / 250;
      }
      return {win: out[0], draw: out[1], lose: Math.max(0, 1 - out[0] - out[1])};
    };
  }

  const left = (overs) => { const d = Math.floor(overs / 90), r = overs % 90; return [d && `${d} day${d > 1 ? 's' : ''}`, (r || !d) && `${r} overs`].filter(Boolean).join(' and '); };

  return {match, pct, position, total, when, title, search, table, left};
});
