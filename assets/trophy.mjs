// The Draft's cup, and the moment it is lifted: the team on a stage at night, the cup going up, confetti, then the cup by itself with the
// club, the season and the best player engraved on it and a plate on its base for every title. Loaded only when somebody has won.
// The cup is modelled in Blender (blender/trophy_models.py). cup(), confetti() and stage() need no screen, so Node can test them.
import {MODELS} from './trophy-models.mjs';

const TAU = Math.PI * 2, PER = 12;                                          // plates to a step of the base
export const TOP = 3.68, BASE = 0.4, KIT = '#e8602c';                       // its height without the steps, the height of a step, and the user's colour in the 3D ground
const BAND = {low: 2.03, high: 2.49, r: [0.777, 0.803]}, PLINTH = {low: 0.09, high: 0.39, r: 0.7285}, SIDE = 0.94 * Math.cos(TAU / 24);
const lerp = (a, b, t) => a + (b - a) * t, clamp = (x, a = 0, b = 1) => Math.min(Math.max(x, a), b), ease = (t) => { t = clamp(t); return t * t * (3 - 2 * t); };

// A model written by blender/kit.py as three.js geometry.
export function shape(T, m) {
  const g = new T.BufferGeometry(), read = (s, Type) => new Type(Uint8Array.from(atob(s), (c) => c.charCodeAt(0)).buffer), col = read(m.color, Uint8Array), c = new T.Color(), lin = new Float32Array(col.length);
  for (let i = 0; i < col.length; i += 3) { c.setRGB(col[i] / 255, col[i + 1] / 255, col[i + 2] / 255, T.SRGBColorSpace); lin.set([c.r, c.g, c.b], i); }
  g.setAttribute('position', new T.BufferAttribute(Float32Array.from(read(m.position, Int16Array), (v) => v / 32767 * m.size), 3));
  g.setAttribute('normal', new T.BufferAttribute(read(m.normal, Int8Array), 3, true));
  g.setAttribute('color', new T.BufferAttribute(lin, 3));
  g.setIndex(new T.BufferAttribute(read(m.index, Uint16Array), 1));
  return g;
}

// ---------- what is written on it. new_: makes a canvas; Node passes its own ----------
const canvas = (w, h) => Object.assign(document.createElement('canvas'), {width: w, height: h});
const SERIF = 'Georgia, "Times New Roman", serif';
// The largest size up to `most` at which every line fits.
function sized(x, lines, wide, most, weight = 600) {
  let size = most;
  for (; size > 12; size -= 2) { x.font = `${weight} ${size}px ${SERIF}`; if (lines.every((l) => x.measureText(l).width <= wide)) break; }
  return size;
}
// Long names go on two lines, split as evenly as the words allow.
export function lines(name, long = 13) {
  const w = name.split(' ');
  if (name.length <= long || w.length < 2) return [name];
  let best = null;
  for (let i = 1; i < w.length; i++) { const l = [w.slice(0, i).join(' '), w.slice(i).join(' ')], m = Math.max(l[0].length, l[1].length); if (!best || m < best.m) best = {l, m}; }
  return best.l;
}
// Round the bowl: the club twice, so that one of them can always be found.
function bowlFace(make, name, under) {
  const W = 3072, H = 288, c = make(W, H), x = c.getContext('2d'), l = lines(name.toUpperCase()), wide = W * 0.265;
  x.fillStyle = '#f2f4f8'; x.fillRect(0, 0, W, H);
  x.fillStyle = '#1d1a1c'; x.textAlign = 'center'; x.textBaseline = 'middle';
  const size = sized(x, l, wide, l.length > 1 ? 92 : 124), room = l.length > 1 ? [66, 150] : [108];
  for (const at of [0, W / 2, W]) {
    x.font = `600 ${size}px ${SERIF}`;
    l.forEach((t, i) => x.fillText(t, at, room[i]));
    x.fillRect(at - 210, 211, 60, 3); x.fillRect(at + 150, 211, 60, 3);
    sized(x, [under], 270, 38, 400);
    x.fillText(under, at, l.length > 1 ? 236 : 214);
  }
  if (l.length > 1) { x.fillStyle = '#f2f4f8'; for (const at of [0, W / 2, W]) { x.fillRect(at - 212, 209, 64, 7); x.fillRect(at + 148, 209, 64, 7); } }
  return c;
}
function plinthFace(make, top, name) {
  const W = 3072, H = 200, c = make(W, H), x = c.getContext('2d');
  x.fillStyle = '#17100e'; x.fillRect(0, 0, W, H);
  x.fillStyle = '#ffd27a'; x.textAlign = 'center'; x.textBaseline = 'middle';
  for (const at of [0, W / 2, W]) {
    if (top) { x.font = `400 38px ${SERIF}`; x.fillText(top, at, 44); }
    sized(x, [name], W * 0.27, top ? 84 : 104); x.fillText(name, at, top ? 122 : 104);
  }
  return c;
}
// Every plate in one picture, four across.
function plateFaces(make, titles) {
  const w = 384, h = 192, rows = Math.ceil(titles.length / 4), c = make(4 * w, rows * h), x = c.getContext('2d');
  x.fillStyle = '#e9ecf2'; x.fillRect(0, 0, 4 * w, rows * h);
  titles.forEach((t, i) => {
    const a = (i % 4) * w, b = Math.floor(i / 4) * h, last = i === titles.length - 1;
    if (last) { x.fillStyle = '#ffce63'; x.fillRect(a, b, w, h); }
    x.fillStyle = '#1d1a1c'; x.textAlign = 'center'; x.textBaseline = 'middle';
    x.font = `600 52px ${SERIF}`; x.fillText(`Season ${t.no}`, a + w / 2, b + (t.star ? 62 : 98));
    if (t.star) { const l = lines(t.star, 17); sized(x, l, w - 56, l.length > 1 ? 36 : 40, 400); l.forEach((s, k) => x.fillText(s, a + w / 2, b + (l.length > 1 ? 112 + 38 * k : 126))); }
  });
  return c;
}

