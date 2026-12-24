// The sums behind the globe page: ground totals up to a year, tours, and where things sit on a sphere. No drawing code in here,
// so scripts/test_globe.js can check it in Node. Data: data/globe (scripts/globe.py, scripts/globe_land.py).
//
// The globe has radius 1. Longitude 0 faces +z, east is +x and north is +y. A view is {lat, lon, zoom}: the spot in the middle
// and how close the camera is, from 0 (the whole globe) to 1.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.GlobeCore = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const RAD = Math.PI / 180, FEW = 10, FOV = 36, NEAR = 0.05, TRIP = 35 * 864e5;
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), mix = (a, b, t) => a + (b - a) * t;
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], unit = (a) => { const n = Math.hypot(...a) || 1; return a.map((x) => x / n); };
  const wrap = (lon) => ((lon + 180) % 360 + 360) % 360 - 180;

  // ---- on the sphere ----
  const xyz = (lat, lon, r = 1) => [r * Math.cos(lat * RAD) * Math.sin(lon * RAD), r * Math.sin(lat * RAD), r * Math.cos(lat * RAD) * Math.cos(lon * RAD)];
  function latlon(v) { const u = unit(v); return [Math.asin(clamp(u[1], -1, 1)) / RAD, Math.atan2(u[0], u[2]) / RAD]; }
  const angle = (a, b) => Math.acos(clamp(dot(xyz(...a), xyz(...b)), -1, 1));
  function between(a, b, t) {                              // t of the way along the great circle from a to b, as a unit vector
    const p = xyz(...a), q = xyz(...b), w = Math.acos(clamp(dot(p, q), -1, 1));
    if (w < 1e-6) return p;
    if (Math.PI - w < 1e-3) return between(t < 0.5 ? a : [a[0] > 0 ? a[0] - 90 : a[0] + 90, a[1]], t < 0.5 ? [a[0] > 0 ? a[0] - 90 : a[0] + 90, a[1]] : b, t < 0.5 ? 2 * t : 2 * t - 1);
    const s = Math.sin(w), i = Math.sin((1 - t) * w) / s, j = Math.sin(t * w) / s;
    return unit([0, 1, 2].map((k) => i * p[k] + j * q[k]));
  }
  function arc(a, b, n) {                                  // n + 1 points from a to b, rising in the middle: further goes higher
    const rise = 0.02 + 0.26 * (angle(a, b) / Math.PI);
    return Array.from({length: n + 1}, (_, k) => { const t = k / n, r = 1.002 + rise * 4 * t * (1 - t) * (angle(a, b) > 0.002 ? 1 : 0); return between(a, b, t).map((x) => x * r); });
  }

  // ---- the camera ----
  function camera(view, aspect = 1) {
    const z = clamp(view.zoom, 0, 1), half = Math.atan(Math.tan(FOV / 2 * RAD) * Math.min(1, aspect));
    const far = 1.13 / Math.sin(half) - 1, alt = Math.exp(mix(Math.log(far), Math.log(NEAR), z));
    const up = xyz(view.lat, view.lon), south = xyz(view.lat - 90, view.lon), s = clamp((z - 0.15) / 0.85, 0, 1), tilt = 0.98 * s * s * (3 - 2 * s);
    const target = up.map((x) => x * Math.min(1, 2.6 * z)), dir = up.map((x, k) => x * Math.cos(tilt) + south[k] * Math.sin(tilt));
    const b = dot(target, dir), d = -b + Math.sqrt(b * b + (1 + alt) ** 2 - dot(target, target));     // out along dir to height alt
    return {pos: target.map((x, k) => x + d * dir[k]), target, up: xyz(view.lat + 90, view.lon), alt, far, size: Math.pow(alt / far, 0.86)};
  }
  const seen = (p, cam) => dot(p, cam) > 1;                // is a spot on the surface on the camera's side of the horizon?
  function turn(view, dx, dy, height, aspect) {            // drag by pixels
    const deg = 2 * camera(view, aspect).alt * Math.tan(FOV / 2 * RAD) / height / RAD;
    return {...view, lat: clamp(view.lat + dy * deg, -78, 78), lon: wrap(view.lon - dx * deg / Math.max(0.35, Math.cos(view.lat * RAD)))};
  }
  function flight(from, to) {                              // the way from one view to another: up, across and down
    const a = [from.lat, from.lon], b = [to.lat, to.lon], far = angle(a, b) / Math.PI, dip = Math.min(1, far * 3) * 0.75;
    return {
      ms: 650 + 1500 * Math.sqrt(far),
      at(t) {
        if (t >= 1) return {...to};
        const e = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(2 - 2 * t, 3) / 2, [lat, lon] = latlon(between(a, b, e)), z = mix(from.zoom, to.zoom, e);
        return {lat, lon, zoom: clamp(z * (1 - dip * Math.sin(Math.PI * e)), 0, 1)};
      },
    };
  }
  function pick(marks, x, y, reach) {                      // the nearest pillar on screen: marks are {i, x0, y0, x1, y1}
    let best = null, least = reach;
    for (const m of marks) {
      const dx = m.x1 - m.x0, dy = m.y1 - m.y0, t = clamp(((x - m.x0) * dx + (y - m.y0) * dy) / (dx * dx + dy * dy || 1), 0, 1);
      const d = Math.hypot(x - m.x0 - t * dx, y - m.y0 - t * dy);
      if (d < least) { least = d; best = m.i; }
    }
    return best;
  }
  function labels(marks, weight, wide, most, size, taken = []) {   // which names fit: the weightiest first, none over another or over a box in `taken`
    const out = [];
    for (const m of marks.slice().sort((a, b) => weight(b.i) - weight(a.i) || a.i - b.i)) {
      if (out.length >= most || weight(m.i) <= 0) break;
      const w = wide(m.i), box = {i: m.i, x: m.x1 - w / 2, y: m.y1 - 22, w, h: 17};
      if (box.x < 4 || box.x + w > size[0] - 4 || box.y < 4 || box.y + box.h > size[1] - 4) continue;
      if ([...taken, ...out].every((o) => box.x > o.x + o.w || box.x + w < o.x || box.y > o.y + o.h || box.y + box.h < o.y)) out.push(box);
    }
    return out;
  }

  // ---- the land ----
  function dots(land, layer = land) {                      // {lat, lon, country} of every dot; land.fine is the closer grid
    const lat = [], lon = [], country = [];
    for (const row of layer.rows) {
      const y = -90 + (row[0] + 0.5) * layer.step, n = Math.max(1, Math.round(360 * Math.cos(y * RAD) / layer.step));
      for (let k = 1; k < row.length; k += 3) for (let i = 0; i < row[k + 1]; i++) { lat.push(y); lon.push(-180 + (row[k] + i + 0.5) * 360 / n); country.push(row[k + 2]); }
    }
    return {lat, lon, country};
  }
  const coast = (land) => land.coast.map((c) => { let x = 0, y = 0; const out = []; for (let k = 0; k < c.length; k += 2) { x += c[k]; y += c[k + 1]; out.push([y * land.unit, x * land.unit]); } return out; });

  // ---- the grounds ----
  const yearOf = (m) => +m[0].slice(0, 4), T = {DATE: 0, NO: 1, G: 2, T1: 3, T2: 4, WON: 5, HOME: 6, RUNS: 7, OUTS: 8};
  const blank = () => ({tests: 0, runs: 0, outs: 0, par: 0, first: null, last: null, host: 0, won: 0, lost: 0, drawn: 0, tied: 0, allDrawn: 0});
  function add(s, m, level) {
    const y = yearOf(m);
    s.tests++; s.runs += m[T.RUNS]; s.outs += m[T.OUTS]; s.par += m[T.OUTS] * level[y];
    if (s.first === null) s.first = y;
    s.last = y;
    if (m[T.WON] === -1) s.allDrawn++;
    if (m[T.HOME] >= 0) { s.host++; s[m[T.WON] === -1 ? 'drawn' : m[T.WON] === -2 ? 'tied' : m[T.WON] === m[T.HOME] ? 'won' : 'lost']++; }
    return s;
  }
  function finish(s) {
    s.avg = s.outs ? s.runs / s.outs : null;
    s.vs = s.par ? 100 * s.runs / s.par : null;
    s.home = s.host ? 100 * s.won / s.host : null;
    s.draws = s.tests ? 100 * s.allDrawn / s.tests : null;
    s.few = s.tests < FEW;
    return s;
  }
  function tally(data, year = Infinity) {                  // one line per ground, counting Tests up to and including a year
    const out = data.grounds.map(blank);
    for (const m of data.matches) { if (yearOf(m) > year) break; add(out[m[T.G]], m, data.level); }
    return out.map(finish);
  }
  function decades(data, g, year = Infinity) {
    const out = {};
    for (const m of data.matches) if (m[T.G] === g && yearOf(m) <= year) { const d = Math.floor(yearOf(m) / 10) * 10; add(out[d] = out[d] || blank(), m, data.level); }
    return Object.keys(out).map((d) => ({decade: +d, ...finish(out[d])}));
  }
  function visitors(data, g, year = Infinity) {            // how often each side has come here without being at home
    const n = {};
    for (const m of data.matches) if (m[T.G] === g && yearOf(m) <= year) for (const t of [m[T.T1], m[T.T2]]) if (t !== m[T.HOME]) n[t] = (n[t] || 0) + 1;
    return Object.keys(n).map((t) => ({team: +t, tests: n[t]})).sort((a, b) => b.tests - a.tests || a.team - b.team);
  }
  function tours(data) {
    // Legs of every tour, by the year of the Test at the far end: a side leaves its home, then goes from Test to Test for as long
    // as the next one away from home starts within 35 days. The stops are real; the way between them is drawn, not known.
    const at = {}, out = {};
    for (const m of data.matches) for (const t of [m[T.T1], m[T.T2]]) {
      if (t === m[T.HOME]) { at[t] = null; continue; }
      const g = data.grounds[m[T.G]], day = Date.parse(m[T.DATE]), was = at[t], base = data.teams[t].base;
      const from = was && day - was.day <= TRIP ? was.spot : base, spot = [g.lat, g.lon];
      if (from && angle(from, spot) > 0.002) (out[yearOf(m)] = out[yearOf(m)] || []).push({team: t, from, to: spot, g: m[T.G]});
      at[t] = {day, spot};
    }
    return out;
  }
  function firsts(data) {                                  // {year: grounds that hosted their first Test}
    const out = {}, had = new Set();
    for (const m of data.matches) if (!had.has(m[T.G])) { had.add(m[T.G]); (out[yearOf(m)] = out[yearOf(m)] || []).push(m[T.G]); }
    return out;
  }

  // ---- what the pillars show ----
  const COLD = [0.24, 0.72, 1], PALE = [0.93, 0.93, 0.9], WARM = [1, 0.55, 0.13], GREY = [0.5, 0.57, 0.68];
  const blend = (a, b, t) => a.map((x, k) => mix(x, b[k], t));
  const both = (t) => (t < 0.5 ? blend(COLD, PALE, Math.pow(t * 2, 2.6)) : blend(PALE, WARM, Math.pow(t * 2 - 1, 0.4)));
  const n1 = (x) => x.toFixed(1), pc = (x) => `${Math.round(x)}%`;
  const METRICS = {
    vs: {label: 'Runs against the time', lo: 80, hi: 120, say: (v) => Math.round(v) + '', ends: ['Runs hard to get', 'Runs easy to get'], paint: both,
      about: 'Runs per wicket against all Tests within five years: 100 is normal for the time, 110 is 10% more.'},
    avg: {label: 'Runs per wicket', lo: 22, hi: 38, say: n1, ends: ['22', '38'], paint: both, about: 'Runs off the bat for each wicket that fell. Scores were lower before 1914, so old grounds look harder.'},
    home: {label: 'Home wins', lo: 0, hi: 80, say: pc, ends: ['0%', '80%'], paint: (t) => blend([0.42, 0.32, 0.85], [0.35, 1, 0.72], t), about: 'How many of the home side’s Tests there it won. Draws count as not winning.'},
    tests: {label: 'Number of Tests', lo: 0, hi: 151, say: (v) => v + '', ends: ['1', '151'], paint: (t) => blend([0.55, 0.36, 0.2], [1, 0.84, 0.4], Math.sqrt(t)), about: 'Every men’s Test played at the ground.'},
  };
  function pillar(metric, s) {                             // {height 0 to 1, colour, width, few}: grounds with few Tests are short, thin and grey
    if (!s.tests) return {height: 0, colour: GREY, width: 0, few: true};
    const M = METRICS[metric], v = s[metric], few = metric !== 'tests' && (s.few || v === null || (metric === 'home' && s.host < FEW));
    if (few) return {height: 0.07 + 0.05 * Math.min(1, s.tests / FEW), colour: GREY, width: 0.55, few: true};
    const t = clamp((v - M.lo) / (M.hi - M.lo), 0, 1);
    return {height: 0.14 + 0.86 * t, colour: M.paint(t), width: 0.8 + 0.5 * Math.sqrt(Math.min(1, s.tests / 100)), few: false};
  }
  function order(stats, field, down = true) {              // ground numbers sorted for the table: rates from few Tests come last
    const rate = field in METRICS && field !== 'tests' || field === 'draws';
    const thin = (s) => (!rate ? 0 : s[field] === null ? 2 : s.few || (field === 'home' && s.host < FEW) ? 1 : 0);
    return stats.map((s, i) => i).filter((i) => stats[i].tests).sort((a, b) => {
      const A = stats[a], B = stats[b];
      return thin(A) - thin(B) || (down ? B[field] - A[field] : A[field] - B[field]) || B.tests - A.tests || a - b;
    });
  }
  const fold = (s) => s.normalize('NFD').replace(/[\u0300-\u036f’'.\-]/g, '').toLowerCase();
  function search(data, text, most = 6) {                  // by ground, place, country or any name it has had
    const q = fold(text).trim();
    if (!q) return [];
    return data.grounds.map((g, i) => {
      const names = [g.name, g.place, ...g.names, g.country].map(fold), k = names.findIndex((n) => n.startsWith(q)), w = names.findIndex((n) => n.includes(' ' + q)), any = names.findIndex((n) => n.includes(q));
      return {i, score: k >= 0 ? k : w >= 0 ? 20 + w : any >= 0 ? 40 + any : null, n: data.count ? data.count[i] : 0};
    }).filter((r) => r.score !== null).sort((a, b) => a.score - b.score || b.n - a.n || a.i - b.i).slice(0, most).map((r) => r.i);
  }
  function highlights(stats) {                             // the ends of each scale among grounds with enough Tests
    const end = (f, down) => { const i = order(stats, f, down)[0]; return i === undefined || (f !== 'tests' && (stats[i].few || stats[i][f] === null || (f === 'home' && stats[i].host < FEW))) ? null : i; };
    return [{say: 'Hardest for runs', metric: 'vs', i: end('vs', false)}, {say: 'Easiest for runs', metric: 'vs', i: end('vs', true)},
      {say: 'Best for the home side', metric: 'home', i: end('home', true)}, {say: 'Worst for the home side', metric: 'home', i: end('home', false)}, {say: 'Most Tests', metric: 'tests', i: end('tests', true)}].filter((h) => h.i !== null);
  }
  return {FEW, FOV, T, METRICS, clamp, mix, wrap, xyz, latlon, angle, between, arc, camera, seen, turn, flight, pick, labels, dots, coast, tally, decades, visitors, tours, firsts, pillar, order, search, highlights};
});
