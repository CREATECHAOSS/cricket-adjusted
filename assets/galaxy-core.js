// The player galaxy's rules: where each star sits, what is lit, where the camera goes, what a click hits. No drawing and no page
// code, so Node can test it (scripts/test_galaxy_core.js). assets/galaxy-scene.js draws it, assets/galaxy.js runs the page.
//
// Space: x = bowling and y = batting, one unit for each run a Test better than the rest of the match (data/galaxy/players.json);
// z = time, YEAR units a year, later years further away (-z), so a camera flying forward in time has bowling to its right.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.GalaxyCore = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const YEAR = 4.5, FOV = 50;
  // Told apart on black; not the teams' official colours.
  const COLOURS = {Australia: '#ffd24a', England: '#eef3ff', India: '#4aa8ff', 'West Indies': '#ff5f6d', 'South Africa': '#38d38a', 'New Zealand': '#b78cff',
    Pakistan: '#a5e84c', 'Sri Lanka': '#ff9a3d', Bangladesh: '#ff7fd0', Zimbabwe: '#d9a878', Ireland: '#35e0d6', Afghanistan: '#8fb0c9'};
  const colour = (team) => COLOURS[team] || '#c9ced6';
  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const fold = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

  // ---------- players ----------
  const zOf = (year) => -(year - 1950) * YEAR, yearOf = (z) => 1950 - z / YEAR;
  // The file's rows as objects with their place in space. A career runs from the start of its first year to the end of its last.
  function load(file) {
    const slugs = new Map();
    const players = file.players.map((row, i) => {
      const p = Object.fromEntries(file.cols.map((c, j) => [c, row[j]]));
      p.i = i; p.team = p.teams[0]; p.key = fold(p.name); p.mid = (p.first + p.last + 1) / 2;
      p.pos = [p.bowl, p.bat, zOf(p.mid)];
      p.size = 0.46 * Math.sqrt(p.tests);                                        // the star's width: its area goes with Tests played
      return p;
    });
    // Links need one name each: namesakes after the one with most Tests carry the year of their debut.
    [...players].sort((a, b) => b.tests - a.tests).forEach((p) => {
      let s = p.key.replace(/ /g, '-');
      if (slugs.has(s)) s += `-${p.first}`;
      while (slugs.has(s)) s += 'x';
      slugs.set(s, p); p.slug = s;
    });
    const span = (k) => players.map((p) => p.pos[k]), lo = (v, step) => Math.floor(Math.min(...v) / step) * step, hi = (v, step) => Math.ceil(Math.max(...v) / step) * step;
    const first = Math.min(...players.map((p) => p.first)), last = Math.max(...players.map((p) => p.last));
    const box = {x: [lo(span(0), 10), hi(span(0), 10)], y: [lo(span(1), 10), hi(span(1), 10)], z: [zOf(last + 1), zOf(first)]};
    ['bat', 'bowl', 'total'].forEach((k) => [...players].sort((a, b) => b[k] - a[k]).forEach((p, i) => { p[`${k}Rank`] = i + 1; }));
    const teams = [...new Set(players.flatMap((p) => p.teams))].map((name) => ({name, colour: colour(name), n: players.filter((p) => p.teams.includes(name)).length}));
    teams.sort((a, b) => b.n - a.n || a.name.localeCompare(b.name));
    return {players, slugs, box, first, last, teams, meta: file.meta, testsByYear: file.tests_by_year};
  }

  // ---------- what is lit ----------
  const during = (p, year) => p.first <= year && p.last >= Math.floor(year);
  // 1 = lit, less = dimmed. view: {year, team, pick}; a year shows the men playing then, a picked man shows those of his own years.
  function light(p, view) {
    if (view.pick === p) return 1.6;
    let v = 1;
    if (view.team) v *= p.teams.includes(view.team) ? 1.15 : 0.07;
    if (view.year != null) {
      const out = Math.max(p.first - view.year, view.year - (p.last + 1), 0);        // years outside the career: fades over one year
      v *= 0.13 + 1.07 * clamp(1 - out, 0, 1);
    } else if (view.pick) v *= p.first <= view.pick.last && p.last >= view.pick.first ? 0.85 : 0.2;
    return v;
  }
  // A team's constellation: a line through its best man (runs a Test, batting and bowling together) of each decade, by mid-career.
  function constellation(players, team) {
    const best = new Map();
    for (const p of players) {
      if (!p.teams.includes(team)) continue;
      const d = Math.floor(p.mid / 10) * 10, was = best.get(d);
      if (!was || p.total > was.total) best.set(d, p);
    }
    return [...best.keys()].sort((a, b) => a - b).map((d) => best.get(d));
  }

  // ---------- cameras: {pos, target, aspect, shift} ----------
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], len = (a) => Math.sqrt(dot(a, a)), unit = (a) => add([0, 0, 0], a, 1 / (len(a) || 1));
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  // World to screen: x and y run -1 to 1 (right and up), depth is the distance in front. The same picture as three's camera.
  function eye(cam) {
    const f = unit(sub(cam.target, cam.pos)), r = unit(cross(f, [0, 1, 0])), u = cross(r, f), t = Math.tan(FOV * Math.PI / 360), a = cam.aspect, up = 2 * (cam.shift || 0);
    return (p) => {
      const d = sub(p, cam.pos), depth = dot(d, f);
      return {x: dot(d, r) / (depth * t * a), y: dot(d, u) / (depth * t) + up, depth};
    };
  }
  // The whole galaxy: from the side on a wide screen, more along time on a narrow one, aimed and backed off until every star fits.
  function overview(g, aspect) {
    const wide = clamp((aspect - 0.6) / 1.0, 0, 1), from = unit([0.42 + 0.4 * wide, 0.44 - 0.13 * wide, 0.8 - 0.32 * wide]);
    let target = [g.box.x, g.box.y, g.box.z].map(([a, b]) => (a + b) / 2), d = 900;
    const right = unit(cross([-from[0], -from[1], -from[2]], [0, 1, 0])), up = cross(right, [-from[0], -from[1], -from[2]]), half = Math.tan(FOV * Math.PI / 360);
    for (let i = 0; i < 40; i++) {
      const see = eye({pos: add(target, from, d), target, aspect});
      let x0 = 9, x1 = -9, y0 = 9, y1 = -9;
      for (const p of g.players) { const s = see(p.pos); x0 = Math.min(x0, s.x); x1 = Math.max(x1, s.x); y0 = Math.min(y0, s.y); y1 = Math.max(y1, s.y); }
      target = add(add(target, right, (x0 + x1) / 2 * half * aspect * d * 0.7), up, (y0 + y1) / 2 * half * d * 0.7);
      d = clamp(d * (0.4 + 0.6 * Math.max((x1 - x0) / 2 / 0.86, (y1 - y0) / 2 / 0.66)), 150, 5000);
    }
    return {pos: add(target, from, d), target};
  }
  const gap = (a, b) => len(sub(a.pos, b.pos));
  // Up close to one star, looking on in time. The emptier the sky around him, the further back, so a lonely star is seen to be alone.
  function closeUp(g, p) {
    const near = g.players.filter((q) => q !== p).map((q) => gap(p, q)).sort((a, b) => a - b)[7] || 40;
    return {pos: add(p.pos, unit([0.5, 0.2, 0.84]), clamp(2.4 * near, 60, 190)), target: [...p.pos]};
  }
  // Behind a year, looking forward: the past streams by, the men then playing are ahead and lit, the future is beyond them.
  function atYear(year, aspect) {
    const back = 175 + 90 * clamp((1 - aspect) / 0.5, 0, 1);
    return {pos: [26, 52, zOf(year) + back], target: [6, 27, zOf(year) - 10]};
  }
  // A flight between two cameras: at(0) is a, at(1) is b, swinging up and out on the way so it doesn't cut through the crowd.
  function flight(a, b) {
    const far = len(sub(b.pos, a.pos)), lift = Math.min(far * 0.16, 110);
    const at = (t) => {
      const s = t <= 0 ? 0 : t >= 1 ? 1 : t * t * t * (t * (t * 6 - 15) + 10), up = Math.sin(Math.PI * s) * lift, mix = (p, q) => add(p, sub(q, p), s);
      return {pos: add(mix(a.pos, b.pos), [0.5, 0.8, 0], up), target: mix(a.target, b.target)};
    };
    return {at, ms: clamp(900 + far * 3.2, 900, 3400)};
  }

  // ---------- screen ----------
  // Where every star falls on a w x h screen: [{p, x, y, depth, r}] in pixels, r = its radius. Stars behind the camera are left out.
  function onScreen(players, cam, w, h) {
    const see = eye(cam), k = h / (2 * Math.tan(FOV * Math.PI / 360)), out = [];
    for (const p of players) {
      const s = see(p.pos);
      if (s.depth < 2 || Math.abs(s.x) > 1.1 || Math.abs(s.y) > 1.1) continue;
      out.push({p, x: (s.x + 1) / 2 * w, y: (1 - s.y) / 2 * h, depth: s.depth, r: p.size * k / s.depth / 2});
    }
    return out;
  }
  // The star under a pointer: the closest within `reach` pixels of its edge; dimmed ones only when nothing lit is as near.
  function hit(seen, x, y, reach, view) {
    let best = null, low = Infinity;
    for (const s of seen) {
      const d = Math.hypot(s.x - x, s.y - y) - Math.min(s.r, 30);
      if (d > reach) continue;
      const score = Math.max(d, 0) + (light(s.p, view) < 0.3 ? reach : 0) + s.depth * 1e-4;
      if (score < low) { low = score; best = s.p; }
    }
    return best;
  }
  const clash = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h, covered = (b, l) => l.some((o) => clash(b, o));
  // Names to write: the picked man first, then those with the most career runs above the rest, nearer ones favoured, none overlapping.
  // taken: boxes already in use, by the page's controls or the words along the axes. Only the picked man may be written over them.
  function labels(seen, view, w, h, most, taken = []) {
    const lit = seen.filter((s) => s.x > 4 && s.x < w - 4 && s.y > 12 && s.y < h - 12 && light(s.p, view) >= 0.6);
    const worth = (s) => (s.p === view.pick ? 1e9 : (Math.abs(s.p.total) * s.p.tests + 60 * Math.max(s.p.bat, s.p.bowl)) / (s.depth + 120));
    const out = [];
    for (const s of lit.sort((a, b) => worth(b) - worth(a))) {
      const wide = 14 + 6.8 * s.p.name.length, off = 5 + clamp(s.r, 0, 26), left = s.x + off + wide > w ? s.x - off - wide : s.x + off;
      const b = {p: s.p, x: left, y: s.y - 9, w: wide, h: 18};
      if (left < 0 || covered(b, out) || (s.p !== view.pick && covered(b, taken))) continue;
      out.push(b);
      if (out.length >= most) break;
    }
    return out;
  }

  // Words along the axes: what up, across and the middle mean, each on the nearest frame where there is room, and a year at the foot of
  // each decade's frame. Each has a box, clear of the others and of `taken`.
  function axes(g, cam, w, h, taken = []) {
    const see = eye(cam), {x, y} = g.box, out = [];
    const at = (p) => { const s = see(p); return {x: (s.x + 1) / 2 * w, y: (1 - s.y) / 2 * h, ok: s.depth > 20 && Math.abs(s.x) < 0.97 && Math.abs(s.y) < 0.97, depth: s.depth}; };
    const frames = [], box = (a, wide, up) => ({x: clamp(a.x + 5, 4, w - wide - 4), y: a.y - up, w: wide, h: 18});
    for (let d = Math.ceil(g.first / 10) * 10; d <= g.last; d += 10) {
      const foot = at([x[1], y[0], zOf(d)]);
      frames.push({d, depth: foot.depth});
      if (foot.ok) out.push({kind: 'year', text: `${d}`, ...foot, box: box(foot, 36, 2)});
    }
    out.sort((a, b) => a.depth - b.depth);
    frames.sort((a, b) => a.depth - b.depth);
    const words = [];
    for (const [text, X, Y, wide] of [['better batting', 0, y[1], 88], ['better bowling', x[1], 0, 90], ['average', 0, 0, 52]]) {
      for (const f of frames) {
        const a = at([X, Y, zOf(f.d)]), b = box(a, wide, 20);
        if (!a.ok || covered(b, taken) || covered(b, words.map((o) => o.box))) continue;
        words.push({kind: 'axis', text, ...a, box: b});
        break;
      }
    }
    for (const a of out) if (!covered(a.box, taken) && !covered(a.box, words.map((o) => o.box))) words.push(a);
    return words;
  }

  // ---------- finding and describing ----------
  // Search: whole names first, then surnames, then anything holding the words; more Tests first.
  function search(players, text, most = 8) {
    const q = fold(text);
    if (!q) return [];
    const words = q.split(' ');
    const rank = (p) => (p.key === q ? 0 : p.key.split(' ').pop().startsWith(q) ? 1 : p.key.startsWith(q) ? 2 : words.every((w) => p.key.split(' ').some((n) => n.startsWith(w))) ? 3 : p.key.includes(q) ? 4 : 9);
    return players.map((p) => [rank(p), p]).filter(([r]) => r < 9).sort((a, b) => a[0] - b[0] || b[1].tests - a[1].tests).slice(0, most).map(([, p]) => p);
  }
  const top = (list, by) => list.reduce((a, b) => (by(b) > by(a) ? b : a));
  const signed = (v) => (Math.abs(v) < 0.05 ? '0.0' : (v > 0 ? '+' : '−') + Math.abs(v).toFixed(1));
  const count = (n) => Math.round(n).toLocaleString('en-GB');
  // The named stops. Each man is found in the data, not written in, so a refresh can't leave a stop saying something untrue.
  function stops(g) {
    const P = g.players, bat = top(P, (p) => p.bat), next = top(P.filter((p) => p !== bat), (p) => p.bat), bowl = top(P, (p) => p.bowl);
    const both = top(P.filter((p) => p.tests >= 50), (p) => Math.min(p.bat, p.bowl)), long = top(P, (p) => p.last - p.first + p.tests / 1000), most = top(P, (p) => p.tests);
    return [
      {id: 'all', label: 'Everyone'},
      {id: 'bat', label: 'Top batting', p: bat, why: `The highest star of all. The next, ${next.name}, is ${(bat.bat - next.bat).toFixed(0)} runs a Test lower.`},
      {id: 'bowl', label: 'Top bowling', p: bowl, why: `The furthest out on the bowling side: ${bowl.bowl.toFixed(0)} runs a Test better than the rest of the match.`},
      {id: 'both', label: 'Both at once', p: both, why: 'Of everyone with 50 or more Tests, the one furthest above average at batting and bowling at once.'},
      {id: 'long', label: 'Longest career', p: long, why: `${long.last - long.first} years from first Test to last: the longest streak here.`},
      {id: 'most', label: 'Most Tests', p: most, why: `The biggest star: ${most.tests} Tests.`}
    ];
  }
  // One year of the journey: Tests begun, how many of these men were playing, and the brightest three among them.
  function yearNote(g, year) {
    const y = Math.floor(year), then = g.players.filter((p) => during(p, y)).sort((a, b) => b.total - a.total), tests = g.testsByYear[y] || 0;
    const war = (y >= 1915 && y <= 1919) || (y >= 1940 && y <= 1945);
    return {year: y, tests, playing: then.length, best: then.slice(0, 3), text: tests ? `${tests} ${tests === 1 ? 'Test' : 'Tests'}` : war ? 'No Tests: world war' : 'No Tests'};
  }
  const years = (p) => (p.first === p.last ? `${p.first}` : `${p.first}–${p.last}`);
  // The card's words and numbers.
  function facts(g, p) {
    const n = count(g.players.length), th = (k) => (k % 100 > 10 && k % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][k % 10] || 'th');
    const place = (k) => (k === 1 ? `best of ${n}` : `${count(k)}${th(k)} of ${n}`);
    return {
      name: p.name, line: `${p.teams.join(', ')} · ${years(p)} · ${p.tests} Tests`,
      bat: {value: signed(p.bat), place: place(p.batRank), career: p.inns ? `${count(p.runs)} runs${p.avg == null ? '' : ` at ${p.avg.toFixed(2)}`}${p.c100 ? `, ${p.c100} hundred${p.c100 === 1 ? '' : 's'}` : ''}` : 'Never batted'},
      bowl: p.balls_bowled ? {value: signed(p.bowl), place: place(p.bowlRank), career: `${count(p.wkts)} wicket${p.wkts === 1 ? '' : 's'}${p.wkts ? ` at ${p.bowl_avg.toFixed(2)}` : ''}${p.w5 ? `, ${p.w5} five-wicket haul${p.w5 === 1 ? '' : 's'}` : ''}`}
        : {value: '0.0', place: '', career: 'Never bowled'},
      total: signed(p.total), link: playerLink(p)
    };
  }
  // Player Lab (assets/player-link.js) knows the men of the ball-by-ball years, 2001 on; the others are in the All-Time table.
  const playerLink = (p) => (p.lab ? {href: `../tests/?${new URLSearchParams({player: p.lab, role: p.bat >= p.bowl ? 'bat' : 'bowl'})}#player`, text: 'Open player page'}
    : {href: '../tests/#alltime-tests', text: 'See the All-Time Tests table'});
  // The table: the same facts for reading. sort: name, first, tests, bat, bowl or total.
  function rows(g, {text = '', team = '', sort = 'total', dir = -1} = {}) {
    const q = fold(text), v = (p) => p[sort];
    return g.players.filter((p) => (!team || p.teams.includes(team)) && (!q || q.split(' ').every((w) => p.key.includes(w))))
      .sort((a, b) => dir * (sort === 'name' ? a.key.localeCompare(b.key) : v(a) - v(b)) || b.total - a.total || a.i - b.i);
  }
  // The next star in time order, for the keyboard, among those lit by team.
  function step(g, from, by, team) {
    const line = g.players.filter((p) => !team || p.teams.includes(team)).sort((a, b) => a.mid - b.mid || a.i - b.i), at = line.indexOf(from);
    return line[at < 0 ? (by > 0 ? 0 : line.length - 1) : (at + by + line.length) % line.length];
  }

  return {YEAR, FOV, COLOURS, colour, rgb, fold, clamp, zOf, yearOf, load, during, light, constellation, eye, overview, closeUp, atYear, flight, onScreen, hit, labels, axes, clash,
    search, stops, yearNote, years, facts, playerLink, rows, step, signed, count, gap};
});
