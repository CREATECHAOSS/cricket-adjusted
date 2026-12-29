/* The Greatest, Your Way: every reasonable mix of values, four ways of scaling them, and what you'd have to believe for each man to come first.

     node scripts/greatest_mixes.js        after greatest_data.py -> data/greatest/page.json, men.json and data/home/greatest.svg

   A REASONABLE MIX. Career or best years, and Tests or white ball, each at 0, 25, 50, 75 and 100%. Batting and bowling both count, one of them perhaps for half.
   Matches at home, against weaker sides and outside big matches count in full, for half or for a fifth. Few sides in his time: ignored, half or in full.
   Men from before one-day cricket judged on Tests alone, or not. 12,150 mixes, all counted the same. Which mixes are "reasonable" is a choice too.
   WHAT YOU'D HAVE TO BELIEVE is looked for over the whole of every slider, also batting only and nothing but big matches: 40,000 mixes drawn by lot,
   then a climb from the best of them for each man, then back towards the middle for as long as he stays first. */
'use strict';
const fs = require('fs'), path = require('path'), G = require('../assets/greatest-core.js');
const ROOT = path.join(__dirname, '..'), read = (f) => JSON.parse(fs.readFileSync(path.join(ROOT, f), 'utf8'));
const write = (f, d) => fs.writeFileSync(path.join(ROOT, f), typeof d === 'string' ? d : `${JSON.stringify(d)}\n`);
const LEVELS = {long: [0, .25, .5, .75, 1], test: [0, .25, .5, .75, 1], side: [-.5, 0, .5], home: [1, .5, .2], weak: [1, .5, .2], plain: [1, .5, .2], era: [0, .5, 1], fair: [1, 0]};
const DRAWS = 40000, SCALES = ['top', 'spread', 'win', 'place'];

