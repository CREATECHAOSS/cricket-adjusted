// The Captain's Call: sums and words, no page. Used by assets/captains.js and scripts/test_captains.js.
(function (root) {
  'use strict';
  const MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  const when = (d) => `${+d.slice(8)} ${MONTHS[+d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
  const points = ([w, d]) => w + d / 2;
  const SMALL = 2;                                   // points under which a call is called about right

  function read(d) {
    const rows = d.rows.map((r) => { const o = {}; d.keys.forEach((k, i) => { o[k] = r[i]; }); o.cost = o.early + o.late; o.known = o.like >= d.least; o.kind = kind(o); return o; });
    const by = new Map(rows.map((r) => [r.id, r]));
    return {rows, by, wait: d.wait, ask: d.ask, ahead: d.ahead, last: d.last, game: d.game.map(([id, before, lead, wkts, left, odds]) => ({m: by.get(id), before, lead, wkts, left, odds}))};
  }
  /** What the page says of a call. A cost whose lowest answer is none isn't held against anybody. */
  function kind(r) {
    if (!r.known) return 'unknown';
    if (r.cost < SMALL || r.low <= 0) return 'right';
    return r.early >= r.late ? 'soon' : 'late';
  }
  const pts = (x) => { const v = Math.abs(x) < 10 ? Math.round(Math.abs(x) * 10) / 10 : Math.round(Math.abs(x)); return `${v} ${v === 1 ? 'point' : 'points'}`; };
  const result = (r) => (r.won === 100 ? `${r.side} won` : r.won === 0 ? `${r.side} lost` : 'Drawn');
  const total = (r) => `${r.score}/${r.down}`;
  function verdict(r) {
    if (r.kind === 'unknown') return `Fewer than ten other Tests saw a declaration like this one, so we don’t put a cost on it.`;
    const range = `The six versions of our odds say between ${r.low} and ${r.high}.`;
    if (r.kind === 'soon') return `Too soon, on the odds: batting on for about ${r.hours} more overs looked worth ${pts(r.early)} more. ${range}`;
    if (r.kind === 'late') return `Too late, on the odds: waiting gave up ${pts(r.late)}. ${range}`;
    return r.cost < .3 ? 'About as good as a declaration gets.' : `About right. On the odds it gave up ${pts(r.cost)}, too little to argue about. ${range}`;
  }
  /** The curve: overs from the declaration (below none: before it), with the odds of closing there. */
  const curve = (r, wait) => [...r.before.map(([h, lead, wkts, w, d]) => ({x: -h, lead, wkts, w, d})), {x: 0, lead: r.lead, w: r.close[0], d: r.close[1]}, ...r.after.map(([w, d], i) => ({x: wait[i], w, d}))].map((p) => ({...p, v: points([p.w, p.d])}));
  const LISTS = {
    cost: (rows) => rows.filter((r) => r.known && r.low > 0).sort((a, b) => b.low - a.low),
    best: (rows) => rows.filter((r) => r.kind === 'right' && r.cost < 1).sort((a, b) => b.saved - a.saved),
  };
  function search(rows, q) {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) return [];
    return rows.filter((r) => { const t = `${r.side} ${r.other} ${r.ground} ${r.captain || ''} ${r.date}`.toLowerCase(); return words.every((w) => t.includes(w)); }).reverse();
  }
  /** The game: what each choice was worth, which was best, and how far off the one picked was. */
  function marked(g, pick) {
    const v = g.odds.map(points), best = Math.max(...v);
    return {v, best: v.indexOf(best), off: best - v[pick]};
  }
  const api = {read, when, points, pts, result, total, verdict, curve, LISTS, search, marked, SMALL};
  if (typeof module !== 'undefined') module.exports = api; else root.CaptainsCore = api;
}(typeof window === 'undefined' ? globalThis : window));
