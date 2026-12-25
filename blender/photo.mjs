// Writes the real 3D ground, moved by its own code, to a file that blender/photo.py photographs: a look at the game without a browser.
//   node blender/photo.mjs . out.json bowled        (or eyes, tv, hit, keep, stand; CAM=x,y,z,atx,aty,atz,fov puts the camera elsewhere)
//   python blender/run.py blender/photo.py out.json out.png 960 540
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import {pathToFileURL} from 'node:url';
const [repo, out, shot] = process.argv.slice(2), u = (f) => pathToFileURL(path.resolve(repo, f)).href, three = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'three-')), 'three.mjs');
fs.copyFileSync(path.resolve(repo, 'assets/vendor/three.min.js'), three);
const T = await import(pathToFileURL(three).href), S = await import(u('assets/stadium.mjs'));
fs.rmSync(path.dirname(three), {recursive: true});
const w = S.world(T, {crowd: 5000}); w.camera.aspect = 16 / 9;
let s = 5; const rng = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 2 ** 32; };
const [what, mode, at, sd] = {bowled: ['bowled', 'tv', null, 5], eyes: ['six', 'eyes', 0.45, 8], tv: ['six', 'tv', 0.1, 3], hit: ['six', 'tv', 0.72, 3], keep: ['bowled', 'tv', null, 9], stand: ['six', 'tv', -0.9, 3]}[shot]; s = sd;
w.mode(mode); w.bowl(what === 'six' ? {kind: 'run', bat: 6, runs: 6} : {kind: 'wicket', how: 'bowled', bat: 0, runs: 0}, {side: 0, team: 'A', score: '1/1', note: ''}, rng);
const p = w.state().now.p, stop = at ?? p.out.at + (shot === 'keep' ? 0.05 : 0.22);
while (w.state().now && w.state().now.t < stop) w.frame(1 / 60);
if (process.env.CAM) { const [x, y, z, a, b, c, f] = process.env.CAM.split(',').map(Number); w.camera.position.set(x, y, z); w.camera.lookAt(a, b, c); w.camera.fov = f; }
w.scene.updateMatrixWorld(true); w.camera.updateMatrixWorld(true);
const list = [], M = new T.Matrix4(), C = new T.Color();
w.scene.traverse((o) => {
  if (!o.isMesh || !o.visible || ['sky', 'target'].includes(o.name)) return;
  const g = o.geometry, m = o.material, vc = m.vertexColors && g.attributes.color, a = (x) => Array.from({length: x.count * x.itemSize}, (_, i) => +x.array[i]);
  const e = {name: o.name || g.type, pos: a(g.attributes.position), idx: g.index ? Array.from(g.index.array) : null, col: vc ? a(vc) : null, flat: !!m.isMeshBasicMaterial, op: m.transparent ? m.opacity : 1, copies: []};
  const n = o.isInstancedMesh ? o.count : 1;
  for (let i = 0; i < n; i++) { if (o.isInstancedMesh) { o.getMatrixAt(i, M); M.premultiply(o.matrixWorld); } else M.copy(o.matrixWorld); C.copy(m.color); if (o.instanceColor) { const q = new T.Color(); o.getColorAt(i, q); C.multiply(q); } e.copies.push([M.elements.map((v) => +v.toFixed(5)), [C.r, C.g, C.b].map((v) => +v.toFixed(4))]); }
  if (n) list.push(e);
});
fs.writeFileSync(out, JSON.stringify({cam: w.camera.matrixWorld.elements, fov: w.camera.fov, list}));
console.log(shot, 'meshes', list.length, 'ball', w.state().ball.position.toArray().map((v) => v.toFixed(2)).join(), 'fov', w.camera.fov.toFixed(1));