function grid() { let out = [{}]; for (const k of G.KEYS) out = out.flatMap((s) => LEVELS[k].map((v) => ({...s, [k]: v}))); return out; }
function lot(seed) { return () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
/** The n highest, in order: a full sort of 2,000 men isn't needed. */
function top(v, n) { const o = []; let low = -Infinity; for (let i = 0; i < v.length; i++) if (v[i] > low || o.length < n) { let k = o.length; while (k && v[o[k - 1]] < v[i]) k--; o.splice(k, 0, i); if (o.length > n) o.pop(); if (o.length === n) low = v[o[n - 1]]; } return o; }

function count(M, mixes) {
  const seen = Object.fromEntries(SCALES.map((h) => [h, [1, 5, 10].map(() => new Float64Array(M.N))])), level = new Float64Array(M.N), keep = new Set(), same = {}, firsts = [];
  SCALES.slice(1).forEach((h) => { same[h] = {first: 0, ten: 0}; });
  for (const S of mixes) {
    const f = G.figures(M, S);
    f.X.forEach((x) => top(x, 12).forEach((i) => keep.add(i)));
    let ref;
    for (const h of SCALES) {
      const R = G.score(M, S, h, f), o = top(R.score, 30);
      o.slice(0, 10).forEach((i, k) => { seen[h][2][i]++; if (k < 5) seen[h][1][i]++; if (!k) seen[h][0][i]++; });
      if (h === 'top') {
        ref = o; firsts.push(o[0]); o.forEach((i) => keep.add(i));
        const d = G.doubt(M, S, R, o[0]);
        o.forEach((i, k) => { if (!k || !G.apart(R.score[o[0]] - R.score[i], d, G.doubt(M, S, R, i))) level[i]++; });
      } else { same[h].first += o[0] === ref[0]; same[h].ten += o.slice(0, 10).filter((i) => ref.slice(0, 10).includes(i)).length; }
    }
  }
  return {seen, level, keep, same, firsts};
}

function believe(M, extra, near) {
  const rand = lot(29), N = M.N, found = Array.from({length: N}, () => null), try_ = Array.from({length: N}, () => []);
  const lead = (R, i) => { let m = -Infinity; for (let k = 0; k < N; k++) if (k !== i && R[k] > m) m = R[k]; return R[i] / Math.max(m, 1e-9); };
  const look = (S) => {
    const v = G.score(M, S).score, o = top(v, 25), far = G.far(S);
    if (!found[o[0]] || far < found[o[0]].far) found[o[0]] = {S, far};
    o.forEach((i) => { const r = v[i] / v[o[0]], t = try_[i]; if (t.length < 4 || r > t[t.length - 1][0]) { t.push([r, S]); t.sort((a, b) => b[0] - a[0]); t.length = Math.min(t.length, 4); } });
  };
  look(G.MIDDLE);
  extra.forEach(look);
  const any = () => Object.fromEntries(G.KEYS.map((k) => { const [a, b] = G.RANGE[k], u = rand(), v = u < .2 ? 0 : u > .8 ? 1 : (u - .2) / .6; return [k, k === 'fair' ? +(rand() < .5) : a + v * (b - a)]; }));
  for (let i = 0; i < DRAWS; i++) look(any());
  const drawn = found.filter(Boolean).length;
  const step = (S, k, d) => ({...S, [k]: k === 'fair' ? 1 - S.fair : Math.min(G.RANGE[k][1], Math.max(G.RANGE[k][0], S[k] + d))});
  const climb = (i, S) => {                                                           // towards being first
    let m = lead(G.score(M, S).score, i);
    for (let d = .3; d > .02 && m <= 1; d /= 2) for (let go = true; go && m <= 1;) {
      go = false;
      for (const k of G.KEYS) for (const s of [d, -d]) { const T = step(S, k, s), r = lead(G.score(M, T).score, i); if (r > m + 1e-6) { S = T; m = r; go = true; } }
    }
    return m > 1 ? S : null;
  };
  const back = (i, S) => {                                                            // as near the middle as he stays first
    for (let d = .5; d > .01; d /= 2) for (let go = true; go;) {
      go = false;
      for (const k of G.KEYS) {
        const gap = G.MIDDLE[k] - S[k];
        if (Math.abs(gap) < 1e-9) continue;
        const T = {...S, [k]: k === 'fair' || Math.abs(gap) <= d ? G.MIDDLE[k] : S[k] + Math.sign(gap) * d};
        if (top(G.score(M, T).score, 1)[0] === i) { S = T; go = true; }
      }
    }
    return S;
  };
  let climbed = 0;
  for (let i = 0; i < N; i++) {
    if (!found[i] && try_[i].length && (try_[i][0][0] > .8 || near.has(i))) for (const [, S] of try_[i]) { const T = climb(i, S); if (T) { found[i] = {S: T, far: G.far(T)}; climbed++; break; } }
    if (found[i]) {
      let S = back(i, found[i].S);
      for (const [, T] of try_[i]) if (top(G.score(M, T).score, 1)[0] === i) { const U = back(i, T); if (G.far(U) < G.far(S)) S = U; }
      const round = G.read(G.write(S));                                               // the page's own steps
      found[i] = top(G.score(M, round).score, 1)[0] === i ? G.write(round) : G.write(found[i].S);
      if (top(G.score(M, G.read(found[i])).score, 1)[0] !== i) found[i] = null;
    }
    if (!found[i]) for (const [, T] of try_[i]) {                                     // first only once a near miss is put on the page's steps
      const r = G.read(G.write(T));
      if (top(G.score(M, r).score, 1)[0] === i) { found[i] = G.write(back(i, r)); if (top(G.score(M, G.read(found[i])).score, 1)[0] !== i) found[i] = G.write(r); break; }
    }
  }
  return {found, closest: try_.map((t) => (t.length ? t[0] : [0, null])), drawn, climbed};
}

function main() {
  const C = read('.refresh/greatest/cells.json'), ids = Object.keys(C.men), D = {...C, men: ids.map((k) => C.men[k])}, M = G.load(D), mixes = grid(), t0 = Date.now();
  const all = count(M, mixes), n = mixes.length;
  console.log(n, 'mixes', (Date.now() - t0) / 1000, 's;', all.keep.size, 'men ever near the top');
  const both = {...D, men: [...all.keep].sort((a, b) => a - b).map((i) => D.men[i])}, back = [...all.keep].sort((a, b) => a - b), K = G.load(both);
  const near = new Set(back.map((i, k) => (all.seen.top[2][i] ? k : -1)));
  const extra = mixes.filter((_, i) => i % 3 === 0), B = believe(K, extra, near);
  // men the search needed among the ten best who aren't in the file? the file's scores must be the full list's
  const rand = lot(3);
  let off = 0;
  for (let i = 0; i < 400; i++) {
    const S = Object.fromEntries(G.KEYS.map((k) => { const [a, b] = G.RANGE[k]; return [k, k === 'fair' ? +(rand() < .5) : a + rand() * (b - a)]; })), x = G.score(M, S).score, y = G.score(K, S).score;
    for (const i of top(x, 20)) { const k = back.indexOf(i); off = Math.max(off, k < 0 ? 99 : Math.abs(x[i] - y[k])); }
  }
  console.log('whole list against the file, 400 mixes, top twenty: furthest', off.toFixed(3), '; first in some mix:', B.found.filter(Boolean).length, 'men (', B.drawn, 'by lot,', B.climbed, 'by climbing )', (Date.now() - t0) / 1000, 's');
  const share = (v) => Math.round(1e4 * v / n) / 1e4;
  const men = back.map((i, k) => ({id: ids[i], m: D.men[i], count: [0, 1, 2].map((j) => share(all.seen.top[j][i])), level: share(all.level[i]), others: SCALES.slice(1).map((h) => [0, 1, 2].map((j) => share(all.seen[h][j][i]))), way: B.found[k], close: B.closest[k][0], best: B.closest[k][1] && G.write(B.closest[k][1])}));
  const list = [...men].sort((a, b) => b.count[2] - a.count[2] || b.count[1] - a.count[1]);
  for (const x of list.slice(0, 45)) console.log(x.m.name.padEnd(24), x.count.map((v) => `${(100 * v).toFixed(1)}%`.padStart(7)).join(''), `level ${(100 * x.level).toFixed(0)}%`.padStart(11), ' other scalings, first:', x.others.map((o) => (100 * o[0]).toFixed(1)).join(' '), 'ten:', x.others.map((o) => (100 * o[2]).toFixed(0)).join(' '), x.way || `never, ${x.close.toFixed(2)}`);
  console.log('first somewhere:', list.filter((x) => x.way).map((x) => `${x.m.name} ${x.way}`).join('; '));
  const same = Object.fromEntries(Object.entries(all.same).map(([h, s]) => [h, {first: share(s.first), ten: Math.round(100 * s.ten / n) / 100}]));
  console.log('same first / of the ten, other scalings:', same);
  // ---- files
  const T = {}, names = [];
  const pack = (f) => [f.cells.map((c) => `${c[0]},${c[1]},${c[2]},${Math.round(1e4 * c[3])},${Math.round(1e4 * c[4])}`).join(';'), f.var.map((v) => +v.toPrecision(3))];
  const team = (t) => { if (!(t in T)) { T[t] = names.length; names.push(t); } return T[t]; };
  write('data/greatest/men.json', {teams: names, sides: D.sides, pull: D.pull, wide: D.wide, men: men.map((x) => [x.id, x.m.name, x.m.teams.map(team), Object.fromEntries(Object.entries(x.m.f).map(([f, v]) => [f, pack(v)]))])});
  // ---- the home page's picture: the eight men in the ten best most often
  const bars = list.slice(0, 8).map((x, k) => { const y = 66 + 53 * k, w = (v) => (520 * v).toFixed(0), hue = k ? '#ffffff' : '#ffc24b'; return `<text x="308" y="${y + 9}" font-size="27" font-weight="600" fill="${hue}" text-anchor="end">${x.m.name.split(' ').pop()}</text><rect x="330" y="${y - 13}" width="${w(x.count[2])}" height="26" rx="5" fill="#4a63a8"/><rect x="330" y="${y - 13}" width="${w(x.count[0])}" height="26" rx="5" fill="#ffc24b"/><text x="${345 + +w(x.count[2])}" y="${y + 9}" font-size="25" fill="#b9c6e4">${Math.round(100 * x.count[2])}%</text>`; }).join('\n');
  write('data/home/greatest.svg', `<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1024"/></linearGradient></defs><rect width="960" height="540" fill="url(#g)"/>\n${bars}\n<text x="330" y="502" font-size="25" fill="#ffc24b">First</text><text x="404" y="502" font-size="25" fill="#b9c6e4">and top ten, of ${n.toLocaleString('en-GB')} mixes</text></svg>\n`);
  const keep = (x) => x.count[2] > 0 || x.way || x.level > 0;
  write('data/greatest/page.json', {mixes: n, draws: DRAWS + extra.length + 1, all: ids.length, last: Object.values(D.info).map((i) => i.last).sort().pop(), info: D.info, same, scales: SCALES, men: men.map((x) => (keep(x) ? [x.count, x.level, x.others, x.way, Math.round(1000 * x.close) / 1000, x.best] : 0))});
  for (const f of ['men', 'page']) console.log(f, Math.round(fs.statSync(path.join(ROOT, `data/greatest/${f}.json`)).size / 1024), 'KB');
}
if (require.main === module) main();
module.exports = {grid, LEVELS, top};
