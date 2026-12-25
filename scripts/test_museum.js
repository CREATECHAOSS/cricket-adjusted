// Checks for the 3D museum on the published data: the floor plan and the walking (museum-core.js), the shapes and their light (museum-build.js),
// and the drawing (museum-scene.js) with three.js but without a screen. Run by test_museum.py, or: node scripts/test_museum.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const C = require(path.join(root, 'assets', 'museum-core.js')), text = (f) => fs.readFileSync(path.join(root, f), 'utf8');
const museum = JSON.parse(text('data/museum/museum.json')), walls = JSON.parse(text('data/museum/walls.json')), p = C.plan(museum), SHAPES = [0.5, 1, 1.6, 2.2];
// As ES modules whatever Node's version makes of a .js file
const load = (f) => import('data:text/javascript;base64,' + Buffer.from(text(f)).toString('base64')), sum = (l) => l.reduce((a, b) => a + b, 0);
const good = (v) => ['x', 'y', 'z', 'yaw', 'pitch'].every((k) => Number.isFinite(v[k]));
const lists = (s) => (s.kind === 'room' ? {stars: C.starsOf(s, walls.rooms[s.n].players), studs: C.studsOf(s, walls.rooms[s.n].tests), kinds: walls.rooms[s.n].tests.map((t) => t[3])} : null);
const more = {next: '2027–2051', since: 1877, seal: {tests: museum.meta.tests, players: museum.meta.players}};
let maker;
// The rooms modelled in Blender: assets/museum/ROOM.json, made by blender/museum_models.py and museum_pack.py
const folder = path.join(root, 'assets', 'museum'), made = fs.existsSync(folder) ? fs.readdirSync(folder).filter((f) => f.endsWith('.json') && f !== 'shared.json').map((f) => f.slice(0, -5)) : [], shared = made.length ? JSON.parse(text('assets/museum/shared.json')) : {}, baked = (id) => JSON.parse(text(`assets/museum/${id}.json`));
const away = (g) => {                                      // how many triangles face the wrong way
  let wrong = 0; const n = g.position.length / 3;
  for (let i = 0; i < g.index.length; i += 3) {
    const q = [0, 1, 2].map((j) => g.index[i + j]); assert(q.every((j) => j < n));
    const [A, D, E] = q.map((j) => [g.position[3 * j], g.position[3 * j + 1], g.position[3 * j + 2]]), u = D.map((x, j) => x - A[j]), v = E.map((x, j) => x - A[j]), N = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = Math.hypot(...N);
    if (l > 1e-7 && sum(N.map((x, j) => x / l * (g.normal[3 * q[0] + j] + g.normal[3 * q[1] + j] + g.normal[3 * q[2] + j]))) < -30) wrong++;
  }
  return wrong;
};

