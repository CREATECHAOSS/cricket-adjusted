/* Getting In: plays out a T20 innings ball by ball from the tables in data/settle/settle.json (scripts/settle_build.py).
   Works in the browser (window.Settle) and in Node (scripts/test_settle.js). */
(function (root) {
  'use strict';
  function Settle(file) {
    const T = file.table, meta = file.meta, B = T.top.length;
    const men = file.players.map((r) => ({ name: r[0], side: r[1], place: r[2], first: r[3], last: r[4], innings: r[5], balls: r[6], outs: r[7], level: r[8], sd: r[9], speed: r[10] }));
    const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
    men.forEach((m) => { m.key = plain(m.name); });
    const named = (n) => men.find((m) => m.name === n);
    function find(q, n = 7) {
      const w = plain(q.trim()).split(/\s+/).filter(Boolean);
      if (!w.length) return [];
      return men.filter((m) => w.every((x) => m.key.includes(x))).sort((a, b) => (plain(b.name.split(' ').pop()) === w[w.length - 1]) - (plain(a.name.split(' ').pop()) === w[w.length - 1]) || b.balls - a.balls).slice(0, n);
    }
    /* chance he is out on each ball, chance he is still there to face it, runs he still has coming */
    function play(man, over = meta.start[man.place]) {
      const slot = man.place === 2 ? 1 : man.place, down = man.place - 2, out = [], run = [], stop = [], here = [1], ahead = Array(B + 1).fill(0);
      for (let t = 0; t < B; t++) {
        const at = over + T.pace * t, o = Math.min(Math.floor(at), 19), w = Math.min(Math.round(down + T.fall * t), 9);
        out.push(Math.exp(T.base + T.over[o] + T.slot[slot] + T.down[w] + T.top[t] + T.early[t] * (slot >= 8 ? T.late[0] : slot >= 5 ? T.late[1] : 0) + man.level));
        stop.push(at > 19 ? 1 : T.cut[o][w]);
        run.push(T.rpb[T.kind[t]][o] * man.speed);
        here.push(here[t] * (1 - out[t]) * (1 - stop[t]));
      }
      for (let t = B - 1; t >= 0; t--) ahead[t] = run[t] + (1 - out[t]) * (1 - stop[t]) * ahead[t + 1];
      return { over, out, here, ahead, length: stop.findIndex((c) => c === 1) + 1 || B };
    }
    const usual = (place) => ({ name: 'Average', place, level: 0, sd: 0, speed: meta.speed });
    const less = (x) => Math.exp(x) - 1;
    /* against the average man on the same ball: likelier (+) or less likely (-) to be out, with a 95% range */
    const against = (m) => ({ mid: less(m.level), lo: less(m.level - 1.96 * m.sd), hi: less(m.level + 1.96 * m.sd) });
    const playing = (least, places) => men.filter((m) => m.last >= meta.years[1] - 1 && m.balls >= least && places.includes(m.place));
    return { meta, men, named, find, play, usual, against, playing, curve: file.curve, pace: file.pace };
  }
  if (typeof module === 'object' && module.exports) module.exports = Settle; else root.Settle = Settle;
}(this));
