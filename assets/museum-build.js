// The Long Room's walls, lamps and exhibits as plain lists of triangles, each corner already lit. No three.js and no page code: Node builds and checks
// every room (scripts/test_museum.js). assets/museum-scene.js puts the lists on the graphics card, assets/museum-core.js says where things stand.
//
// Light is worked out once, here, from as many lamps as a room likes, so drawing a frame costs the same whatever the light: no lights and no shadows
// are left for the graphics card. Colours are linear light; a corner that glows by itself keeps its colour whatever falls on it.
//
// Some rooms are modelled and lit in Blender instead (blender/museum_models.py; the files are in assets/museum/). `unpack` reads one, and build() then
// adds only what the data decides: the exhibits, the stars, the studs and the words, lit by the same baked light.

const TAU = 2 * Math.PI, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, ease = (t) => t * t * (3 - 2 * t);
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a) => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }, along = (a, b, t) => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)];
export const ink = (hex, k = 1) => [1, 3, 5].map((i) => k * (parseInt(hex.slice(i, i + 2), 16) / 255) ** 2.2);
const shade = (c, k) => c.map((x) => x * k);

// ---------- a list of triangles, and the shapes that go into it ----------
export function kit() {
  const P = [], N = [], C = [], S = [], U = [], I = [];
  let col = [1, 1, 1], gloss = 0, metal = 0, glow = 0, at = [0, 0, 0], cy = 1, sy = 0, size = 1;
  const me = {
    P, N, C, S, U, I,
    paint(c, g = 0, m = 0, e = 0) { col = typeof c === 'string' ? ink(c) : c; gloss = g; metal = m; glow = e; return me; },
    // Everything after this stands at (x, y, z), turned by `yaw` and `k` times as big
    stand(x = 0, y = 0, z = 0, yaw = 0, k = 1) { at = [x, y, z]; cy = Math.cos(yaw); sy = Math.sin(yaw); size = k; return me; },
    spin: (p) => [p[0] * cy + p[2] * sy, p[1], -p[0] * sy + p[2] * cy],
    place(p) { const q = me.spin(p); return [at[0] + size * q[0], at[1] + size * q[1], at[2] + size * q[2]]; },
    dot(p, n, uv, c = col) { const q = me.place(p), m = me.spin(n); P.push(q[0], q[1], q[2]); N.push(m[0], m[1], m[2]); C.push(c[0], c[1], c[2]); S.push(gloss, metal, glow); U.push(uv ? uv[0] : 0, uv ? uv[1] : 0); return P.length / 3 - 1; },
    tri(a, b, c) { I.push(a, b, c); return me; },
    // A flat piece from corner p along u and v, cut into nu by nv, facing u x v
    sheet(p, u, v, nu = 1, nv = 1, uv = null, hole = null) {
      const n = unit(cross(u, v)), first = P.length / 3;
      for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) { const a = i / nu, b = j / nv; me.dot([p[0] + u[0] * a + v[0] * b, p[1] + u[1] * a + v[1] * b, p[2] + u[2] * a + v[2] * b], n, uv ? [uv[0] + a * uv[2], uv[1] + b * uv[3]] : null); }
      for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { if (hole && hole((i + 0.5) / nu, (j + 0.5) / nv)) continue; const k = first + j * (nu + 1) + i; I.push(k, k + 1, k + nu + 2, k, k + nu + 2, k + nu + 1); }
      return me;
    },
    // A box standing on (x, y, z), w across, h tall, d deep; `cut` is the length its big faces are cut to, so light can change across them
    box(x, y, z, w, h, d, cut = 9) {
      const a = x - w / 2, b = x + w / 2, c = z - d / 2, e = z + d / 2, t = y + h, k = (l) => Math.max(1, Math.ceil(l / cut));
      me.sheet([a, y, e], [w, 0, 0], [0, h, 0], k(w), k(h)).sheet([b, y, c], [-w, 0, 0], [0, h, 0], k(w), k(h)).sheet([b, y, e], [0, 0, -d], [0, h, 0], k(d), k(h)).sheet([a, y, c], [0, 0, d], [0, h, 0], k(d), k(h));
      return me.sheet([a, t, e], [w, 0, 0], [0, 0, -d], k(w), k(d)).sheet([a, y, c], [w, 0, 0], [0, 0, d], k(w), k(d));
    },
    // A shape turned on a lathe about the upright through (x, z): list of [radius, height], bottom first. Neighbours at one height make a flat ring.
    turn(x, z, list, seg = 24, colour = null, smooth = true) {
      const rows = [];
      for (let i = 0; i + 1 < list.length; i++) {
        const [r0, y0] = list[i], [r1, y1] = list[i + 1], l = Math.hypot(r1 - r0, y1 - y0) || 1, here = [(y1 - y0) / l, (r0 - r1) / l];
        rows.push([r0, y0, here, i], [r1, y1, here, i + 1]);
      }
      if (smooth) for (let i = 1; i + 1 < rows.length; i += 2) { const a = rows[i][2], b = rows[i + 1][2]; if (a[0] * b[0] + a[1] * b[1] > 0.55) { const m = [a[0] + b[0], a[1] + b[1]], l = Math.hypot(...m); rows[i][2] = rows[i + 1][2] = [m[0] / l, m[1] / l]; } }
      for (let i = 0; i < rows.length; i += 2) {
        const first = P.length / 3;
        for (const [r, y, n, k] of [rows[i], rows[i + 1]]) for (let j = 0; j <= seg; j++) { const a = j / seg * TAU, s = Math.sin(a), c = Math.cos(a); me.dot([x + r * s, y, z + r * c], [n[0] * s, n[1], n[0] * c], null, colour ? colour(j / seg, k) : col); }
        for (let j = 0; j < seg; j++) { const a = first + j, b = a + seg + 1; I.push(a, a + 1, b + 1, a, b + 1, b); }
      }
      return me;
    },
    tube(x, y, z, r, h, seg = 20) { return me.turn(x, z, [[0, y], [r, y], [r, y + h], [0, y + h]], seg); },
    ball(x, y, z, r, seg = 18, rings = 12, colour = null) {
      const first = P.length / 3, [rx, ry, rz] = Array.isArray(r) ? r : [r, r, r];
      for (let j = 0; j <= rings; j++) for (let i = 0; i <= seg; i++) { const b = j / rings * Math.PI, a = i / seg * TAU, d = [Math.sin(b) * Math.sin(a), -Math.cos(b), Math.sin(b) * Math.cos(a)]; me.dot([x + rx * d[0], y + ry * d[1], z + rz * d[2]], unit([d[0] / rx, d[1] / ry, d[2] / rz]), null, colour ? colour(d) : col); }
      for (let j = 0; j < rings; j++) for (let i = 0; i < seg; i++) { const a = first + j * (seg + 1) + i, b = a + seg + 1; if (j) I.push(a, a + 1, b + 1); if (j < rings - 1) I.push(a, b + 1, b); }
      return me;
    },
    // A round bar from a to b, r0 thick at a and r1 at b, with flat ends
    rod(a, b, r0, r1 = r0, seg = 10) {
      const w = unit(sub(b, a)), u = unit(cross(Math.abs(w[1]) > 0.9 ? [1, 0, 0] : [0, 1, 0], w)), v = cross(w, u), first = P.length / 3;
      for (const [p, r] of [[a, r0], [b, r1]]) for (let j = 0; j <= seg; j++) { const t = j / seg * TAU, n = [0, 1, 2].map((k) => u[k] * Math.cos(t) + v[k] * Math.sin(t)); me.dot([p[0] + r * n[0], p[1] + r * n[1], p[2] + r * n[2]], n); }
      for (let j = 0; j < seg; j++) { const p = first + j, q = p + seg + 1; I.push(p, p + 1, q + 1, p, q + 1, q); }
      for (const [p, r, s] of [[a, r0, -1], [b, r1, 1]]) if (r > 0.004) { const n = shade(w, s), c = me.dot(p, n); for (let j = 0; j <= seg; j++) { const t = j / seg * TAU; me.dot([0, 1, 2].map((k) => p[k] + r * (u[k] * Math.cos(t) + v[k] * Math.sin(t))), n); if (j) { if (s > 0) I.push(c, c + j, c + j + 1); else I.push(c, c + j + 1, c + j); } } }
      return me;
    },
    // A slab with an outline: points [x, y] anticlockwise seen from +z, d thick, middle at z. The outline must be star-shaped about its centre.
    slab(x, y, z, pts, d) {
      const c = [0, 1].map((k) => pts.reduce((s, p) => s + p[k], 0) / pts.length);
      for (const s of [1, -1]) { const m = me.dot([x + c[0], y + c[1], z + s * d / 2], [0, 0, s]); pts.forEach((p) => me.dot([x + p[0], y + p[1], z + s * d / 2], [0, 0, s])); pts.forEach((_, i) => { const a = m + 1 + i, b = m + 1 + (i + 1) % pts.length; if (s > 0) I.push(m, a, b); else I.push(m, b, a); }); }
      pts.forEach((p, i) => { const q = pts[(i + 1) % pts.length], n = unit([q[1] - p[1], p[0] - q[0], 0]), a = me.dot([x + p[0], y + p[1], z + d / 2], n), b = me.dot([x + q[0], y + q[1], z + d / 2], n), e = me.dot([x + q[0], y + q[1], z - d / 2], n), f = me.dot([x + p[0], y + p[1], z - d / 2], n); I.push(a, f, e, a, e, b); });
      return me;
    },
    // Another list's triangles, stood where this one stands
    copy(o, tilt = null) { const first = P.length / 3; for (let i = 0; i < o.P.length; i += 3) { let p = [o.P[i], o.P[i + 1], o.P[i + 2]], n = [o.N[i], o.N[i + 1], o.N[i + 2]]; if (tilt) { p = tilt(p); n = tilt(n, true); } me.dot(p, n, null, o.C.length ? o.C.slice(i, i + 3) : col); } for (const i of o.I) I.push(first + i); return me; },
  };
  return me;
}
const about = (axis, a, o = [0, 0, 0]) => { const c = Math.cos(a), s = Math.sin(a), [i, j] = axis === 'x' ? [1, 2] : axis === 'z' ? [0, 1] : [2, 0]; return (p, way) => { const q = way ? p.slice() : sub(p, o), r = q.slice(); r[i] = c * q[i] - s * q[j]; r[j] = s * q[i] + c * q[j]; return way ? r : [r[0] + o[0], r[1] + o[1], r[2] + o[2]]; }; };

