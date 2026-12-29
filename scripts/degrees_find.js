// What the web of teams says: the centre, the edges, the longest chain, the oldest links alive. Uses the page's own search (assets/degrees-core.js) on the page's own file.
//   node scripts/degrees_find.js      data/degrees/web.bin -> data/degrees/page.json, and every man's figures in .refresh/degrees/far.json for scripts/degrees_check.py
'use strict';
const fs = require('fs'), path = require('path'), zlib = require('zlib');
const C = require('../assets/degrees-core.js');
const root = path.join(__dirname, '..'), at = (f) => path.join(root, f);
const w = C.read(new Uint8Array(zlib.gunzipSync(fs.readFileSync(at('data/degrees/web.bin')))));
const last = w.list[w.list.length - 1].day, now = last - 365 * 86400000;
const lastDay = (p) => w.list[w.his[w.from[p + 1] - 1] >> 1].day, firstDay = (p) => w.list[w.his[w.from[p]] >> 1].day;
const iso = (d) => new Date(d).toISOString().slice(0, 10), all = [...Array(w.men).keys()];
const MIXED = new Set(['ICC World XI', 'Asia XI', 'Africa XI']);
const man = (p) => ({n: w.names[p], s: C.sidesOf(w, p).filter((s) => !MIXED.has(s)).join(' and '), y: C.span(w, p), m: C.caps(w, p), ...(w.page[p] ? {a: w.page[p] === 1 ? 1 : w.page[p]} : {})});
const match = (i) => { const m = w.list[i]; return {f: m.format, t: m.sides.map((s) => w.sides[s]), g: w.grounds[m.ground], d: iso(m.day)}; };
const line = (c) => c && {men: c.men.map(man), ways: c.ways, links: c.links.map((x) => ({...match(x[0].match), n: x.length, same: x[0].same}))};
const find = (name, side) => { const got = all.filter((p) => w.names[p] === name && C.sidesOf(w, p).includes(side)); if (got.length !== 1) throw new Error(`${name}: ${got.length}`); return got[0]; };
const room = {d: new Int16Array(w.men), seen: new Uint8Array(w.team.length), line: new Uint16Array(w.men)};
const count = (d) => { const n = []; for (const x of d) if (x >= 0) n[x] = (n[x] || 0) + 1; return n; };

// without: matches of the World, Asia and Africa XIs left out, to see how much of the answer hangs on them
function without(web) {
  const his = [], from = new Int32Array(web.men + 1);
  for (let p = 0; p < web.men; p++) { for (let i = web.from[p]; i < web.from[p + 1]; i++) { const t = web.his[i]; if (!MIXED.has(web.sides[web.list[t >> 1].sides[t & 1]])) his.push(t); } from[p + 1] = his.length; }
  return {...web, his: Int32Array.from(his), from};
}
function everybody(web, opp) {
  const part = new Int32Array(web.men).fill(-1), sum = new Float64Array(web.men), most = new Int16Array(web.men), n = new Int32Array(web.men), pairs = [];
  let longest = [];
  for (const a of all) {
    const d = C.far(web, a, opp, room);
    let s = 0, k = 0, m = 0;
    for (let q = 0; q < web.men; q++) if (d[q] >= 0) { s += d[q]; k++; if (d[q] > m) m = d[q]; pairs[d[q]] = (pairs[d[q]] || 0) + 1; if (part[q] < 0) part[q] = a; }
    sum[a] = s; most[a] = m; n[a] = k;
    if (m > (longest[0] || 0)) longest = [m, []];
    if (m === longest[0]) for (let q = a + 1; q < web.men; q++) if (d[q] === m) longest[1].push([a, q]);
  }
  const big = Math.max(...n), inside = all.filter((p) => n[p] === big), mean = (p) => sum[p] / (n[p] - 1), rank = inside.slice().sort((a, b) => mean(a) - mean(b) || a - b);
  return {part, sum, most, n, big, inside, mean, rank, longest, pairs};
}
const row = (x) => (p) => ({...man(p), v: +x.mean(p).toFixed(3), k: x.most[p]});
function centre(x, opp) {
  const parts = new Map();
  for (const p of all) parts.set(x.part[p], (parts.get(x.part[p]) || 0) + 1);
  // of the pairs furthest apart, the one whose two men played most
  const best = x.longest[1].slice().sort((a, b) => C.caps(w, b[0]) + C.caps(w, b[1]) - C.caps(w, a[0]) - C.caps(w, a[1]) || a[0] - b[0] || a[1] - b[1])[0];
  const mean = x.inside.reduce((s, p) => s + x.sum[p], 0) / x.big / (x.big - 1), low = x.mean(x.rank[x.rank.length - 1]);
  return {men: x.big, parts: parts.size, mean: +mean.toFixed(2), top: x.rank.slice(0, 10).map(row(x)), far: x.rank.filter((p) => low - x.mean(p) < 5e-4).map(row(x)),
    round: count(C.far(w, x.rank[0], opp)), pairs: x.longest[1].length, longest: line(C.chain(w, ...best, opp)), spread: x.pairs.slice(1).map((n) => n / 2)};
}

