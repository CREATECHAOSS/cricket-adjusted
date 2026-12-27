// Checks the field plan of a delivery (assets/stadium-plan.mjs). Run: node scripts/test_stadium.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import * as P from '../assets/stadium-plan.mjs';
import * as F from '../assets/stadium-figures.mjs';

let s = 7;
const rng = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 2 ** 32; };
const far = (p) => Math.hypot(p[0], p[2]), KINDS = [];
for (const bat of [0, 1, 2, 3, 4, 5, 6]) KINDS.push({kind: 'run', bat, runs: bat}, {kind: 'noball', bat, runs: bat + 1});
for (const runs of [1, 2, 3, 5]) KINDS.push({kind: 'wide', bat: 0, runs});
for (const runs of [1, 2, 3, 4]) KINDS.push({kind: 'bye', bat: 0, runs});
KINDS.push({kind: 'wicket', bat: 0, runs: 0}, {kind: 'runout', bat: 0, runs: 0}, {kind: 'runout', bat: 1, runs: 1});
const seen = new Set();
let n = 0;
for (const e of KINDS) for (let i = 0; i < 1500; i++) {
  const p = P.plan(e, rng, i % 2 === 0), what = `${JSON.stringify(e)} ${JSON.stringify(p)}`, last = p.segs.at(-1).b;
  for (const g of p.segs) { assert([...g.a, ...g.b, g.h, g.d].every(Number.isFinite) && g.d > 0, what); }
  assert(p.end > p.segs.reduce((t, g) => t + g.d, 0) - 1e-9 && p.end < 12, what);
  const boundary = (e.kind === 'run' || e.kind === 'noball') ? e.bat === 4 || e.bat >= 6 : e.kind === 'wide' ? e.runs >= 5 : e.kind === 'bye' && e.runs >= 4;
  assert.equal(p.over, boundary, what);
  assert.equal(far(last) > P.ROPE, boundary, what);                         // the ball ends past the rope only for a boundary
  if (e.bat >= 6) { const r = far(last); assert(r > 74 && r < 110, what); assert(Math.abs(last[1] - P.seatHeight(r)) < 1, what); }
  if (e.kind === 'wicket' || e.kind === 'runout') { assert(p.out && p.out.at <= p.end, what); seen.add(p.out.how); } else assert.equal(p.out, null, what);
  if (!boundary && e.kind === 'run') assert.equal(p.runs, e.bat === 5 ? 5 : e.bat, what);
  if (p.chase) assert(Math.hypot(...p.chase.at) < P.ROPE + 1, what);       // fielders stay on the grass
  for (let t = 0; t < p.end; t += 0.05) assert(P.ballAt(p.segs, t)[1] >= 0, what);   // never under the ground
  n++;
}
assert.deepEqual([...seen].sort(), ['bowled', 'caught', 'lbw', 'runout']);
// Figures: every pose has finite joints, and no limb is stretched by more than 15%.
const POSES = [F.STAND, F.READY, F.KEEP, F.CATCH, F.PICK, F.THROW, F.CHEER, F.OUT, F.SIX, F.WIDE, F.STANCE];
for (let t = 0; t < 7; t += 0.1) POSES.push(F.run(t), F.run(t, 0.5), F.four(t));
for (let t = -0.6; t < 3; t += 0.02) { POSES.push(F.through(F.BOWL, t)); for (const k of ['drive', 'pull', 'block', 'leave']) POSES.push(F.through(F.batting(k, 0.78), t)); }
for (const p of POSES) {
  const l = F.limbs(p);
  for (const [a, m, b, most] of [[l.shoulders, l.elbows, l.hands, 0.61], [l.hips, l.knees, l.feet, 0.92]]) for (const i of [0, 1]) {
    const len = Math.hypot(...a[i].map((v, k) => v - m[i][k])) + Math.hypot(...b[i].map((v, k) => v - m[i][k]));
    assert(Number.isFinite(len) && len < most * 1.15, `${len} ${JSON.stringify(p)}`);
  }
}
// The models: every part is whole, and the ground acts out each kind of ball with them, without a screen.
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'stadium-')), copy = path.join(dir, 'three.mjs');
fs.copyFileSync(new URL('../assets/vendor/three.min.js', import.meta.url), copy);
const T = await import(pathToFileURL(copy).href), {world, model} = await import('../assets/stadium.mjs'), {MODELS} = await import('../assets/stadium-models.mjs');
fs.rmSync(dir, {recursive: true});
let triangles = 0;
for (const name in MODELS) {
  const g = model(T, name), {position, normal, color} = g.attributes, list = g.index.array;
  assert(position.count > 0 && normal.count === position.count && color.count === position.count && list.length % 3 === 0, name);
  assert(Math.max(...list) === position.count - 1 && [...position.array, ...color.array].every(Number.isFinite), name);
  for (let i = 0; i < normal.count; i++) assert(Math.abs(Math.hypot(normal.getX(i), normal.getY(i), normal.getZ(i)) - 1) < 0.05, name);
  triangles += list.length / 3;
}
const size = (name) => { const g = model(T, name); g.computeBoundingBox(); return g.boundingBox.getSize(new T.Vector3()); };
assert(Math.abs(size('bat').y - 0.86) < 0.01 && size('bat').x < 0.12 && Math.abs(size('ball').x / 2 - 1) < 0.07 && Math.abs(size('stump').y - 0.92) < 0.01);
const ground = world(T, {crowd: 20}), parts = ground.scene.children.filter((o) => o.isInstancedMesh && o.name && o.name !== 'crowd'), room = new Map(parts.map((o) => [o, o.instanceMatrix.count])), full = new Set();
for (const e of [{kind: 'run', bat: 0, runs: 0}, {kind: 'run', bat: 2, runs: 2}, {kind: 'run', bat: 4, runs: 4}, {kind: 'run', bat: 6, runs: 6}, {kind: 'wide', bat: 0, runs: 1}, {kind: 'runout', bat: 0, runs: 0}, ...['bowled', 'lbw', 'caught'].map((how) => ({kind: 'wicket', how, bat: 0, runs: 0}))]) {
  ground.bowl(e, {spin: e.bat === 2}, rng);
  for (let i = 0; ground.busy() && i < 900; i++) {
    ground.frame(1 / 30);
    for (const o of parts) { assert(o.count <= room.get(o), `${o.name}: ${o.count} copies`); if (i % 5 === 0) assert(o.instanceMatrix.array.slice(0, o.count * 16).every(Number.isFinite), o.name); if (o.count === room.get(o)) full.add(o.name); }
  }
  assert(!ground.busy(), JSON.stringify(e));
}
assert.deepEqual([...full].sort(), ['bat', 'glove', 'hat', 'head', 'helmet', 'limb', 'pad', 'shoe', 'torso']);
console.log(`${Object.keys(MODELS).length} models ok, ${triangles} triangles; ${POSES.length} poses ok; stadium plan: ${n} deliveries ok`);

