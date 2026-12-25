// Draws still pictures of the 3D stadium the way the page does, with a small renderer of its own, so no browser or graphics card is needed.
// Run by scripts/stadium_pictures.py, or: node scripts/stadium_pictures.mjs <repo> <out.png> '<shots as JSON>' (size from PW, PH, SS, COLS;
// SMALL=1 for the phone's version; SHEET is the crowd's picture as plain RGBA bytes, which stadium_pictures.py writes). The sums for the
// grass, the sky, the windows and the tone are the same as the page's shaders in assets/arena.mjs.
import {writeFileSync, readFileSync} from 'node:fs'; import zlib from 'node:zlib'; import {pathToFileURL} from 'node:url';
const [repo, out, shotsJson] = process.argv.slice(2), shots = JSON.parse(shotsJson), COLS = Math.min(+process.env.COLS || 2, shots.length), SMALL = !!process.env.SMALL;
const T = await import('data:text/javascript;base64,' + readFileSync(repo + '/assets/vendor/three.min.js').toString('base64'));
const {world} = await import(pathToFileURL(repo + '/assets/stadium.mjs')), {TOWERS} = await import(pathToFileURL(repo + '/assets/arena.mjs'));
const W = +process.env.PW || 640, H = +process.env.PH || 360, SS = +process.env.SS || 2, w = W * SS, h = H * SS;
const SHEET = process.env.SHEET ? readFileSync(process.env.SHEET) : null, SW = 640, SH = SHEET ? SHEET.length / 4 / SW : 0;
const clamp = (x, a = 0, b = 1) => Math.min(Math.max(x, a), b), mix = (a, b, t) => a + (b - a) * t, step = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); }, fract = (x) => x - Math.floor(x);
const hash2 = (x, y) => { x = fract(x * 0.1031); y = fract(y * 0.103); const d = x * (y + 33.33) + y * (x + 33.33); x += d; y += d; return fract((x + y) * x * 7.13); };
const soft2 = (x, y) => { const i = Math.floor(x), j = Math.floor(y); let f = x - i, g = y - j; f = f * f * (3 - 2 * f); g = g * g * (3 - 2 * g); return mix(mix(hash2(i, j), hash2(i + 1, j), f), mix(hash2(i, j + 1), hash2(i + 1, j + 1), f), g); };
const px3 = [0, 0, 0], set3 = (a, b, c) => { px3[0] = a; px3[1] = b; px3[2] = c; };

