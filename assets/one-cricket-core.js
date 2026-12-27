// One Cricket: reads data/one-cricket/bowlers.json (scripts/one_cricket_page.py). No drawing here, so Node can test it.
(function (root) {
  'use strict';
  const RECENT = 2025, ENOUGH = 1200, STEADY = 600, WELL = 1500, FOUR_IN_FIVE = 1.2816, INTERNATIONAL = 3;
  const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

  function OneCricket(file) {
    const {meta} = file;
    const men = file.players.map((a, i) => ({i, name: a[0], side: a[1], kind: ['pace', 'spin', ''][a[2]], first: a[3], last: a[4], balls: a[5], seen: a[6], comp: a[7], phase: a[8], print: a[9], key: plain(a[0])}));
    // One row of a chart: runs an over off the bat, forecast without this part of his record, and what really happened
    function cell(p, view, t) {
      const [balls, f, sd, real, rough] = p[view].slice(5 * t, 5 * t + 5), cost = (view === 'comp' ? meta.cost : meta.phasecost)[t], w = FOUR_IN_FIVE * sd;
      return {t, name: (view === 'comp' ? meta.comps : meta.phases)[t], balls, cost, f: f / 1000, lo: Math.max(0, f - w) / 1000, hi: (f + w) / 1000, real: real ? real / 1000 : null, rough: real ? rough / 100 : null,
        z: real ? (real - f) / sd : 0, elsewhere: view === 'comp' && t < INTERNATIONAL && !balls && !!p.seen[t]};
    }
    const cells = (p, view) => (view === 'comp' ? meta.comps : meta.phases).map((n, t) => n && cell(p, view, t)).filter(Boolean);
    // The hardest to score off, by forecast, of those who have never bowled there
    const never = (t, recent, n = 12) => men.filter((p) => !p.comp[5 * t] && p.balls >= ENOUGH && !(t < INTERNATIONAL && p.seen[t]) && (!recent || p.last >= RECENT))
      .map((p) => ({p, c: cell(p, 'comp', t)})).sort((a, b) => a.c.f - b.c.f).slice(0, n);
    // Those whose record there is furthest from what the rest of their cricket says: way < 0 cheaper, > 0 dearer
    const odd = (t, way, n = 8) => men.map((p) => ({p, c: cell(p, 'comp', t)})).filter((x) => x.c.balls >= STEADY && x.c.z * way > FOUR_IN_FIVE).sort((a, b) => way * (b.c.z - a.c.z)).slice(0, n);
    // Twins: nearest in how singles, fours and sixes come off them in Tests, ODIs and T20Is
    const logs = men.map((p) => p.print.map((x) => Math.log(x))), D = logs[0].length;
    const sd = Array.from({length: D}, (_, j) => { const m = logs.reduce((s, l) => s + l[j], 0) / men.length; return Math.sqrt(logs.reduce((s, l) => s + (l[j] - m) ** 2, 0) / men.length); });
    const twins = (p, n = 5) => men.filter((q) => q !== p && q.balls >= WELL).map((q) => ({p: q, d: Math.sqrt(logs[q.i].reduce((s, x, j) => s + ((x - logs[p.i][j]) / sd[j]) ** 2, 0) / D)})).sort((a, b) => a.d - b.d).slice(0, n);
    // His most surprising record, or null if every one is about what the rest suggest
    function surprise(p) {
      const l = cells(p, 'comp').filter((c) => c.real !== null && Math.abs(c.z) > FOUR_IN_FIVE).sort((a, b) => Math.abs(b.z) - Math.abs(a.z));
      return l[0] || null;
    }
    function find(q, n = 8) {
      const words = plain(q).split(/[\s.]+/).filter(Boolean);
      return words.length ? men.filter((p) => words.every((w) => p.key.includes(w))).sort((a, b) => (b.key.split(' ').pop() === words[words.length - 1]) - (a.key.split(' ').pop() === words[words.length - 1]) || b.balls - a.balls).slice(0, n) : [];
    }
    return {meta, men, cells, never, odd, twins, surprise, find, named: (n) => men.find((p) => p.name === n)};
  }
  const api = {OneCricket, FOUR_IN_FIVE, RECENT, ENOUGH, STEADY};
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.OneCricketCore = api;
}(typeof self !== 'undefined' ? self : this));
