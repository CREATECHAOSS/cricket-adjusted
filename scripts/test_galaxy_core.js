// node scripts/test_galaxy_core.js   (also run by test_galaxy.py)
'use strict';
const assert = require('assert'), path = require('path'), {pathToFileURL} = require('url');
const root = path.join(__dirname, '..'), C = require(path.join(root, 'assets', 'galaxy-core.js'));
const g = C.load(require(path.join(root, 'data', 'galaxy', 'players.json')));
const near = (a, b, tol = 1e-6) => assert(Math.abs(a - b) <= tol, `${a} is not ${b}`);
const man = (name) => { const p = g.players.filter((q) => q.name === name).sort((a, b) => b.tests - a.tests)[0]; assert(p, `${name} is missing`); return p; };
const tests = {
  'a star sits at his figures and the middle of his career'() {
    const p = man('Donald Bradman');
    assert.deepStrictEqual([p.first, p.last, p.tests, p.team], [1928, 1948, 52, 'Australia']);
    assert.deepStrictEqual(p.pos.slice(0, 2), [p.bowl, p.bat]); near(C.yearOf(p.pos[2]), 1938.5);
    for (const q of g.players) {
      near(q.bat + q.bowl, q.total, 0.02);
      assert(q.pos.every(Number.isFinite) && q.tests >= g.meta.min_tests && q.first <= q.last && q.teams.length, q.name);
      ['x', 'y', 'z'].forEach((k, i) => assert(q.pos[i] >= g.box[k][0] && q.pos[i] <= g.box[k][1], `${q.name} is outside the box`));
    }
    assert(C.zOf(2000) < C.zOf(1900), 'later years are further away');
  },
  'area goes with Tests played'() { const [a, b] = [man('Donald Bradman'), man('Sachin Tendulkar')]; near((b.size / a.size) ** 2, b.tests / a.tests); },
  'Bradman is alone'() {
    const don = man('Donald Bradman'), bats = g.players.map((p) => p.bat).sort((a, b) => b - a), pairs = bats.slice(1).map((v, i) => bats[i] - v);
    assert.strictEqual(don.bat, bats[0]); assert(pairs[0] > 4 * Math.max(...pairs.slice(1, 1000)), 'his lead dwarfs any other gap above the crowd');
    assert(Math.min(...g.players.filter((q) => q !== don).map((q) => C.gap(don, q))) > 40);
  },
  'every link name is its own, and namesakes keep theirs'() {
    assert.strictEqual(g.slugs.size, g.players.length);
    for (const p of g.players) { assert(/^[a-z0-9-]+$/.test(p.slug), p.slug); assert.strictEqual(g.slugs.get(p.slug), p); }
    assert.strictEqual(g.slugs.get('imran-khan').first, 1971); assert.strictEqual(g.slugs.get('imran-khan-2014').first, 2014);
  },
  'the overview shows every star, on any screen'() {
    for (const aspect of [0.45, 0.6, 1, 1.6, 2.4]) {
      const seen = C.onScreen(g.players, {...C.overview(g, aspect), aspect}, 1000 * aspect, 1000);
      assert.strictEqual(seen.length, g.players.length, `aspect ${aspect}`);
      const x = seen.map((s) => s.x / 1000 / aspect), y = seen.map((s) => s.y / 1000);
      assert(Math.min(...x, ...y) > 0.02 && Math.max(...x, ...y) < 0.98, `aspect ${aspect}`);
      assert(Math.max(...x) - Math.min(...x) > 0.75 || Math.max(...y) - Math.min(...y) > 0.55, `aspect ${aspect} leaves the screen empty`);
      if (aspect > 1) assert(seen.find((s) => s.p === man('George Lohmann')).x < seen.find((s) => s.p === man('Joe Root')).x, 'time runs left to right');
    }
  },
  'a close-up has its man in the middle'() {
    for (const p of g.players) { const s = C.eye({...C.closeUp(g, p), aspect: 1.5})(p.pos); near(s.x, 0, 1e-9); near(s.y, 0, 1e-9); assert(s.depth >= 59.9 && s.depth <= 190.1); }
    assert(C.eye({...C.closeUp(g, man('Donald Bradman')), aspect: 1, shift: 0.2})(man('Donald Bradman').pos).y > 0.39, 'lifted above the card');
  },
  'on the journey the men of that year are in front'() {
    for (const aspect of [0.5, 1.7]) for (const year of [1890, 1935, 1980, 2020]) {
      const then = g.players.filter((p) => p.first <= year && p.last >= year && Math.abs(p.mid - year) < 8);
      const seen = C.onScreen(then, {...C.atYear(year, aspect), aspect}, 1000 * aspect, 1000).filter((s) => s.x > 0 && s.x < 1000 * aspect && s.y > 0 && s.y < 1000);
      assert(seen.length > 0.9 * then.length, `${year}: ${seen.length} of ${then.length}`);
    }
  },
  'a flight starts and ends where it says, without a jump'() {
    const a = C.overview(g, 1.6), b = C.closeUp(g, man('Shane Warne')), f = C.flight(a, b);
    assert.deepStrictEqual(f.at(0), {pos: a.pos, target: a.target});
    f.at(1).pos.forEach((v, i) => near(v, b.pos[i], 1e-6)); f.at(1).target.forEach((v, i) => near(v, b.target[i], 1e-6));
    const d = Math.hypot(...a.pos.map((v, i) => v - b.pos[i]));
    for (let t = 0; t < 1; t += 0.01) { const p = f.at(t).pos, q = f.at(t + 0.01).pos; assert(Math.hypot(...p.map((v, i) => v - q[i])) < d * 0.03); }
    assert(f.ms >= 900 && f.ms <= 3400);
  },
  'light: a year, a team, a man'() {
    const don = man('Donald Bradman'), hutton = man('Leonard Hutton'), root = man('Joe Root');
    assert.strictEqual(C.light(don, {}), 1);
    assert(C.light(don, {year: 1935}) > 1 && C.light(root, {year: 1935}) < 0.2);
    assert(C.light(don, {year: 1948.9}) > 1, 'lit to the end of his last year');
    assert(C.light(don, {team: 'Australia'}) > 1 && C.light(don, {team: 'England'}) < 0.1);
    const v = {pick: don}; assert(C.light(don, v) > 1.5 && C.light(hutton, v) > 0.8 && C.light(root, v) < 0.3);
  },
  'a constellation is the best man of each decade, in order'() {
    for (const t of g.teams) {
      const line = C.constellation(g.players, t.name), decade = (p) => Math.floor(p.mid / 10);
      assert(line.length && line.length <= 16); line.slice(1).forEach((p, i) => assert(decade(p) > decade(line[i])));
      for (const p of line) assert(!g.players.some((q) => q.teams.includes(t.name) && decade(q) === decade(p) && q.total > p.total));
    }
  },
  'a click finds the star under it, a lit one first'() {
    const cam = {...C.overview(g, 1.6), aspect: 1.6}, seen = C.onScreen(g.players, cam, 1600, 1000), at = seen.find((s) => s.p.name === 'Donald Bradman');
    assert.strictEqual(C.hit(seen, at.x + 3, at.y - 3, 12, {}), at.p); assert.strictEqual(C.hit(seen, 3, 3, 12, {}), null);
    const two = [{p: man('Joe Root'), x: 50, y: 50, depth: 10, r: 4}, {p: man('Donald Bradman'), x: 56, y: 50, depth: 90, r: 4}];
    assert.strictEqual(C.hit(two, 50, 50, 12, {}).name, 'Joe Root'); assert.strictEqual(C.hit(two, 50, 50, 12, {year: 1935}).name, 'Donald Bradman');
  },
  'names never overlap, and the picked man is always named'() {
    for (const [w, h] of [[1400, 800], [390, 640]]) {
      const cam = {...C.overview(g, w / h), aspect: w / h}, seen = C.onScreen(g.players, cam, w, h), pick = man('Ian Botham'), out = C.labels(seen, {pick}, w, h, 18);
      assert.strictEqual(out[0].p, pick); assert(out.length > 5);
      out.forEach((a, i) => { assert(a.x >= 0 && a.x + a.w <= w + 1, a.p.name); out.slice(0, i).forEach((b) => assert(a.x >= b.x + b.w || b.x >= a.x + a.w || a.y >= b.y + b.h || b.y >= a.y + a.h)); });
    }
  },
  'nothing is written behind the controls, or across the words along the axes'() {
    for (const [w, h, taken] of [[1280, 730, [{x: 30, y: 15, w: 390, h: 340}, {x: 30, y: 550, w: 1220, h: 180}, {x: 1200, y: 440, w: 60, h: 95}]], [390, 630, [{x: 8, y: 8, w: 374, h: 145}, {x: 8, y: 480, w: 374, h: 150}, {x: 330, y: 360, w: 56, h: 100}]]]) {
      const cam = {...C.overview(g, w / h), aspect: w / h}, seen = C.onScreen(g.players, cam, w, h), pick = man('Donald Bradman');
      const words = C.axes(g, cam, w, h, taken), boxes = words.map((a) => a.box), held = taken.concat(words.filter((a) => a.kind === 'axis').map((a) => a.box)), out = C.labels(seen, {pick}, w, h, 18, held);
      boxes.forEach((a, i) => assert(!taken.some((b) => C.clash(a, b)) && !boxes.slice(0, i).some((b) => C.clash(a, b)), words[i].text));
      assert(out[0].p === pick && out.length > 5 && out.slice(1).every((l) => !held.some((b) => C.clash(l, b))));
      for (const t of ['better batting', 'better bowling', 'average']) assert(words.some((a) => a.text === t), `${t} at ${w} wide`);
    }
  },
  'the axes are named in every main view'() {
    for (const [w, h] of [[1400, 800], [390, 640]]) for (const cam of [C.overview(g, w / h), C.atYear(1935, w / h)]) {
      const text = C.axes(g, {...cam, aspect: w / h}, w, h).map((a) => a.text);
      for (const t of ['better batting', 'better bowling', 'average']) assert(text.includes(t), `${t} at ${w} wide`);
      assert(text.some((t) => /^(18|19|20)\d0$/.test(t)));
    }
  },
  'search: surname, first name, part of a name'() {
    const first = (q) => C.search(g.players, q)[0]?.name;
    assert.strictEqual(first('bradman'), 'Donald Bradman'); assert.strictEqual(first('Shane Warne'), 'Shane Warne'); assert.strictEqual(first('sach ten'), 'Sachin Tendulkar');
    assert.strictEqual(first('imran khan'), 'Imran Khan'); assert.strictEqual(C.search(g.players, 'imran khan')[0].first, 1971);
    assert.deepStrictEqual(C.search(g.players, '  '), []); assert.deepStrictEqual(C.search(g.players, 'zzzz'), []); assert(C.search(g.players, 'a').length <= 8);
  },
  'the stops are what their labels say'() {
    const s = Object.fromEntries(C.stops(g).map((x) => [x.id, x]));
    assert.strictEqual(s.bat.p.name, 'Donald Bradman'); assert(s.bat.why.includes('George Headley'));
    assert(g.players.every((p) => p.bat <= s.bat.p.bat && p.bowl <= s.bowl.p.bowl && p.tests <= s.most.p.tests && p.last - p.first <= s.long.p.last - s.long.p.first));
    assert(s.both.p.bat > 0 && s.both.p.bowl > 0 && s.both.p.tests >= 50);
    assert(s.most.why.includes(String(s.most.p.tests)));
  },
  'a year of the journey'() {
    const y = C.yearNote(g, 1948.7); assert.strictEqual(y.year, 1948); assert(y.tests > 0 && y.best[0].name === 'Donald Bradman' && y.playing > 50);
    assert.strictEqual(C.yearNote(g, 1942).text, 'No Tests: world war');
    let total = 0; for (let k = g.first; k <= g.last; k++) total += C.yearNote(g, k).tests;
    assert.strictEqual(total, g.meta.tests);
  },
  'the card and its link'() {
    const don = C.facts(g, man('Donald Bradman')), root = C.facts(g, man('Joe Root')), boult = C.facts(g, man('Shane Warne'));
    assert.strictEqual(don.line, 'Australia · 1928–1948 · 52 Tests'); assert.strictEqual(don.bat.career, '6,996 runs at 99.94, 29 hundreds'); assert(don.bat.place.startsWith('best of'));
    assert.strictEqual(don.link.href, '../tests/#alltime-tests'); assert.strictEqual(root.link.href, '../tests/?player=JE+Root&role=bat#player');
    assert(boult.bowl.career.startsWith('708 wickets at 25.42')); assert.strictEqual(C.facts(g, g.players.find((p) => !p.balls_bowled)).bowl.career, 'Never bowled');
    for (const p of g.players) assert(!/NaN|undefined|null/.test(JSON.stringify(C.facts(g, p)).replace(/:null/g, '')), p.name);
  },
  'the table sorts and filters'() {
    assert.strictEqual(C.rows(g, {sort: 'bat'})[0].name, 'Donald Bradman'); assert.strictEqual(C.rows(g).length, g.players.length);
    const wi = C.rows(g, {team: 'West Indies', sort: 'first', dir: 1}); assert(wi.every((p) => p.teams.includes('West Indies'))); assert(wi[0].first <= wi[wi.length - 1].first);
    assert.deepStrictEqual(C.rows(g, {text: 'bradman'}).map((p) => p.name), ['Donald Bradman']);
  },
  'stepping goes through every star and round again'() {
    let p = C.step(g, null, 1); const start = p, met = new Set();
    do { met.add(p); p = C.step(g, p, 1); } while (p !== start);
    assert.strictEqual(met.size, g.players.length); assert.strictEqual(C.step(g, C.step(g, start, 1), -1), start);
    assert(C.step(g, null, -1, 'India').teams.includes('India'));
  },
  'every team has a colour of its own'() { const c = g.teams.map((t) => t.colour); assert.strictEqual(new Set(c).size, c.length); assert(g.teams.every((t) => C.COLOURS[t.name]), 'a team without a colour'); }
};