const T = everybody(w, false), O = everybody(w, true), bare = without(w), X = everybody(bare, false);
const playing = all.filter((p) => lastDay(p) >= now);
// men playing now: the teammate who began longest ago, then the shortest chain to the first Test
const oldest = playing.map((p) => { const q = [...C.near(w, p, false).keys()].sort((a, b) => firstDay(a) - firstDay(b) || a - b)[0]; return [p, q]; }).filter((x) => x[1] !== undefined)
  .sort((a, b) => firstDay(a[1]) - firstDay(b[1]) || firstDay(a[0]) - firstDay(b[0]) || a[0] - b[0]);
function back(opp) {
  const first = [...w.who.subarray(0, w.team[2])];
  let best = null;
  for (const a of first) { const d = C.far(w, a, opp); for (const p of playing) if (d[p] >= 0 && (!best || d[p] < best[0] || (d[p] === best[0] && C.caps(w, p) + C.caps(w, a) > C.caps(w, best[1]) + C.caps(w, best[2])))) best = [d[p], p, a]; }
  return line(C.chain(w, best[1], best[2], opp));
}
const don = find('Donald Bradman', 'Australia'), kohli = find('Virat Kohli', 'India');
const toDon = (opp) => { const d = C.far(w, don, opp), now = playing.filter((p) => d[p] >= 0); return {all: count(d), now: count(now.map((p) => d[p])), out: playing.length - now.length,
  near: now.sort((a, b) => d[a] - d[b] || C.caps(w, b) - C.caps(w, a)).slice(0, 8).map((p) => ({...man(p), v: d[p]}))}; };
// The men it hangs on: take one away and how many others in the big web are cut off from the biggest piece left
function hinges() {
  const out = [], start = T.rank[0], order = new Int32Array(w.men), low = new Int32Array(w.men), size = new Int32Array(w.men), cut = new Int32Array(w.men), mates = all.map((p) => (T.n[p] === T.big ? [...C.near(w, p, false).keys()] : []));
  let t = 0;
  const stack = [[start, -1, 0]];
  order[start] = low[start] = ++t; size[start] = 1;
  while (stack.length) {
    const top = stack[stack.length - 1], [p, up] = top;
    if (top[2] < mates[p].length) {
      const q = mates[p][top[2]++];
      if (q === up) continue;
      if (order[q]) low[p] = Math.min(low[p], order[q]);
      else { order[q] = low[q] = ++t; size[q] = 1; stack.push([q, p, 0]); }
    } else {
      stack.pop();
      if (up >= 0) { size[up] += size[p]; low[up] = Math.min(low[up], low[p]); if (low[p] >= order[up] && up !== start) cut[up] += size[p]; }
    }
  }
  for (const p of T.inside) if (cut[p]) out.push([p, Math.min(cut[p], T.big - 1 - cut[p])]);
  return out.sort((a, b) => b[1] - a[1] || a[0] - b[0]).slice(0, 10).map(([p, n]) => ({...man(p), v: n}));
}
const report = JSON.parse(fs.readFileSync(at('.refresh/degrees/table.json'), 'utf8')).report;
const out = {
  to: iso(last), men: w.men, matches: w.list.length, playing: playing.length, cover: ['TEST', 'ODI', 'T20I'].map((f) => [f, report[f].matches, report[f].top, report[f].missing, report[f].short]),
  kohli: [line(C.chain(w, kohli, don, false)), line(C.chain(w, kohli, don, true))], mates: centre(T, false), opp: centre(O, true),
  bare: {men: X.big, top: X.rank.slice(0, 5).map(row(X))}, don: [toDon(false), toDon(true)],
  oldest: oldest.slice(0, 8).map(([p, q]) => ({...man(p), q: man(q), ...match(C.met(w, p, q)[0].match)})), back: [back(false), back(true)], hinges: hinges(),
  split: report.SPLIT, new: report.NEW, two: report.TWO_COUNTRIES.length,
};
fs.writeFileSync(at('data/degrees/page.json'), JSON.stringify(out).replace(/,"(?=[a-z]+":[[{])/g, ',\n"') + '\n');
fs.writeFileSync(at('.refresh/degrees/far.json'), JSON.stringify({mates: [[...T.sum], [...T.most], [...T.n]], opp: [[...O.sum], [...O.most], [...O.n]], bare: [[...X.sum], [...X.most], [...X.n]],
  chains: [out.kohli, out.mates.longest, out.opp.longest, out.back].flat()}));
const s = (x) => `${x.n} (${x.s} ${x.y}, ${x.m}) ${x.v ?? ''}`, show = (c) => c.men.map((m, i) => (i ? ` -[${c.links[i - 1].t.join(' v ')} ${c.links[i - 1].d.slice(0, 4)}]- ` : '') + m.n + ' ' + m.y).join('');
console.log(out.kohli.map(show).join('\n'), '\nTOP', out.mates.top.map(s), '\nOPP', out.opp.top.map(s), '\nBARE', out.bare.men, out.bare.top.map(s), '\nFAR', out.mates.far.map(s), out.opp.far.map(s), '\nLONG', out.mates.pairs, show(out.mates.longest), '\n', out.opp.pairs, show(out.opp.longest),
  '\nDON', JSON.stringify(out.don.map((d) => [d.all, d.now, d.out, d.near.map(s)])), '\nOLD', out.oldest.map((o) => s(o) + ' with ' + s(o.q) + ' ' + o.d + o.t), '\nBACK', out.back.map(show).join('\n'), '\nHINGE', out.hinges.map(s), out.playing);
