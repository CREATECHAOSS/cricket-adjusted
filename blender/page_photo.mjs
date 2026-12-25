// Lets Node build a page's three.js scene, writing and all, and photographs it with Blender: a look at it without a browser.
//   import {T, make, photograph, load} from './page_photo.mjs';  photograph(scene, camera, 'out.png', {w, h, panels, hall})
// Canvases are recorded here and drawn by blender/page_photo.py, which also runs Blender through blender/run.py.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import {pathToFileURL, fileURLToPath} from 'node:url'; import {spawnSync} from 'node:child_process';
const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url))), here = fs.mkdtempSync(path.join(os.tmpdir(), 'three-')), three = path.join(here, 'three.mjs');
fs.copyFileSync(path.join(ROOT, 'assets/vendor/three.min.js'), three);
export const T = await import(pathToFileURL(three).href), load = (f) => import(pathToFileURL(path.join(ROOT, f)).href);
fs.rmSync(here, {recursive: true});

const WIDE = {i: 0.3, l: 0.3, j: 0.3, ' ': 0.25, '.': 0.28, ',': 0.28, m: 0.88, w: 0.75, M: 0.95, W: 0.98, I: 0.4, f: 0.34, t: 0.35, r: 0.42};      // Georgia, roughly
export function make(width, height) {
  const ops = [], state = {fillStyle: '#000', strokeStyle: '#000', lineWidth: 1, font: '10px serif', textAlign: 'left', textBaseline: 'alphabetic', globalAlpha: 1, lineCap: 'butt'}, x = {};
  for (const k in state) Object.defineProperty(x, k, {get: () => state[k], set: (v) => { state[k] = v; }});
  for (const f of ['fillRect', 'strokeRect', 'clearRect', 'fillText', 'beginPath', 'moveTo', 'lineTo', 'arc', 'closePath', 'fill', 'stroke', 'save', 'restore', 'translate', 'rotate', 'scale', 'ellipse', 'quadraticCurveTo', 'bezierCurveTo', 'roundRect', 'setLineDash', 'rect', 'clip']) x[f] = (...a) => { ops.push([f, a, {...state}]); };
  x.measureText = (t) => { const size = +/([\d.]+)px/.exec(state.font)[1], heavy = /cursive/.test(state.font) ? 1.25 : /^(600|700|bold)/.test(state.font) ? 1.1 : 1; return {width: [...String(t)].reduce((n, c) => n + (WIDE[c] || (/[A-Z]/.test(c) ? 0.7 : 0.53)), 0) * size * heavy}; };
  x.createLinearGradient = x.createRadialGradient = (...a) => { const g = {gradient: a, stops: []}; g.addColorStop = (t, c) => g.stops.push([t, c]); return g; };
  return {width, height, ops, getContext: () => x};
}

// o.more: further pictures of the same scene in the same run, [{cam: the camera's matrixWorld elements, fov, out}]
export function photograph(scene, camera, out, o = {}) {
  const {w = 960, h = 540} = o, list = [], pics = [], M = new T.Matrix4(), C = new T.Color(), num = (a) => Array.from(a, (v) => +v.toFixed(5));
  camera.aspect = w / h; camera.updateProjectionMatrix(); scene.updateMatrixWorld(true); camera.updateMatrixWorld(true);
  const shown = (x) => !x || (x.visible && shown(x.parent)), plain = (a) => Array.from({length: a.count * a.itemSize}, (_, i) => a.normalized ? a.array[i] / 127 : a.array[i]);
  const pic = (t) => { if (!t || !t.image) return null; const i = t.image; if (i.ops || i.file) { let k = pics.findIndex((p) => p.image === i); if (k < 0) k = pics.push({image: i, width: i.width, height: i.height, ops: i.ops, file: i.file}) - 1; return {k, repeat: [t.repeat.x, t.repeat.y], offset: [t.offset.x, t.offset.y]}; } return null; };
  scene.traverse((x) => {
    if (!x.isMesh || !shown(x) || x.userData.noPhoto) return;
    const g = x.geometry, m = [].concat(x.material)[0], vc = m.vertexColors && g.attributes.color, copies = [], n = x.isInstancedMesh ? x.count : 1;
    for (let i = 0; i < n; i++) { if (x.isInstancedMesh) { x.getMatrixAt(i, M); M.premultiply(x.matrixWorld); } else M.copy(x.matrixWorld); C.copy(m.color); if (m.toneMapped === false && o.exposure) C.multiplyScalar(1 / o.exposure); if (x.instanceColor) { const q = new T.Color(); x.getColorAt(i, q); C.multiply(q); } if (Math.abs(M.determinant()) > 1e-12) copies.push([num(M.elements), num([C.r, C.g, C.b])]); }
    if (!copies.length) return;
    const uv = (k) => (g.attributes[k] ? num(plain(g.attributes[k])) : null);
    list.push({name: x.name || g.type, pos: num(plain(g.attributes.position)), nor: g.attributes.normal ? num(plain(g.attributes.normal)) : null, idx: g.index ? Array.from(g.index.array) : null, col: vc ? num(plain(vc)) : null, uv: uv('uv'), uv1: uv('uv1'), copies,
      flat: !!m.isMeshBasicMaterial, op: m.transparent ? m.opacity : 1, add: m.blending === T.AdditiveBlending, metal: m.metalness || 0, rough: m.roughness ?? 1, glow: m.emissive ? num([m.emissive.r, m.emissive.g, m.emissive.b].map((v) => v * m.emissiveIntensity)) : null, map: pic(m.map), light: pic(m.lightMap), lit: m.lightMapIntensity || 0, bump: !!m.bumpMap, clear: !!(m.transparent && m.map), cut: m.alphaTest || 0});
  });
  const lights = [];
  scene.traverse((l) => { if (!l.isLight || !shown(l)) return; const c = num([l.color.r, l.color.g, l.color.b]), p = l.getWorldPosition(new T.Vector3()).toArray(); lights.push({kind: l.type, c, k: l.intensity, at: p, to: l.target ? l.target.getWorldPosition(new T.Vector3()).toArray() : null, ground: l.groundColor ? num([l.groundColor.r, l.groundColor.g, l.groundColor.b]) : null, angle: l.angle, reach: l.distance}); });
  const file = path.join(os.tmpdir(), `page-${process.pid}-${Math.random().toString(36).slice(2)}.json`);
  fs.writeFileSync(file, JSON.stringify({cam: camera.matrixWorld.elements, fov: camera.fov, more: o.more || [], list, lights, pics: pics.map(({image, ...p}) => p), panels: o.panels || [], hall: o.hall || '#000000', env: o.env ?? 1, exposure: o.exposure ?? 1, w, h, samples: o.samples || 24, aces: o.aces !== false}));
  const r = spawnSync('python', [path.join(ROOT, 'blender/page_photo.py'), file, path.resolve(out)], {encoding: 'utf8'});
  fs.rmSync(file, {force: true});
  if (r.status || /Error|Traceback/.test(r.stdout + r.stderr)) console.log(r.stdout, r.stderr);
  return r.status;
}