(async () => {
  let failed = 0;
  // The names and clicks are placed by C.eye(), the stars by three's camera: they have to agree.
  const three = await import(pathToFileURL(path.join(root, 'assets', 'vendor', 'three.min.js')).href).catch(() => null);
  if (three) tests['the page and three.js see the same picture'] = () => {
    for (const shift of [0, 0.2]) {
      const cam = {...C.closeUp(g, man('Keith Miller')), aspect: 1.5, shift}, camera = new three.PerspectiveCamera(C.FOV, 1.5, 1, 8000);
      camera.position.fromArray(cam.pos); camera.lookAt(...cam.target); if (shift) camera.setViewOffset(1500, 1000, 0, 1000 * shift, 1500, 1000);
      camera.updateProjectionMatrix(); camera.updateMatrixWorld();
      const see = C.eye(cam);
      for (const p of g.players.slice(0, 300)) { const a = see(p.pos), b = new three.Vector3(...p.pos).project(camera); if (a.depth > 2) { near(a.x, b.x, 1e-3 * (1 + Math.abs(b.x))); near(a.y, b.y, 1e-3 * (1 + Math.abs(b.y))); } }
    }
  };
  for (const [name, run] of Object.entries(tests)) { try { run(); console.log('ok   ' + name); } catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + (e.stack || e)); } }
  console.log(`${Object.keys(tests).length - failed} of ${Object.keys(tests).length} passed`);
  process.exitCode = failed ? 1 : 0;
})();
