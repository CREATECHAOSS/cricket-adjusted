// The Ground Report's sums, with no page in them, so scripts/test_grounds.js can run them. Figures arrive in tenths of a percent (scripts/grounds_build.py).
(function (root) {
  'use strict';
  const FORMATS = {TEST: 'Tests', ODI: 'ODIs', T20: 'T20s'}, ONE = {TEST: 'Test', ODI: 'ODI', T20: 'T20'};
  // more and less: what a figure above or below nothing means
  const MEASURES = {
    runs: {name: 'Scoring speed', note: 'Runs a ball', more: 'faster', less: 'slower'}, fours: {name: 'Boundaries', note: 'Fours and sixes a ball', more: 'more', less: 'fewer'},
    bat: {name: 'Runs a wicket', note: 'How dear wickets are', more: 'more', less: 'fewer'}, spinw: {name: 'Help for spin', note: 'Spin’s wickets against pace’s', more: 'more', less: 'fewer'},
    spinr: {name: 'Runs off spin', note: 'Spin’s runs a ball against pace’s', more: 'more', less: 'fewer'}, newr: {name: 'Runs in the first six', note: 'Against the overs after', more: 'more', less: 'fewer'}};
  const IDEAS = {
    runs: {name: 'Scoring speed', unit: '%', high: 'fastest', what: 'runs a ball'}, fours: {name: 'Boundaries', unit: '%', high: 'highest for boundaries', what: 'boundaries a ball'},
    spinw: {name: 'Spin’s wickets', unit: '%', high: 'best for spin', what: 'spin’s wickets against pace’s'}, late: {name: 'Wearing out', unit: '%', high: 'kindest to bat on late', what: 'runs a wicket late in the match against early'},
    second: {name: 'Batting second', unit: '%', high: 'best to bat second on', what: 'the second innings’ runs a wicket against the first’s'},
    first: {name: 'Bat first and win', unit: '', high: 'best for batting first', what: 'wins in 100 for the side batting first, over what its form promised'},
    home: {name: 'Fortresses', unit: '', high: 'strongest fortresses', what: 'home wins in 100, over what the side’s form and ordinary home advantage promised'}};
  const pct = (t) => t / 10;

  function load(d) {
    d.grounds.forEach((g, i) => { g.i = i; });
    d.byId = new Map(d.grounds.map((g) => [g.id, g]));
    d.years = (f) => [f.y[0], f.y[1]];
    return d;
  }
  // a T20 first innings, whole and dry, for an ordinary side: the only format where forecasting totals passed
  const par = (meta, v) => meta.rates.T20.total * Math.exp(meta.pull * v / 1000);
  const perOver = (meta, fmt, v) => meta.rates[fmt].rpo * (1 + v / 1000);

  function board(d, fmt, {by = 'runs', up = false, country = '', find = ''} = {}) {
    const q = plain(find), rows = d.grounds.filter((g) => g.f[fmt]).map((g) => ({g, f: g.f[fmt], v: g.f[fmt].v}));
    const key = by === 'raw' ? (r) => r.f.raw : by === 'n' ? (r) => r.f.n : (r) => r.v[by].now[0];
    rows.sort((a, b) => (up ? key(a) - key(b) : key(b) - key(a)) || b.f.n - a.f.n);
    rows.forEach((r, i) => { r.place = i + 1; });
    return rows.filter((r) => (!country || r.g.country === country) && (!q || plain(`${r.g.name} ${r.g.town} ${r.g.country}`).includes(q)));
  }
  const plain = (s) => s.normalize('NFD').replace(/[̀-ͯ’'.]/g, '').toLowerCase().trim();
  function search(d, text, fmt, most = 8) {
    const q = plain(text);
    if (!q) return [];
    const at = (g) => { const n = plain(g.name), t = plain(g.town); return n.startsWith(q) || t.startsWith(q) ? 0 : ` ${n} ${t} ${plain(g.country)}`.includes(` ${q}`) ? 1 : `${n} ${t}`.includes(q) ? 2 : 9; };
    const size = (g) => (g.f[fmt] ? 1e4 : 0) + Object.values(g.f).reduce((s, f) => s + f.n, 0);
    return d.grounds.map((g) => [at(g), g]).filter((r) => r[0] < 9).sort((a, b) => a[0] - b[0] || size(b[1]) - size(a[1])).slice(0, most).map((r) => r[1]);
  }
  // grounds whose scoring speed has moved by more than its range
  function changed(d) {
    const all = d.grounds.flatMap((g) => Object.entries(g.f).filter(([, f]) => f.v.runs.change).map(([fmt, f]) => ({g, fmt, v: f.v.runs.change[0], half: f.v.runs.change[1]})));
    return {of: all.length, rows: all.filter((r) => Math.abs(r.v) > r.half).sort((a, b) => Math.abs(b.v) - Math.abs(a.v))};
  }
  // men: [name, matches, rate, rate made fair, half, (average, made fair, half,) ground, share of balls]
  function men(m, fmt, job, by, down) {
    const rows = m[`${fmt}.${job}`], av = by === 'av', at = av ? 5 : 2;
    if (av && rows[0].length < 10) return null;
    const out = rows.map((r) => ({name: r[0], n: r[1], was: r[at], fair: r[at + 1], half: r[at + 2], ground: r[r.length - 2], share: r[r.length - 1], d: +(r[at + 1] - r[at]).toFixed(2)}));
    // a batter is flattered when the fair figure is lower, a bowler when it is higher
    const sign = (job === 'bat') !== !!down ? 1 : -1;
    return out.sort((a, b) => sign * (a.d - b.d) || b.n - a.n);
  }
  // one idea in one format: the grounds' first halves against their second, each about the average of all of them, and what became of the top tenth
  function lasting(d, idea, fmt) {
    const l = d.lasts[`${idea}.${fmt}`];
    if (!l) return null;
    const w = l.pts.reduce((s, p) => s + p[1], 0), mid = [2, 3].map((k) => l.pts.reduce((s, p) => s + p[1] * p[k], 0) / w);
    const pts = l.pts.map(([id, n, a, b]) => { const g = d.byId.get(id); return {id, n, name: g ? g.name : d.others[id][0], town: g ? g.town : d.others[id][1], a: pct(a - mid[0]), b: pct(b - mid[1])}; });
    const k = Math.max(5, Math.round(pts.length / 7)), top = [...pts].sort((a, b) => b.a - a.a).slice(0, k), n = top.reduce((s, p) => s + p.n, 0);
    return {r: l.r[0], lo: l.r[1], hi: l.r[2], pts, top, k, then: top.reduce((s, p) => s + p.n * p.a, 0) / n, since: top.reduce((s, p) => s + p.n * p.b, 0) / n};
  }
  // what the check says of an idea in a format: passed, failed, or never tried
  const verdict = (check, idea, fmt) => { const c = check.leanings[`${idea}.${fmt}`]; return c ? (c.passed ? 'passed' : 'failed') : ''; };

  const api = {FORMATS, ONE, MEASURES, IDEAS, load, par, perOver, board, search, changed, men, lasting, verdict, pct, plain};
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.GroundsCore = api;
})(typeof window === 'undefined' ? globalThis : window);