// ---------- a room from Blender ----------
const bytes = (t) => { const s = atob(t), a = new Uint8Array(s.length); for (let i = 0; i < a.length; i++) a[i] = s.charCodeAt(i); return a; };
function shapeOf(o) { return {size: o.size, p: new Int16Array(bytes(o.p).buffer), n: new Int8Array(bytes(o.n).buffer), c: bytes(o.c), s: bytes(o.s), i: new Uint16Array(bytes(o.i).buffer), e: o.e ? bytes(o.e) : null}; }
// What museum_pack.py wrote, with every shape stood where it goes; z0 is where the room begins. shared: the shapes used in more than one room.
export function unpack(d, shared, z0) {
  const shapes = {}, get = (k) => shapes[k] || (shapes[k] = shapeOf(d.shapes[k] || shared[k])), light = bytes(d.light), list = d.puts.map((q) => [get(q[0]), q]), many = (f) => list.reduce((a, q) => a + f(q[0]), 0), n = many((o) => o.p.length / 3);
  if (light.length !== 3 * n) throw new Error(`light for ${light.length / 3} corners of ${n}`);
  const solid = {position: new Float32Array(3 * n), normal: new Int8Array(3 * n), color: new Float32Array(3 * n), shine: new Uint8Array(3 * n), index: new Uint32Array(many((o) => o.i.length))}; let v = 0, t = 0;
  for (const [o, [, x, y, z, yaw, kx, ky, kz, r, g, b]] of list) {
    const c = Math.cos(yaw), s = Math.sin(yaw), K = [kx, ky, kz].map((k) => k * o.size / 32767), tint = [r, g, b], m = o.p.length / 3, flip = kx * ky * kz < 0;
    for (let i = 0; i < m; i++) {
      const j = 3 * i, q = 3 * (v + i), px = o.p[j] * K[0], pz = o.p[j + 2] * K[2], a = [o.n[j] / kx, o.n[j + 1] / ky, o.n[j + 2] / kz], l = 127 / (Math.hypot(...a) || 1);
      solid.position[q] = x + px * c + pz * s; solid.position[q + 1] = y + o.p[j + 1] * K[1]; solid.position[q + 2] = z0 + z - px * s + pz * c;
      solid.normal[q] = Math.round(l * (a[0] * c + a[2] * s)); solid.normal[q + 1] = Math.round(l * a[1]); solid.normal[q + 2] = Math.round(l * (a[2] * c - a[0] * s));
      for (let k = 0; k < 3; k++) { solid.color[q + k] = (o.c[j + k] / 255) ** 2 * tint[k] * (light[q + k] / 255) ** 2 * d.top; solid.shine[q + k] = o.s[j + k]; }
    }
    for (let i = 0; i < o.i.length; i += 3) { solid.index[t++] = v + o.i[i]; solid.index[t++] = v + o.i[i + (flip ? 2 : 1)]; solid.index[t++] = v + o.i[i + (flip ? 1 : 2)]; }
    v += m;
  }
  const own = (o, bright) => { if (!o) return null; const q = shapeOf(o), m = q.p.length / 3, out = {position: new Float32Array(3 * m), normal: q.n, color: new Float32Array(3 * m), shine: new Uint8Array(3 * m), index: new Uint32Array(q.i)}; for (let i = 0; i < 3 * m; i++) { out.position[i] = q.p[i] * q.size / 32767 + (i % 3 === 2 ? z0 : 0); out.color[i] = (q.c[i] / 255) ** 2 * (bright ? q.e[Math.floor(i / 3)] / 255 * 8 : 1); } return out; };
  const flats = d.flats.map((f) => { const m = f.p.length / 3, by = (a) => Float32Array.from({length: 3 * m}, (_, i) => a[i % 3]); return {role: f.role, rect: f.rect, position: Float32Array.from(f.p, (x, i) => (i % 3 === 2 ? x + z0 : x)), normal: Int8Array.from(f.n, (x) => Math.round(127 * x)), color: by(f.c), shine: Uint8Array.from({length: 3 * m}, (_, i) => Math.round(i % 3 === 2 ? 16 * f.s[2] : 255 * f.s[i % 3])), uv: new Float32Array(f.at), spot: new Float32Array(f.uv), index: new Uint32Array(f.i)}; });
  const at = (l) => [l[0], l[1], l[2] + z0], P = d.probe;
  return {plan: d.plan, solid, flats, glow: own(d.glow, true), glass: own(d.glass), map: d.map, env: d.env, eye: at(d.eye), sky: d.sky, probe: {n: P.n, lo: at(P.lo), hi: at(P.hi), v: Float32Array.from(bytes(P.v), (x) => (x / 255) ** 2 * P.top)}, lamps: d.lamps.map((l) => ({p: at(l), c: l.slice(3, 6), r: l[6]})), halos: d.halos.map((l) => ({p: at(l), c: l.slice(3, 6), size: l[6]})), shafts: d.shafts.map((l) => ({...l, p: at(l.p), to: at(l.to)}))};
}
// The light in the air at p that a surface facing n would catch: six ways at each point of a grid, mixed
export function airLight(g, p, n) {
  const at = [0, 1, 2].map((k) => clamp((p[k] - g.lo[k]) / (g.hi[k] - g.lo[k]), 0, 1) * (g.n[k] - 1)), a = at.map((x, k) => Math.min(Math.floor(x), g.n[k] - 2)), f = at.map((x, k) => x - a[k]), L = [0, 0, 0];
  for (let c = 0; c < 8; c++) {
    const w = (c & 1 ? f[0] : 1 - f[0]) * (c & 2 ? f[1] : 1 - f[1]) * (c & 4 ? f[2] : 1 - f[2]); if (w < 1e-4) continue;
    const q = 18 * (((a[0] + (c & 1)) * g.n[1] + a[1] + (c >> 1 & 1)) * g.n[2] + a[2] + (c >> 2));
    for (let k = 0; k < 3; k++) { const m = w * n[k] * n[k], o = q + 6 * k + (n[k] < 0 ? 3 : 0); L[0] += m * g.v[o]; L[1] += m * g.v[o + 1]; L[2] += m * g.v[o + 2]; }
  }
  return L;
}

// ---------- light ----------
// room: {sky, ground (light from above and below), lamps: [{p, c, r}], box: walls that darken the corners near them, block: upright things that cast a
// shadow on the floor}
function lightAt(room, p, n, corners = true) {
  if (room.air) return airLight(room.air, p, n);
  const up = n[1] * 0.5 + 0.5, L = [0, 1, 2].map((k) => mix(room.ground[k], room.sky[k], up));
  if (corners && room.box) {
    const [x0, x1, y0, y1, z0, z1] = room.box, d = (v) => 1 - 0.55 * Math.exp(-Math.max(0, v) / 0.45);
    const k = (n[0] > 0.5 ? 1 : d(p[0] - x0)) * (n[0] < -0.5 ? 1 : d(x1 - p[0])) * (n[1] > 0.5 ? 1 : d(p[1] - y0)) * (n[1] < -0.5 || room.open ? 1 : d(y1 - p[1])) * (n[2] < -0.5 ? 1 : d(z0 - p[2])) * (n[2] > 0.5 ? 1 : d(p[2] - z1));
    L[0] *= k; L[1] *= k; L[2] *= k;
  }
  for (const l of room.lamps) {
    const v = sub(l.p, p), d2 = dot(v, v), d = Math.sqrt(d2) || 1, face = dot(n, v) / d;
    let k = Math.max(0, face * 0.86 + 0.14) / (1 + d2 / (l.r * l.r));
    if (l.dir) k *= ease(clamp((-dot(v, l.dir) / d - l.wide) / (1 - l.wide) * 1.6, 0, 1));
    if (k > 0.002) { L[0] += l.c[0] * k; L[1] += l.c[1] * k; L[2] += l.c[2] * k; }
  }
  return L;
}
export function bake(k, room, corners = true) {
  const out = new Float32Array(k.C.length);
  for (let i = 0; i < k.C.length; i += 3) {
    const g = k.S[i + 2], L = g ? [g, g, g] : lightAt(room, [k.P[i], k.P[i + 1], k.P[i + 2]], [k.N[i], k.N[i + 1], k.N[i + 2]], corners);
    out[i] = k.C[i] * L[0]; out[i + 1] = k.C[i + 1] * L[1]; out[i + 2] = k.C[i + 2] * L[2];
  }
  const byte = (a, m) => a.map((x) => Math.round(m * x));
  return {position: new Float32Array(k.P), normal: new Int8Array(byte(k.N, 127)), color: out, shine: new Uint8Array(k.S.map((x, i) => (i % 3 === 2 ? 0 : Math.round(255 * x)))), uv: new Float32Array(k.U), index: new Uint32Array(k.I)};
}
// Light on the floor as a picture, w by h dots over the box, with soft shadows under what stands there. Kept as the square root of a quarter.
export function floorLight(room, w, h) {
  const [x0, x1, , , z0, z1] = room.box, out = new Uint8Array(w * h * 4), up = [0, 1, 0];
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const p = [mix(x0, x1, (i + 0.5) / w), 0.01, mix(z0, z1, (j + 0.5) / h)];
    const lit = {...room, lamps: room.lamps.filter((l) => { l.k = 1; for (const b of room.block) { const dx = l.p[0] - p[0], dz = l.p[2] - p[2], ll = dx * dx + dz * dz, t = clamp(((b.x - p[0]) * dx + (b.z - p[2]) * dz) / (ll || 1), 0, 1), y = t * l.p[1]; if (y > (b.top || 3)) continue; const d = Math.hypot(p[0] + t * dx - b.x, p[2] + t * dz - b.z); l.k *= clamp((d - b.r * 0.55) / (b.r * 0.9), 0.12, 1); } return l.k > 0.02; }).map((l) => (l.k < 1 ? {...l, c: shade(l.c, l.k)} : l))};
    const L = lightAt(lit, p, up);
    let near = 1; for (const b of room.block) near *= 1 - 0.5 * Math.exp(-Math.max(0, Math.hypot(p[0] - b.x, p[2] - b.z) - b.r) / 0.16);
    for (let c = 0; c < 3; c++) out[4 * (j * w + i) + c] = clamp(255 * Math.sqrt(L[c] * near / 4), 0, 255);
    out[4 * (j * w + i) + 3] = 255;
  }
  return {data: out, w, h};
}