let light = 1;
function turf(x, y, wide) {
  const near = clamp(1 - wide * 9), mid = clamp(1 - wide * 1.2), ex = Math.abs(x), ey = Math.abs(y), patchy = soft2(x * 0.16, y * 0.16) * 0.6 + soft2(x * 0.55, y * 0.55) * 0.4, grain = soft2(x * 4.7, y * 4.7), fine = soft2(x * 46, y * 17);
  let k, t, to;
  if (ex < 1.525 && ey < 11.3) {
    const q = soft2(x * 5, y * 5) * 0.7, cracks = step(0.045, 0, Math.abs(soft2(x * 2.6 + q, y * 1.7 + q) - 0.5)) * step(1.35, 0.5, ex), feet = step(1, 0.2, Math.hypot((ex - 0.55) * 1.5, (ey - 9.3) * 0.75)) * (0.55 + 0.45 * grain);
    k = (0.86 + 0.16 * patchy + 0.1 * (grain - 0.5) * mid + 0.14 * (fine - 0.5) * near) * (1 - 0.26 * cracks * mid); t = 0.5 * feet + 0.12 * step(2.6, 0.4, Math.abs(ey - 4.4)) * soft2(x * 2.3, y * 2.3); to = [0.36, 0.24, 0.13];
  } else {
    k = 0.84 + 0.3 * patchy + 0.16 * (grain - 0.5) * mid + 0.42 * (fine - 0.5) * near; px3[0] *= 1 + 0.35 * (soft2(x * 0.31 + 9, y * 0.31 + 9) - 0.5);
    t = clamp(step(1, 0, Math.hypot((x + 0.9) * 0.62, (y + 14.5) * 0.12)) + step(1, 0, Math.hypot((x - 0.9) * 0.62, (y - 14.5) * 0.14)) + step(1.2, 0, ex - 1.5) * step(1.5, 0, ey - 11) * 0.5) * 0.42 * (0.4 + 0.6 * grain); to = [0.33, 0.27, 0.12];
  }
  for (let i = 0; i < 3; i++) px3[i] = mix(px3[i] * k, to[i] * 1.27 * light, t);     // 1.27: the light on level ground
}
function clouds(d) {
  const v = 1 / (Math.max(d.y, 0) + 0.12), x = d.x * v, y = d.z * v, n = soft2(x * 1.1, y * 2.6) * 0.5 + soft2(x * 2.7 + 4, y * 6.1 + 4) * 0.3 + soft2(x * 6.3 + 9, y * 13 + 9) * 0.2, c = step(0.5, 0.82, n) * step(0.01, 0.1, d.y) * step(0.75, 0.2, d.y) * 0.6, t = step(0.05, 0.4, d.y);
  px3[0] = mix(px3[0], mix(0.62, 0.09, t), c); px3[1] = mix(px3[1], mix(0.2, 0.08, t), c); px3[2] = mix(px3[2], mix(0.22, 0.2, t), c);
}
function windows(u, v, id, wide) {
  if (id < 0) return;
  const x = u / 2.6, y = v / 3.1, i = Math.floor(x), j = Math.floor(y), far = clamp(wide * 0.5 * 1.3 - 0.2), q = hash2(i + Math.floor(id + 0.5) * 3.7, j + 1), on = Math.max(Math.abs(fract(x) - 0.5) * 1.5, Math.abs(fract(y) - 0.5) * 1.7) <= 0.45 ? 1 : 0;
  if (q < 0.64) return; const k = mix(on, 0.4, far) * (0.25 + 0.6 * fract(q * 37)), c = q > 0.93 ? [0.62, 0.78, 1] : [1, 0.62, 0.27]; for (let m = 0; m < 3; m++) px3[m] += c[m] * k;
}
function tone() {                                                           // ACESFilmicToneMapping in three.js, exposure 1.15
  const [r, g, b] = px3.map((v) => v * 1.15 / 0.6), f = (v) => (v * (v + 0.0245786) - 0.000090537) / (v * (0.983729 * v + 0.432951) + 0.238081), a = f(0.59719 * r + 0.35458 * g + 0.04823 * b), c = f(0.076 * r + 0.90834 * g + 0.01566 * b), d = f(0.0284 * r + 0.13383 * g + 0.83777 * b);
  set3(clamp(1.60475 * a - 0.53108 * c - 0.07367 * d), clamp(-0.10208 * a + 1.10813 * c - 0.00605 * d), clamp(-0.00327 * a - 0.07276 * c + 1.07602 * d));
}