// info: {name, under: the line below the club, star: the best player, titles: [{no, star}], oldest first}. make: makes a canvas, or null for no writing.
export function cup(T, info = {}, make = null) {
  const g = new T.Group(), titles = (info.titles || []).slice(-3 * PER), steps = Math.max(1, Math.ceil(titles.length / PER)), vc = {vertexColors: true};
  const gold = new T.MeshStandardMaterial({color: '#f6b93e', metalness: 1, roughness: 0.17, side: T.DoubleSide, ...vc}), silver = new T.MeshStandardMaterial({color: '#e9ecf2', metalness: 1, roughness: 0.13, side: T.DoubleSide, ...vc});
  const wood = new T.MeshStandardMaterial({color: '#1d1310', roughness: 0.24, metalness: 0.1, ...vc}), put = (geo, m, y = 0) => { const x = new T.Mesh(geo, m); x.position.y = y; g.add(x); return x; };
  const picture = (c, repeat) => { const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; if (repeat) t.wrapS = T.RepeatWrapping; return t; };
  put(shape(T, MODELS.gold), gold); put(shape(T, MODELS.silver), silver); put(shape(T, MODELS.wood), wood);
  if (make && info.name) {
    const a = picture(bowlFace(make, info.name, info.under || 'Champions'), true), engraved = new T.MeshStandardMaterial({map: a, bumpMap: a, bumpScale: 2, metalness: 1, roughness: 0.2});
    put(new T.CylinderGeometry(BAND.r[1], BAND.r[0], BAND.high - BAND.low, 96, 1, true), engraved, (BAND.low + BAND.high) / 2);
    const b = picture(plinthFace(make, info.star ? 'Best player' : '', info.star || 'Champions'), true);
    put(new T.CylinderGeometry(PLINTH.r, PLINTH.r, PLINTH.high - PLINTH.low, 96, 1, true), new T.MeshStandardMaterial({map: b, roughness: 0.4, metalness: 0.2}), (PLINTH.low + PLINTH.high) / 2);
  }
  const step = shape(T, MODELS.step), plate = shape(T, MODELS.plate), wide = (k) => 1 + 0.16 * k;
  for (let k = 0; k < steps; k++) put(step, wood, -BASE * k).scale.set(wide(k), 1, wide(k));
  if (titles.length) {                                                      // the newest at the front in gold, the older ones round to its left
    const tin = new T.InstancedMesh(plate, new T.MeshStandardMaterial({metalness: 1, roughness: 0.22, ...vc}), titles.length), one = new T.Object3D(), c = new T.Color(), pos = [], nor = [], uv = [], rows = Math.ceil(titles.length / 4), v = new T.Vector3();
    titles.forEach((t, i) => {
      const back = titles.length - 1 - i, k = Math.floor(back / PER), a = -(back % PER) * TAU / PER, s = wide(k);
      one.position.set(Math.sin(a) * SIDE * s, -0.19 - BASE * k, Math.cos(a) * SIDE * s); one.rotation.set(0, a, 0); one.scale.set(s, 1, 1); one.updateMatrix(); tin.setMatrixAt(i, one.matrix); tin.setColorAt(i, c.set(back ? '#e9ecf2' : '#f6b93e'));
      const u = (i % 4) / 4, w = 1 - Math.floor(i / 4) / rows, q = (x, y) => { v.set(x * 0.184, y * 0.09, 0.0145).applyMatrix4(one.matrix); pos.push(v.x, v.y, v.z); nor.push(Math.sin(a), 0, Math.cos(a)); uv.push(u + (x + 1) / 8, w - (1 - y) / 2 / rows); };
      for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]]) q(x, y);
    });
    g.add(tin);
    if (make) {
      const f = new T.BufferGeometry(), t = picture(plateFaces(make, titles));
      for (const [n, l, d] of [['position', pos, 3], ['normal', nor, 3], ['uv', uv, 2]]) f.setAttribute(n, new T.Float32BufferAttribute(l, d));
      put(f, new T.MeshStandardMaterial({map: t, bumpMap: t, bumpScale: 1.5, metalness: 0.85, roughness: 0.3}));
    }
  }
  g.userData.foot = BASE * steps;                                           // how far it reaches below its own zero
  return g;
}