// ---------- the two statues ----------
// Each is one smooth skin round a set of bars and balls (surface nets on a grid), so limbs run into each other as they do in bronze. They are the same
// in every room and look like nobody.
const bar = (a, b, r0, r1 = r0) => { const d = sub(b, a), l = dot(d, d); return (p) => { const q = sub(p, a), t = clamp(dot(q, d) / l, 0, 1); return Math.hypot(q[0] - t * d[0], q[1] - t * d[1], q[2] - t * d[2]) - mix(r0, r1, t); }; };
const egg = (c, r) => (p) => { const q = [(p[0] - c[0]) / r[0], (p[1] - c[1]) / r[1], (p[2] - c[2]) / r[2]], l = Math.hypot(...q), g = Math.hypot(q[0] / r[0], q[1] / r[1], q[2] / r[2]); return g ? l * (l - 1) / g : -Math.min(...r); };
// A board from a to b: `wide` across `side`, `thick` through
const board = (a, b, side, wide, thick, round = 0.012) => { const m = along(a, b, 0.5), w = unit(sub(b, a)), l = Math.hypot(...sub(b, a)) / 2, u = unit(sub(side, shade(w, dot(side, w)))), v = cross(w, u); return (p) => { const q = sub(p, m), d = [Math.abs(dot(q, w)) - l, Math.abs(dot(q, u)) - wide, Math.abs(dot(q, v)) - thick]; return Math.hypot(...d.map((x) => Math.max(x, 0))) + Math.min(Math.max(...d), 0) - round; }; };
const melt = (parts, k) => (p) => { let d = 9; for (const f of parts) { const e = f(p), h = Math.max(k - Math.abs(d - e), 0) / k; d = Math.min(d, e) - h * h * k / 4; } return d; };
const BATTER = () => {
  const body = melt([
    bar([-0.02, 0.98, 0.01], [0.09, 1.18, 0.03], 0.125, 0.13), egg([0.13, 1.3, 0.04], [0.17, 0.2, 0.135]), bar([0.2, 1.42, 0.04], [0.29, 1.53, 0.07], 0.062, 0.055),   // trunk and neck
    bar([0.09, 0.93, 0], [0.43, 0.56, 0.05], 0.1, 0.078), bar([0.43, 0.56, 0.05], [0.43, 0.13, 0.03], 0.075, 0.052), bar([0.42, 0.05, 0.02], [0.64, 0.045, 0.08], 0.05, 0.04),                                    // front leg
    bar([-0.1, 0.94, 0.02], [-0.32, 0.55, 0.07], 0.1, 0.074), bar([-0.32, 0.55, 0.07], [-0.63, 0.2, 0.02], 0.07, 0.05), bar([-0.66, 0.15, 0.02], [-0.55, 0.045, 0.1], 0.048, 0.04),                              // back leg
    bar([0.33, 1.38, -0.03], [0.6, 1.5, 0.06], 0.068, 0.052), bar([0.6, 1.5, 0.06], [0.68, 1.41, 0.31], 0.05, 0.04), bar([-0.01, 1.37, 0.09], [0.27, 1.2, 0.3], 0.068, 0.05), bar([0.27, 1.2, 0.3], [0.6, 1.33, 0.34], 0.05, 0.04),   // arms
  ], 0.07);
  const hands = melt([egg([0.69, 1.4, 0.35], [0.06, 0.06, 0.055]), egg([0.63, 1.33, 0.36], [0.06, 0.055, 0.055])], 0.03);
  const pads = [board([0.5, 0.68, 0.06], [0.5, 0.12, 0.04], [0, 0, 1], 0.075, 0.03, 0.03), board([-0.28, 0.63, 0.1], [-0.56, 0.22, 0.07], [0, 0, 1], 0.07, 0.028, 0.028)];
  const head = melt([egg([0.36, 1.66, 0.1], [0.1, 0.125, 0.092]), egg([0.35, 1.73, 0.1], [0.115, 0.085, 0.108])], 0.02), peak = board([0.42, 1.715, 0.11], [0.54, 1.69, 0.13], [0, 0, 1], 0.07, 0.004, 0.008);
  const up = unit([0.5, 0.86, -0.12]), g = [0.6, 1.27, 0.36], on = (t) => [g[0] + up[0] * t, g[1] + up[1] * t, g[2] + up[2] * t];
  const bat = [bar(on(0), on(0.36), 0.019), board(on(0.36), on(0.94), [0.35, 0, 0.94], 0.052, 0.014, 0.01)];
  return melt([body, hands, ...pads, head, peak, ...bat], 0.016);
};
const BOWLER = () => {
  const body = melt([
    bar([0, 1.0, 0], [0, 1.2, 0], 0.125, 0.128), egg([0.0, 1.36, 0], [0.135, 0.2, 0.17]), bar([0.02, 1.5, 0.0], [0.07, 1.6, -0.03], 0.062, 0.055),
    bar([0.05, 0.96, -0.08], [0.34, 0.6, -0.07], 0.1, 0.074), bar([0.34, 0.6, -0.07], [0.6, 0.14, -0.06], 0.072, 0.05), bar([0.6, 0.06, -0.06], [0.8, 0.1, -0.05], 0.048, 0.038),
    bar([-0.05, 0.96, 0.08], [-0.3, 0.6, 0.1], 0.1, 0.074), bar([-0.3, 0.6, 0.1], [-0.68, 0.33, 0.1], 0.07, 0.05), bar([-0.71, 0.29, 0.1], [-0.68, 0.1, 0.11], 0.046, 0.036),
    bar([0.0, 1.47, 0.17], [0.03, 1.78, 0.22], 0.066, 0.05), bar([0.03, 1.78, 0.22], [0.1, 2.06, 0.2], 0.048, 0.035), bar([0.03, 1.45, -0.17], [0.3, 1.5, -0.3], 0.066, 0.05), bar([0.3, 1.5, -0.3], [0.46, 1.27, -0.24], 0.048, 0.035),
  ], 0.07);
  const hands = [egg([0.12, 2.1, 0.2], [0.042, 0.055, 0.035]), egg([0.48, 1.23, -0.23], [0.04, 0.05, 0.035])], head = melt([egg([0.11, 1.73, -0.04], [0.1, 0.125, 0.092]), egg([0.09, 1.79, -0.04], [0.108, 0.075, 0.102])], 0.03);
  return melt([body, ...hands, head, egg([0.16, 2.185, 0.2], [0.04, 0.04, 0.04])], 0.02);
};
export function skin(f, lo, hi, cell) {
  const n = lo.map((a, i) => Math.ceil((hi[i] - a) / cell) + 1), [nx, ny, nz] = n, D = new Float32Array(nx * ny * nz).fill(1), at = (i, j, k) => i + nx * (j + ny * k), pos = (i, j, k) => [lo[0] + i * cell, lo[1] + j * cell, lo[2] + k * cell], B = 5;
  for (let k = 0; k < nz; k += B) for (let j = 0; j < ny; j += B) for (let i = 0; i < nx; i += B) {
    if (f(pos(i + 2, j + 2, k + 2)) > cell * B * 1.3) continue;                    // nothing of the figure in this block
    for (let c = k; c < Math.min(nz, k + B); c++) for (let b = j; b < Math.min(ny, j + B); b++) for (let a = i; a < Math.min(nx, i + B); a++) D[at(a, b, c)] = f(pos(a, b, c));
  }
  const spot = new Int32Array(nx * ny * nz).fill(-1), P = [], N = [], I = [];
  for (let k = 0; k < nz - 1; k++) for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    let m = 0, x = 0, y = 0, z = 0;
    for (let e = 0; e < 12; e++) {                                                 // the twelve edges of the cube
      const axis = e >> 2, u = e & 1, v = (e >> 1) & 1, a = axis === 0 ? [0, u, v] : axis === 1 ? [u, 0, v] : [u, v, 0], b = a.slice(); b[axis] = 1;
      const da = D[at(i + a[0], j + a[1], k + a[2])], db = D[at(i + b[0], j + b[1], k + b[2])];
      if (da < 0 !== db < 0) { const t = da / (da - db); x += a[0] + t * (b[0] - a[0]); y += a[1] + t * (b[1] - a[1]); z += a[2] + t * (b[2] - a[2]); m++; }
    }
    if (!m) continue;
    const p = [lo[0] + (i + x / m) * cell, lo[1] + (j + y / m) * cell, lo[2] + (k + z / m) * cell], h = cell * 0.6;
    spot[at(i, j, k)] = P.length / 3; P.push(...p);
    N.push(...unit([0, 1, 2].map((q) => { const a = p.slice(), b = p.slice(); a[q] += h; b[q] -= h; return f(a) - f(b); })));
  }
  const quad = (a, b, c, d, flip) => { if (Math.min(a, b, c, d) < 0) return; if (flip) I.push(a, d, c, a, c, b); else I.push(a, b, c, a, c, d); };
  for (let k = 1; k < nz - 1; k++) for (let j = 1; j < ny - 1; j++) for (let i = 1; i < nx - 1; i++) {
    const d = D[at(i, j, k)] < 0;
    if (d !== D[at(i + 1, j, k)] < 0) quad(spot[at(i, j - 1, k - 1)], spot[at(i, j, k - 1)], spot[at(i, j, k)], spot[at(i, j - 1, k)], !d);
    if (d !== D[at(i, j + 1, k)] < 0) quad(spot[at(i - 1, j, k - 1)], spot[at(i - 1, j, k)], spot[at(i, j, k)], spot[at(i, j, k - 1)], !d);
    if (d !== D[at(i, j, k + 1)] < 0) quad(spot[at(i - 1, j - 1, k)], spot[at(i, j - 1, k)], spot[at(i, j, k)], spot[at(i - 1, j, k)], !d);
  }
  return {P, N, C: [], I};
}
const made = {};
export const statue = (who, cell = 0.027) => made[who + cell] || (made[who + cell] = who === 'batter' ? skin(BATTER(), [-0.82, -0.02, -0.28], [1.22, 2.24, 0.56], cell) : skin(BOWLER(), [-0.86, -0.02, -0.46], [0.94, 2.32, 0.42], cell));

// ---------- how each room looks: decoration, chosen by hand ----------
// Lamps: `row` hangs two lines of them; c is their light, r how far it carries.
export const LOOKS = [
  {name: 'gaslight', wall: '#2c4a3b', pattern: 'damask', low: '#4a2a18', trim: '#6b4022', roof: '#8d7a55', beam: '#4a2b19', metal: '#d9a441', star: '#ffd98a', plinth: '#3b2114', bronze: '#a8733c', floor: 'herring', a: '#6a4327', b: '#54331d', shine: 0.5, sky: [0.1, 0.08, 0.06], ground: [0.09, 0.055, 0.035],
    lamp: 'gas', light: [1.5, 0.86, 0.38], r: 2.7, haze: [0.05, 0.028, 0.012], bricks: ['#8f4a30', '#c9a36a', '#a65b3a', '#dcc08a', '#7d3a28', '#b98a55'], accent: '#e8b04b', text: '#f3d9a4', back: '#24140b'},
  {name: 'skylight', wall: '#7e2f35', pattern: 'stripe', low: '#e9dfca', trim: '#f3ead6', roof: '#e8dcc2', beam: '#f6eedc', metal: '#c89b45', star: '#ffe2a0', plinth: '#e6dcc8', bronze: '#6f7f6a', floor: 'check', a: '#e6ddca', b: '#7b3b3b', shine: 0.7, sky: [0.3, 0.29, 0.27], ground: [0.2, 0.17, 0.14],
    lamp: 'glassroof', light: [0.95, 0.94, 0.88], r: 3.6, haze: [0.16, 0.13, 0.1], bricks: ['#e8dcc2', '#8e3a3e', '#d2b98c', '#b55d55', '#f4ecda', '#70262c'], accent: '#c89b45', text: '#5a1f24', back: '#f3ead6'},
  {name: 'deco', wall: '#0f3b40', pattern: 'fan', low: '#15110d', trim: '#d8a94a', roof: '#171310', beam: '#cfa04a', metal: '#e6b85a', star: '#ffe08a', plinth: '#14110f', bronze: '#d9a441', floor: 'deco', a: '#16130f', b: '#d9cfb8', shine: 0.95, sky: [0.11, 0.1, 0.09], ground: [0.09, 0.075, 0.05],
    lamp: 'disc', light: [1.35, 1.02, 0.6], r: 3, haze: [0.03, 0.032, 0.03], bricks: ['#e6b85a', '#1d6a6f', '#f2ead8', '#0f4146', '#c98f35', '#8fb3ad'], accent: '#e6b85a', text: '#f2d694', back: '#12100d'},
  {name: 'midcentury', wall: '#d9e2d6', pattern: 'plain', low: '#b98650', trim: '#c79561', roof: '#f3f0e6', beam: '#c79561', metal: '#b98a44', star: '#c9861e', plinth: '#f2ede0', bronze: '#5d6b64', floor: 'terrazzo', a: '#e4dfd2', b: '#b5c4b4', shine: 0.55, sky: [0.4, 0.42, 0.42], ground: [0.25, 0.23, 0.2],
    lamp: 'drum', light: [0.48, 0.48, 0.43], r: 3.6, haze: [0.32, 0.33, 0.31], bricks: ['#d9713b', '#f1c75b', '#3f7f78', '#f3efe4', '#8a4b2e', '#9cc0b4'], accent: '#d9713b', text: '#2c4a45', back: '#f3f0e6'},
  {name: 'neon', wall: '#b8602e', pattern: 'swoop', low: '#4a2415', trim: '#5a2c18', roof: '#2a1510', beam: '#3a1c12', metal: '#d8963c', star: '#ffe9a8', plinth: '#3a1c12', bronze: '#c9c2b6', floor: 'carpet', a: '#7a2f1d', b: '#c46a2a', shine: 0.12, sky: [0.2, 0.15, 0.12], ground: [0.16, 0.09, 0.06],
    lamp: 'tubes', light: [1.25, 0.82, 0.5], r: 3, haze: [0.09, 0.045, 0.025], bricks: ['#f2b134', '#ed553b', '#f6e3b4', '#20639b', '#c43c2a', '#3caea3'], accent: '#ffb52e', text: '#ffe2a8', back: '#2a120b'},
  {name: 'gallery', wall: '#eef1f4', pattern: 'plain', low: '#dfe4ea', trim: '#b9c2cc', roof: '#ffffff', beam: '#aab4bf', metal: '#9fb0c0', star: '#2f6fb3', plinth: '#ffffff', bronze: '#33485e', floor: 'concrete', a: '#c3c9cf', b: '#b4bbc2', shine: 0.85, sky: [0.46, 0.48, 0.52], ground: [0.3, 0.31, 0.34],
    lamp: 'panels', light: [0.36, 0.38, 0.42], r: 4, haze: [0.5, 0.53, 0.57], bricks: ['#2f6fb3', '#cfdbe6', '#16395f', '#7fb2de', '#f1f5f9', '#4b8fce'], accent: '#2f6fb3', text: '#173049', back: '#ffffff'},
  {name: 'floodlit', wall: '#16202c', pattern: 'seats', low: '#0f1720', trim: '#2b3a4a', roof: '#0a1018', beam: '#33475a', metal: '#8fa6ba', star: '#ffe7b0', plinth: '#17222e', bronze: '#dbe4ec', floor: 'grass', a: '#2c5c33', b: '#244e2b', shine: 0.06, sky: [0.16, 0.2, 0.28], ground: [0.09, 0.13, 0.1],
    lamp: 'towers', light: [4.2, 4.4, 4.7], r: 4.2, haze: [0.02, 0.03, 0.05], bricks: ['#ff5a8a', '#f3f6fa', '#35c2ff', '#ffd23f', '#b14bff', '#4be39a'], accent: '#ffd23f', text: '#eaf2ff', back: '#0b131c'},
];
const STONE = {name: 'marble', trim: '#cfc9bd', metal: '#e6b85a', shine: 0.95, accent: '#ffcf6b', text: '#ffe6ad', back: '#0d1322', haze: [0.012, 0.018, 0.04]};
export const lookOf = (s) => (s.kind === 'room' ? LOOKS[Math.min(s.n, LOOKS.length - 1)] : STONE);