// The arena: every corner is where Blender put it, the seats are where sixes land, and nothing stands between a camera and the play.
const {place, seats, arena} = await import('../assets/arena.mjs'), {CHECK, ARENA} = await import('../assets/arena-models.mjs');
for (const [k, A, p, q, r, y] of CHECK) { const got = place(k, A, p, q); assert(Math.hypot(got[0] - r, got[1] - y) < 0.02, `place ${k} ${A}`); }
const chairs = seats();
assert(chairs.length > 15000 && chairs.every((c) => Math.abs(c.y - P.seatHeight(c.r)) < 0.75 && c.light.every((v) => v >= 0 && v <= 2) && c.light[1] > 0.02), 'seats');
for (const small of [false, true]) {
  const w = world(T, {crowd: 60, small}), home = w.scene.getObjectByName('arena'), solid = home.children.filter((o) => ['stands', 'fittings'].includes(o.name)), drawn = solid.reduce((n, o) => n + o.geometry.index.count / 3, 0);
  assert(solid.length === 7 && drawn > 20000 && drawn < (small ? 50000 : 80000), `${drawn} triangles`);
  for (const o of solid) { const {position, color} = o.geometry.attributes; assert(position.array.every(Number.isFinite) && color.array.every((v) => v >= 0 && v <= 2.1), o.name); assert(Math.max(...[0, 1, 2].map((i) => o.geometry.index.array[i])) < position.count); }
  if (small) continue;
  w.scene.updateMatrixWorld(true);
  const ray = new T.Raycaster(), clear = (what) => {
    const from = w.camera.position.clone(), b = w.state().ball, marks = [[0, 1, 9], [0, 1, -9], ...(b.visible ? [b.position.toArray()] : [])];
    w.camera.updateMatrixWorld(true); w.camera.updateProjectionMatrix();
    for (const m of marks) { const to = new T.Vector3(...m), seen = to.clone().project(w.camera); if (Math.abs(seen.x) > 1 || Math.abs(seen.y) > 1 || seen.z > 1) continue; const d = to.clone().sub(from), far = d.length(); ray.set(from, d.normalize()); ray.far = far - 0.6; const hit = ray.intersectObjects(solid, false)[0]; assert(!hit, `${what}: ${hit && hit.object.name} is in front of ${m.map((v) => v.toFixed(1))} from ${from.toArray().map((v) => v.toFixed(1))}`); }
  };
  for (const calm of [false, true]) {
    const g = calm ? world(T, {crowd: 20, calm}) : w; if (calm) { w.camera.position.copy(g.camera.position); w.camera.quaternion.copy(g.camera.quaternion); w.camera.fov = g.camera.fov; clear('still'); continue; }
    for (let i = 0; i < 1000; i++) { w.frame(0.1); if (i % 12 === 0) clear('drone'); }
    for (const e of [{kind: 'run', bat: 6, runs: 6}, {kind: 'run', bat: 6, runs: 6}, {kind: 'run', bat: 4, runs: 4}, {kind: 'run', bat: 1, runs: 1}, {kind: 'wicket', how: 'caught', bat: 0, runs: 0}]) { w.bowl(e, {}, rng); for (let i = 0; w.busy() && i < 400; i++) { w.frame(1 / 20); if (i % 6 === 0) clear(JSON.stringify(e)); } }
  }
}
// The show: dark while a ball is on its way, alight after a six or a win, and never there for readers who want nothing to move.
{
  const w = world(T, {crowd: 60}), get = (n) => w.scene.getObjectByName(n), bright = (n) => get(n).visible ? get(n).geometry.attributes.color.array.reduce((a, b) => Math.max(a, b), 0) : 0, run = (s) => { for (let t = 0; t < s; t += 0.05) w.frame(0.05); };
  w.bowl({kind: 'run', bat: 6, runs: 6}, {}, rng); run(1); assert(bright('beams') < 0.02 && !get('flames').visible, 'dark during a ball');
  let lit = false; for (let i = 0; w.busy() && i < 400; i++) { w.frame(1 / 20); lit = lit || (get('flames').visible && bright('beams') > 0.2); } assert(lit, 'a six lights the ground');
  w.win(0); run(3); assert(bright('beams') > 0.3 && bright('phones') > 0.3 && get('stands').material.color.r < 1 && w.camera.position.y < 12, 'a win'); for (const n of ['beams', 'flames', 'phones', 'edge']) for (const k of ['position', 'color']) assert(get(n).geometry.attributes[k].array.every(Number.isFinite), n);
  w.bowl({kind: 'run', bat: 0, runs: 0}, {}, rng); run(1.5); assert(bright('beams') < 0.05 && bright('phones') < 1.1, 'the next ball is dark again'); assert(get('stands').material.color.r > 1.98, 'and the floodlights are back');
  const still = world(T, {crowd: 60, calm: true}); still.win(0); still.frame(0.1); for (const n of ['beams', 'flames', 'phones', 'edge']) assert(!still.scene.getObjectByName(n), 'calm: ' + n);
}
assert(fs.statSync(new URL('../assets/arena-models.mjs', import.meta.url)).size + fs.statSync(new URL('../assets/arena-crowd.webp', import.meta.url)).size < 400 * 1024, 'the arena is over 400 KB');
console.log(`arena ok: ${chairs.length} seats`);
