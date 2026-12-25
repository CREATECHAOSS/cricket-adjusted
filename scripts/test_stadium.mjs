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