const tests = {
  'the rooms follow each other without a break'() {
    assert.strictEqual(p.rooms.length, museum.rooms.length); assert.strictEqual(p.spaces.filter((s) => s.kind === 'dark').length, museum.gaps.length);
    p.spaces.forEach((s, i) => { assert(s.z0 > s.z1); if (i) assert(Math.abs(p.spaces[i - 1].z1 - C.DOOR.deep - s.z0) < 1e-9 || i === 1); assert.strictEqual(C.at(p, (s.z0 + s.z1) / 2), s); });
    assert.strictEqual(new Set(p.exhibits.map((e) => e.id)).size, p.exhibits.length);
    for (const r of p.rooms) assert.deepStrictEqual(r.exhibits.map((e) => e.kind).sort(), [...C.ORDER].sort(), `${r.id} has every exhibit`);
    assert.strictEqual(p.hall.exhibits.length, museum.hall.records.length);
  },
  'there is a clear place to see everything from'() {
    for (const shape of SHAPES) {
      for (const s of p.spaces) { const v = C.entry(p, s, shape); assert(good(v)); assert(C.open(p, v.x, v.z), `${s.id} entrance`); }
      for (const e of p.exhibits) { const v = C.viewOf(p, e, shape); assert(good(v) && C.open(p, v.x, v.z), `${e.id} at ${shape}`); assert.strictEqual(C.at(p, v.z), e.room, e.id); }
    }
  },
  'things do not stand in each other'() {
    for (const s of p.spaces) for (const a of s.exhibits) for (const b of s.exhibits) if (a !== b && a.foot && b.foot) assert(Math.hypot(a.x - b.x, a.z - b.z) > a.foot + b.foot + 0.7, `${a.id} and ${b.id}`);
  },
  'every walk keeps out of the walls and the exhibits'() {
    const stops = C.tour(p); assert(stops.length > p.spaces.length + 40);
    for (const shape of [0.55, 1.7]) {
      const views = stops.map((s) => (s.e ? C.viewOf(p, s.e, shape) : C.entry(p, s.space, shape)));
      for (let i = 1; i < views.length; i++) {
        const w = C.walk(p, views[i - 1], views[i]); assert(!w.far && w.ms <= 6500, `the tour glides to ${i}`);
        for (let t = 0; t <= 1; t += 0.02) {
          const v = w.at(t), s = C.at(p, v.z); assert(good(v));
          if (s.kind === 'room' || s.kind === 'dark') assert(Math.abs(v.x) < s.w / 2 - 0.2, `through a wall of ${s.id}`);
          for (const e of s.exhibits) if (e.foot) assert(Math.hypot(e.x - v.x, e.z - v.z) > e.foot - 0.05, `through ${e.id} on the way to ${stops[i].e ? stops[i].e.id : stops[i].space.id}`);
        }
        const end = w.at(1); assert(Math.hypot(end.x - views[i].x, end.z - views[i].z) < 1e-9);
      }
    }
  },
  'a wall stops you and a doorway does not'() {
    { const r = p.rooms[0], rope = C.PROPS[r.id][0], x = rope[0], z = r.z0 - rope[1] + rope[2]; let v = {x, z: z + 2}; for (let i = 0; i < 100; i++) v = C.step(p, v, {x, z: v.z - 0.1}); assert(v.z > z && v.z < z + 1, "the ropes stop you too"); }
    const r = p.rooms[1], a = {x: 0, z: r.z0 - 7}; let v = a;
    for (let i = 0; i < 200; i++) v = C.step(p, v, {x: v.x - 0.2, z: v.z}); assert(v.x > -r.w / 2 && v.x < -r.w / 2 + 1);
    v = C.entry(p, p.spaces[0]); for (let i = 0; i < 4000; i++) v = C.step(p, v, {x: 0, z: v.z - 0.1}); assert.strictEqual(C.at(p, v.z), p.hall, 'straight on is the whole way through');
  },
  'a tap hits what is there'() {
    for (const e of p.exhibits) { if (e.kind === 'floor') continue; const v = C.viewOf(p, e, 1.6), hit = C.pick(p, C.ray(v, 0, 0, 1.6), {}); assert(hit && hit.kind === 'exhibit' && hit.e === e, `${e.id}: ${hit && (hit.e ? hit.e.id : hit.kind)}`); }
    for (const r of p.rooms) {
      const v = C.entry(p, r, 1.6), on = C.pick(p, C.ray({...v, pitch: 0}, 0, 0, 1.6), {}); assert(on.kind === 'go' && on.space === p.spaces[p.spaces.indexOf(r) + 1]);
      const down = C.pick(p, C.ray({...v, pitch: -0.9}, 0, 0, 1.6), {}); assert.strictEqual(down.kind, 'floor');
      const marks = {[r.id]: {star: lists(r).stars, stud: lists(r).studs}};
      for (const [kind, i] of [['star', 0], ['star', walls.rooms[r.n].players.length - 1], ['stud', 0]]) {
        const m = marks[r.id][kind][i], from = {x: m.x + (m.x < 0 ? 2 : -2), y: C.EYE, z: m.z}, dir = [m.x - from.x, m.y - from.y, 0], l = Math.hypot(...dir), hit = C.pick(p, {o: [from.x, from.y, from.z], d: dir.map((q) => q / l)}, marks);
        assert(hit && (hit.kind === 'exhibit' || (hit.kind === kind && Math.hypot(hit.mark.y - m.y, hit.mark.z - m.z) < 0.25)), `${r.id} ${kind} ${i}`);
      }
    }
  },
  'a star for each player and a stud for each Test, all on the wall and in their own year'() {
    assert.strictEqual(sum(walls.rooms.map((r) => r.players.length)), museum.meta.players); assert.strictEqual(sum(walls.rooms.map((r) => r.tests.length)), museum.meta.tests);
    for (const r of p.rooms) {
      const l = lists(r); assert.strictEqual(l.stars.length, r.data.debuts); assert.strictEqual(l.studs.length, r.data.tests);
      for (const m of [...l.stars, ...l.studs]) assert(m.z < r.z0 - 0.2 && m.z > r.z1 + 0.2 && m.y > 1.3 && m.y < r.h - 0.3, `${r.id} ${m.i}`);
      l.stars.forEach((m) => assert(Math.abs(m.z - C.yearZ(r, walls.rooms[r.n].players[m.i][1])) <= 0.5));
      assert(l.stars.filter((m) => m.gap < 0).length < 0.08 * l.stars.length, 'too many stars on top of each other');
    }
  },
  'links, the plan and the tour'() {
    assert.strictEqual(C.find(p, '1877-bat').e.kind, 'bat'); assert.strictEqual(C.find(p, 'hall').space, p.hall); assert.strictEqual(C.find(p, 'nothing'), null);
    for (const wide of [300, 1000]) { const s = C.strip(p, wide), end = s[s.length - 1]; assert(Math.abs(end.x + end.w - wide) < 1e-6); for (const o of s) assert(o.w > 8 && o.h > 0 && o.h <= 1); assert.strictEqual(C.spot(s, 10), 0); let was = -1; for (let z = 0; z > p.hall.z1; z -= 0.5) { const x = C.spot(s, z); assert(x >= was - 1e-6 && x <= wide + 1e-6); was = x; } }
  },
  async 'every space is built whole, facing the right way, and lit'() {
    maker = maker || await load('assets/museum-build.js');
    for (const s of p.spaces) {
      const b = maker.build(C, s, lists(s), more);
      for (const k of ['solid', 'wall', 'glass']) {
        const g = b[k], n = g.position.length / 3; let wrong = 0;
        for (const a of [g.position, g.normal, g.color, g.uv, g.shine]) for (let i = 0; i < a.length; i++) if (!Number.isFinite(a[i])) assert.fail(`${s.id} ${k}`);
        for (let i = 0; i < g.index.length; i += 3) {
          const q = [0, 1, 2].map((j) => g.index[i + j]); assert(q.every((j) => j < n));
          const [A, D, E] = q.map((j) => [g.position[3 * j], g.position[3 * j + 1], g.position[3 * j + 2]]), u = D.map((x, j) => x - A[j]), v = E.map((x, j) => x - A[j]), N = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
          if (sum(N.map((x, j) => x * (g.normal[3 * q[0] + j] + g.normal[3 * q[1] + j] + g.normal[3 * q[2] + j]))) < -1e-12) wrong++;
        }
        assert(wrong <= g.index.length / 3 * 0.005, `${s.id} ${k}: ${wrong} triangles face away`);
      }
      const l = b.light.data; let most = 0; for (let i = 0; i < l.length; i++) most = Math.max(most, i % 4 < 3 ? l[i] : 0); assert(most > 40, `${s.id} floor is dark`);
      assert(b.solid.index.length / 3 < 200000, `${s.id} is heavy`);
      for (const t of b.texts) assert([...t.p, ...t.u, ...t.v].every(Number.isFinite), `${s.id} ${t.id}`);
      if (s.kind === 'room') for (const e of s.exhibits) if (e.foot || e.kind === 'balls') assert(b.texts.some((t) => t.style === 'ticket' && t.id.includes(e.kind)), `${e.id} has no ticket`);
    }
  },
  async 'any room can draw whichever exhibit of its own the data gives it'() {
    maker = maker || await load('assets/museum-build.js');
    const kinds = [...new Set(museum.rooms.map((r) => r.exhibits.find((e) => e.id === 'own').v.what).concat('trunks'))];
    for (const what of kinds) for (const value of what === 'candle' ? [40, 400] : [0.4, 3, 27.6, 60]) {
      const fake = JSON.parse(JSON.stringify(museum)), own = fake.rooms[2].exhibits.find((e) => e.id === 'own'); own.v = {...own.v, what, value};
      const q = C.plan(fake), b = maker.build(C, q.rooms[2], lists(q.rooms[2]), more); assert(b.solid.position.every(Number.isFinite), `${what} ${value}`); for (const s of SHAPES) assert(good(C.viewOf(q, q.rooms[2].exhibits.find((e) => e.kind === 'own'), s)));
    }
  },
  async 'the rooms from Blender fit the plan, and their light fits them'() {
    maker = maker || await load('assets/museum-build.js'); assert(made.length, 'no rooms in assets/museum');
    for (const id of made) {
      const s = p.spaces.find((x) => x.id === id), d = baked(id), m = maker.unpack(d, shared, s.z0), again = `${id}: run blender/museum_models.py again`; assert(s, id);
      assert(Math.abs(d.plan.w - s.w) < 1e-9 && Math.abs(d.plan.h - s.h) < 1e-9 && Math.abs(d.plan.long - (s.z0 - s.z1)) < 1e-9, again); assert.deepStrictEqual(d.plan.door, C.DOOR, again);
      for (const [k, [x, at]] of Object.entries(d.plan.places)) { const e = s.exhibits.find((q) => q.kind === k); assert(Math.abs(e.x - x) < 1e-9 && Math.abs(s.z0 - at - e.z) < 1e-9, `${k} has moved. ${again}`); }
      if (m.glow) { const g = m.glow, sky = []; for (let i = 0; i < g.index.length; i += 3) { const [A, B, D] = [0, 1, 2].map((j) => g.index[i + j] * 3); if ([A, B, D].every((q) => g.position[q + 1] > s.h + 3)) sky.push((g.position[B + 2] - g.position[A + 2]) * (g.position[D] - g.position[A]) - (g.position[B] - g.position[A]) * (g.position[D + 2] - g.position[A + 2])); } if (id !== '2021') assert(sky.every((y) => y < 0), `${id}: the sky faces away`); }
      const n = m.solid.index.length / 3; assert(n > 5000 && n < 150000, `${id}: ${n} triangles`); assert(away(m.solid) < n * 0.005, `${id}: ${away(m.solid)} of ${n} face away`);
      for (const a of [m.solid.position, m.solid.color, m.probe.v]) assert(a.every(Number.isFinite), id);
      const P = m.solid.position; for (let i = 0; i < P.length; i += 3) assert(Math.abs(P[i]) < s.w / 2 + 25 && P[i + 1] > -0.6 && P[i + 1] < s.h + 25 && P[i + 2] < s.z0 + 25 && P[i + 2] > s.z1 - 25, `${id}: something stands far outside`);
      const low = C.DOOR.h + 0.67, high = C.DOOR.h + 0.57 + Math.min(1.75, s.h - C.DOOR.h - 0.92); for (let i = 0; i < P.length; i += 3) assert(!(Math.abs(P[i]) < 2.65 && P[i + 1] > low && P[i + 1] < high && P[i + 2] > s.z1 + 0.24 && P[i + 2] < s.z1 + 1.5), `${id}: something hides the scoreboard`);
      assert(m.flats.some((f) => f.role === 'floor') && m.flats.filter((f) => f.role === 'wall').length >= 2, id); for (const f of m.flats) { assert(away(f) === 0, `${id} ${f.role} faces away`); assert(f.spot.every((x) => x >= 0 && x <= 1), id); }
      let dark = 0; for (let i = 0; i < P.length; i += 3) if (Math.max(m.solid.color[i], m.solid.color[i + 1], m.solid.color[i + 2]) < 0.003) dark += 3 / P.length; assert(dark < 0.35, `${id}: ${Math.round(100 * dark)}% is black`);
      const all = [`${id}.json`, `${id}.webp`, `${id}-env.webp`].map((f) => fs.statSync(path.join(folder, f)).size); assert(all[0] < 2.6e6 && all[1] < 4e5 && all[2] < 9e4, `${id} is a big download: ${all}`);
      const f = maker.airLight(m.probe, [0, 1.6, (s.z0 + s.z1) / 2], [0, 1, 0]); assert(f.every((x) => x > 0.01 && x < 30), `${id}: ${f}`);
    }
  },
  async 'nobody walks through the furniture from Blender'() {
    maker = maker || await load('assets/museum-build.js');
    for (const id of made) {
      const s = p.spaces.find((x) => x.id === id), P = maker.unpack(baked(id), shared, s.z0).solid.position, hit = new Set(); assert(C.PROPS[id], `${id} has no furniture in museum-core.js`);
      for (let i = 0; i < P.length; i += 3) if (P[i + 1] > 0.3 && P[i + 1] < 1.7 && C.open(p, P[i], P[i + 2], s)) hit.add(`${P[i].toFixed(0)}, ${(s.z0 - P[i + 2]).toFixed(0)}`);
      assert(!hit.size, `${id}: add to PROPS what stands at ${[...hit].join('; ')}`);
      for (const [x, along] of C.PROPS[id]) assert(Math.abs(x) <= s.w / 2 && along > 0 && along < C.LONG, id);
    }
  },
  'the shaders’ inputs and outputs match'() {
    const s = text('assets/museum-scene.js'), part = (n) => s.match(new RegExp(`const ${n} = \`([^]*?)\`;`))[1].replace(/\$\{(\w+)\}/g, (_, k) => part(k));
    const names = (t) => [...t.matchAll(/varying (\w+) ([^;]+);/g)].flatMap((m) => m[2].split(',').map((n) => `${m[1]} ${n.trim()}`)).sort();
    for (const [v, f] of [['SOLID_VERT', 'SOLID_FRAG'], ['SOLID_VERT', 'WALL_FRAG'], ['SOLID_VERT', 'GLASS_FRAG'], ['FLOOR_VERT', 'FLOOR_FRAG'], ['WORDS_VERT', 'WORDS_FRAG'], ['HALO_VERT', 'HALO_FRAG'], ['SKY_VERT', 'SKY_FRAG'], ['STAR_VERT', 'STAR_FRAG']]) {
      for (const n of names(part(f))) assert(names(part(v)).includes(n), `${f} reads ${n}`);
      for (const t of [part(v), part(f)]) { assert(!/#(endif|else)[ \t]*[^\s]/.test(t), `${f}: something follows #endif on its line`); for (const [a, b] of ['()', '{}', '[]']) assert.strictEqual(t.split(a).length, t.split(b).length, `${f} ${a}`); assert(!/\b(sample|input|output|filter|half|flat|smooth|active|common|partition|resource|patch|cast|union|goto|this|using|fixed|noise[1-4])\b/.test(t.replace(/\/\/.*/g, '')), `${f} uses a reserved word`); }
    }
  },
  async 'the rooms are drawn, and only what can be seen'() {
    maker = maker || await load('assets/museum-build.js');
    const THREE = await load('assets/vendor/three.min.js'), {createScene} = await load('assets/museum-scene.js'), seen = {draws: 0, names: []};
    const pen = () => new Proxy({}, {get: (o, k) => (k in o ? o[k] : k === 'measureText' ? (t) => ({width: String(t).length * 20}) : k === 'getImageData' ? (x, y, w, h) => ({data: new Uint8ClampedArray(4 * w * h).fill(200)}) : (...a) => { if (k === 'fillText') { assert(!/undefined|NaN|null/.test(a[0]), a[0]); seen.names.push(String(a[0])); } for (const n of a) if (typeof n === 'number') assert(Number.isFinite(n), `${String(k)}(${a})`); }), set: (o, k, v) => { o[k] = v; return true; }});
    const renderer = {setClearColor() {}, setPixelRatio(r) { seen.ratio = r; }, setSize() {}, setRenderTarget(t) { seen.target = t; }, render(s, c) { seen.draws++; seen.scene = s; s.updateMatrixWorld(); }};
    for (const phone of [false, true]) {
      const s = createScene({THREE, core: C, maker, plan: p, walls, phone, renderer, fetchRoom: (id, ask) => (ask ? made.includes(id) : id === made[made.length - 1] && phone ? Promise.reject(new Error('left out')) : Promise.resolve({data: baked(id), shared, light: {width: 8, height: 8}, env: {width: 8, height: 4}})), paper: (width, height) => ({width, height, getContext: pen})});
      s.resize(1000, 600, 3); assert.strictEqual(seen.ratio, phone ? 1.6 : 2);
      assert.strictEqual(s.draw(C.entry(p, p.spaces[0], 1.6)), false, 'the next room is not ready'); if (made.includes(p.spaces[1].id)) assert(!s.raise(1), 'its files have not come'); for (let i = 0; i < p.spaces.length; i++) await s.load(i); s.raise(1);
      for (let i = s.next(); i >= 0; i = s.next()) s.raise(i);
      const uses = {}; seen.scene.traverse((o) => { if (o.geometry) for (const k in o.geometry.attributes) { uses[k] = 1; assert(o.geometry.attributes[k].array.every(Number.isFinite), k); } });
      for (const m of text('assets/museum-scene.js').matchAll(/attribute \w+ ([^;`]+);/g)) for (const k of m[1].split(',')) if (k.trim() !== 'spot' || !phone) assert(uses[k.trim()], `no geometry has ${k}`);
      for (const q of p.spaces) { assert.strictEqual(s.draw(C.entry(p, q, 1.6)), true, q.id); const n = seen.scene.children.filter((o) => o.isGroup && o.visible).length; assert(n >= 1 && n <= 5, `${n} rooms drawn from ${q.id}`); }
      const across = p.rooms[3]; s.draw({x: 0, y: C.EYE, z: (across.z0 + across.z1) / 2, yaw: Math.PI / 2, pitch: 0}); assert.strictEqual(seen.scene.children.filter((o) => o.isGroup && o.visible).length, 1, 'facing a wall, the other rooms are left out');
      s.choose(p.exhibits[0]); s.choose(s.marks[p.rooms[0].id].star[0]); s.choose(null); s.slide(100); s.draw(C.entry(p, p.hall, 1.6)); assert(s.slow()); s.plain(); assert(!s.slow()); const was = seen.draws; s.draw(C.entry(p, p.rooms[0], 1.6)); assert.strictEqual(seen.draws, was + 1, 'no second drawing for the reflection');
    }
    for (const r of museum.rooms) { const b = r.exhibits.find((e) => e.id === 'board'); assert(seen.names.includes(b.v.name) || seen.names.includes(b.v.name.toUpperCase()), `${b.v.name} is on the board`); }
  },
};
(async () => {
  let bad = 0;
  for (const [name, f] of Object.entries(tests)) try { await f(); } catch (e) { bad++; console.error(`FAILED ${name}\n${e.stack}`); }
  console.log(`${Object.keys(tests).length - bad} of ${Object.keys(tests).length} passed`);
  process.exitCode = bad ? 1 : 0;
})();