// ---------- confetti: two cannons first, then it keeps falling for `last` seconds ----------
const COLOURS = ['#ffc84a', '#fff4d8', KIT, '#ffb020', '#f4f1ea', '#ffd97a'];
export function confetti(T, rng, count = 420, last = 9, delay = 0) {
  const mesh = new T.InstancedMesh(new T.PlaneGeometry(0.075, 0.042), new T.MeshBasicMaterial({side: T.DoubleSide}), count), one = new T.Object3D(), c = new T.Color(), HIGH = 4.6;
  const bits = Array.from({length: count}, (_, i) => {
    const side = i % 2 ? 1 : -1, a = 0.55 + rng() * 0.7, v = 5 + 5.5 * rng(), shot = i < count * 0.72;
    mesh.setColorAt(i, c.set(COLOURS[i % COLOURS.length]));
    return {p: shot ? [side * 3.1, 0.3, 0.6 + rng()] : [(rng() - 0.5) * 8, HIGH + rng() * 3, (rng() - 0.35) * 5], v: shot ? [-side * v * Math.cos(a) * 0.62, v * Math.sin(a) * 1.15, (rng() - 0.35) * 2.4] : [0, -0.8, 0], from: shot ? delay + rng() * 0.45 : delay, drop: 0.65 + rng() * 0.6, a: rng() * 7, s: 2 + rng() * 5, on: true};
  });
  mesh.frustumCulled = false;
  return {mesh, bits, step(dt, t) {                    // returns whether any is still in the air
    let left = 0;
    bits.forEach((b, i) => {
      const out = b.on && t >= b.from;
      if (out) {
        const slow = Math.exp(-1.5 * dt);
        b.v[0] *= slow; b.v[2] *= slow; b.v[1] = b.v[1] > -b.drop ? b.v[1] * Math.exp(-0.75 * dt) - 5.2 * dt : -b.drop;
        for (const k of [0, 1, 2]) b.p[k] += b.v[k] * dt;
        if (b.p[1] < -0.5) { if (t < last) { b.p = [(rng() - 0.5) * 8, HIGH + rng(), (rng() - 0.35) * 5]; b.v = [0, -b.drop, 0]; } else b.on = false; }
      }
      left += b.on;
      one.position.set(b.p[0] + 0.12 * Math.sin(t * 1.7 + b.a), b.p[1], b.p[2]); one.rotation.set(t * b.s + b.a, b.a, t * b.s * 0.6); one.scale.setScalar(out && b.on ? 1 : 0);
      one.updateMatrix(); mesh.setMatrixAt(i, one.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    return left > 0;
  }};
}

// What the metal mirrors, and what lights it: [w, h, x, y, z, brightness, colour], all facing the middle. A dark hall with a few bright windows.
export const PANELS = [[5, 8, -9, 5, 4, 7], [3, 9, 9, 3, 5, 5, '#ffe2b8'], [9, 3, 0, 11, 0, 8], [7, 4, 0, 2, -10, 2.5, '#ffb077'], [1.2, 7, 3.5, 3, 10, 6], [4, 6, -8, 1, -5, 3, '#ffd9a0'], [4, 6, 8, 1, -5, 3, '#ffd9a0']];
export const HALL = '#4a3a30';
export function mirrored(T, renderer, panels = PANELS, hall = HALL) {
  const room = new T.Scene();
  room.background = new T.Color(hall);
  for (const [w, h, x, y, z, power, tint = '#ffffff'] of panels) { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({color: new T.Color(tint).multiplyScalar(power), side: T.DoubleSide})); m.position.set(x, y, z); m.lookAt(0, 1, 0); room.add(m); }
  const maker = new T.PMREMGenerator(renderer), light = maker.fromScene(room, 0.03);
  maker.dispose(); room.traverse((o) => { if (o.geometry) { o.geometry.dispose(); o.material.dispose(); } });
  return light;
}

// ---------- the stage ----------
const LIFT = 2.1, FORWARD = 5.2, HOME = 7;                                  // seconds: the cup goes up, leaves the captain's hands, stands in front
const SPOTS = [[0, 0.62], [-0.74, 0.12], [0.74, 0.12], [-1.44, -0.06], [1.44, -0.06], [-2.14, -0.34], [2.14, -0.34], [-0.4, -0.72], [0.4, -0.72], [-1.1, -0.86], [1.1, -0.86]];
const SKINS = ['#b07a52', '#c99468', '#8a5a3a', '#e0b48c', '#6d4530', '#d8a47a'];
// S and F: assets/stadium.mjs and assets/stadium-figures.mjs, for the players' parts and poses.
export function stage(T, S, F, info, {make = null, rng = Math.random, calm = false} = {}) {
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(30, 1.6, 0.1, 80), put = (geo, m) => { const x = new T.Mesh(geo, m); scene.add(x); return x; };
  { // the sky over the stands, and the lights of the crowd
    const g = new T.PlaneGeometry(60, 26, 1, 12), p = g.attributes.position, col = [], c = new T.Color(), stops = [[-13, '#0a0f26'], [-3, '#241a44'], [0.5, '#7a3f63'], [2.4, '#3b2c66'], [6, '#121a45'], [13, '#060a1c']].map(([h, v]) => [h, new T.Color(v)]);
    for (let i = 0; i < p.count; i++) { const h = p.getY(i), k = Math.max(1, stops.findIndex((s) => h <= s[0])), [a, b] = [stops[k - 1], stops[k]]; c.copy(a[1]).lerp(b[1], (h - a[0]) / (b[0] - a[0])); col.push(c.r, c.g, c.b); }
    g.setAttribute('color', new T.Float32BufferAttribute(col, 3));
    put(g, new T.MeshBasicMaterial({vertexColors: true, toneMapped: false, depthWrite: false})).position.set(0, 2, -20);
  }
  const N = 170, glow = new T.InstancedMesh(new T.CircleGeometry(1, 20), new T.MeshBasicMaterial({transparent: true, opacity: 0.36, blending: T.AdditiveBlending, depthWrite: false, toneMapped: false}), N), one = new T.Object3D(), tint = new T.Color(), dots = [];
  for (let i = 0; i < N; i++) {
    const tower = i < 24, x = tower ? (i % 4 < 2 ? -1 : 1) * (5.4 + 3.2 * (i % 2)) + (i % 3 - 1) * 0.42 : (rng() - 0.5) * 26, y = tower ? 5.6 + 0.42 * (Math.floor(i / 12)) + 0.5 * (i % 2) : 0.2 + 3.2 * rng() ** 1.4;
    dots.push({x, y, z: -14 - 3 * rng(), r: tower ? 0.27 : 0.09 + 0.2 * rng() ** 2, a: rng() * 7, tower});
    glow.setColorAt(i, tint.set(tower ? '#fff6e0' : ['#ffcf8a', '#ff9d6b', '#a9b8ff', '#fff1d0', KIT][Math.floor(rng() * 5)]).multiplyScalar(tower ? 1 : 0.35 + 0.65 * rng()));
  }
  glow.frustumCulled = false; scene.add(glow);
  const rays = new T.MeshBasicMaterial({color: '#ffdca8', vertexColors: true, transparent: true, opacity: 0.16, blending: T.AdditiveBlending, depthWrite: false, side: T.DoubleSide, toneMapped: false}), beams = [];
  for (const [x, lean] of [[-4.6, 0.5], [-2.2, 0.18], [2.2, -0.18], [4.6, -0.5]]) { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute([-0.04, 0, 0, 0, 0, 0, 0.04, 0, 0, -1.3, 9, 0, 0, 9, 0, 1.3, 9, 0], 3)); g.setAttribute('color', new T.Float32BufferAttribute([0, 1, 0, 0, 0, 0].flatMap((v) => [v, v, v]), 3)); g.setIndex([0, 1, 4, 0, 4, 3, 1, 2, 5, 1, 5, 4]); const b = put(g, rays); b.position.set(x, 0.2, -4); beams.push({b, lean}); }

  const floor = new T.MeshStandardMaterial({color: '#141a38', roughness: 0.28, metalness: 0.4}), rim = new T.MeshStandardMaterial({color: '#f6b93e', metalness: 1, roughness: 0.25});
  put(new T.CylinderGeometry(3.3, 3.3, 0.3, 64), floor).position.y = -0.15;
  put(new T.TorusGeometry(3.3, 0.035, 8, 80).rotateX(Math.PI / 2), rim);
  put(new T.CylinderGeometry(9, 9, 0.1, 48), new T.MeshLambertMaterial({color: '#0b1026'})).position.y = -0.36;
  const stand = put(new T.CylinderGeometry(0.46, 0.52, 1, 48), floor), hoop = put(new T.TorusGeometry(0.47, 0.018, 8, 64).rotateX(Math.PI / 2), rim);
  stand.position.set(0, 0.24, 2.5); hoop.position.set(0, 0.74, 2.5);
  if (make) {                                                               // the club's name in lights over their heads
    const c = make(2048, 128), x = c.getContext('2d'), text = `${info.name.toUpperCase()}   •   CHAMPIONS`;
    x.fillStyle = '#0a0e24'; x.fillRect(0, 0, 2048, 128); x.fillStyle = '#ffc765'; x.textAlign = 'center'; x.textBaseline = 'middle';
    sized(x, [text], 1500, 88, 700); x.fillText(text, 1024, 68);
    const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8;
    const a = 1.25, b = put(new T.CylinderGeometry(5.4, 5.4, 0.42, 48, 1, true, Math.PI - a / 2, a), new T.MeshBasicMaterial({map: t, side: T.BackSide, toneMapped: false}));
    t.wrapS = T.RepeatWrapping; t.repeat.x = -1; b.position.set(0, 3.32, 3.3);
  }
  const lights = [[new T.HemisphereLight('#9fb0ff', '#2a1c30', 1.2), 0.25], ...[[-2, 5, 7, 2.6, '#fff0d8', 0.2], [-5, 5, -6, 3.4, '#ffd9a0', 0.8], [5, 5, -6, 3.4, '#a8bcff', 0.8]].map(([x, y, z, k, tone, left]) => { const l = new T.DirectionalLight(tone, k); l.position.set(x, y, z); return [l, left]; })].map(([l, left]) => { scene.add(l); return {l, full: l.intensity, left}; });      // left: how much of it stays on when the cup has come forward

  // ---------- the team ----------
  const PART = {torso: 1, limb: 9, head: 1, cap: 1, shoe: 2, hand: 2}, skin = new T.MeshLambertMaterial({vertexColors: true}), mesh = {}, used = {}, V = () => new T.Vector3(), a_ = V(), b_ = V(), x_ = V(), y_ = V(), z_ = V(), root = new T.Matrix4(), mat = new T.Matrix4();
  for (const k in PART) { mesh[k] = new T.InstancedMesh(k === 'hand' ? new T.IcosahedronGeometry(1, 2) : S.model(T, k), k === 'hand' ? new T.MeshLambertMaterial() : skin, PART[k] * SPOTS.length); mesh[k].frustumCulled = false; for (let i = 0; i < mesh[k].count; i++) mesh[k].setColorAt(i, tint.set('#fff')); scene.add(mesh[k]); }
  const men = SPOTS.map(([x, z], i) => ({x, z, yaw: -x * 0.13, skin: SKINS[Math.floor(rng() * SKINS.length)], size: 0.97 + 0.07 * rng(), wait: i ? 0.05 + 0.28 * rng() : 0, beat: 5.4 + 1.6 * rng(), a: rng() * 6, jump: i ? 0.1 + 0.13 * rng() : 0}));
  const bar = (k, a, b, w, d, c, along = [1, 0, 0]) => {
    const i = used[k]++;
    a_.set(...a).applyMatrix4(root); b_.set(...b).applyMatrix4(root); y_.subVectors(b_, a_); z_.crossVectors(x_.set(...along).transformDirection(root), y_).normalize(); x_.crossVectors(y_, z_).normalize();
    mesh[k].setMatrixAt(i, mat.makeBasis(x_.multiplyScalar(w), y_, z_.multiplyScalar(d)).setPosition(a_)); mesh[k].setColorAt(i, tint.set(c));
  };
  const piece = (k, at, s, c) => { const i = used[k]++; mesh[k].setMatrixAt(i, mat.makeScale(s, s, s).setPosition(...at).premultiply(root)); mesh[k].setColorAt(i, tint.set(c)); };
  const LOW = {hip: [0, 0.72, -0.12], chest: [0, 1.12, 0.12], head: [0, 1.36, 0.26], fl: [0.24, 0, 0.02], fr: [-0.24, 0, 0.02], hl: [0.2, 0.8, 0.5], hr: [-0.2, 0.8, 0.5], bat: [0, -1, 0]}, dark = '#1c2850';
  function team(t) {
    for (const k in PART) used[k] = 0;
    men.forEach((m, i) => {
      const up = ease((t - LIFT - m.wait) / 0.42), shake = t < LIFT ? Math.sin(t * 34 + m.a) * 0.018 * ease(t / LIFT) : 0, hop = calm ? 0 : up * m.jump * Math.abs(Math.sin((t - LIFT) * m.beat / 2 + m.a)) * Math.exp(-Math.max(0, t - 12) / 6), free = ease((t - FORWARD) / 0.7);
      let p;
      if (i) p = F.blend({...LOW, hl: [0.24, 0.72 + shake * 2, 0.5], hr: [-0.24, 0.72 - shake * 2, 0.5]}, {...F.CHEER, hl: [0.3 + 0.1 * Math.sin(t * 5 + m.a), 2.0, 0.12], hr: [-0.3 - 0.1 * Math.sin(t * 4.4 + m.a), 2.0, 0.12]}, up);
      else {                                                                // the captain, with both hands on the cup until it leaves him
        const h = hold(t), w = lerp(0.19, 0.42, free);
        p = F.blend(LOW, {...F.CHEER, head: [0, 1.7, -0.02]}, up); p.hl = [w, Math.min(h[1] + 0.06, 2.06), h[2] - m.z]; p.hr = [-w, Math.min(h[1] + 0.06, 2.06), h[2] - m.z];
        if (free) for (const k of ['hl', 'hr']) { p[k][1] = lerp(p[k][1], 2.02, free); p[k][2] = lerp(p[k][2], 0.1, free); }
      }
      one.position.set(m.x, hop, m.z); one.rotation.set(0, m.yaw, 0); one.scale.setScalar(m.size); one.updateMatrix(); root.copy(one.matrix);
      const l = F.limbs(p), neck = [p.chest[0], p.chest[1] + 0.07, p.chest[2]];
      bar('torso', [p.hip[0], p.hip[1] - 0.06, p.hip[2]], neck, 0.22, 0.13, KIT);
      bar('limb', [p.hip[0] - 0.08, p.hip[1] - 0.01, p.hip[2]], [p.hip[0] + 0.08, p.hip[1] - 0.01, p.hip[2]], 0.125, 0.135, dark, [0, 0, 1]);
      for (const s of [0, 1]) {
        const f = l.feet[s];
        bar('limb', l.elbows[s], l.shoulders[s], 0.07, 0.07, KIT); bar('limb', l.hands[s], l.elbows[s], 0.052, 0.052, m.skin); bar('limb', l.knees[s], l.hips[s], 0.105, 0.105, dark); bar('limb', f, l.knees[s], 0.075, 0.075, dark);
        bar('shoe', [f[0], f[1] - 0.02, f[2] - 0.08], [f[0], f[1] - 0.02, f[2] + 0.17], 0.055, 0.06, '#f5f5f5'); piece('hand', l.hands[s], 0.05, m.skin);
      }
      piece('head', p.head, 1.05, m.skin); piece('cap', p.head, 1.07, KIT);
    });
    for (const k in mesh) { mesh[k].instanceMatrix.needsUpdate = true; mesh[k].instanceColor.needsUpdate = true; }
  }

  // ---------- the cup: low in his hands, up, and then to the front ----------
  const trophy = cup(T, info, make), foot = trophy.userData.foot, SMALL = 0.17, LARGE = 0.415;
  const hold = (t) => { const u = ease((t - LIFT) / 0.5), pump = calm ? 0 : 0.05 * Math.sin((t - LIFT) * 5.6) * u; return [0, lerp(0.74, 2.06, u) + pump, lerp(1.2, 0.8, u)]; };
  scene.add(trophy);
  function show(t) {                                                        // t: seconds since it opened. Everything but the confetti follows from it
    const u = ease((t - FORWARD) / (HOME - FORWARD)), h = hold(Math.min(t, FORWARD + 0.4)), k = lerp(SMALL, LARGE, u);
    trophy.scale.setScalar(k);
    trophy.position.set(0, lerp(h[1], 0.745, u) + 0.5 * Math.sin(u * Math.PI) + foot * k, lerp(h[2], 2.5, u));
    team(t);
    for (const {l, full, left} of lights) l.intensity = full * lerp(1, left, u);
    stand.position.y = lerp(-0.9, 0.24, ease((t - FORWARD + 0.9) / 1.1)); hoop.position.y = stand.position.y + 0.5;
    dots.forEach((d, i) => { const w = d.tower ? 1 : 0.8 + 0.35 * Math.sin(t * 1.3 + d.a) + (calm ? 0 : 1.4 * Math.max(0, Math.sin(t * 2.1 + d.a * 9) - 0.985) * 60); one.position.set(d.x, d.y, d.z); one.rotation.set(0, 0, 0); one.scale.setScalar(d.r * w); one.updateMatrix(); glow.setMatrixAt(i, one.matrix); });
    glow.instanceMatrix.needsUpdate = true;
    beams.forEach(({b, lean}, i) => { b.rotation.z = lean + (calm ? 0 : 0.16 * Math.sin(t * 0.7 + i * 1.7)); }); rays.opacity = 0.05 + 0.13 * ease((t - LIFT) / 0.4);
    const near = ease(t / LIFT), out = ease((t - LIFT) / 0.8), eye = [lerp(lerp(1.5, 0.7, near), 0, u), lerp(lerp(1.0, 1.15, near), 1.75, ease((t - LIFT) / 4)), lerp(lerp(lerp(6.6, 5.6, near), 8.2, out), 7, u)], at = [0, lerp(lerp(1.12, 1.72, out), 1.6, u), lerp(0, 2.5, u)];
    const tall = clamp(1.25 / camera.aspect, 1, 1.45);                      // on a narrow box, stand further back
    camera.position.set(eye[0], eye[1], at[2] + (eye[2] - at[2]) * lerp(tall, 1 + (tall - 1) * 0.45, u)); camera.lookAt(...at);
  }
  return {scene, camera, trophy, show, papers: calm ? null : () => confetti(T, rng, 420, 13, LIFT + 0.12)};
}

// host: an element in the page. It tidies up after itself once host leaves the page. Throws when WebGL can't start.
// urls: {three, stadium, figures}. info: as for cup(), or only the winner's name.
export async function mount(host, urls, info) {
  if (typeof info === 'string') info = {name: info};
  const [T, S, F] = await Promise.all([import(urls.three), import(urls.stadium), import(urls.figures)]), calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const renderer = new T.WebGLRenderer({antialias: true}), el = renderer.domElement;
  renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  const light = mirrored(T, renderer), s = stage(T, S, F, info, {make: canvas, calm}), {scene, camera, trophy} = s, END = HOME + 1;
  scene.environment = light.texture; scene.environmentIntensity = 0.85;
  let paper = null, raf = 0, was = 0, t = calm ? END : 0, seen = true, spin = 0, drag = null, closed = false;
  function begin() {
    if (paper) { scene.remove(paper.mesh); paper.mesh.geometry.dispose(); paper.mesh.material.dispose(); }
    paper = s.papers && s.papers(); if (paper) scene.add(paper.mesh);
  }
  begin();
  // A slow graphics chip is never sent a frame before it has finished the last. They pile up otherwise, and leaving the page waits for them all.
  const gl = renderer.getContext();
  let sent = null;
  const behind = () => { if (!sent) return false; if (gl.getSyncParameter(sent, gl.SYNC_STATUS) === gl.UNSIGNALED) return true; gl.deleteSync(sent); sent = null; return false; };
  function draw(now) {
    raf = 0;
    if (closed) return;
    if (!host.isConnected) { close(); return; }
    if (behind()) { next(); return; }
    const dt = Math.min(0.05, was ? (now - was) / 1000 : 0), idle = calm || t < HOME ? 0 : 0.35;
    was = now; if (!calm) t += dt;
    if (!drag) { trophy.rotation.y += spin * dt; spin += (idle - spin) * Math.min(1, dt * 1.5); }
    if (paper && paper.mesh.visible) paper.mesh.visible = paper.step(dt, t);
    s.show(t);
    renderer.render(scene, camera);
    if (!window.OLD_CUP) sent = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
    if (!calm || drag || Math.abs(spin) > 0.01) next(); else was = 0;
  }
  const next = () => { if (!raf && seen && !document.hidden && !closed) raf = requestAnimationFrame(draw); };
  const size = new ResizeObserver(() => { const w = host.clientWidth, h = host.clientHeight; if (!w || !h) return; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); next(); });
  const sight = new IntersectionObserver(([e]) => { seen = e.isIntersecting; was = 0; if (!host.isConnected) close(); else next(); });
  const woke = () => { was = 0; next(); };
  function close() {
    if (closed) return;
    closed = true; cancelAnimationFrame(raf); size.disconnect(); sight.disconnect(); document.removeEventListener('visibilitychange', woke);
    scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); for (const m of [].concat(o.material || [])) { if (m.map) m.map.dispose(); m.dispose(); } });
    light.dispose(); renderer.dispose(); renderer.forceContextLoss(); el.remove();
  }
  el.addEventListener('pointerdown', (e) => { drag = {x: e.clientX, at: e.timeStamp}; el.setPointerCapture(e.pointerId); next(); });
  el.addEventListener('pointermove', (e) => { if (!drag) return; const d = (e.clientX - drag.x) * 0.012; trophy.rotation.y += d; spin = Math.max(-6, Math.min(6, d / Math.max(0.008, (e.timeStamp - drag.at) / 1000))); drag = {x: e.clientX, at: e.timeStamp}; next(); });
  for (const e of ['pointerup', 'pointercancel']) el.addEventListener(e, () => { drag = null; was = 0; next(); });
  el.addEventListener('webglcontextlost', () => { if (!closed) { close(); host.hidden = true; } });
  document.addEventListener('visibilitychange', woke);
  host.prepend(el); size.observe(host); sight.observe(host); next();
  return {close, calm, again() { t = 0; spin = 0; trophy.rotation.y = 0; begin(); woke(); }};
}
