// The sums behind the Match Winners page, kept apart from the page so Node can test them (scripts/test_wins.js).
// data/wins/players.json has one row per man and format, years.json the same by calendar year; scripts/wins.py makes both.
(function (root) {
  'use strict';
  const FORMATS = ['TEST', 'ODI', 'T20I'], Z = 1.645;                        // ranges hold nine times in ten
  const LABEL = {TEST: 'Tests', ODI: 'ODIs', T20I: 'T20Is', ALL: 'All three'}, ONE = {TEST: 'Test', ODI: 'ODI', T20I: 'T20I', ALL: 'match'};
  const ENOUGH = {TEST: 30, ODI: 60, T20I: 30, ALL: 100};                     // matches before a figure per 100 means much
  // An all-rounder bowls this many balls and scores this many runs in a usual match; a bowler only the first.
  const LOAD = {TEST: {balls: 72, runs: 35}, ODI: {balls: 24, runs: 18}, T20I: {balls: 9, runs: 12}};
  const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[’']/g, '');
  const slugOf = (s) => plain(s).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

  // The page's own copies (scripts/page_files.py) have a row for each man and format; this puts them under the man again.
  const unflat = (d) => {
    if (!d.flat) return d;
    const n = d.players.length || d.players, by = Array.from({length: n}, () => ({})), years = !d.players.length;
    for (const [i, k, ...r] of d.flat) { const f = by[i], fmt = FORMATS[k]; if (years) (f[fmt] = f[fmt] || []).push(r); else f[fmt] = r; }
    return {...d, flat: null, players: years ? by : d.players.map((m, i) => [...m, by[i]])};
  };
  function load(d) {
    d = unflat(d);
    const men = d.players.map(([id, name, teams, f], i) => {
      const by = {};
      for (const k of FORMATS) if (f[k]) by[k] = Object.fromEntries(d.cols.map((c, j) => [c, f[k][j]]));
      return {i, id, name, teams: teams.map((t) => d.teams[t]), f: by, first: Math.min(...Object.values(by).map((x) => x.first)), key: plain(name)};
    });
    const slugs = new Map();
    for (const m of men) {                                                    // most wins first, so the better-known namesake keeps the plain name
      const s = slugOf(m.name);
      m.slug = slugs.has(s) ? `${s}-${m.first}` : s;
      slugs.set(m.slug, m);
    }
    return {meta: d.meta, men, slugs, years: null};
  }
  function addYears(g, d) {
    d = unflat(d);
    g.years = d.players.map((f) => Object.fromEntries(Object.entries(f).map(([k, rows]) => [k, rows.map((r) => Object.fromEntries(d.cols.map((c, j) => [c, r[j]])))])));
    return g;
  }

  const formats = (view) => (view === 'ALL' ? FORMATS : [view]);
  // A Test win can be made to count for more than a one-day win; everything else in a Test is scaled with it.
  const worth = (fmt, view, w) => (view === 'ALL' && fmt === 'TEST' ? w : 1);
  const rate = (o) => { o.rate = 100 * o.wins / o.n; o.rateHalf = 100 * o.half / o.n; return o; };

  function career(m, view, w = 1) {
    const o = {n: 0, won: 0, drew: 0, bat: 0, bowl: 0, own: 0, lost: 0, first: 9999, last: 0}; let sq = 0;
    for (const k of formats(view)) {
      const x = m.f[k], v = worth(k, view, w);
      if (!x) continue;
      for (const c of ['n', 'won', 'drew']) o[c] += x[c];
      for (const c of ['bat', 'bowl', 'own', 'lost']) o[c] += v * x[c];
      o.first = Math.min(o.first, x.first); o.last = Math.max(o.last, x.last); sq += (v * x.half) ** 2;
    }
    if (!o.n) return null;
    o.wins = o.bat + o.bowl; o.half = Math.sqrt(sq);
    return rate(o);
  }

  // How unsure k of his matches are, squared. Luck from match to match grows with the root of k; doubt about the yardstick itself (pitches, opponents,
  // stand-ins) grows with k. Their sizes are set so that all his matches give the range of his career.
  function doubt(x, k) {
    const all = x.half ** 2, luck = Math.min(all, (Z * x.swing) ** 2 * x.n), part = k / x.n;
    return luck * part + (all - luck) * part ** 2;
  }
  const unsure = (m, view, w, played) => Math.sqrt(formats(view).reduce((s, k) => s + (played[k] ? worth(k, view, w) ** 2 * doubt(m.f[k], played[k]) : 0), 0));
  const plus = (a, b) => { const o = {...a}; for (const k in b) o[k] = (o[k] || 0) + b[k]; return o; };

  function seasons(g, m, view, w = 1) {
    const by = new Map();
    for (const k of formats(view)) for (const r of g.years[m.i][k] || []) {
      const v = worth(k, view, w), o = by.get(r.year) || {first: r.year, last: r.year, n: 0, won: 0, drew: 0, bat: 0, bowl: 0, own: 0, lost: 0, played: {}};
      for (const c of ['n', 'won', 'drew']) o[c] += r[c];
      for (const c of ['bat', 'bowl', 'own', 'lost']) o[c] += v * r[c];
      o.played[k] = r.n;
      by.set(r.year, o);
    }
    return [...by.values()].sort((a, b) => a.first - b.first).map((o) => done(m, view, w, o));
  }
  const done = (m, view, w, o) => { o.wins = o.bat + o.bowl; o.half = unsure(m, view, w, o.played); return rate(o); };

  // His best run of `span` calendar years, trimmed to the years he played.
  function peak(g, m, view, w = 1, span = 5) {
    const ys = seasons(g, m, view, w);
    let best = null;
    for (let i = 0; i < ys.length; i++) {
      const o = {n: 0, won: 0, drew: 0, bat: 0, bowl: 0, own: 0, lost: 0, played: {}, first: ys[i].first};
      for (let j = i; j < ys.length && ys[j].first < ys[i].first + span; j++) {
        for (const c of ['n', 'won', 'drew', 'bat', 'bowl', 'own', 'lost']) o[c] += ys[j][c];
        o.played = plus(o.played, ys[j].played);
        o.last = ys[j].first;
      }
      if (!best || o.bat + o.bowl > best.bat + best.bowl) best = o;
    }
    return best && done(m, view, w, best);
  }

  function role(m, fmt) {
    const x = m.f[fmt], l = LOAD[fmt], bowls = x.sent / x.n >= l.balls;
    return bowls ? (x.runs / x.n >= l.runs ? 'all-rounder' : 'bowler') : x.keep >= .5 ? 'keeper' : 'batter';
  }
  // Over all three, he is what he was in the format he played most.
  const roleIn = (m, view) => role(m, view === 'ALL' ? FORMATS.filter((k) => m.f[k]).sort((a, b) => m.f[b].n - m.f[a].n)[0] : view);

  const LISTS = {careers: 'Careers', years: 'Best years', peaks: 'Best 5 years', defeats: 'In defeats'};
  // q: {list, view, w, by: 'wins'|'rate', least, team, role, from, to, find}. The place of each man is his place before the search box narrows the list.
  function board(g, q) {
    const rows = [], find = q.find ? plain(q.find).trim() : '';
    for (const m of g.men) {
      if (q.team && !m.teams.includes(q.team)) continue;
      const c = career(m, q.view, q.w);
      if (!c || (q.role && roleIn(m, q.view) !== q.role)) continue;
      const add = (o) => { const mid = (o.first + o.last) / 2; if (o.n >= (q.least || 0) && (!q.from || mid >= q.from) && (!q.to || mid < q.to + 1)) rows.push({m, ...o}); };
      if (q.list === 'years') seasons(g, m, q.view, q.w).forEach(add);
      else if (q.list === 'peaks') add(peak(g, m, q.view, q.w));
      else add(c);
    }
    const key = q.list === 'defeats' ? 'lost' : q.by || 'wins';
    rows.sort((a, b) => b[key] - a[key] || a.m.i - b.m.i).forEach((r, i) => { r.place = i + 1; });
    return find ? rows.filter((r) => fits(r.m, find)) : rows;
  }
  // Every word typed starts one of his names.
  const fits = (m, typed) => { const names = m.key.split(/[\s-]+/); return typed.split(/\s+/).every((t) => names.some((n) => n.startsWith(t)) || m.key.startsWith(t)); };
  function search(g, text, view, most = 8) {
    const t = plain(text).trim(), out = [];
    if (t) for (const m of g.men) if (fits(m, t) && career(m, view)) { out.push(m); if (out.length === most) break; }
    return out;
  }

  // The line of a career: a point after each calendar year, by the year or by the matches played so far.
  function curve(g, m, view, w = 1) {
    let wins = 0, n = 0, played = {};
    const ys = seasons(g, m, view, w);
    if (!ys.length) return [];
    return [{year: ys[0].first - 1, n: 0, wins: 0, half: 0}, ...ys.map((y) => { wins += y.wins; n += y.n; played = plus(played, y.played); return {year: y.first, n, wins, half: unsure(m, view, w, played), got: y}; })];
  }

  const AVERAGE = {bat: {least: {TEST: 40, ODI: 50, T20I: 30}, of: (x) => x.runs / x.outs, by: 1}, bowl: {least: {TEST: 100, ODI: 100, T20I: 40}, of: (x) => x.conc / x.wkts, by: -1}};
  // Everyone with enough outs (or wickets), placed by his average and by the wins the same skill brought per match.
  function against(g, fmt, craft) {
    const a = AVERAGE[craft], men = g.men.filter((m) => m.f[fmt] && m.f[fmt][craft === 'bat' ? 'outs' : 'wkts'] >= a.least[fmt] && (craft === 'bowl' || ['batter', 'keeper', 'all-rounder'].includes(role(m, fmt))) && (craft === 'bat' || role(m, fmt) !== 'batter'))
      .map((m) => { const x = m.f[fmt]; return {m, n: x.n, first: x.first, last: x.last, average: a.of(x), rate: 100 * x[craft] / x.n, wins: x[craft], half: x.half}; });
    men.sort((p, q) => a.by * (q.average - p.average)).forEach((r, i) => { r.byAverage = i + 1; });
    men.sort((p, q) => q.rate - p.rate).forEach((r, i) => { r.byWins = i + 1; });
    return men;
  }
  // Clearly worth wins, and further up by wins than by average (or, turned round, the other way).
  function underrated(g, fmt, craft, most = 12, flattered = false) {
    const all = against(g, fmt, craft), top = all.length / 3;
    const pick = flattered ? all.filter((r) => r.byAverage <= top) : all.filter((r) => r.byWins <= top && r.wins > r.half);
    return {of: all.length, rows: pick.sort((p, q) => (flattered ? 1 : -1) * ((p.byAverage - p.byWins) - (q.byAverage - q.byWins))).slice(0, most)};
  }

  function kinds(g, fmt, least = ENOUGH[fmt]) {
    const men = g.men.filter((m) => m.f[fmt] && m.f[fmt].n >= least).map((m) => { const x = m.f[fmt]; return {m, kind: role(m, fmt), n: x.n, bat: 100 * x.bat / x.n, bowl: 100 * x.bowl / x.n, rate: 100 * (x.bat + x.bowl) / x.n, half: 100 * x.half / x.n, x}; });
    const means = ['all-rounder', 'batter', 'bowler', 'keeper'].map((k) => { const v = men.filter((r) => r.kind === k); return {kind: k, n: v.length, mean: v.reduce((s, r) => s + r.rate, 0) / v.length, best: v.sort((a, b) => b.rate - a.rate)[0]}; });
    return {men, means: means.sort((a, b) => b.mean - a.mean), both: men.filter((r) => r.x.bat > 0 && r.x.bowl > 0).sort((a, b) => Math.min(b.x.bat, b.x.bowl) - Math.min(a.x.bat, a.x.bowl))};
  }

  // His side's record, and what is left of it with their own next man in his place. A draw counts half a win.
  function without(m, fmt) {
    const x = m.f[fmt], gone = Math.max(0, Math.min(x.won, x.own));
    return {n: x.n, won: x.won, drew: x.drew, lost: x.n - x.won - x.drew, own: x.own, half: x.half, kept: x.won - gone, gone};
  }

  root.WinsCore = {FORMATS, LABEL, ONE, ENOUGH, LISTS, AVERAGE, load, addYears, career, seasons, peak, role, roleIn, board, search, curve, against, underrated, kinds, without, plain};
  if (typeof module !== 'undefined') module.exports = root.WinsCore;
})(typeof window !== 'undefined' ? window : globalThis);
