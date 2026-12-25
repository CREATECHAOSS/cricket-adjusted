// The 3D ground as the page draws it, for blender/arena_photo.py to photograph: same lights, crowd cards, grass, sky and tone, no browser.
//   node blender/arena_photo.mjs out.bin '{"cam":[x,y,z],"look":[x,y,z],"fov":50}' [small]      (or {"t":8,"calm":true}: the page's own camera after 8 quiet seconds; {"ball":"six","t":2.5})
//   python blender/run.py blender/arena_photo.py out.bin out.png 960 540
import fs from 'node:fs'; import {fileURLToPath} from 'node:url';
const [out, json, small] = process.argv.slice(2), o_ = JSON.parse(json), T = await import('data:text/javascript;base64,' + fs.readFileSync(new URL('../assets/vendor/three.min.js', import.meta.url)).toString('base64')), S = await import('../assets/stadium.mjs');
const w = S.world(T, {crowd: small ? 9000 : 18000, small: !!small, calm: !!o_.calm}); w.camera.aspect = o_.aspect || 16 / 9;
let s = o_.seed || 3; const rng = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 2 ** 32; };
if (o_.ball) { if (o_.ball === 'face') { w.set(null, 0, o_.who || 'bat'); w.frame(0.02); } else { w.bowl(o_.ball === 'six' ? {kind: 'run', bat: 6, runs: 6} : {kind: 'wicket', how: 'bowled', bat: 0, runs: 0}, {side: 0}, rng); for (let i = 0; i < 900 && w.state().now && w.state().now.t < o_.t; i++) w.frame(1 / 60); } }
else for (let t = 0; t < (o_.t || 0.1); t += 0.05) w.frame(0.05);
const cam = w.camera; if (o_.cam) { cam.position.set(...o_.cam); cam.fov = o_.fov || 50; cam.lookAt(...o_.look); } cam.updateProjectionMatrix(); w.scene.updateMatrixWorld(true); cam.updateMatrixWorld(true);
const L = [[70, 90, -50, 1.7], [-80, 90, 40, 1.1]].map(([x, y, z, k]) => [new T.Vector3(x, y, z).normalize(), new T.Color('#fff4e0').multiplyScalar(k / Math.PI)]), up = new T.Color('#cfdcff').multiplyScalar(1.9 / Math.PI), down = new T.Color('#31502c').multiplyScalar(1.9 / Math.PI);
const pos = [], col = [], cards = [], cardAt = [], M = new T.Matrix4(), N = new T.Matrix3(), v = new T.Vector3(), n = new T.Vector3(), C = new T.Color(), q = new T.Color(), fog = w.scene.fog, right = new T.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), top = new T.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), tan = Math.tan(cam.fov * Math.PI / 360);
const cheer = w.scene.getObjectByName('arena') && w.cheer ? w.cheer : null;
w.scene.traverseVisible((o) => {
  if (o.name === 'sky' || !(o.isMesh || o.isPoints)) return;
  const g = o.geometry, m = o.material, P = g.attributes.position, K = m.vertexColors && g.attributes.color, I = g.index, id = ['grass', 'pitch'].includes(o.name) ? 2 : m.toneMapped === false ? 1 : 0;
  if (o.name === 'crowd') {
    const a = g.attributes.aSeat, k = g.attributes.aSkin;
    for (let i = 0; i < o.count; i++) {
      o.getMatrixAt(i, M); v.setFromMatrixPosition(M); const e = M.elements, size = Math.hypot(e[4], e[5], e[6]), dx = cam.position.x - v.x, dy = cam.position.y - v.y, dz = cam.position.z - v.z, h = Math.hypot(dx, dz), wx = dx / h, wz = dz / h, r = Math.hypot(v.x, v.z), back = -(wx * v.x + wz * v.z) / r < -0.1, x = a.getX(i);
      const joy = o_.joy || 0, isUp = joy > x * 0.6 + 0.08, row = isUp ? (back ? 5 : (x * 17) % 1 < 0.5 ? 2 : 3) : back ? 4 : x > 0.86 ? 1 : 0, t = 0.6 * Math.max(dy / Math.hypot(h, dy), 0), l = Math.hypot(1, t); o.getColorAt(i, q);
      cards.push(a.getW(i), row, q.r, q.g, q.b, k.getX(i), k.getY(i), k.getZ(i), k.getW(i));
      for (const [sx, sy] of [[-0.85, 0], [0.85, 0], [0.85, 2.75], [-0.85, 2.75]]) cardAt.push(v.x + wz * sx * size - wx * t / l * sy * size, v.y + sy * size / l, v.z - wx * sx * size - wz * t / l * sy * size);
    }
    return;
  }
  const copies = o.isInstancedMesh ? o.count : 1, G = g.attributes.normal;
  for (let k = 0; k < copies; k++) {
    if (o.isInstancedMesh) { o.getMatrixAt(k, M); M.premultiply(o.matrixWorld); } else M.copy(o.matrixWorld);
    N.getNormalMatrix(M); C.copy(m.color); if (o.instanceColor) { o.getColorAt(k, q); C.multiply(q); }
    const one = (i) => {
      v.fromBufferAttribute(P, i).applyMatrix4(M); q.copy(C); if (K) { q.r *= K.getX(i); q.g *= K.getY(i); q.b *= K.getZ(i); }
      if (m.isMeshLambertMaterial) { n.fromBufferAttribute(G, i).applyMatrix3(N).normalize(); const u = n.y * 0.5 + 0.5, l = L.map(([d]) => Math.max(n.dot(d), 0)); q.r *= lp(down.r, up.r, u) + l[0] * L[0][1].r + l[1] * L[1][1].r; q.g *= lp(down.g, up.g, u) + l[0] * L[0][1].g + l[1] * L[1][1].g; q.b *= lp(down.b, up.b, u) + l[0] * L[0][1].b + l[1] * L[1][1].b; }
      if (o.name === 'city') { q.r += 0.03; q.g += 0.022; q.b += 0.014; }
      if (m.fog) q.lerp(fog.color, Math.min(Math.max((v.distanceTo(cam.position) - fog.near) / (fog.far - fog.near), 0), 1));
    };
    if (o.isPoints) { for (let i = 0; i < P.count; i++) { one(i); const d = v.distanceTo(cam.position), z = m.size * tan * (m.sizeAttenuation ? 1 : 2 * d / 800) / 2, r = [q.r, q.g, q.b]; const p = v.clone(); for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]]) { v.copy(p).addScaledVector(right, a * z).addScaledVector(top, b * z); pos.push(v.x, v.y, v.z); col.push(...r, 1, 1); } } continue; }
    for (let i = 0; i < (I ? I.count : P.count); i++) { one(I ? I.getX(i) : i); pos.push(v.x, v.y, v.z); col.push(q.r, q.g, q.b, m.transparent ? m.opacity : 1, m.side === T.DoubleSide ? id + 10 : m.side === T.BackSide ? id + 20 : id); }
  }
});
function lp(a, b, t) { return a + (b - a) * t; }
const head = Buffer.from(JSON.stringify({cam: cam.matrixWorld.elements, fov: cam.fov, n: pos.length / 3, cards: cards.length / 9, towers: (await import('../assets/arena.mjs')).TOWERS})), size = Buffer.alloc(4), f = (l) => Buffer.from(Float32Array.from(l).buffer); size.writeUInt32LE(head.length);
fs.writeFileSync(out, Buffer.concat([size, head, f(pos), f(col), f(cards), f(cardAt)])); console.log('triangles', pos.length / 9, 'cards', cards.length / 9, 'camera', cam.position.toArray().map((x) => x.toFixed(1)).join(), 'fov', cam.fov.toFixed(1));
