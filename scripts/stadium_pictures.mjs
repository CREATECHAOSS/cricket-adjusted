// Draws still pictures of the 3D stadium with a small z-buffer renderer, so no browser or graphics card is needed. Run by
// scripts/stadium_pictures.py, or: node scripts/stadium_pictures.mjs <repo> <out.png> '<shots as JSON>' (size from PW, PH, SS, COLS).
import {writeFileSync, readFileSync} from 'node:fs'; import zlib from 'node:zlib'; import {pathToFileURL} from 'node:url';
const [repo, out, shotsJson] = process.argv.slice(2), COLS = +process.env.COLS || 2;
const T = await import('data:text/javascript;base64,' + readFileSync(repo + '/assets/vendor/three.min.js').toString('base64'));
const {world} = await import(pathToFileURL(repo + '/assets/stadium.mjs'));
const W = +process.env.PW || 640, H = +process.env.PH || 360, SS = +process.env.SS || 2, w = W * SS, h = H * SS;
function render(scene, camera) {
  camera.aspect = W / H; camera.updateProjectionMatrix(); camera.updateMatrixWorld(true); scene.updateMatrixWorld(true);
  const vp = new T.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse), z = new Float32Array(w * h).fill(Infinity), px = new Float32Array(w * h * 3), bg = scene.background;
  for (let i = 0; i < w * h; i++) { px[i * 3] = bg.r; px[i * 3 + 1] = bg.g; px[i * 3 + 2] = bg.b; }
  const L = [new T.Vector3(70, 90, -50).normalize(), new T.Vector3(-80, 90, 40).normalize()];
  const mvp = new T.Matrix4(), wm = new T.Matrix4(), im = new T.Matrix4(), v = [0, 1, 2].map(() => new T.Vector4()), p = [0, 1, 2].map(() => new T.Vector3()), e1 = new T.Vector3(), e2 = new T.Vector3(), c = new T.Color(), ic = new T.Color();
  const list = []; scene.traverseVisible((o) => { if (o.isMesh || o.isPoints) list.push(o); }); list.sort((a, b) => (b.name === 'sky') - (a.name === 'sky') || (a.material.transparent ? 1 : 0) - (b.material.transparent ? 1 : 0));
  let tris = 0;
  for (const o of list) {
    const m = o.material, g = o.geometry, P = g.attributes.position, C = m.vertexColors ? g.attributes.color : null, I = g.index, hd = g.attributes.aHead, n = I ? I.count : P.count, k = o.isInstancedMesh ? o.count : 1, op = m.transparent ? m.opacity : 1;
    for (let q = 0; q < k; q++) {
      if (o.isInstancedMesh) { o.getMatrixAt(q, im); wm.multiplyMatrices(o.matrixWorld, im); if (o.instanceColor) o.getColorAt(q, ic); else ic.setRGB(1, 1, 1); } else { wm.copy(o.matrixWorld); ic.setRGB(1, 1, 1); }
      if (o.isPoints) { for (let i = 0; i < P.count; i++) { v[0].set(P.getX(i), P.getY(i), P.getZ(i), 1).applyMatrix4(wm).applyMatrix4(vp); if (v[0].w < .5) continue; const x = Math.round((v[0].x / v[0].w + 1) * w / 2), y = Math.round((1 - v[0].y / v[0].w) * h / 2), d = v[0].z / v[0].w; const pr = Math.max(1, Math.round(m.sizeAttenuation === false ? SS * m.size / 2 : m.size * h / v[0].w / camera.projectionMatrix.elements[5] * .5 * 1.4)); for (let a = 0; a < pr; a++) for (let b = 0; b < pr; b++) { const X = x + a, Y = y + b; if (X < 0 || Y < 0 || X >= w || Y >= h) continue; const j = Y * w + X; if (d < z[j]) { px[j * 3] += C.getX(i); px[j * 3 + 1] += C.getY(i); px[j * 3 + 2] += C.getZ(i); } } } continue; }
      mvp.multiplyMatrices(vp, wm);
      for (let i = 0; i < n; i += 3) {
        const id = [0, 1, 2].map((j) => (I ? I.getX(i + j) : i + j)); let bad = false;
        for (let j = 0; j < 3; j++) { p[j].fromBufferAttribute(P, id[j]); v[j].set(p[j].x, p[j].y, p[j].z, 1).applyMatrix4(mvp); p[j].applyMatrix4(wm); }
        const poly = []; for (let j = 0; j < 3; j++) { const A = v[j], B = v[(j + 1) % 3], ia = A.w > .5, ib = B.w > .5; if (ia) poly.push(A.clone()); if (ia !== ib) poly.push(A.clone().lerp(B, (.5 - A.w) / (B.w - A.w))); }
        for (let f = 1; f + 1 < poly.length; f++) {
        const s = [poly[0], poly[f], poly[f + 1]].map((u) => [(u.x / u.w + 1) * w / 2, (1 - u.y / u.w) * h / 2, u.z / u.w]), area = (s[1][0] - s[0][0]) * (s[2][1] - s[0][1]) - (s[2][0] - s[0][0]) * (s[1][1] - s[0][1]);
        if (!area) continue; const front = area < 0; if (m.side === T.FrontSide && !front) continue; if (m.side === T.BackSide && front) continue;
        const x0 = Math.max(0, Math.floor(Math.min(s[0][0], s[1][0], s[2][0]))), x1 = Math.min(w - 1, Math.ceil(Math.max(s[0][0], s[1][0], s[2][0]))), y0 = Math.max(0, Math.floor(Math.min(s[0][1], s[1][1], s[2][1]))), y1 = Math.min(h - 1, Math.ceil(Math.max(s[0][1], s[1][1], s[2][1])));
        if (x0 > x1 || y0 > y1) continue; tris++;
        c.copy(m.color).multiply(ic); if (C) c.setRGB(c.r * C.getX(id[0]), c.g * C.getY(id[0]), c.b * C.getZ(id[0])); if (hd && hd.getX(id[0])) c.setRGB(.35, .17, .09);
        if (!m.isMeshBasicMaterial) { const nn = e1.subVectors(p[1], p[0]).cross(e2.subVectors(p[2], p[0])).normalize(); if (!front) nn.negate(); const l = .33 * (1.25 + .5 * nn.y) + .54 * Math.max(nn.dot(L[0]), 0) + .35 * Math.max(nn.dot(L[1]), 0); c.multiplyScalar(l); }
        for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
          const a = ((s[1][0] - x - .5) * (s[2][1] - y - .5) - (s[2][0] - x - .5) * (s[1][1] - y - .5)) / area, b = ((s[2][0] - x - .5) * (s[0][1] - y - .5) - (s[0][0] - x - .5) * (s[2][1] - y - .5)) / area, q3 = 1 - a - b;
          if (a < 0 || b < 0 || q3 < 0) continue; const d = a * s[0][2] + b * s[1][2] + q3 * s[2][2], j = y * w + x; if (d >= z[j]) continue;
          if (o.name === 'sky') { c.setRGB(a * C.getX(id[0]) + b * C.getX(id[1]) + q3 * C.getX(id[2]), a * C.getY(id[0]) + b * C.getY(id[1]) + q3 * C.getY(id[2]), a * C.getZ(id[0]) + b * C.getZ(id[1]) + q3 * C.getZ(id[2])); } else if (op === 1) z[j] = d; px[j * 3] += (c.r - px[j * 3]) * op; px[j * 3 + 1] += (c.g - px[j * 3 + 1]) * op; px[j * 3 + 2] += (c.b - px[j * 3 + 2]) * op;
        }
        }
      }
    }
  }
  if (process.env.GLOW) for (const [tx, tz] of [45, 135, 225, 315].map((d) => [Math.sin(d * Math.PI / 180) * 124, Math.cos(d * Math.PI / 180) * 124])) {
    v[0].set(tx, 69, tz, 1).applyMatrix4(vp); if (v[0].w < 1) continue; const x = (v[0].x / v[0].w + 1) * w / 2, y = (1 - v[0].y / v[0].w) * h / 2, R = 62 * h / v[0].w * camera.projectionMatrix.elements[5] * .5;
    for (let Y = Math.max(0, Math.floor(y - R)); Y < Math.min(h, y + R); Y++) for (let X = Math.max(0, Math.floor(x - R)); X < Math.min(w, x + R); X++) { const q = Math.hypot(X - x, Y - y) / R; if (q >= 1) continue; const k = .55 * (1 - q) ** 4 + .1 * (1 - q) ** 2, j = (Y * w + X) * 3; px[j] += .87 * k; px[j + 1] += .93 * k; px[j + 2] += k; }
  }
  const o = new Uint8Array(W * H * 3), g = (x) => 255 * Math.min(1, x) ** (1 / 2.2);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) for (let k = 0; k < 3; k++) { let t = 0; for (let a = 0; a < SS; a++) for (let b = 0; b < SS; b++) t += px[((y * SS + a) * w + x * SS + b) * 3 + k]; o[(y * W + x) * 3 + k] = g(t / SS / SS); }
  return [o, tris];
}
const shots = JSON.parse(shotsJson), cols = COLS, rows = Math.ceil(shots.length / cols), S = new Uint8Array(W * cols * H * rows * 3);
let s_ = 3; const rng = () => { s_ = (s_ * 1664525 + 1013904223) >>> 0; return s_ / 2 ** 32; };
let i = 0;
for (const s of shots) {
  const W3 = world(T, {crowd: s.crowd || 9000}); if (s.mode) W3.mode(s.mode);
  W3.camera.aspect = W / H;
  if (s.face) {                                                             // a ball of The Last Over: {d: the ball, o: what became of it, at: when he swung}; t is seconds after release
    const {d, o, at} = s.face; W3.set(d.field); if (s.t != null) W3.bowlTo(d, {side: s.side || 0});
    const clock = () => (W3.clock() == null ? 99 : W3.clock());
    while (s.t != null && clock() < s.t) { W3.frame(1 / 60); if (o && W3.waiting() && clock() >= (at == null ? d.arrive : at)) W3.hit(o, at); }
    if (s.t == null) W3.frame(1 / 60);
  } else if (s.e) { s_ = s.seed || 3; W3.bowl(s.e, {side: s.side || 0, spin: s.spin}, rng); let n = 0; const p = W3.state().now.p; const at = s.t != null ? s.t : s.c != null ? (p.contact || .78) + s.c : p.end - s.end; while (W3.state().now && W3.state().now.t < at && n++ < 900) W3.frame(1 / 60); }
  else for (let t = 0; t < (s.t || 4); t += .05) W3.frame(.05);
  if (s.cam) { W3.camera.position.set(...s.cam); W3.camera.fov = s.fov || 40; W3.camera.lookAt(...s.look); }
  const [img, tris] = render(W3.scene, W3.camera); console.log(i, tris, 'triangles', JSON.stringify(W3.camera.position.toArray().map((v) => +v.toFixed(1))));
  const ox = (i % cols) * W, oy = Math.floor(i / cols) * H; for (let y = 0; y < H; y++) S.set(img.subarray(y * W * 3, (y + 1) * W * 3), ((oy + y) * W * cols + ox) * 3); i++;
}
const cw = W * cols, ch = H * rows, raw = Buffer.alloc((cw * 3 + 1) * ch); for (let y = 0; y < ch; y++) Buffer.from(S.buffer, y * cw * 3, cw * 3).copy(raw, y * (cw * 3 + 1) + 1);
const tab = Array.from({length: 256}, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; }), crc = (b) => { let c = ~0; for (const x of b) c = tab[(c ^ x) & 255] ^ (c >>> 8); return ~c >>> 0; };
const chunk = (t, d) => { const b = Buffer.concat([Buffer.from(t), d]), l = Buffer.alloc(4), c = Buffer.alloc(4); l.writeUInt32BE(d.length); c.writeUInt32BE(crc(b)); return Buffer.concat([l, b, c]); }, hd = Buffer.alloc(13); hd.writeUInt32BE(cw, 0); hd.writeUInt32BE(ch, 4); hd[8] = 8; hd[9] = 2;
writeFileSync(out, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', hd), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
