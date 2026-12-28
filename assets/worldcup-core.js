/* Plays a World Cup. No page in here: scripts/worldcup_play.js runs it for the published chances, assets/worldcup.js in the browser.
   A side is a strength in log odds. Before each tournament every side also gets a nudge that lasts it all the way through (the form and the
   team news nobody can see from here), and every match its own luck. */
(function (root) {
  'use strict';
  function rng(seed) { let a = seed >>> 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  const normal = r => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
  const pairs = g => g.flatMap((a, i) => g.slice(i + 1).map(b => [a, b]));

  /* cup: {sides: {name: {s, home}}, homeEdge, spread, unit, off, format, groups, legs, qualifier, ...}. The nudge already widens the results, so
     the forecast log odds are stretched to leave each match's chance where the test found it honest. */
  function player(cup, r) {
    const stretch = Math.sqrt(1 + 2 * cup.spread * cup.spread * .346), s = {}, log = [];
    for (const k in cup.sides) s[k] = cup.sides[k].s * stretch + normal(r) * cup.spread;
    const h = cup.homeEdge * stretch;
    const home = (k, stage) => { const w = cup.sides[k].home; return w === true || (w && w.includes(stage)) ? 1 : 0; };
    function game(a, b, stage, knockout) {
      if (!knockout && r() < cup.off) { log.push({ a, b, stage, off: true }); return 0; }
      const u = Math.min(Math.max(r(), 1e-9), 1 - 1e-9);
      const m = (s[a] - s[b] + h * (home(a, stage) - home(b, stage)) + Math.log(u / (1 - u))) * cup.unit;
      log.push({ a, b, stage, m });
      return m;
    }
    return { game, log };
  }
  /* Points, then wins, then margins (standing in for net run rate). rows: [{k, p, w, m}] best first. */
  function table(ks, res, start, win) {
    const t = {}; for (const k of ks) t[k] = { k, p: 0, w: 0, m: 0, n: 0, ...(start && start[k]) };
    for (const [a, b, m] of res) {
      const A = t[a], B = t[b]; A.n++; B.n++; A.m += m; B.m -= m;
      if (m > 0) { A.p += win; A.w++; } else if (m < 0) { B.p += win; B.w++; } else { A.p += win / 2; B.p += win / 2; }
    }
    return Object.values(t).sort((x, y) => y.p - x.p || y.w - x.w || y.m - x.m || (x.k < y.k ? -1 : 1));
  }
  function play(cup, r) {
    const { game, log } = player(cup, r), out = { log, tables: {}, reach: {} };
    const rr = (ks, stage, legs, list) => { const q = []; for (let l = 0; l < (legs || 1); l++) for (const [a, b] of list || pairs(ks)) q.push([a, b, game(a, b, stage)]); return q; };
    const ko = (a, b, stage) => game(a, b, stage, true) > 0 ? [a, b] : [b, a];
    let groups = cup.groups.map(g => g.slice());
    if (cup.qualifier) {                                                 // 2027: ten sides for one place and three tickets to a play-in for the last
      const mix = cup.qualifier.slice();                                // the draw isn't out, so it is drawn afresh each time
      for (let i = mix.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [mix[i], mix[j]] = [mix[j], mix[i]]; }
      const two = [mix.slice(0, 5), mix.slice(5)], res = two.map(g => rr(g, 'qualifier')), tb = two.map((g, i) => table(g, res[i], null, 2)), six = tb.map(t => t.slice(0, 3).map(x => x.k));
      const all = six[0].concat(six[1]), kept = res.flat().filter(([a, b]) => all.includes(a) && all.includes(b));
      const cross = six[0].flatMap(a => six[1].map(b => [a, b])), last = table(all, kept.concat(rr(all, 'qualifier', 1, cross)), null, 2).map(x => x.k);
      const f = ko(last[0], last[1], 'qualifier'), go = [f[0], f[1], last[2], last[3]];
      const ss = table(go.slice(1), rr(go.slice(1), 'super series'), null, 2);
      out.qualifier = { tables: tb, four: go }; out.tables['super series'] = ss;
      for (const k of go) out.reach[k] = 1;
      groups = groups.map(g => g.map(k => k === 'Qualifier A' ? go[0] : k === 'Qualifier B' ? ss[0].k : k));
    }
    for (const k of groups.flat()) out.reach[k] = 2;
    const res = groups.map(g => rr(g, 'group', cup.legs)), win = cup.win || 2, tb = groups.map((g, i) => table(g, res[i], null, win));
    out.tables.group = tb;
    const at = (g, n) => tb[g][n - 1].k;
    let semis;
    if (cup.format === 'league') semis = [[at(0, 1), at(0, 4)], [at(0, 2), at(0, 3)]];
    else if (cup.format === 'semis') semis = [[at(0, 1), at(1, 2)], [at(1, 1), at(0, 2)]];
    else if (cup.format === 'quarters') {
      const q = [[at(0, 1), at(1, 4)], [at(0, 3), at(1, 2)], [at(0, 2), at(1, 3)], [at(0, 4), at(1, 1)]];
      const w = q.map(([a, b]) => { out.reach[a] = out.reach[b] = 3; return ko(a, b, 'quarter-final')[0]; });
      semis = [[w[0], w[1]], [w[2], w[3]]];
    } else {
      let into = tb.map(t => t.slice(0, cup.through).map(x => x.k)), start = {}, list = null;
      if (cup.format === 'super7') {                                     // three from each group and the better fourth; nothing carried over
        const four = tb.map(t => t[3]).sort((x, y) => y.p - x.p || y.w - x.w || y.m - x.m)[0].k;
        into = [into.flat().concat(four)];
      } else {                                                           // Super Six and Super Eight: results against the others who came through count
        const all = into.flat();
        res.forEach((q, g) => { for (const row of table(groups[g], q.filter(([a, b]) => all.includes(a) && all.includes(b)), null, win)) if (all.includes(row.k)) start[row.k] = { ...row, n: 0 }; });
        if (cup.small) res.flat().forEach(([a, b, m]) => { const w = m > 0 ? a : b, l = m > 0 ? b : a; if (all.includes(w) && !all.includes(l) && m) start[w].p += cup.small; });
        list = into.flatMap((g, i) => into.slice(i + 1).flatMap(o => g.flatMap(a => o.map(b => [a, b]))));
      }
      const all = into.flat(); for (const k of all) out.reach[k] = 3;
      const s = table(all, rr(all, 'super', 1, list), start, win);
      out.tables.super = s;
      semis = [[s[0].k, s[3].k], [s[1].k, s[2].k]];
    }
    const w = semis.map(([a, b]) => { out.reach[a] = out.reach[b] = 4; return ko(a, b, 'semi-final'); });
    const f = ko(w[0][0], w[1][0], 'final');
    out.reach[f[1]] = 5; out.reach[f[0]] = 6; out.winner = f[0]; out.loser = f[1];
    return out;
  }
  /* Chances over n tournaments. {side: [main draw or play-in, group stage, next stage, semi-final, final, title]} */
  function odds(cup, n, seed) {
    const r = rng(seed), c = {}; for (const k in cup.sides) c[k] = [0, 0, 0, 0, 0, 0];
    for (let i = 0; i < n; i++) { const q = play(cup, r).reach; for (const k in q) for (let j = 0; j < q[k]; j++) c[k][j]++; }
    for (const k in c) c[k] = c[k].map(x => x / n);
    return c;
  }
  /* The same with each side's nudge known: how far its chance could move once October shows how good it is. 80% ranges. */
  function ranges(cup, worlds, n, seed) {
    const r = rng(seed), got = {}, stretch = Math.sqrt(1 + 2 * cup.spread * cup.spread * .346); for (const k in cup.sides) got[k] = [];
    for (let w = 0; w < worlds; w++) {
      const sides = {}; for (const k in cup.sides) sides[k] = { ...cup.sides[k], s: cup.sides[k].s * stretch + normal(r) * cup.spread };
      const o = odds({ ...cup, sides, homeEdge: cup.homeEdge * stretch, spread: 0 }, n, seed + w + 1);
      for (const k in o) got[k].push(o[k]);
    }
    const out = {};
    for (const k in got) out[k] = [3, 4, 5].map(j => { const v = got[k].map(x => x[j]).sort((a, b) => a - b); return [v[Math.floor(worlds * .1)], v[Math.ceil(worlds * .9) - 1]]; });
    return out;
  }
  const chance = (cup, a, b) => 1 / (1 + Math.exp(-(cup.sides[a].s - cup.sides[b].s)));
  root.WC = { rng, play, odds, ranges, chance, table };
  if (typeof module !== 'undefined') module.exports = root.WC;
})(typeof window === 'undefined' ? globalThis : window);