// ---------- the exhibits ----------
const BATWOOD = '#d8b67c';
function bat(k, h, wood = BATWOOD) {                                     // a cricket bat of height h standing on its toe at the origin, face to +z
  const w = 0.112 * h, blade = 0.62 * h, rows = [[0, 0.8], [0.02, 0.97], [0.05, 1], [0.86, 1], [0.93, 0.86], [1, 0.32]], c = ink(wood), pale = shade(c, 1.12), S = [[-1, 0.1], [-0.92, 0.42], [0.92, 0.42], [1, 0.1], [0.75, -0.35], [0, -0.95], [-0.75, -0.35]];
  k.paint(c, 0.28);
  for (let q = 0; q < S.length; q++) {                                             // one strip up the blade for each side of its section, so edges stay crisp
    const a = S[q], b = S[(q + 1) % S.length], n = unit([(b[1] - a[1]) * 0.45, 0, b[0] - a[0]]), m = k.P.length / 3;
    const out = [(a[0] + b[0]) / 2, 0, (a[1] + b[1]) / 2], flip = dot(n, out) < 0 ? -1 : 1, nn = shade(n, flip);
    for (const [t, s] of rows) { const thick = 0.42 * w * (0.62 + 0.6 * Math.sin(Math.PI * clamp(t * 0.8 + 0.08, 0, 1))); for (const p of [a, b]) k.dot([p[0] * w / 2 * s, t * blade, p[1] * thick * (p[1] < 0 ? 1 : 0.55)], nn, null, q === 1 ? pale : c); }
    for (let i = 0; i + 1 < rows.length; i++) { const A = m + 2 * i; k.I.push(A, A + 1, A + 3, A, A + 3, A + 2); }
  }
  k.rod([0, blade * 0.93, 0], [0, blade * 1.06, 0], 0.17 * w, 0.17 * w, 12);
  for (let i = 0; i < 26; i++) { const y = blade * 1.02 + (h - blade * 1.02) * i / 26; k.paint(i % 5 === 4 ? '#7b2f22' : '#3d3a35', 0.1).rod([0, y, 0], [0, y + (h - blade) / 26 * 0.92, 0], 0.165 * w, 0.165 * w, 12); }
}
const TICKET = 0.62;
function plinth(k, T, r, h, seg = 32) { k.paint(T.plinth, 0.35).turn(0, 0, [[0, 0], [r * 1.12, 0], [r * 1.12, 0.09], [r * 1.02, 0.13], [r, 0.16], [r, h - 0.1], [r * 1.05, h - 0.07], [r * 1.05, h], [0, h]], seg); k.paint(T.metal, 0.8, 1).turn(0, 0, [[r * 1.03, 0.15], [r * 1.035, 0.17], [r * 1.0, 0.185]], seg); }
const OWN = {
  ducks(k, T, v) {
    k.paint(T.plinth, 0.3).turn(0, 0, [[0, 0], [1.2, 0], [1.2, 0.34], [1.24, 0.38], [1.24, 0.44], [1.14, 0.44], [1.12, 0.4]], 40); k.paint('#0d2a30', 1).turn(0, 0, [[1.13, 0.4], [0, 0.4]], 40);
    const n = Math.round(v.value), body = ['#e9c34a', '#b7683a', '#f2ead8', '#3f6b57'];
    for (let i = 0; i < n; i++) {
      const a = i * 2.39996, r = Math.sqrt((i + 0.6) / n) * 0.94, x = Math.sin(a) * r, z = Math.cos(a) * r, y = a + 1.9, c = Math.cos(y), s = Math.sin(y), to = (p) => [x + p[0] * c + p[2] * s, 0.4 + p[1], z - p[0] * s + p[2] * c], big = clamp(4.2 / Math.sqrt(n), 0.7, 1.35);
      const part = kit(); part.paint(body[i % 4], 0.45).ball(0, 0.075, 0, [0.085, 0.07, 0.135], 14, 9).ball(0, 0.125, -0.12, [0.03, 0.035, 0.05], 8, 6); part.ball(0, 0.19, 0.095, 0.056, 12, 8); part.paint('#d9713b', 0.4).ball(0, 0.18, 0.165, [0.028, 0.012, 0.045], 8, 6); part.paint('#111111', 0.8).ball(0.04, 0.205, 0.125, 0.0105, 6, 4).ball(-0.04, 0.205, 0.125, 0.0105, 6, 4);
      for (let q = 0; q < part.P.length; q += 3) for (let w = 0; w < 3; w++) part.P[q + w] *= big;
      const first = k.P.length / 3; for (let q = 0; q < part.P.length; q += 3) { const p = to([part.P[q], part.P[q + 1], part.P[q + 2]]), m = [part.N[q] * c + part.N[q + 2] * s, part.N[q + 1], -part.N[q] * s + part.N[q + 2] * c]; k.paint(part.C.slice(q, q + 3), 0.45); k.dot(p, m); } for (const q of part.I) k.I.push(first + q);
    }
  },
  draws(k, T, v, glass) {
    plinth(k, T, 0.78, 0.4); const y0 = 0.4, h = 2.3, f = clamp(v.value / 100, 0, 1), R = 0.5, R0 = 0.05, prof = (t) => R0 + (R - R0) * Math.sin(Math.min(1, Math.abs(2 * t - 1) * 1.25) * Math.PI / 2) ** 1.5;   // t from 0 at the foot to 1 at the top
    k.paint(T.trim, 0.5).tube(0, y0, 0, 0.72, 0.12, 36).tube(0, y0 + h + 0.12, 0, 0.72, 0.12, 36); k.paint(T.metal, 0.8, 1); for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2 + 0.5; k.rod([0.62 * Math.sin(a), y0 + 0.1, 0.62 * Math.cos(a)], [0.62 * Math.sin(a), y0 + h + 0.14, 0.62 * Math.cos(a)], 0.032); }
    const pts = (a, b) => { const o = []; for (let i = 0; i <= 14; i++) { const t = mix(a, b, i / 14); o.push([prof(t), y0 + 0.12 + t * h]); } return o; }, vol = (a, b) => pts(a, b).reduce((s, p, i, l) => (i ? s + (p[1] - l[i - 1][1]) * (p[0] ** 2 + l[i - 1][0] ** 2) / 2 : 0), 0), whole = vol(0.5, 1);
    let top = 0.5; while (top < 0.99 && vol(0.5, top) < f * whole) top += 0.004; let low = 0; while (low < 0.5 && vol(0, low) < (1 - f) * whole) low += 0.004;
    const sand = '#e2b566'; if (f > 0.01) { const p = pts(0.5, top).map(([r, y]) => [r * 0.96, y]); k.paint(sand, 0.05).turn(0, 0, [...p, [0, p[14][1] - 0.05]], 32); }
    const q = pts(0.002, low).map(([r, y]) => [r * 0.96, y]); k.paint(sand, 0.05).turn(0, 0, [[0, y0 + 0.125], ...q, [0, q[14][1] + 0.16]], 32); if (f > 0.01) k.rod([0, q[14][1], 0], [0, y0 + 0.12 + h / 2, 0], 0.012);
    glass.turn(0, 0, pts(0, 1), 36);
  },
  trunks(k, T, v) {
    const n = Math.round(v.value), roll = seeded(7), shades = ['#7a4a2a', '#5a3524', '#8f6236', '#3f4a44', '#6b2f2a', '#a1763f']; let i = 0;
    for (let layer = 0; i < n; layer++) { const across = Math.max(1, 5 - (layer >> 1)), deep = layer < 4 ? 3 : 2; for (let a = 0; a < across && i < n; a++) for (let b = 0; b < deep && i < n; b++, i++) {
      const w = 0.5 + 0.06 * roll(), h = 0.225, d = 0.4, x = (a - (across - 1) / 2) * 0.58 + 0.03 * (roll() - 0.5), z = (b - (deep - 1) / 2) * 0.46 + 0.04 * (roll() - 0.5), y = layer * 0.235;
      k.paint(shades[Math.floor(roll() * 6)], 0.3).box(x, y, z, w, h, d); k.paint('#2b1a12', 0.3); for (const s of [-0.3, 0.3]) k.box(x + s * w, y - 0.002, z, 0.035, h + 0.008, d + 0.012); k.paint(T.metal, 0.8, 1).box(x, y + h * 0.55, z + d / 2 + 0.008, 0.07, 0.05, 0.02).box(x, y + h * 0.55, z - d / 2 - 0.008, 0.07, 0.05, 0.02); } }
  },
  dial(k, T, v) {
    k.paint(T.plinth, 0.35).box(0, 0, 0, 1.3, 0.22, 0.7).box(0, 0.22, -0.05, 0.36, 0.9, 0.3); const y = 2.05, r = 1.02, ring = kit().turn(0, 0, [[0, -0.08], [r, -0.08], [r + 0.06, -0.03], [r + 0.06, 0.05], [r, 0.09], [r - 0.05, 0.05], [0, 0.05]], 56), lie = about('x', Math.PI / 2);
    ring.C.length = 0; k.paint(T.back, 0.3).stand2(ring, [0, y, 0], lie); k.paint(T.metal, 0.8, 1); const rim = kit().turn(0, 0, [[r, 0.05], [r + 0.02, 0.1], [r + 0.075, 0.06], [r + 0.075, -0.05]], 56); rim.C.length = 0; k.stand2(rim, [0, y, 0], lie);
    const turn = (x) => mix(-2.36, 2.36, clamp(x / 6, 0, 1)), hand = (x, long, wide, c, z, e) => { const a = turn(x), d = [Math.sin(a), Math.cos(a)], n = [d[1], -d[0]], p = (l, w) => [d[0] * l + n[0] * w, d[1] * l + n[1] * w]; k.paint(c, 0.4, 0, e).slab(0, y, z, [p(-0.16, wide), p(-0.16, -wide), p(long, -0.006), p(long, 0.006)], 0.02); };
    for (let i = 0; i <= 24; i++) { const a = turn(i / 4), big = i % 4 === 0, c = [Math.sin(a), Math.cos(a)]; k.paint(T.text, 0, 0, 1.1).slab(0, y, 0.064, [[c[0] * 0.95 + c[1] * 0.012, c[1] * 0.95 - c[0] * 0.012], [c[0] * 0.95 - c[1] * 0.012, c[1] * 0.95 + c[0] * 0.012], [c[0] * (big ? 0.84 : 0.9) - c[1] * 0.012, c[1] * (big ? 0.84 : 0.9) + c[0] * 0.012], [c[0] * (big ? 0.84 : 0.9) + c[1] * 0.012, c[1] * (big ? 0.84 : 0.9) - c[0] * 0.012]], 0.012); }
    hand(v.rest, 0.62, 0.02, '#8899a8', 0.075, 0); hand(v.value, 0.86, 0.04, T.accent, 0.1, 1.6); k.paint(T.metal, 0.8, 1).ball(0, y, 0.11, [0.08, 0.08, 0.05], 16, 8);
  },
  raised(k, T, v) {
    plinth(k, T, 0.85, 0.5); const n = Math.round(v.value), one = kit(); bat(one, 1.15);
    for (let i = 0; i < n; i++) { const r = Math.sqrt((i + 0.4) / n), a = i * 2.39996, lean = 0.62 * r, up = about('z', Math.PI), out = about('x', lean); const turnY = about('y', a); k.stand(k.home[0], k.home[1], k.home[2], k.home[3]); k.paint('#ffffff', 0.28); copyAs(k, one, (p, w) => { let q = up(p, w); if (!w) q = [q[0], q[1] + 1.15 + 0.75 + 0.22 * (1 - r), q[2]]; q = out(q, w); if (!w) q = [q[0], q[1], q[2] + 0.42 * r]; q = turnY(q, w); return q; }); }
  },
  dominoes(k, T, v) {
    k.paint(T.plinth, 0.3).box(0, 0, 0, 2.8, 0.42, 1.7); const down = Math.round(v.value / 2), roll = seeded(3), one = kit(); one.turn(0, 0, [[0, 0], [0.012, 0], [0.03, 0.05], [0.03, 0.62], [0.024, 0.65], [0, 0.65]], 12); one.C.length = 0;
    for (let i = 0; i < 50; i++) { const x = (i % 10 - 4.5) * 0.25, z = (Math.floor(i / 10) - 2) * 0.27, flat = i % 10 + 10 * (4 - Math.floor(i / 10)) < down; k.paint(flat ? T.accent : '#e3c48f', 0.35); const a = roll() * 0.5 - 0.25; k.stand2(one, [x, flat ? 0.455 + (i % 3) * 0.055 : 0.42, z], flat ? (p, w) => about('y', a)(about('z', -Math.PI / 2)(p, w), w) : null); }
  },
  candle(k, T, v) {
    const h = v.value / 100; plinth(k, T, 0.62, 0.3); k.paint(T.metal, 0.8, 1).turn(0, 0, [[0.46, 0.3], [0.5, 0.36], [0.3, 0.36], [0.28, 0.33]], 32); k.paint('#fff3d6', 0.25);
    k.turn(0, 0, [[0.19, 0.3], [0.19, 0.3 + h * 0.5], [0.186, 0.3 + h - 0.06], [0.17, 0.3 + h], [0.1, 0.3 + h - 0.03], [0, 0.3 + h - 0.035]], 32, (a, i) => shade(ink('#fff3d6'), i > 2 ? 1.5 : 1)); for (let i = 0; i < 7; i++) { const a = i * 0.9, l = 0.25 + 0.6 * ((i * 37 % 10) / 10); k.ball(0.185 * Math.sin(a), 0.3 + h - l / 2 - 0.04, 0.185 * Math.cos(a), [0.024, l / 2, 0.024], 8, 8); }
    k.paint('#2a2018').rod([0, 0.3 + h - 0.05, 0], [0, 0.3 + h + 0.06, 0], 0.01); k.paint([1, 0.62, 0.2], 0, 0, 5).turn(0, 0, [[0, 0.3 + h + 0.03], [0.045, 0.3 + h + 0.09], [0.04, 0.3 + h + 0.16], [0, 0.3 + h + 0.32]], 12);
  },
  caps(k, T, v) {
    const n = Math.round(v.value), rows = 5, per = Math.ceil(n / rows), tone = ['#234a7d', '#1f5b3a', '#7a2230', '#d8b04a']; k.paint(T.trim, 0.35); for (let r = 0; r < rows; r++) k.box(0, r ? r * 0.36 - 0.0 : 0, 0.55 - r * 0.3, 2.5, r ? 0.05 : 0.36, 0.3); for (const s of [-1.22, 1.22]) k.box(s, 0, 0, 0.07, 1.9, 1.35);
    for (let i = 0; i < n; i++) { const r = Math.floor(i / per), x = (i % per - (Math.min(per, n - r * per) - 1) / 2) * 2.3 / per, y = r ? r * 0.36 + 0.05 : 0.36, z = 0.55 - r * 0.3, c = ink(tone[(i * 7 + r) % 4]); k.paint(c, 0.12).turn(x, z, [[0.098, y], [0.108, y + 0.05], [0.09, y + 0.1], [0.045, y + 0.128], [0, y + 0.135]], 14); k.ball(x, y + 0.137, z, 0.012, 6, 4); k.paint(shade(c, 0.8), 0.2).ball(x, y + 0.012, z + 0.105, [0.082, 0.012, 0.07], 10, 5); }
  },
};
function seeded(a) { return () => { a = (a * 16807) % 2147483647; return (a - 1) / 2147483646; }; }
function copyAs(k, o, f) { const first = k.P.length / 3; for (let i = 0; i < o.P.length; i += 3) k.dot(f([o.P[i], o.P[i + 1], o.P[i + 2]]), f([o.N[i], o.N[i + 1], o.N[i + 2]], true), null, o.C.length ? o.C.slice(i, i + 3) : undefined); for (const i of o.I) k.I.push(first + i); }