function render(scene, camera, joy) {
  camera.aspect = W / H; camera.updateProjectionMatrix(); camera.updateMatrixWorld(true); scene.updateMatrixWorld(true);
  const vp = new T.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).elements, z = new Float32Array(w * h).fill(Infinity), px = new Float32Array(w * h * 3), eye = camera.position, tan = Math.tan(camera.fov * Math.PI / 360), dot = 2 * tan / h, fog = scene.fog;
  let on = 1; scene.traverse((o) => { if (o.isHemisphereLight) on = o.intensity / 1.9; });
  light = on;
  const L = [[70, 90, -50, 1.7], [-80, 90, 40, 1.1]].map(([x, y, q, k]) => [new T.Vector3(x, y, q).normalize(), new T.Color('#fff4e0').multiplyScalar(on * k / Math.PI)]), up = new T.Color('#cfdcff').multiplyScalar(on * 1.9 / Math.PI), down = new T.Color('#31502c').multiplyScalar(on * 1.9 / Math.PI);
  // a corner: x, y, z, r, g, b, and three numbers its kind of surface needs
  const PLAIN = 0, RAW = 1, TURF = 2, CARD = 3, CITY = 4, SKY = 5;
  let tris = 0;
  const clip = (c) => { const x = c[0], y = c[1], q = c[2]; return [vp[0] * x + vp[4] * y + vp[8] * q + vp[12], vp[1] * x + vp[5] * y + vp[9] * q + vp[13], vp[3] * x + vp[7] * y + vp[11] * q + vp[15], ...c]; };
  function triangle(a, b, c, kind, side, op, tint, plus) {
    a = clip(a); b = clip(b); c = clip(c); const poly = [], N = 0.3;
    for (const [A, B] of [[a, b], [b, c], [c, a]]) { if (A[2] > N) poly.push(A); if ((A[2] > N) !== (B[2] > N)) { const t = (N - A[2]) / (B[2] - A[2]); poly.push(A.map((v, i) => mix(v, B[i], t))); } }
    for (let f = 1; f + 1 < poly.length; f++) {
      const P = [poly[0], poly[f], poly[f + 1]], X = P.map((p) => (p[0] / p[2] + 1) * w / 2), Y = P.map((p) => (1 - p[1] / p[2]) * h / 2), I = P.map((p) => 1 / p[2]), area = (X[1] - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (Y[1] - Y[0]);
      if (!area || (side === T.FrontSide && area > 0) || (side === T.BackSide && area < 0)) continue;
      const x0 = Math.max(0, Math.floor(Math.min(...X))), x1 = Math.min(w - 1, Math.ceil(Math.max(...X))), y0 = Math.max(0, Math.floor(Math.min(...Y))), y1 = Math.min(h - 1, Math.ceil(Math.max(...Y))); if (x0 > x1 || y0 > y1) continue; tris++;
      const n = P[0].length, v = new Array(n);
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        const e = ((X[1] - x - 0.5) * (Y[2] - y - 0.5) - (X[2] - x - 0.5) * (Y[1] - y - 0.5)) / area, g = ((X[2] - x - 0.5) * (Y[0] - y - 0.5) - (X[0] - x - 0.5) * (Y[2] - y - 0.5)) / area, k = 1 - e - g; if (e < 0 || g < 0 || k < 0) continue;
        const q = e * I[0] + g * I[1] + k * I[2], depth = 1 / q, j = y * w + x; if (kind !== SKY && depth >= z[j]) continue;
        const r0 = e * I[0] / q, r1 = g * I[1] / q, r2 = k * I[2] / q; for (let i = 3; i < n; i++) v[i] = P[0][i] * r0 + P[1][i] * r1 + P[2][i] * r2;
        set3(v[6], v[7], v[8]);
        if (kind === CARD) {
          if (!SHEET) continue; const s = (Math.min(Math.floor((1 - v[10]) * SH), SH - 1) * SW + Math.min(Math.floor(v[9] * SW), SW - 1)) * 4; if (SHEET[s + 3] < 107) continue;
          const l = (SHEET[s] / 255) ** 2.2, m = SHEET[s + 1] / 255, o = SHEET[s + 2] / 255, r = Math.max(1 - m - o, 0) * tint[6]; set3(l * (tint[0] * m + tint[3] * o + 0.8 * r), l * (tint[1] * m + tint[4] * o + 0.86 * r), l * (tint[2] * m + tint[5] * o + r));
        }
        const far = depth * dot;
        if (kind === TURF) turf(v[3], v[5], Math.hypot(far, far * depth / Math.max(eye.y, 0.5))); else if (kind === CITY) windows(v[9], v[10], v[11], far); else if (kind === SKY) { const d = new T.Vector3(v[3], v[4], v[5]).sub(eye).normalize(); clouds(d); }
        if (kind !== RAW && kind !== SKY && depth > fog.near) { const t = Math.min((depth - fog.near) / (fog.far - fog.near), 1); set3(mix(px3[0], fog.color.r, t), mix(px3[1], fog.color.g, t), mix(px3[2], fog.color.b, t)); }
        if (kind !== RAW && kind !== SKY) tone();
        if (plus) { for (let i = 0; i < 3; i++) px[j * 3 + i] = Math.min(px[j * 3 + i] + px3[i], 1); continue; }
        if (op === 1 && kind !== SKY) z[j] = depth; for (let i = 0; i < 3; i++) px[j * 3 + i] = mix(px[j * 3 + i], Math.min(px3[i], 1), op);
      }
    }
  }
  const list = [], v = new T.Vector3(), n = new T.Vector3(), M = new T.Matrix4(), N = new T.Matrix3(), c = new T.Color(), t = new T.Color(); scene.traverseVisible((o) => { if (o.isMesh || o.isPoints) list.push(o); }); list.sort((a, b) => (b.name === 'sky') - (a.name === 'sky') || !!a.material.transparent - !!b.material.transparent || !!a.isPoints - !!b.isPoints);
  for (const o of list) {
    const g = o.geometry, m = o.material, P = g.attributes.position, K = m.vertexColors && g.attributes.color, I = g.index, G = g.attributes.normal, wall = g.attributes.aWall, op = m.transparent ? m.opacity : 1, kind = o.name === 'sky' ? SKY : ['grass', 'pitch'].includes(o.name) ? TURF : wall ? CITY : m.toneMapped === false ? RAW : PLAIN;
    if (o.name === 'crowd') {
      const a = g.attributes.aSeat, k = g.attributes.aSkin;
      for (let i = 0; i < o.count; i++) {
        o.getMatrixAt(i, M); const e = M.elements, x = e[12], y = e[13], q = e[14], size = Math.hypot(e[4], e[5], e[6]), dx = eye.x - x, dy = eye.y - y, dz = eye.z - q, l = Math.hypot(dx, dz), ax = dx / l, az = dz / l, r = Math.hypot(x, q), seat = a.getX(i), luck = seat % 1, back = -(ax * x + az * q) / r < -0.1, up = seat < 2 && joy[a.getY(i)] > luck * 0.6 + 0.08;
        const row = up ? (back ? 5 : fract(luck * 17) < 0.5 ? 2 : 3) : seat > 1 ? (back ? 7 : 6) : back ? 4 : luck > 0.86 ? 1 : 0, s = 0.6 * clamp(dy / Math.hypot(l, dy)), q2 = Math.hypot(1, s), at = (u, f) => { const b = (u - 0.5) * 1.7 * size, H_ = f * 2.75 * size / q2; return [x + az * b - ax * s * H_, y + H_, q - ax * b - az * s * H_, 0, 0, 0, (a.getW(i) + u) / 8, 1 - (row + 1 - f) / 8, 0]; };
        o.getColorAt(i, t); const tint = [t.r, t.g, t.b, k.getX(i), k.getY(i), k.getZ(i), k.getW(i)].map((v) => v * m.color.r), A = at(0, 0), B = at(1, 0), C = at(1, 1), D = at(0, 1); triangle(A, B, C, CARD, T.DoubleSide, 1, tint); triangle(A, C, D, CARD, T.DoubleSide, 1, tint);
      }
      continue;
    }
    for (let q = 0; q < (o.isInstancedMesh ? o.count : 1); q++) {
      if (o.isInstancedMesh) { o.getMatrixAt(q, M); M.premultiply(o.matrixWorld); } else M.copy(o.matrixWorld);
      N.getNormalMatrix(M); c.copy(m.color); if (o.instanceColor) { o.getColorAt(q, t); c.multiply(t); }
      const at = (i) => {
        v.fromBufferAttribute(P, i).applyMatrix4(M); let r = c.r, e = c.g, b = c.b; if (K) { r *= K.getX(i); e *= K.getY(i); b *= K.getZ(i); }
        if (m.isMeshLambertMaterial) { n.fromBufferAttribute(G, i).applyMatrix3(N).normalize(); const u = n.y * 0.5 + 0.5, l = L.map(([d]) => Math.max(n.dot(d), 0)), s = (x) => mix(down[x], up[x], u) + l[0] * L[0][1][x] + l[1] * L[1][1][x]; r *= s('r'); e *= s('g'); b *= s('b'); }
        return wall ? [v.x, v.y, v.z, r, e, b, wall.getX(i), wall.getY(i), wall.getZ(i)] : [v.x, v.y, v.z, r, e, b];
      };
      if (o.isPoints) {
        for (let i = 0; i < P.count; i++) {
          const p = clip(at(i)); if (p[2] < 0.5) continue; const x = Math.round((p[0] / p[2] + 1) * w / 2), y = Math.round((1 - p[1] / p[2]) * h / 2), r = Math.max(1, Math.round(m.sizeAttenuation === false ? SS * m.size : m.size * h / 2 / p[2]));
          const soft = m.transparent && r > 2;
          for (let a = 0; a < r; a++) for (let b = 0; b < r; b++) { const fade = soft ? step(0.5, 0, Math.hypot((a + 0.5) / r - 0.5, (b + 0.5) / r - 0.5)) : 1; if (!fade) continue; const X = soft ? x + a - (r >> 1) : x + a, Y = soft ? y + b - (r >> 1) : y + b, j = Y * w + X; if (X >= 0 && Y >= 0 && X < w && Y < h && p[2] < z[j]) for (let k = 0; k < 3; k++) px[j * 3 + k] = Math.min(px[j * 3 + k] + p[6 + k] * fade, 1); }
        }
        continue;
      }
      for (let i = 0, k = I ? I.count : P.count; i < k; i += 3) triangle(...[0, 1, 2].map((j) => at(I ? I.getX(i + j) : i + j)), kind, m.side, op, null, m.blending === T.AdditiveBlending);
    }
  }
  for (const [tx, tz] of TOWERS) {                                          // the glow round the lamps
    const p = clip([tx * 0.98, 68.8, tz * 0.98]); if (p[2] < 1) continue; const x = (p[0] / p[2] + 1) * w / 2, y = (1 - p[1] / p[2]) * h / 2, R = 29 / (p[2] * tan) * h / 2;
    for (let Y = Math.max(0, Math.floor(y - R)); Y < Math.min(h, y + R); Y++) for (let X = Math.max(0, Math.floor(x - R)); X < Math.min(w, x + R); X++) { const q = Math.hypot(X - x, Y - y) / R, j = Y * w + X; if (q >= 1 || z[j] < p[2] - 14) continue; const k = 0.75 * (q < 0.18 ? mix(1, 0.42, q / 0.18) : q < 0.5 ? mix(0.42, 0.1, (q - 0.18) / 0.32) : mix(0.1, 0, (q - 0.5) / 0.5)); px[j * 3] += 0.74 * k; px[j * 3 + 1] += 0.81 * k; px[j * 3 + 2] += k; }
  }
  const o = new Uint8Array(W * H * 3), g = (x) => 255 * Math.min(1, x) ** (1 / 2.2);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) for (let k = 0; k < 3; k++) { let s = 0; for (let a = 0; a < SS; a++) for (let b = 0; b < SS; b++) s += Math.min(px[((y * SS + a) * w + x * SS + b) * 3 + k], 1); o[(y * W + x) * 3 + k] = g(s / SS / SS); }
  return [o, tris];
}
const cols = COLS, rows = Math.ceil(shots.length / cols), S = new Uint8Array(W * cols * H * rows * 3);
let s_ = 3; const rng = () => { s_ = (s_ * 1664525 + 1013904223) >>> 0; return s_ / 2 ** 32; };
let i = 0;
for (const s of shots) {
  const W3 = world(T, {crowd: s.crowd || (SMALL ? 13000 : 18000), small: SMALL, calm: !!s.calm}); if (s.mode) W3.mode(s.mode); if (s.win != null) W3.win(s.win);
  W3.camera.aspect = W / H;
  if (s.face) {                                                             // a ball of The Last Over: {d: the ball, o: what became of it, at: when he swung}; t is seconds after release
    const {d, o, at} = s.face; W3.set(d.field, s.side || 0, s.who); if (s.t != null) W3.bowlTo(d, {side: s.side || 0});
    const clock = () => (W3.clock() == null ? 99 : W3.clock());
    while (s.t != null && clock() < s.t) { W3.frame(1 / 60); if (o && W3.waiting() && clock() >= (at == null ? d.arrive : at)) W3.hit(o, at); }
    if (s.t == null) W3.frame(1 / 60);
  } else if (s.e) { s_ = s.seed || 3; W3.bowl(s.e, {side: s.side || 0, spin: s.spin}, rng); let n = 0; const p = W3.state().now.p; const at = s.t != null ? s.t : s.c != null ? (p.contact || .78) + s.c : p.end - s.end; while (W3.state().now && W3.state().now.t < at && n++ < 900) W3.frame(1 / 60); }
  else for (let t = 0; t < (s.t || 4); t += .05) W3.frame(.05);
  if (s.cam) { W3.camera.position.set(...s.cam); W3.camera.fov = s.fov || 40; W3.camera.lookAt(...s.look); }
  const [img, tris] = render(W3.scene, W3.camera, s.joy || (W3.joy ? W3.joy() : [0, 0])); console.log(i, tris, 'triangles', JSON.stringify(W3.camera.position.toArray().map((v) => +v.toFixed(1))));
  const ox = (i % cols) * W, oy = Math.floor(i / cols) * H; for (let y = 0; y < H; y++) S.set(img.subarray(y * W * 3, (y + 1) * W * 3), ((oy + y) * W * cols + ox) * 3); i++;
}
const cw = W * cols, ch = H * rows, raw = Buffer.alloc((cw * 3 + 1) * ch); for (let y = 0; y < ch; y++) Buffer.from(S.buffer, y * cw * 3, cw * 3).copy(raw, y * (cw * 3 + 1) + 1);
const tab = Array.from({length: 256}, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; }), crc = (b) => { let c = ~0; for (const x of b) c = tab[(c ^ x) & 255] ^ (c >>> 8); return ~c >>> 0; };
const chunk = (t, d) => { const b = Buffer.concat([Buffer.from(t), d]), l = Buffer.alloc(4), c = Buffer.alloc(4); l.writeUInt32BE(d.length); c.writeUInt32BE(crc(b)); return Buffer.concat([l, b, c]); }, hd = Buffer.alloc(13); hd.writeUInt32BE(cw, 0); hd.writeUInt32BE(ch, 4); hd[8] = 8; hd[9] = 2;
writeFileSync(out, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', hd), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
