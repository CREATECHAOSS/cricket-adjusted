// Checks for assets/globe-core.js on the published data, and for assets/globe-scene.js with three.js but without a screen.
// Run by test_globe.py, or: node scripts/test_globe.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const C = require(path.join(root, 'assets', 'globe-core.js')), text = (f) => fs.readFileSync(path.join(root, f), 'utf8');
const data = JSON.parse(text('data/globe/globe.json')), land = JSON.parse(text('data/globe/land.json')), all = C.tally(data), sum = (l, f) => l.reduce((a, x) => a + f(x), 0);
const spot = (id) => data.grounds.findIndex((g) => g.id === id), near = (a, b, e = 1e-9) => assert(Math.abs(a - b) < e, `${a} is not ${b}`), len = (p) => Math.hypot(...p);
// As ES modules whatever Node's version makes of a .js file
const load = (f) => import('data:text/javascript;base64,' + Buffer.from(text(f)).toString('base64'));

const tests = {
  'positions go to the sphere and back'() {
    for (const g of data.grounds) { const [lat, lon] = C.latlon(C.xyz(g.lat, g.lon, 2.5)); near(lat, g.lat); near(lon, g.lon); }
    near(C.angle([0, 0], [0, 90]), Math.PI / 2);
    const lords = data.grounds[spot('lords')], oval = data.grounds[spot('oval')];
    near(C.angle([lords.lat, lords.lon], [oval.lat, oval.lon]) * 6371, 6.5, 0.6);
    assert.deepStrictEqual([C.wrap(190), C.wrap(-190), C.wrap(20)], [-170, 170, 20]);
  },
  'every ground stands on or beside land of its own country'() {
    const D = C.dots(land, land.fine), seen = new Set(D.country);
    assert(C.dots(land).lat.length > 10000 && D.lat.length === D.country.length && !seen.has(-1));
    for (const s of [seen, new Set(C.dots(land).country)]) land.countries.forEach((c, i) => assert(s.has(i), `${c} can never light up`));
    for (const g of data.grounds) {
      const c = land.countries.indexOf(g.country);
      assert(c >= 0, g.country);
      const km = 6371 * Math.min(...D.lat.map((y, k) => (D.country[k] === c ? C.angle([y, D.lon[k]], [g.lat, g.lon]) : 9)));
      assert(km < 45, `${g.id} is ${Math.round(km)} km from ${g.country}`);
    }
    for (const line of C.coast(land)) for (const [lat, lon] of line) assert(Math.abs(lat) <= 90 && Math.abs(lon) <= 180.1);
  },
  'ground totals add up in every year'() {
    assert.strictEqual(sum(all, (s) => s.tests), data.meta.placed);
    assert.strictEqual(sum(all, (s) => s.runs), sum(data.matches, (m) => m[7]));
    for (const s of all) { assert.strictEqual(s.host, s.won + s.lost + s.drawn + s.tied); assert(s.host <= s.tests); }
    for (const year of [1877, 1900, 1946, 1999]) {
      const t = C.tally(data, year), n = data.matches.filter((m) => +m[0].slice(0, 4) <= year).length;
      assert.strictEqual(sum(t, (s) => s.tests), n);
      assert(t.every((s, i) => s.tests <= all[i].tests));
    }
    assert.strictEqual(C.tally(data, 1877).filter((s) => s.tests).length, 1);
    data.grounds.forEach((g, i) => { assert.strictEqual(sum(C.decades(data, i), (d) => d.tests), all[i].tests); assert(sum(C.visitors(data, i), (v) => v.tests) >= all[i].tests); });
    near(100 * sum(all, (s) => s.runs) / sum(all, (s) => s.par), 100, 0.5);      // the average ground is 100
    assert.strictEqual(sum(Object.values(C.firsts(data)), (l) => l.length), data.grounds.length);
  },
  'grounds with few Tests never look like findings'() {
    for (const by of ['vs', 'avg', 'home']) {
      const tall = all.filter((s) => s.few).map((s) => C.pillar(by, s)), list = C.order(all, by);
      assert(tall.every((p) => p.few && p.height < 0.13 && p.width < 0.6));
      const thin = list.map((i) => all[i].few || (by === 'home' && all[i].host < C.FEW));
      assert(!thin.slice(0, thin.indexOf(true)).includes(true) && !thin.slice(thin.indexOf(true)).includes(false), by);
      assert.strictEqual(list.length, data.grounds.length);
    }
    for (const h of C.highlights(all)) assert(!all[h.i].few, h.say);
    assert.deepStrictEqual(C.highlights(C.tally(data, 1877)).map((h) => h.say), ['Most Tests']);
    for (const s of all) for (const by in C.METRICS) { const p = C.pillar(by, s); assert(p.height > 0 && p.height <= 1 && p.colour.every((x) => x >= 0 && x <= 1)); }
  },
  'the camera stays outside the globe and looks at the right place'() {
    for (const aspect of [0.5, 1, 1.8]) for (const lat of [-78, -43, 0, 51, 78]) for (let zoom = 0; zoom <= 1; zoom += 0.1) {
      const c = C.camera({lat, lon: 100, zoom}, aspect);
      near(len(c.pos), 1 + c.alt, 1e-9); assert(c.alt >= 0.0499 && [...c.pos, ...c.target, ...c.up].every(Number.isFinite));
      assert(C.seen(C.xyz(lat, 100), c.pos), 'the middle of the view is hidden');
    }
    const v = C.turn({lat: 0, lon: 179, zoom: 0}, -100, 0, 700, 1.5);
    assert(v.lon < 0 && v.lon > -180, 'dragging left goes east, over the date line');
    const f = C.flight({lat: 51, lon: 0, zoom: 0.6}, {lat: -37, lon: 145, zoom: 0.6});
    near(f.at(1).lat, -37); near(f.at(0).lat, 51, 1e-6); assert(f.at(0.5).zoom < 0.3, 'a long flight climbs first');
  },
  'tours start at home, end at the ground and stay above the sea'() {
    const legs = C.tours(data), flat = Object.values(legs).flat();
    assert.deepStrictEqual(legs[1877].map((a) => data.teams[a.team].name), ['England']);
    for (const a of flat) { const g = data.grounds[a.g]; assert.deepStrictEqual(a.to, [g.lat, g.lon]); }
    for (const a of legs[2019]) for (const p of C.arc(a.from, a.to, 20)) assert(len(p) > 1 && len(p) < 1.6);
    for (const p of C.arc([10, 20], [-10, -160], 20)) assert(p.every(Number.isFinite), 'exactly opposite places');
  },
  'search, picking and names on screen'() {
    data.count = all.map((s) => s.tests);
    const find = (q) => C.search(data, q).map((i) => data.grounds[i].id);
    assert.strictEqual(find('lords')[0], 'lords'); assert.strictEqual(find('Feroz')[0], 'delhi'); assert.strictEqual(find('dacca')[0], 'dhaka'); assert(find('durban').includes('lords-durban')); assert.deepStrictEqual(find('  '), []);
    const marks = [{i: 1, x0: 50, y0: 90, x1: 50, y1: 30}, {i: 2, x0: 70, y0: 90, x1: 70, y1: 80}];
    assert.strictEqual(C.pick(marks, 52, 40, 14), 1); assert.strictEqual(C.pick(marks, 68, 88, 14), 2); assert.strictEqual(C.pick(marks, 200, 40, 14), null);
    const boxes = C.labels(marks.concat({i: 3, x0: 300, y0: 90, x1: 300, y1: 60}), (i) => i, () => 60, 5, [400, 200]);
    assert.deepStrictEqual(boxes.map((b) => b.i), [3, 2, 1].filter((i) => boxes.some((b) => b.i === i))); assert(boxes.length >= 2);
  },
  'the shaders’ inputs and outputs match'() {
    const s = text('assets/globe-scene.js'), part = (n) => s.match(new RegExp(`const ${n} = \`([^]*?)\`;`))[1].replace('${head}', s.match(/const head = '([^']*)'/)[1]);
    const names = (t, kind) => [...t.matchAll(new RegExp(`${kind} (\\w+) ([^;]+);`, 'g'))].flatMap((m) => m[2].split(',').map((n) => `${m[1]} ${n.trim()}`)).sort();
    for (const [v, f] of [['LAND_VERT', 'LAND_FRAG'], ['ARC_VERT', 'ARC_FRAG'], ...['SEA', 'AIR', 'CORE', 'HALO', 'FOOT', 'RING'].map((n) => ['SOLID_VERT', `${n}_FRAG`])]) {
      assert.deepStrictEqual(names(part(f), 'varying'), names(part(v), 'varying'), f);
      for (const t of [part(v), part(f)]) for (const [a, b] of ['()', '{}', '[]']) assert.strictEqual(t.split(a).length, t.split(b).length);
    }
  },
  async 'the scene draws only when something moves'() {
    const THREE = await load('assets/vendor/three.min.js'), {createScene} = await load('assets/globe-scene.js');
    const make = (still) => {
      const q = [], seen = {draws: 0};
      const renderer = {setClearColor() {}, setPixelRatio(r) { seen.ratio = r; }, setSize() {}, render(s, c) { seen.draws++; seen.scene = s; seen.lens = c; s.updateMatrixWorld(); }};
      const s = createScene({THREE, core: C, data, land, still, renderer, raf: (f) => q.push(f)});
      let t = 1000;
      const run = (most = 900) => { let n = 0; while (q.length && n < most) { q.shift()(t += 16); n++; } return n; };
      s.resize(1000, 600, 3);
      s.show(all.map((x) => C.pillar('vs', x)), land.countries.map(() => true));
      return {s, q, seen, run};
    };
    const {s, q, seen, run} = make(false);
    assert(run() < 900 && q.length === 0, 'it never came to rest');
    assert.strictEqual(seen.ratio, 2);
    const uses = {};
    seen.scene.traverse((o) => { if (o.geometry) for (const k in o.geometry.attributes) { uses[k] = 1; assert(o.geometry.attributes[k].array.every(Number.isFinite), k); } });
    s.setArcs(C.tours(data)[2019].map((a) => ({from: a.from, to: a.to, colour: [1, 1, 1], strength: 1, fresh: true}))); s.pulse(3); s.choose(3);
    assert(run() > 10 && !q.length);
    seen.scene.traverse((o) => { if (o.geometry) for (const k in o.geometry.attributes) { uses[k] = 1; assert(o.geometry.attributes[k].array.every(Number.isFinite), k); } });
    for (const m of text('assets/globe-scene.js').matchAll(/attribute \w+ ([^;`]+);/g)) for (const k of m[1].split(',')) assert(uses[k.trim()], `no geometry has ${k}`);
    const g = data.grounds[spot('galle')];
    s.fly({lat: g.lat, lon: g.lon, zoom: 0}); run();
    const at = (id) => s.marks().find((m) => m.i === spot(id));
    near(at('galle').x0, 500, 1); near(at('galle').y0, 300, 1);
    assert(at('perth').x0 > 600 && at('perth').y0 > 380, 'Perth is below and to the right of Galle'); assert(at('karachi').x0 < 470 && at('karachi').y0 < 260); assert(!at('sabina'), 'Kingston is on the far side');
    s.fly({lat: 51.5, lon: -0.1, zoom: 1}); run();
    assert(Math.hypot(at('lords').x0 - at('oval').x0, at('lords').y0 - at('oval').y0) > 6, 'Lord’s and The Oval come apart up close');
    s.drift(7); assert.strictEqual(run(30), 30); s.run(false); q.length && run(1); assert.strictEqual(q.length, 0, 'a hidden page stops'); s.drift(0); s.run(true); run(); assert.strictEqual(q.length, 0);
    const slow = make(true);
    slow.s.fly({lat: -37, lon: 145, zoom: 0.5}); slow.s.throw(900, 0); slow.s.drift(7); slow.s.pulse(1);
    assert(slow.run() <= 3, 'reduced motion jumps instead of moving'); near(slow.s.view().lat, -37);
  },
};
(async () => {
  let bad = 0;
  for (const [name, f] of Object.entries(tests)) try { await f(); } catch (e) { bad++; console.error(`FAILED ${name}\n${e.stack}`); }
  console.log(`${Object.keys(tests).length - bad} of ${Object.keys(tests).length} passed`);
  process.exitCode = bad ? 1 : 0;
})();