const MAKE = {
  bat(k, T, v) {
    if (!k.made) plinth(k, T, 0.62, 0.34); k.stand(k.home[0], k.home[1] + 0.34, k.home[2], k.home[3]); bat(k, v.level / 10);
    k.stand(k.home[0], k.home[1], k.home[2], k.home[3]).paint(T.metal, 0.7, 1).rod([0.98, 0, 0], [0.98, 0.34 + 3.5, 0], 0.022).tube(0.98, 0, 0, 0.14, 0.05); const near = v.others.indexOf(v.level);
    v.others.forEach((h, i) => { const y = 0.34 + h / 10; k.paint(i === near ? T.accent : T.metal, 0.6, 1, i === near ? 1.3 : 0).rod([0.98, y, 0], [i === near ? 0.3 : 0.8, y, 0], i === near ? 0.014 : 0.011); });
  },
  scales(k, T, v) {
    if (!k.made) plinth(k, T, 0.72, 0.4); k.paint(T.metal, 0.85, 1).turn(0, 0, [[0.34, 0.4], [0.3, 0.46], [0.09, 0.56], [0.055, 0.8], [0.055, 1.6], [0.09, 1.66], [0.055, 1.72], [0.05, 2.62], [0.1, 2.68], [0.05, 2.76], [0, 2.86]], 24);
    const a = Math.min(v.gap, 24) * Math.PI / 180, y = 2.62, L = 1.12, end = (s) => [s * L * Math.cos(a), y - s * L * Math.sin(a), 0]; k.rod(end(-1), end(1), 0.036, 0.036, 12).ball(0, y, 0.0, 0.085, 16, 10);
    for (const s of [-1, 1]) { const e = end(s), py = e[1] - 1.05; k.paint(T.metal, 0.85, 1).ball(e[0], e[1], 0, 0.05, 12, 8); for (let i = 0; i < 3; i++) { const b = i * TAU / 3 + 0.5; k.rod(e, [e[0] + 0.36 * Math.sin(b), py, 0.36 * Math.cos(b)], 0.007, 0.007, 5); } k.turn(e[0], 0, [[0, py - 0.12], [0.22, py - 0.09], [0.38, py], [0.4, py + 0.015], [0.36, py + 0.01], [0.2, py - 0.07], [0, py - 0.095]], 28); k.paint(s > 0 ? T.accent : T.bronze, 0.6).ball(e[0], py + 0.05, 0, 0.15, 20, 14); }
  },
  floor() {},
  batter(k, T) { if (k.made) return; plinth(k, T, 0.86, 0.72); k.stand(k.home[0] - 0.12 * Math.cos(0.5), k.home[1] + 0.72, k.home[2], 0.35, 1.18).paint(T.bronze, 0.62, 1).copy(statue('batter')); },
  bowler(k, T) { if (k.made) return; plinth(k, T, 0.86, 0.72); k.stand(k.home[0], k.home[1] + 0.72, k.home[2], Math.PI - 0.5, 1.18).paint(T.bronze, 0.62, 1).copy(statue('bowler')); },
  tower(k, T, v) {
    if (!k.made) plinth(k, T, 0.92, 0.3); const per = 22, R = 0.68, h = 0.068, d = 0.15; let i = 0;
    v.tests.forEach((runs, t) => { const tone = ink(T.bricks[t % T.bricks.length]); for (let j = 0; j < runs; j++, i++) { const row = Math.floor(i / per), a = (i % per + (row % 2) / 2) / per * TAU, wide = TAU * R / per * 0.94, c = Math.cos(a), s = Math.sin(a), y = 0.3 + row * h, b = 0.9 + 0.2 * ((i * 73 % 17) / 17); k.paint(shade(tone, b), 0.15); const H = h * 0.92, q = (x, yy, z) => [s * (R + z) + c * x, y + yy, c * (R + z) - s * x], w = wide / 2;
      const face = (n, ...ps) => { const m = k.P.length / 3; for (const p of ps) k.dot(q(...p), [n[0] * c + n[2] * s, n[1], -n[0] * s + n[2] * c]); k.I.push(m, m + 1, m + 2, m, m + 2, m + 3); };
      face([0, 0, 1], [-w, 0, 0], [w, 0, 0], [w, H, 0], [-w, H, 0]); face([0, 1, 0], [-w, H, 0], [w, H, 0], [w, H, -d], [-w, H, -d]); face([1, 0, 0], [w, 0, 0], [w, 0, -d], [w, H, -d], [w, H, 0]); face([-1, 0, 0], [-w, 0, -d], [-w, 0, 0], [-w, H, 0], [-w, H, -d]); } });
    k.paint('#120c08').turn(0, 0, [[R - d * 0.8, 0.3], [R - d * 0.8, 0.3 + Math.floor((i - 1) / per) * h]], 22);
  },
  balls(k, T, v, glass, room) {
    const top = Math.min(room.h, 5.4) - 0.05; k.paint(T.plinth, 0.9).turn(0, 0, [[0, 0], [1.25, 0], [1.25, 0.05], [1.2, 0.07], [0, 0.07]], 48); k.paint(T.metal, 0.8, 1).turn(0, 0, [[1.21, 0.07], [1.23, 0.085], [1.25, 0.05]], 48);
    k.turn(0, 0, [[0, top - 0.1], [0.62, top - 0.1], [0.66, top - 0.05], [0.62, top]], 36);
    v.rings.forEach((n, q) => { const r = v.rings.length > 1 ? (q ? 0.62 : 1.0) : 0.85, y = q ? 1.55 : 2.55; for (let i = 0; i < n; i++) { const a = (i + q / 2) / n * TAU, x = r * Math.sin(a), z = r * Math.cos(a), t = a * 1.7 + q; k.paint(T.metal, 0.4, 1).rod([x, y + 0.15, z], [x * 0.55, top - 0.1, z * 0.55], 0.0035, 0.0035, 4); const ax = [Math.cos(t) * 0.8, 0.6, Math.sin(t) * 0.8], red = ink('#a3141f'), seam = ink('#f3e6cf'); k.paint(red, 0.75).ball(x, y, z, 0.155, 26, 20, (d) => { const e = Math.abs(dot(d, ax)); return e < 0.035 ? shade(red, 0.55) : e < 0.13 ? seam : red; }); } });
  },
  own(k, T, v, glass) { OWN[v.what](k, T, v, glass); },
};

// ---------- the rooms ----------
// Everything in one space, lit: {solid, wall, glass, floor, lamps, halos, shafts, texts, light}. Texts are places for words: {id, p, u, v} with the
// words' style, which the scene draws on a canvas.
// made: the room from Blender, if it has one (see unpack), or {bare: true} for the exhibits alone.
export function build(core, s, walls, near = {}, made = null) {
  const T = lookOf(s), k = kit(), wall = kit(), glass = kit(), out = {look: T, texts: [], halos: [], shafts: [], lamps: [], block: [], space: s};
  k.made = made; for (const q of [k, glass]) q.stand2 = (o, p, f) => copyAs(q, o, (x, w) => { const y = f ? f(x, w) : x; return w ? y : [y[0] + p[0], y[1] + p[1], y[2] + p[2]]; });
  const room = {sky: [0, 0, 0], ground: [0, 0, 0], lamps: [], block: out.block, open: false, box: [-s.w / 2, s.w / 2, 0, s.h, s.z0, s.z1]}, lamp = (p, c, r, glowSize = 0.9, more) => { room.lamps.push({p, c, r, ...more}); out.lamps.push({p, c}); if (glowSize) out.halos.push({p, size: glowSize, c}); };
  const say = (id, style, p, u, v, words) => out.texts.push({id, style, p, u, v, words, look: T});
  if (made && !made.bare) { room.air = made.probe; out.made = made; out.lamps.push(...made.lamps); out.halos.push(...made.halos); out.shafts.push(...made.shafts); }
  if (!made || !made.bare || s.kind === 'room') ({yard, dark, room: era, hall}[s.kind])();
  if (made && made.bare) return {raw: k};
  out.wall = bake(wall, room); out.solid = bake(k, room, false); out.glass = bake(glass, {...room, lamps: []}, false);
  if (!made) out.light = floorLight(room, ...(s.kind === 'dark' ? [16, 32] : s.kind === 'yard' ? [48, 64] : [96, s.kind === 'hall' ? 96 : 160]));
  for (const t of out.texts) t.lit = lightAt(room, [0, 1, 2].map((i) => t.p[i] + (t.u[i] + t.v[i]) / 2), unit(cross(t.u, t.v)), false);
  out.box = room.box; out.haze = T.haze; out.sky = room.sky; out.ground = room.ground;
  return out;

  // A wall across the building at z, facing the way of `to` (+1 back towards the door, -1 on), with the doorway in it
  function across(z, to, w, h, style) {
    const D = core.DOOR, cut = 0.5, x0 = -w / 2, face = (a, b, y0, y1) => { const n = Math.max(1, Math.round((b - a) / cut)), m = Math.max(1, Math.round((y1 - y0) / cut)), uv = [a / 2, y0 / 2, (b - a) / 2, (y1 - y0) / 2]; if (to > 0) style.sheet([a, y0, z], [b - a, 0, 0], [0, y1 - y0, 0], n, m, uv); else style.sheet([b, y0, z], [a - b, 0, 0], [0, y1 - y0, 0], n, m, uv); };
    face(x0, -D.w / 2, 0, h); face(D.w / 2, -x0, 0, h); face(-D.w / 2, D.w / 2, D.h, h);
  }
  function doorway(z, to, style = T) {                                             // the frame round it, and the depth of the wall behind
    const D = core.DOOR, d = core.DOOR.deep; k.stand().paint(style.trim, 0.4); for (const x of [-1, 1]) { k.box(x * (D.w / 2 + 0.16), 0, z + to * 0.06, 0.32, D.h + 0.02, 0.14, 0.6).box(x * (D.w / 2 + 0.16), 0, z + to * 0.1, 0.4, 0.32, 0.24); }
    k.box(0, D.h, z + to * 0.06, D.w + 0.72, 0.34, 0.16, 0.6).box(0, D.h + 0.34, z + to * 0.1, D.w + 0.96, 0.08, 0.26, 0.6);
    if (to > 0) { const n = (p, u, v) => k.sheet(p, u, v, 2, 5); k.paint(style.trim, 0.3); n([-D.w / 2, 0, z], [0, 0, -d], [0, D.h, 0]); n([D.w / 2, 0, z - d], [0, 0, d], [0, D.h, 0]); k.sheet([-D.w / 2, D.h, z - d], [D.w, 0, 0], [0, 0, d], 4, 2); k.paint(style.trim, 0.5).sheet([-D.w / 2, 0.004, z], [D.w, 0, 0], [0, 0, -d], 4, 2); }
  }
  function era() {
    const {w, h, z0, z1} = s, X = w / 2, mid = (z0 + z1) / 2, data = s.data, L = core.LONG; room.sky = T.sky; room.ground = T.ground; room.open = T.lamp === 'towers';
    if (!made) {
    // Walls: the patterned part above, wood or stone below, a rail between
    const up = 1.16, pale = ink(T.wall); wall.paint(pale, 0.05);
    for (const side of [-1, 1]) { const n = L * 2, m = Math.round((h - up) * 2); if (side < 0) wall.sheet([-X, up, z0], [0, 0, z1 - z0], [0, h - up, 0], n, m, [0, 0, L / 2, (h - up) / 2]); else wall.sheet([X, up, z1], [0, 0, z0 - z1], [0, h - up, 0], n, m, [0, 0, L / 2, (h - up) / 2]); }
    across(z0, -1, w, h, wall); across(z1, 1, w, h, wall); doorway(z0, -1); doorway(z1, 1);
    k.stand(); for (const side of [-1, 1]) {
      k.paint(T.low, 0.3).box(side * (X - 0.03), 0, mid, 0.06, up, L, 0.5); k.paint(T.trim, 0.4).box(side * (X - 0.06), up, mid, 0.12, 0.07, L, 0.7).box(side * (X - 0.05), 0, mid, 0.1, 0.2, L, 0.7).box(side * (X - 0.1), h - 0.2, mid, 0.2, 0.2, L, 0.7);
      k.paint(shade(ink(T.low), 1.3), 0.3); for (let i = 0; i < 25; i++) k.box(side * (X - 0.065), 0.3, z0 - 1.5 - i - 0.5, 0.03, 0.72, 0.8, 0.5);
    }
    for (const [z, to] of [[z0, -1], [z1, 1]]) for (const x of [-1, 1]) { const a = core.DOOR.w / 2 + 0.36, len = X - a; k.paint(T.low, 0.3).box(x * (a + len / 2), 0, z + to * 0.03, len, up, 0.06, 0.5); k.paint(T.trim, 0.4).box(x * (a + len / 2), up, z + to * 0.06, len, 0.07, 0.12, 0.7); }
    roof(w, h, z0, z1);
    } else if (room.open) out.night = {y: h};                                      // the page draws the sky
    // The walls' years: stars on the left for players, studs on the right for Tests
    const gold = ink(T.star); walls.stars.forEach((m) => star(m, gold)); const tones = [ink('#f4f1ea'), ink('#e9b13c'), ink('#3f8fe0'), ink('#8a8f98'), ink('#ff5a6a')];
    k.stand(); walls.studs.forEach((m) => { const c = tones[walls.kinds[m.i]]; k.paint(c, 0.75); dome(m, c); });
    const years = []; for (let y = 0; y < 25; y++) if (y === 0 || (s.start + y) % 5 === 0 && y > 1) years.push(s.start + y);
    for (const y of years) { const z = core.yearZ(s, y); say(`y${y}`, 'year', [-X + 0.09, 0.78, z + 0.42], [0, 0, -0.84], [0, 0.34, 0], String(y)); say(`y${y}`, 'year', [X - 0.09, 0.78, z - 0.42], [0, 0, 0.84], [0, 0.34, 0], String(y)); }
    say('big', 'big', [-3, 0.012, z0 - 2.2], [6, 0, 0], [0, 0, -1.5], data.years);
    // The scoreboard over the way out, and where it leads
    const bw = 5.4, by = core.DOOR.h + 0.62, bh = Math.min(1.75, h - by - 0.3); if (!made) k.paint(T.trim, 0.4).box(0, by - 0.1, z1 + 0.12, bw + 0.24, bh + 0.2, 0.22, 1); say('board', 'board', [-bw / 2, by, z1 + 0.235], [bw, 0, 0], [0, bh, 0], data.exhibits.find((e) => e.id === 'board').v);
    if (near.next) say('next', 'sign', [-1.35, core.DOOR.h + 0.045, z1 + 0.145], [2.7, 0, 0], [0, 0.25, 0], near.next);
    for (const e of s.exhibits) {
      if (!PLACED.has(e.kind)) continue;
      const yaw = {bat: 0.95, scales: -0.95, tower: 0, balls: 0, own: -0.95}[e.kind] || 0; k.home = [e.x, 0, e.z, yaw]; k.stand(e.x, 0, e.z, yaw); glass.stand(e.x, 0, e.z, yaw).paint('#dff2ff', 1); MAKE[e.kind](k, T, e.data.v, glass, s); if (e.data.v.what === 'dial') for (let i = 0; i <= 6; i++) { const a = -2.36 + 4.72 * i / 6, q = [0.68 * Math.sin(a) - 0.12, 2.05 + 0.68 * Math.cos(a) - 0.12, 0.07]; say(`d${i}`, 'digit', k.place(q), k.spin([0.24, 0, 0]), [0, 0.24, 0], String(i)); } k.stand(); glass.stand();
      if (e.foot || e.kind === 'balls') { const r = e.kind === 'balls' ? 0.8 : e.foot; out.block.push({x: e.x, z: e.z, r, top: e.kind === 'balls' ? 0.1 : e.y + e.t / 2 - 0.3}); ticket(e); }
      if (e.kind === 'own' && e.data.v.what === 'candle') lamp([e.x, 0.3 + e.data.v.value / 100 + 0.16, e.z], [1.3, 0.8, 0.35], 1.6, 1.1);
    }
    say('floor', 'chords', [-2.7, 0.012, s.exhibits.find((e) => e.kind === 'floor').z + 2.7], [5.4, 0, 0], [0, 0, -5.4], data.exhibits.find((e) => e.id === 'floor').v);
  }
  function ticket(e) {                                                             // a small slanted label in front of an exhibit
    const [fx, fz] = e.from, l = Math.hypot(fx, fz), d = (e.kind === 'balls' ? 1.6 : e.kind === 'column' ? 1.05 : e.foot + 0.5), aside = e.kind === 'column' ? 0.75 : e.x < 0 ? -0.72 : 0.72, ca = Math.cos(aside), sa = Math.sin(aside), x = e.x + (fx * ca + fz * sa) / l * d, z = e.z + (fz * ca - fx * sa) / l * d, yaw = Math.atan2(fx, fz), c = Math.cos(yaw), q = Math.sin(yaw), W = TICKET, H = 0.3;
    k.stand(x, 0, z, yaw).paint(T.metal, 0.7, 1).rod([0, 0, 0], [0, 0.66, 0], 0.017).tube(0, 0, 0, 0.13, 0.025, 18).paint(T.back, 0.3); const a = 0.62, lo = [-W / 2 - 0.02, 0.64, 0.14], u = [W + 0.04, 0, 0], v = [0, (H + 0.04) * Math.sin(a), -(H + 0.04) * Math.cos(a)]; k.sheet(lo, u, v).sheet([lo[0], lo[1] - 0.012, lo[2]], v, u); k.stand();
    const to = (p) => [x + p[0] * c + p[2] * q, p[1], z - p[0] * q + p[2] * c], turn = (p) => [p[0] * c + p[2] * q, p[1], -p[0] * q + p[2] * c]; say(`t-${e.id}`, 'ticket', to([-W / 2, 0.652, 0.128]), turn([W, 0, 0]), turn([0, H * Math.sin(a), -H * Math.cos(a)]), e.data);
  }
  function star(m, gold) {
    const x = m.x + 0.02, r = m.r, c = [x + 0.03 + r * 0.32, m.y, m.z]; k.paint(gold, 0.8, 1, 0);
    for (let i = 0; i < 10; i++) { const p = [i, i + 1].map((j) => { const a = j / 10 * TAU, q = j % 2 ? r * 0.44 : r; return [x, m.y + q * Math.cos(a), m.z - q * Math.sin(a)]; }), n = unit(cross(sub(p[0], c), sub(p[1], c))), f = n[0] < 0 ? -1 : 1, a = k.dot(c, shade(n, f)), b = k.dot(p[0], shade(n, f)), d = k.dot(p[1], shade(n, f)); if (f > 0) k.I.push(a, b, d); else k.I.push(a, d, b); }
  }
  function dome(m, c) { const n = walls.studs.length > 700 ? 9 : 12, first = k.P.length / 3, x = m.x; k.dot([x - m.r * 0.75, m.y, m.z], [-1, 0, 0], null, c); for (const [q, d] of [[0.7, 0.55], [1, 0]]) for (let i = 0; i < n; i++) { const a = i / n * TAU, u = [0, Math.cos(a), Math.sin(a)]; k.dot([x - m.r * d, m.y + q * m.r * u[1], m.z + q * m.r * u[2]], unit([-(1.05 - q), q * u[1], q * u[2]]), null, c); } for (let i = 0; i < n; i++) { const j = (i + 1) % n; k.I.push(first, first + 1 + j, first + 1 + i, first + 1 + i, first + 1 + n + j, first + 1 + n + i, first + 1 + i, first + 1 + j, first + 1 + n + j); } }
  function roof(w, h, z0, z1) {
    const X = w / 2, L = z0 - z1, mid = (z0 + z1) / 2, flat = (c, y = h, g = 0, e = 0) => k.paint(c, g, 0, e).sheet([-X, y, z1], [w, 0, 0], [0, 0, L], Math.round(w * 2), Math.round(L * 2)), rows = (n, f) => { for (let i = 0; i < n; i++) f(z0 - (i + 0.5) / n * L, i); };
    if (T.lamp === 'gas') {
      flat(T.roof); k.paint(T.beam, 0.25); for (let i = 0; i <= 7; i++) k.box(0, h - 0.32, z0 - i / 7 * L * 0.994 - 0.08, w, 0.32, 0.26, 1); for (const x of [-X / 2, 0, X / 2]) k.box(x, h - 0.24, mid, 0.2, 0.24, L, 1);
      rows(4, (z) => { for (const x of [-3.1, 3.1]) { const y = h - 1.55; k.paint(T.metal, 0.8, 1).rod([x, y, z], [x, h - 0.3, z], 0.016).ball(x, y, z, 0.07, 12, 8); for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2 + 0.4, e = [x + 0.34 * Math.sin(a), y + 0.06, z + 0.34 * Math.cos(a)]; k.paint(T.metal, 0.8, 1).rod([x, y, z], e, 0.011, 0.011, 6); k.paint([1, 0.72, 0.36], 0, 0, 3.4).ball(e[0], e[1] + 0.11, e[2], [0.062, 0.1, 0.062], 10, 8); } lamp([x, y + 0.1, z], T.light, T.r, 1.5); } });
    } else if (T.lamp === 'glassroof') {
      const rise = 0.95, n = 14, pt = (t) => { const x = mix(-X, X, t); return [x, h - 0.25 + rise * (1 - (x / X) ** 2)]; }; k.paint(T.roof, 0.05);
      for (let i = 0; i < n; i++) { const a = pt(i / n), b = pt((i + 1) / n); if (Math.abs(a[0] + b[0]) / 2 < 2.4) continue; const m = Math.round(L * 1.5), p = k.P.length / 3, nn = unit([(b[1] - a[1]), -(b[0] - a[0]), 0]); for (let j = 0; j <= m; j++) for (const q of [a, b]) k.dot([q[0], q[1], z1 + j / m * L], nn); for (let j = 0; j < m; j++) k.I.push(p + 2 * j, p + 2 * j + 1, p + 2 * j + 3, p + 2 * j, p + 2 * j + 3, p + 2 * j + 2); }
      k.paint([0.72, 0.84, 1], 0, 0, 1.35).sheet([-2.5, h + rise - 0.12, z1], [5, 0, 0], [0, 0, L], 2, 2); k.paint(T.beam, 0.2); for (let i = 0; i <= 7; i++) { const z = z0 - 0.1 - i / 7 * (L - 0.2); for (let j = 0; j < n; j++) { const a = pt(j / n), b = pt((j + 1) / n); k.rod([a[0], a[1] - 0.02, z], [b[0], b[1] - 0.02, z], 0.09, 0.09, 6); } } for (const x of [-2.5, -0.85, 0.85, 2.5]) k.box(x, h + rise - 0.26, mid, 0.09, 0.14, L, 2); for (let i = 0; i < 28; i++) k.box(0, h + rise - 0.2, z0 - i - 0.5, 5, 0.06, 0.05);
      for (const [z, f] of [[z0, -1], [z1, 1]]) { const c = k.paint(T.wall, 0.05).dot([0, h - 0.3, z], [0, 0, f]); for (let i = 0; i <= n; i++) k.dot([pt(i / n)[0], pt(i / n)[1], z], [0, 0, f]); for (let i = 0; i < n; i++) if (f > 0) k.I.push(c, c + 2 + i, c + 1 + i); else k.I.push(c, c + 1 + i, c + 2 + i); }
      rows(5, (z) => { lamp([0, h + 0.2, z], shade(T.light, 1.5), T.r, 0); }); rows(5, (z, i) => out.shafts.push({p: [-1.4 + (i % 2) * 0.6, h + 0.6, z], to: [1.8 + (i % 2) * 0.5, 0, z - 1.2], w: 1.7, c: [0.09, 0.088, 0.075]}));
    } else if (T.lamp === 'disc') {
      const steps = [[X, h - 1.0], [X - 1.7, h - 0.62], [X - 3.4, h - 0.26], [X - 5.1, h]]; steps.forEach(([x, y], i) => { const next = steps[i + 1]; k.paint(T.roof, 0.35); if (next) { for (const q of [-1, 1]) { if (q < 0) k.sheet([-x, y, z1], [x - next[0], 0, 0], [0, 0, L], 3, 40); else k.sheet([next[0], y, z1], [x - next[0], 0, 0], [0, 0, L], 3, 40); k.paint(T.beam, 0.6, 1).box(q * next[0], y - 0.02, mid, 0.09, 0.1, L, 1); k.paint([1, 0.76, 0.38], 0, 0, 2.3).box(q * (next[0] - 0.1), y + 0.1, mid, 0.05, 0.05, L, 4); k.paint(T.roof, 0.35); if (q < 0) k.sheet([-next[0], y, z1], [0, 0, L], [0, next[1] - y, 0], 40, 1); else k.sheet([next[0], y, z0], [0, 0, -L], [0, next[1] - y, 0], 40, 1); } } else k.sheet([-x, y, z1], [2 * x, 0, 0], [0, 0, L], 6, 40); });
      rows(4, (z) => { for (const [i, r] of [[0, 0.95], [1, 0.62], [2, 0.32]]) { k.paint(T.metal, 0.8, 1).tube(0, h - 0.62 - i * 0.2, z, r + 0.03, 0.03, 32); k.paint([1, 0.86, 0.62], 0, 0, 1.9).tube(0, h - 0.7 - i * 0.2, z, r, 0.08, 32); } k.paint(T.metal, 0.8, 1).rod([0, h - 0.6, z], [0, h, z], 0.02); lamp([0, h - 1.15, z], shade(T.light, 1.35), T.r * 1.1, 2.6); for (const q of [-1, 1]) lamp([q * (X - 1.9), h - 0.85, z], shade(T.light, 0.6), 1.9, 0); });
    } else if (T.lamp === 'drum') {
      flat(T.roof); k.paint(T.beam, 0.25); for (let i = 0; i < 46; i++) for (const q of [-1, 1]) k.box(q * (X - 1.35), h - 0.16, z0 - 0.3 - i * 0.61, 2.5, 0.16, 0.12);
      rows(4, (z, i) => { const x = i % 2 ? 1.5 : -1.5; k.paint([0.92, 0.97, 1], 0, 0, 1.5).turn(x, z, [[1.05, h - 0.02], [0, h - 0.02]], 36); k.paint('#ffffff', 0.1).turn(x, z, [[1.05, h - 0.1], [1.12, h - 0.1], [1.12, h - 0.01], [1.05, h - 0.01], [1.05, h - 0.1]], 36); out.shafts.push({p: [x, h, z], to: [x + 0.5, 0, z - 0.6], w: 1.9, c: [0.07, 0.075, 0.075]}); lamp([x, h - 0.4, z], shade(T.light, 1.7), T.r, 0); }); rows(3, (z) => { for (const x of [-4.4, 4.4]) { const y = h - 1.5; k.paint(T.metal, 0.6, 1).rod([x, y + 0.2, z], [x, h, z], 0.01); k.paint(T.accent, 0.3).turn(x, z, [[0.36, y], [0.12, y + 0.2], [0.04, y + 0.26], [0, y + 0.26]], 28); k.paint([1, 0.9, 0.7], 0, 0, 2.4).ball(x, y + 0.03, z, 0.075, 12, 8); k.paint([1, 0.88, 0.68], 0, 0, 0.9).turn(x, z, [[0.0, y + 0.18], [0.1, y + 0.185], [0.35, y + 0.005]], 28); lamp([x, y - 0.05, z], [0.6, 0.5, 0.34], 1.9, 0.9); } });
    } else if (T.lamp === 'tubes') {
      flat(T.roof); const bands = [['#ffb52e', 1.2], ['#ff7a2e', 1.65], ['#ff3d2e', 2.1]]; bands.forEach(([c, x]) => { const g = ink(c, 1); for (const q of [-1, 1]) { k.paint(g, 0, 0, 3).box(q * x, h - 0.14, mid, 0.07, 0.07, L - 0.4, 9); k.paint(shade(g, 0.5), 0.1).box(q * x, h - 0.06, mid, 0.3, 0.05, L, 4); } }); k.paint(T.beam, 0.2); for (let i = 0; i < 14; i++) for (const q of [-1, 1]) k.box(q * (X / 2 + 1.3), h - 0.5, z0 - 1 - i * 2, X - 2.7, 0.5, 0.18, 1);
      rows(5, (z) => { lamp([0, h - 0.3, z], [1.15, 0.52, 0.2], 2.6, 0); for (const x of [-4.9, 4.9]) { const y = h - 0.75; k.paint('#15100d', 0.4).rod([x, y, z], [x * 0.96, y + 0.3, z], 0.11, 0.08, 14); k.paint([1, 0.9, 0.72], 0, 0, 4).rod([x * 1.001, y - 0.012, z], [x, y - 0.002, z], 0.09, 0.09, 14); lamp([x, y - 0.1, z], shade(T.light, 1.5), T.r, 1.1); } });
    } else if (T.lamp === 'panels') {
      flat(T.beam, h, 0.1); const nx = 6, nz = 12; for (let i = 0; i < nx; i++) for (let j = 0; j < nz; j++) k.paint([0.93, 0.97, 1], 0, 0, 1.45).sheet([-X + (i + 0.06) * w / nx, h - 0.03, z1 + (j + 0.05) * L / nz], [w / nx * 0.88, 0, 0], [0, 0, L / nz * 0.9]);
      rows(5, (z) => { for (const x of [-4.2, 0, 4.2]) lamp([x, h - 0.4, z], shade(T.light, 1.25), T.r, 0); });
    } else {                                                                       // no roof: a ground at night
      k.paint(T.beam, 0.4, 1); for (let i = 0; i <= 28; i += 2) for (const q of [-1, 1]) k.rod([q * X, h - 3.4, z0 - i * (L / 28)], [q * (X + 0.6), h - 2.4, z0 - i * (L / 28)], 0.05);
      for (const [x, z] of [[-1, z0 - 3], [1, z0 - 3], [-1, z1 + 3], [1, z1 + 3], [-1, mid], [1, mid]]) { const px = x * (X + 1.6), y = h + 3.4; k.paint(T.beam, 0.4, 1).rod([px, 0, z], [px, y, z], 0.16, 0.1, 10); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { const p = [px - x * 0.2, y - 0.5 + i * 0.42, z + (j - 1.5) * 0.46]; k.paint('#1a232d').box(p[0] + x * 0.1, p[1] - 0.19, p[2], 0.14, 0.38, 0.42); k.paint([0.93, 0.97, 1], 0, 0, 6).ball(p[0], p[1], p[2], [0.05, 0.15, 0.15], 10, 6); } lamp([px - x * 0.5, y + 0.1, z], shade(T.light, 1.25), T.r * 1.25, 5.5); }
      for (const q of [-1, 1]) k.paint(T.trim, 0.3).box(q * X, h - 3.5, mid, 0.3, 0.14, L, 1); out.night = {y: h};
    }
  }
  function dark() {
    const {w, h, z0, z1, gap} = s, X = w / 2, L = z0 - z1; room.sky = [0.018, 0.02, 0.026]; room.ground = [0.014, 0.014, 0.016]; wall.paint('#3a3633');
    wall.sheet([-X, 0, z0], [0, 0, -L], [0, h, 0], 16, 8, [0, 0, L / 2, h / 2]).sheet([X, 0, z1], [0, 0, L], [0, h, 0], 16, 8, [0, 0, L / 2, h / 2]); across(z0, -1, w, h + 0.6, wall); across(z1, 1, w, h + 0.6, wall); k.paint('#1b1917').sheet([-X, h, z1], [w, 0, 0], [0, 0, L], 6, 16);
    doorway(z0, -1, {trim: '#2a2725'}); doorway(z1, 1, {trim: '#2a2725'});
    for (const z of [z0 + 0.5, z1 - 0.5]) lamp([0, 2.6, z], [0.62, 0.5, 0.34], 1.3, 0);
    gap.years.forEach((y, i) => { const z = z0 - (i + 0.5) / gap.years.length * L, q = i % 2 ? 1 : -1, x = q * (X - 0.02); k.paint('#4a4640', 0.6, 1).box(x, 1.75, z, 0.05, 0.42, 0.16).rod([x, 1.9, z], [x - q * 0.2, 1.9, z], 0.012).tube(x - q * 0.2, 1.9, z, 0.05, 0.05, 12); glass.paint('#cfe0ff', 1).ball(x - q * 0.2, 2.07, z, [0.085, 0.13, 0.085], 16, 10); k.paint('#26231f').rod([x - q * 0.2, 1.95, z], [x - q * 0.2, 2.05, z], 0.006);
      if (q < 0) say(`g${y}`, 'dim', [x + 0.03, 1.36, z + 0.36], [0, 0, -0.72], [0, 0.29, 0], String(y)); else say(`g${y}`, 'dim', [x - 0.03, 1.36, z - 0.36], [0, 0, 0.72], [0, 0.29, 0], String(y)); });
    say('big', 'dimbig', [-1.7, 0.012, (z0 + z1) / 2 - 1.2], [3.4, 0, 0], [0, 0, -0.85], gap.title);
  }
  function hall() {
    const H = core.HALL, cx = s.cx, cz = s.cz, R = H.r, seg = 72; room.sky = [0.1, 0.12, 0.19]; room.ground = [0.1, 0.085, 0.07]; room.open = true; room.box = [-R, R, 0, 40, cz + R, cz - R]; out.disc = {x: cx, z: cz, r: R};
    // The wall, with the door left out of it
    const door = Math.asin((core.DOOR.w / 2) / R); wall.paint('#26314f'); const y1 = H.roof, first = wall.P.length / 3, rows = 10; for (let j = 0; j <= rows; j++) for (let i = 0; i <= seg; i++) { const a = mix(door, TAU - door, i / seg), n = [-Math.sin(a), 0, -Math.cos(a)]; wall.dot([cx + R * Math.sin(a), j / rows * y1, cz + R * Math.cos(a)], n, [i / seg * 38, j / rows * y1 / 2]); } for (let j = 0; j < rows; j++) for (let i = 0; i < seg; i++) { const a = first + j * (seg + 1) + i, b = a + seg + 1; wall.I.push(a, b + 1, a + 1, a, b, b + 1); }
    const dz = cz + R * Math.cos(door); wall.sheet([core.DOOR.w / 2, core.DOOR.h, dz], [-core.DOOR.w, 0, 0], [0, y1 - core.DOOR.h, 0], 6, 3); k.stand(); doorway(dz, -1, STONE); k.paint('#cfc9bd', 0.3).box(0, 0, dz + 0.7, core.DOOR.w + 0.6, 0.004, 1.4);
    const ring = (r, y, a, c, g = 0.5, m = 0, e = 0) => { k.paint(c, g, m, e); for (let i = 0; i < seg; i++) { const p = (q) => [cx + r * Math.sin(q / seg * TAU), y, cz + r * Math.cos(q / seg * TAU)]; k.rod(p(i), p(i + 1), a, a, 6); } };
    ring(R - 0.05, 0.12, 0.12, '#cfc9bd'); ring(R - 0.05, y1, 0.13, STONE.metal, 0.8, 1); ring(H.ring, y1, 0.055, STONE.metal, 0.8, 1); ring(4, y1, 0.045, STONE.metal, 0.8, 1); ring(R - 0.12, y1 - 0.22, 0.02, [1, 0.72, 0.36], 0, 0, 2.2);
    for (let i = 0; i < 24; i++) { const a = (i + 0.5) / 24 * TAU; k.paint(STONE.metal, 0.8, 1).rod([cx + 4 * Math.sin(a), y1, cz + 4 * Math.cos(a)], [cx + R * Math.sin(a), y1, cz + R * Math.cos(a)], 0.022, 0.022, 5); }
    glass.paint('#9fc3ff', 1).turn(cx, cz, [[R, y1], [4, y1]], 48);                // the roof, at second place
    for (const e of s.exhibits) {
      const n = 20, c = ink('#efe9dc'), gold = ink('#ffcf6b'); k.stand(e.x, 0, e.z, 0); k.paint('#d9d2c3', 0.5).turn(0, 0, [[0, 0], [0.68, 0], [0.68, 0.16], [0.6, 0.2], [0.56, 0.3], [0.5, 0.34]], 32);
      const shaft = (y0, y2, col, g, glow) => { const p = k.P.length / 3, m = Math.max(2, Math.round((y2 - y0) / 0.6)); k.paint(col, g, 0, glow); for (let j = 0; j <= m; j++) for (let i = 0; i <= 2 * n; i++) { const a = i / (2 * n) * TAU, r = (i % 2 ? 0.385 : 0.43), y = mix(y0, y2, j / m); k.dot([r * Math.sin(a), y, r * Math.cos(a)], [Math.sin(a), 0, Math.cos(a)], null, i % 2 ? shade(col, 0.62) : col); } for (let j = 0; j < m; j++) for (let i = 0; i < 2 * n; i++) { const a = p + j * (2 * n + 1) + i, b = a + 2 * n + 1; k.I.push(a, a + 1, b + 1, a, b + 1, b); } };
      shaft(0.34, y1, c, 0.45, 0); shaft(y1, e.tall, gold, 0.3, 1.25); k.paint(gold, 0.5, 1, 1.6).turn(0, 0, [[0.43, e.tall], [0.56, e.tall + 0.08], [0.56, e.tall + 0.18], [0, e.tall + 0.18]], 32); k.paint(gold, 0.8, 1, 0.9).turn(0, 0, [[0.43, y1 - 0.1], [0.52, y1 - 0.05], [0.52, y1 + 0.05], [0.43, y1 + 0.1]], 32); k.stand();
      const a = Math.atan2(e.x - cx, e.z - cz), l = [e.x - 1.15 * Math.sin(a), 0.5, e.z - 1.15 * Math.cos(a)]; room.lamps.push({p: l, c: [1.0, 0.74, 0.42], r: 1.7}); out.lamps.push({p: [e.x, y1 + 0.4, e.z], c: [0.9, 0.62, 0.28]}); out.halos.push({p: [e.x, (y1 + e.tall) / 2, e.z], size: 1.2 + 1.1 * (e.tall - y1), c: [0.42, 0.28, 0.11]}); out.block.push({x: e.x, z: e.z, r: 0.62, top: 9}); ticket(e);
      const d = [e.from[0], e.from[1]], n2 = Math.hypot(...d), f = [d[0] / n2, d[1] / n2], sd = [f[1], -f[0]], W = 1.5; say(`c-${e.data.id}`, 'column', [e.x + f[0] * 0.47 - sd[0] * W / 2, 1.62, e.z + f[1] * 0.47 - sd[1] * W / 2], [sd[0] * W, 0, sd[1] * W], [0, 0.75, 0], e.data.v);
    }
    lamp([cx, 9, cz], [0.5, 0.6, 0.95], 7, 0); say('seal', 'seal', [cx - 3.1, 0.012, cz + 3.1], [6.2, 0, 0], [0, 0, -6.2], near.seal); out.night = {y: y1, all: true};
  }
  function yard() {
    const stone = '#d8c49c', F = 17; room.sky = [0.15, 0.17, 0.3]; room.ground = [0.1, 0.09, 0.11]; room.open = true; room.box = [-45, 45, 0, 60, 60, 0]; k.stand();
    for (const [i, d] of [[0, 2.7], [1, 2.2], [2, 1.7]]) k.paint(stone, 0.1).box(0, i * 0.12 - 0.12, d / 2, 11 - i * 0.6, 0.12, d, 1);
    k.paint(stone, 0.08); { const D = core.DOOR, f = (a, b, y0, y2) => k.sheet([a, y0, 0], [b - a, 0, 0], [0, y2 - y0, 0], Math.round((b - a) * 2), Math.round((y2 - y0) * 2)); f(-F / 2, -D.w / 2, 0, 6.4); f(D.w / 2, F / 2, 0, 6.4); f(-D.w / 2, D.w / 2, D.h, 6.4); } doorway(0.0, 1, {trim: '#5b3820'});
    k.paint(stone, 0.1).box(0, 6.4, 0.75, F + 0.6, 0.95, 1.9, 0.7).box(0, 7.35, 0.85, F + 1.2, 0.16, 2.3, 0.8).slab(0, 7.51, 0.75, [[-F / 2 - 0.4, 0], [F / 2 + 0.4, 0], [0, 2.7]], 1.7);
    k.paint(shade(ink(stone), 1.15), 0.1); for (const q of [-1, 1]) k.rod([q * (F / 2 + 0.75), 7.6, 1.8], [0, 10.42, 1.8], 0.14, 0.14, 6);
    for (const x of [-7.4, -4.1, 4.1, 7.4]) { k.paint(stone, 0.15).turn(x, 1.05, [[0, 0], [0.62, 0], [0.62, 0.22], [0.52, 0.3], [0.46, 0.4], [0.44, 3], [0.38, 5.95], [0.46, 6.05], [0.6, 6.25], [0.6, 6.4]], 24); }
    for (const x of [-5.75, 5.75]) { k.paint([1, 0.66, 0.3], 0, 0, 1.25).sheet([x - 0.6, 1.5, 0.02], [1.2, 0, 0], [0, 2.6, 0]); k.paint('#5b3820', 0.2); for (const q of [-0.6, 0, 0.6]) k.box(x + q, 1.5, 0.04, 0.07, 2.6, 0.06); for (const y of [1.5, 2.35, 3.2, 4.05]) k.box(x, y, 0.04, 1.3, 0.07, 0.06); }
    for (const [x, z] of [[-2.6, 6], [2.6, 6], [-2.6, 13], [2.6, 13]]) { k.paint('#1b1f22', 0.5).turn(x, z, [[0, 0], [0.16, 0], [0.12, 0.3], [0.05, 0.4], [0.04, 2.7], [0.12, 2.76], [0, 2.8]], 12); k.paint([1, 0.7, 0.34], 0, 0, 3).ball(x, 3, z, [0.13, 0.19, 0.13], 12, 8); k.paint('#1b1f22', 0.5).turn(x, z, [[0.18, 3.2], [0.02, 3.36], [0, 3.42]], 10); lamp([x, 3, z], [1.6, 0.92, 0.42], 2.6, 1.8); }
    for (const x of [-1, 1]) lamp([x * 2.6, 3.3, 1.9], [1.5, 0.85, 0.38], 2.4, 0); lamp([0, 2.4, 0.4], [1.6, 0.9, 0.4], 1.6, 0); lamp([0, 8, 9], [0.42, 0.4, 0.55], 7, 0);
    for (let i = 0; i < 26; i++) { const q = i % 2 ? 1 : -1, r = ((i * 7919) % 97) / 97, x = q * (12 + r * 14 + (i >> 1) * 0.6), z = 2 + ((i * 613) % 89) / 89 * 22 - 8, h = 3.6 + 3.2 * r; k.paint(shade(ink('#1f3626'), 0.75 + 0.5 * r)).rod([x, 0, z], [x, h * 0.4, z], 0.16, 0.12, 6).ball(x, h * 0.72, z, [h * 0.32, h * 0.42, h * 0.32], 10, 8); }
    k.paint('#9b8a6a').box(0, 0, 14, 3.4, 0.015, 24, 0.8); say('name', 'name', [-5.6, 6.5, 1.715], [11.2, 0, 0], [0, 0.76, 0], 'THE LONG ROOM'); say('since', 'since', [-1.5, 7.72, 1.62], [3, 0, 0], [0, 1.1, 0], near.since); out.night = {y: 0, dusk: true};
  }
}
const PLACED = new Set(['bat', 'scales', 'batter', 'bowler', 'tower', 'balls', 'own']);
