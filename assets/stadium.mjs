// A floodlit ground in 3D that acts out deliveries. world() builds and moves the scene and needs no screen; mount() puts it on a page.
// The bat, ball, stumps and the players' parts were modelled in Blender (blender/stadium_models.py); every other shape is made here in code. The cricket is decided elsewhere (assets/draft-engine.js).
import {ROPE, STUMPS, CREASE, KEEPER, BOWLER, FIELD, TIERS, plan, approach, struck, ballAt} from './stadium-plan.mjs';
import * as F from './stadium-figures.mjs';
import {MODELS} from './stadium-models.mjs';

const TAU = Math.PI * 2, SIZE = 1.3;                                        // figures are drawn 1.3 times life size, to be seen from the stands
const KITS = ['#e8602c', '#2f7fe0'], SKIN = ['#b07a52', '#c99468', '#8a5a3a', '#e0b48c', '#6d4530', '#d8a47a'];
const lerp = (a, b, t) => a + (b - a) * t, clamp = (x, a = 0, b = 1) => Math.min(Math.max(x, a), b), ease = (t) => { t = clamp(t); return t * t * (3 - 2 * t); };
const RUNUP = 1.55, FROM = [-0.95, -23.5], TO = [-0.7, -9.1], RUN = 1.25;   // seconds and metres; seconds for one run
const STRIKER = 0, PARTNER = 1, FIRST = 2, UMP = 13, UMP2 = 14, PEOPLE = 15;

function dice(seed) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 2 ** 32; }; }

// A model as three.js geometry. Its colours are multiplied by the material's, and by each copy's: the team's, or the skin's.
export function model(T, name) {
  const m = MODELS[name], g = new T.BufferGeometry(), read = (s, Type) => new Type(Uint8Array.from(atob(s), (c) => c.charCodeAt(0)).buffer);
  const col = read(m.color, Uint8Array), c = new T.Color(), lin = new Float32Array(col.length);
  for (let i = 0; i < col.length; i += 3) { c.setRGB(col[i] / 255, col[i + 1] / 255, col[i + 2] / 255, T.SRGBColorSpace); lin.set([c.r, c.g, c.b], i); }
  g.setAttribute('position', new T.BufferAttribute(Float32Array.from(read(m.position, Int16Array), (v) => v / 32767 * m.size), 3));
  g.setAttribute('normal', new T.BufferAttribute(read(m.normal, Int8Array), 3, true));
  g.setAttribute('color', new T.BufferAttribute(lin, 3));
  g.setIndex(new T.BufferAttribute(read(m.index, Uint16Array), 1));
  return g;
}

export function world(T, {crowd = 9000, calm = false, seed = 11} = {}) {
  const rng = dice(seed), scene = new T.Scene(), camera = new T.PerspectiveCamera(38, 16 / 9, 0.5, 900);
  scene.background = new T.Color('#0b1430');
  scene.fog = new T.Fog('#2a2148', 230, 640);
  const mat = (color, o) => new T.MeshLambertMaterial({color, ...o}), glow = (color, o) => new T.MeshBasicMaterial({color, toneMapped: false, ...o});
  const put = (geo, m, name) => { const x = new T.Mesh(geo, m); x.name = name || ''; scene.add(x); return x; };
  scene.add(new T.HemisphereLight('#cfdcff', '#31502c', 1.9));
  for (const [x, z, k] of [[70, -50, 1.7], [-80, 40, 1.1]]) { const l = new T.DirectionalLight('#fff4e0', k); l.position.set(x, 90, z); scene.add(l); }

  { // the sky: dusk at the edge, night overhead
    const g = new T.SphereGeometry(700, 32, 24), p = g.attributes.position, col = new Float32Array(p.count * 3), c = new T.Color(), stops = [[-0.05, '#e08a5c'], [0.06, '#b2577a'], [0.17, '#4f3b86'], [0.36, '#1a2357'], [1, '#070c22']].map(([h, v]) => [h, new T.Color(v)]);
    for (let i = 0; i < p.count; i++) {
      const h = clamp(p.getY(i) / 700, -0.05, 1), west = 0.62 + 0.38 * Math.max(p.getZ(i) / 700, 0), k = Math.max(stops.findIndex((s) => h <= s[0]), 1), [a, b] = [stops[k - 1], stops[k]];
      c.copy(a[1]).lerp(b[1], (h - a[0]) / (b[0] - a[0])).multiplyScalar(lerp(west, 1, clamp(h * 3)));
      col.set([c.r, c.g, c.b], i * 3);
    }
    g.setAttribute('color', new T.BufferAttribute(col, 3));
    const sky = put(g, new T.MeshBasicMaterial({vertexColors: true, side: T.BackSide, depthWrite: false, fog: false, toneMapped: false}), 'sky');
    sky.renderOrder = -1;
    const pos = [], shine = [];
    for (let i = 0; i < 500; i++) { const a = rng() * TAU, y = 0.3 + 0.7 * rng(), r = Math.sqrt(1 - y * y), v = 0.25 + 0.75 * rng() ** 3; pos.push(Math.sin(a) * r * 680, y * 680, Math.cos(a) * r * 680); shine.push(v, v, v); }
    const s = new T.BufferGeometry(); s.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); s.setAttribute('color', new T.Float32BufferAttribute(shine, 3));
    scene.add(new T.Points(s, new T.PointsMaterial({size: 1.6, sizeAttenuation: false, vertexColors: true, fog: false})));
  }

  // ---------- grass ----------
  const flat = (list) => {                                                  // [[x, z, w, d, y, color], ...] as one mesh
    const pos = [], col = [], c = new T.Color();
    for (const [x, z, w, d, y, color] of list) {
      c.set(color);
      for (const [i, j] of [[0, 0], [0, 1], [1, 1], [0, 0], [1, 1], [1, 0]]) { pos.push(x + (i - 0.5) * w, y, z + (j - 0.5) * d); col.push(c.r, c.g, c.b); }
    }
    return shape(pos, col);
  };
  const shape = (pos, col) => {
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
    if (col) g.setAttribute('color', new T.Float32BufferAttribute(col, 3));
    g.computeVertexNormals();
    return g;
  };
  { // mown in stripes, each a strip of quads cut to the circle
    const R = 72, pos = [], col = [], light = new T.Color('#4f9a3d'), dark = new T.Color('#3f8433');
    for (let x = -R; x < R; x += 1.5) {
      const h = (v) => Math.sqrt(Math.max(R * R - v * v, 0)), a = h(x), b = h(x + 1.5), c = Math.floor((x + R) / 6) % 2 ? light : dark;
      pos.push(x, 0, -a, x, 0, a, x + 1.5, 0, b, x, 0, -a, x + 1.5, 0, b, x + 1.5, 0, -b);
      for (let i = 0; i < 6; i++) col.push(c.r, c.g, c.b);
    }
    put(shape(pos, col), mat('#fff', {vertexColors: true}), 'grass');
  }
  const white = '#f4f4ee', marks = [[0, 0, 3.05, 22.6, 0.02, '#cdb583'], [0, 0, 1.3, 19, 0.028, '#d8c294']];
  for (const s of [-1, 1]) marks.push([0, s * CREASE, 3.6, 0.09, 0.04, white], [0, s * STUMPS, 2.64, 0.09, 0.04, white], [1.32, s * 10, 0.09, 2.4, 0.04, white], [-1.32, s * 10, 0.09, 2.4, 0.04, white]);
  put(flat(marks), mat('#fff', {vertexColors: true}), 'pitch');
  { // the 30-yard ring: a dashed line round both sets of stumps
    const l = [];
    for (let i = 0; i < 88; i++) { const a = i / 88 * TAU; l.push([Math.sin(a) * 27.4, Math.cos(a) * 27.4 + Math.sign(Math.cos(a)) * STUMPS, 0.5, 0.5, 0.03, white]); }
    put(flat(l), mat('#fff', {vertexColors: true}), 'ring');
  }
  const rope = put(new T.TorusGeometry(ROPE, 0.16, 5, 120), mat('#fff'), 'rope');
  rope.rotation.x = Math.PI / 2; rope.position.y = 0.12;

  // ---------- stands ----------
  const lathe = (pts, m, name) => put(new T.LatheGeometry(pts.map(([r, y]) => new T.Vector2(r, y)), 96), m, name);
  const steps = ([r0, y0, r1, y1], rows) => { const l = [[r0, 0.3]]; for (let i = 0; i < rows; i++) { const r = lerp(r0, r1, i / rows), y = lerp(y0, y1, i / (rows - 1)); l.push([r, y], [lerp(r0, r1, (i + 1) / rows), y]); } return l; };
  const both = {side: T.DoubleSide}, ROWS = [13, 15], concrete = mat('#39456b', both);
  lathe(steps(TIERS[0], ROWS[0]), concrete, 'lower');
  lathe([[89, 12.5], ...steps(TIERS[1], ROWS[1]).slice(1)], concrete, 'upper');
  lathe([[88, 13], [90, 13], [90, 17]], mat('#1b2444', both), 'gap');
  lathe([[109, 32], [113, 32], [114, 0]], mat('#28335a', both), 'wall');
  lathe([[97, 41], [104, 43.5], [117, 42], [117, 40.6], [104, 42.4], [97, 40.4]], mat('#d5dcee', both), 'roof');
  const strip = (r, y, color, w = 0.2) => { const m = put(new T.TorusGeometry(r, w, 4, 120), glow(color)); m.rotation.x = Math.PI / 2; m.position.y = y; return m; };
  strip(97, 40.6, '#fff3d0', 0.28); strip(114.6, 27, KITS[0], 0.35); strip(115.2, 13, KITS[1], 0.35);
  { // light fins up the outside wall
    const fins = new T.InstancedMesh(new T.BoxGeometry(0.5, 30, 1.2), glow('#7f9cff'), 64);
    for (let i = 0; i < 64; i++) { const a = (i + 0.5) / 64 * TAU; fins.setMatrixAt(i, new T.Matrix4().makeRotationY(a).setPosition(Math.sin(a) * 114.2, 16, Math.cos(a) * 114.2)); }
    scene.add(fins);
  }
  const led = strip(90.2, 15, '#ffb27a', 0.3);
  const posts = new T.InstancedMesh(new T.CylinderGeometry(0.35, 0.5, 42, 6), mat('#8c97b8'), 32), M = new T.Matrix4();
  for (let i = 0; i < 32; i++) posts.setMatrixAt(i, M.makeTranslation(Math.sin(i / 32 * TAU) * 114, 21, Math.cos(i / 32 * TAU) * 114));
  scene.add(posts);
  put(new T.CircleGeometry(620, 48), mat('#0d1528')).rotation.x = -Math.PI / 2;
  scene.children[scene.children.length - 1].position.y = -0.6;
  { // the town outside
    const pos = [], col = [], c = new T.Color();
    for (let i = 0; i < 1500; i++) { const a = rng() * TAU, r = 150 + 380 * rng() ** 0.7; pos.push(Math.sin(a) * r, 0.5 + rng() * rng() * 26, Math.cos(a) * r); c.set(rng() < 0.75 ? '#ffc37a' : '#a9c6ff').multiplyScalar(0.35 + rng() * 0.65); col.push(c.r, c.g, c.b); }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new T.Float32BufferAttribute(col, 3));
    scene.add(new T.Points(g, new T.PointsMaterial({size: 1.5, vertexColors: true, fog: false})));
  }
  { // lamps under the roof, and phones held up in the seats
    const pos = [], col = [];
    for (let i = 0; i < 150; i++) { const a = i / 150 * TAU; pos.push(Math.sin(a) * 104, 42, Math.cos(a) * 104); col.push(1, 0.93, 0.78); }
    for (let i = 0; i < 260; i++) { const a = rng() * TAU, [r0, y0, r1, y1] = TIERS[rng() < 0.4 ? 0 : 1], q = 0.2 + rng() * 0.75, v = 0.5 + rng() * 0.5; pos.push(Math.sin(a) * lerp(r0, r1, q), lerp(y0, y1, q) + 1.5, Math.cos(a) * lerp(r0, r1, q)); col.push(v, v, v); }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new T.Float32BufferAttribute(col, 3));
    scene.add(new T.Points(g, new T.PointsMaterial({size: 0.62, vertexColors: true, fog: false, toneMapped: false})));
  }
  for (const s of [-1, 1]) { const m = put(new T.BoxGeometry(15, 6, 0.4), mat('#0c0f18')); m.position.set(0, 3.4, s * 70.6); }     // sight screens

  // ---------- floodlights ----------
  const TOWERS = [45, 135, 225, 315].map((d) => [Math.sin(d * TAU / 360) * 124, Math.cos(d * TAU / 360) * 124]);
  const mast = new T.InstancedMesh(new T.CylinderGeometry(0.8, 1.6, 66, 8), mat('#9aa5c4'), 4), lamps = new T.InstancedMesh(new T.SphereGeometry(0.85, 8, 6), glow('#fffbe8'), 4 * 28);
  scene.add(mast, lamps);
  const X = new T.Object3D(), HALO = halo();
  TOWERS.forEach(([x, z], i) => {
    mast.setMatrixAt(i, M.makeTranslation(x, 33, z));
    X.position.set(x, 69, z); X.lookAt(0, 0, 0); X.updateMatrix();
    const back = put(new T.BoxGeometry(17, 10, 0.6), mat('#2a3350')); back.position.copy(X.position); back.quaternion.copy(X.quaternion);
    for (let k = 0; k < 28; k++) lamps.setMatrixAt(i * 28 + k, new T.Matrix4().multiplyMatrices(X.matrix, new T.Matrix4().makeTranslation((k % 7 - 3) * 2.3, (Math.floor(k / 7) - 1.5) * 2.3, 0.6)));
    if (HALO) { const s = new T.Sprite(new T.SpriteMaterial({map: HALO, color: '#dfe9ff', blending: T.AdditiveBlending, depthWrite: false, transparent: true, opacity: 0.75, fog: false})); s.position.set(x * 0.985, 68.5, z * 0.985); s.scale.setScalar(58); scene.add(s); }
  });
  function halo() {
    if (typeof document === 'undefined') return null;
    const c = document.createElement('canvas'), g = c.getContext && c.getContext('2d'); c.width = c.height = 128;
    if (!g) return null;
    const r = g.createRadialGradient(64, 64, 2, 64, 64, 64); r.addColorStop(0, '#fff'); r.addColorStop(0.18, 'rgba(255,255,255,.42)'); r.addColorStop(0.5, 'rgba(255,255,255,.1)'); r.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = r; g.fillRect(0, 0, 128, 128);
    return new T.CanvasTexture(c);
  }
  // Words on the boards and the big screens are drawn on canvases; without one they stay plain.
  function panel(w, h) {
    if (typeof document === 'undefined') return null;
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    const g = c.getContext && c.getContext('2d');
    if (!g) return null;
    const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4;
    return {g, t, w, h};
  }
  const boards = panel(2048, 64), screen = panel(1024, 512);
  const ring = put(new T.CylinderGeometry(69.4, 69.4, 1.25, 96, 1, true), boards ? glow('#fff', {map: boards.t, side: T.BackSide}) : glow('#243a78', both), 'boards');
  ring.position.y = 0.75;
  if (boards) { boards.t.wrapS = T.RepeatWrapping; boards.t.repeat.x = -8; }
  const banner = (text, back = '#14224e', ink = '#ffffff') => {
    if (!boards) return;
    const {g, w, h, t} = boards;
    g.fillStyle = back; g.fillRect(0, 0, w, h); g.fillStyle = ink; g.font = '700 44px system-ui,sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
    for (let i = 0; i < 4; i++) g.fillText(text, (i + 0.5) * w / 4, h / 2 + 2, w / 4 - 30);
    t.needsUpdate = true;
  };
  for (const s of [-1, 1]) {
    const back = put(new T.BoxGeometry(35, 18.5, 1.4), mat('#141b30')), face = put(new T.PlaneGeometry(33, 16.5), screen ? glow('#fff', {map: screen.t}) : glow('#1c2c5c'));
    back.position.set(0, 52.4, s * 109); face.position.set(0, 52.4, s * 108.2); face.rotation.y = s > 0 ? Math.PI : 0;
  }
  // info: {score: '143/4', note: 'Need 20 from 12', team: 'My XI', side: 0 or 1}; big: a word that fills the screen
  function board(info, big) {
    if (!screen) return;
    const {g, w, h, t} = screen, kit = KITS[info && info.side || 0];
    g.fillStyle = big ? kit : '#0a1022'; g.fillRect(0, 0, w, h); g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle';
    if (big) { g.font = '800 250px system-ui,sans-serif'; g.fillText(big, w / 2, h / 2 + 10, w - 60); }
    else if (info) {
      g.fillStyle = kit; g.fillRect(0, 0, w, 22); g.fillStyle = '#cfd9f5'; g.font = '600 64px system-ui,sans-serif'; g.fillText(info.team || '', w / 2, 95, w - 60);
      g.fillStyle = '#fff'; g.font = '800 210px system-ui,sans-serif'; g.fillText(info.score || '', w / 2, 265, w - 60);
      g.fillStyle = '#ffd9a8'; g.font = '600 58px system-ui,sans-serif'; g.fillText(info.note || '', w / 2, 440, w - 60);
    }
    t.needsUpdate = true;
  }

  // ---------- the crowd ----------
  const cheer = {uCheer: {value: new T.Vector2(0, 0)}, uTime: {value: 0}, uWave: {value: -9}};
  {
    const body = new T.BoxGeometry(0.62, 0.8, 0.4).toNonIndexed(), head = new T.OctahedronGeometry(0.24, 0), n = body.attributes.position.count, k = head.attributes.position.count;
    body.translate(0, 0.4, 0); head.translate(0, 1.03, 0);
    const join = (name) => { const a = body.attributes[name].array, b = head.attributes[name].array, o = new Float32Array(a.length + b.length); o.set(a); o.set(b, a.length); return new T.BufferAttribute(o, 3); };
    const g = new T.BufferGeometry(); g.setAttribute('position', join('position')); g.setAttribute('normal', join('normal'));
    g.setAttribute('aHead', new T.BufferAttribute(new Float32Array(n + k).fill(1, n), 1));
    const seats = [];
    TIERS.forEach(([r0, y0, r1, y1], t) => { for (let row = 0; row < ROWS[t]; row++) { const r = lerp(r0, r1, (row + 0.55) / ROWS[t]), y = lerp(y0, y1, row / (ROWS[t] - 1)), m = Math.floor(TAU * r / 0.85); for (let i = 0; i < m; i++) { const a = i / m * TAU; if ((a * 24 / TAU) % 1 > 0.045 && !(t === 0 && row < 6 && Math.abs(Math.sin(a)) < 0.12)) seats.push([r, y, a]); } } });
    for (let i = seats.length - 1; i > 0; i--) { const j = Math.floor(rng() * (i + 1)); [seats[i], seats[j]] = [seats[j], seats[i]]; }       // any prefix is spread over the whole ground
    const count = Math.min(crowd, seats.length), m = mat('#fff'), people = new T.InstancedMesh(g, m, count), extra = new Float32Array(count * 4), c = new T.Color();
    for (let i = 0; i < count; i++) {
      const [r, y, a] = seats[i], end = Math.sin(a * 3 + 0.6) + rng() * 1.6 - 0.8, side = end > 0 ? 0 : 1, q = rng();
      X.position.set(Math.sin(a) * r, y, Math.cos(a) * r); X.rotation.set(0, a + Math.PI, 0); X.scale.setScalar(0.92 + rng() * 0.22); X.updateMatrix();
      people.setMatrixAt(i, X.matrix);
      c.set(q < 0.6 ? KITS[side] : ['#f0f0ea', '#e7c84f', '#46526f', '#b9443c', '#2b7a5b', '#d98fb0'][Math.floor(rng() * 6)]).multiplyScalar(0.62 + rng() * 0.45);
      people.setColorAt(i, c);
      extra.set([rng(), side, a, SKIN.length * rng()], i * 4);
    }
    X.scale.setScalar(1); X.rotation.set(0, 0, 0);
    g.setAttribute('aSeat', new T.InstancedBufferAttribute(extra, 4));
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, cheer);
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 aSeat;\nattribute float aHead;\nuniform vec2 uCheer;\nuniform float uTime;\nuniform float uWave;')
        .replace('#include <color_vertex>', '#include <color_vertex>\nvColor.rgb=mix(vColor.rgb,mix(vec3(.08,.03,.015),vec3(.5,.24,.12),fract(aSeat.w)),aHead);')
        .replace('#include <begin_vertex>', `#include <begin_vertex>
float joy=mix(uCheer.x,uCheer.y,aSeat.y);
float away=abs(mod(aSeat.z-uWave+3.14159,6.28318)-3.14159);
transformed.y+=joy*.6*abs(sin(uTime*(5.+3.*aSeat.x)+aSeat.x*6.28))+(uWave<-1.?0.:.8*smoothstep(.32,0.,away));`);
    };
    people.name = 'crowd';
    scene.add(people);
  }

  // ---------- people on the field ----------
  const PART = {torso: PEOPLE, limb: PEOPLE * 9, head: PEOPLE, helmet: 3, cap: PEOPLE, hat: 2, shoe: PEOPLE * 2, pad: 6, glove: 6, hand: PEOPLE * 2, bat: 2}, used = {}, mesh = {}, painted = mat('#fff', {vertexColors: true});
  for (const k in PART) mesh[k] = new T.InstancedMesh(k === 'hand' ? new T.IcosahedronGeometry(1, 1) : model(T, k), k === 'hand' ? mat('#fff') : painted, PART[k]);
  for (const k in mesh) { mesh[k].frustumCulled = false; mesh[k].name = k; for (let i = 0; i < PART[k]; i++) mesh[k].setColorAt(i, new T.Color('#fff')); scene.add(mesh[k]); }
  const tone = new T.CircleGeometry(1, 14).rotateX(-Math.PI / 2), shade = new T.InstancedMesh(tone, new T.MeshBasicMaterial({color: '#0a1c08', transparent: true, opacity: 0.17, depthWrite: false}), PEOPLE * 4 + 1);
  shade.frustumCulled = false; scene.add(shade);
  const men = Array.from({length: PEOPLE}, (_, i) => ({at: [0, 0], yaw: 0, pose: F.STAND, show: true, skin: SKIN[Math.floor(rng() * SKIN.length)], role: i < 2 ? 'bat' : i >= UMP ? 'ump' : i === FIRST + KEEPER ? 'keep' : 'field', gait: rng() * 6}));
  const V = () => new T.Vector3(), a_ = V(), b_ = V(), x_ = V(), y_ = V(), z_ = V(), ref = V(), root = new T.Matrix4(), one = new T.Matrix4(), tint = new T.Color();
  const color = (k, i, c) => { tint.set(c); mesh[k].setColorAt(i, tint); };
  // A part from a to b, w wide along `along` and d deep the other way (both from the middle).
  function bar(k, a, b, w, d, c, along = [1, 0, 0]) {
    const i = used[k]++;
    a_.set(...a).applyMatrix4(root); b_.set(...b).applyMatrix4(root);
    y_.subVectors(b_, a_);
    ref.set(...along).transformDirection(root);
    z_.crossVectors(ref, y_).normalize(); x_.crossVectors(y_, z_).normalize();
    one.makeBasis(x_.multiplyScalar(w * SIZE), y_, z_.multiplyScalar(d * SIZE)).setPosition(a_);
    mesh[k].setMatrixAt(i, one); color(k, i, c);
  }
  // A part facing the way the man does, its middle at `at`.
  function piece(k, at, s, c) {
    const i = used[k]++;
    one.makeScale(...s).setPosition(...at); mesh[k].setMatrixAt(i, one.premultiply(root)); color(k, i, c);
  }
  // The bat: hands at g, the blade pointing along d, its face as near to the bowler (the batter's left) as that allows.
  function holdBat(g, d) {
    const i = used.bat++;
    y_.set(-d[0], -d[1], -d[2]); z_.set(1, 0, 0).addScaledVector(y_, -y_.x);
    if (z_.lengthSq() < 0.02) z_.set(0, 1, 0).addScaledVector(y_, -y_.y);
    z_.normalize(); x_.crossVectors(y_, z_);
    mesh.bat.setMatrixAt(i, one.makeBasis(x_, y_, z_).setPosition(...g).premultiply(root)); color('bat', i, '#ffffff');
  }
  let kit = [0, 1];                                                         // which side bats, which bowls
  function draw() {
    for (const k in PART) used[k] = 0;
    let s = 0;
    for (const m of men) {
      if (!m.show) continue;
      const p = m.pose, l = F.limbs(p), bat = m.role === 'bat', ump = m.role === 'ump', shirt = ump ? '#f2b8c6' : KITS[kit[bat ? 0 : 1]], legs = ump ? '#1b1d26' : tint.set(shirt).multiplyScalar(0.55).getStyle();
      X.position.set(m.at[0], 0, m.at[1]); X.rotation.set(0, m.yaw, 0); X.scale.setScalar(SIZE); X.updateMatrix(); root.copy(X.matrix);
      const neck = [p.chest[0], p.chest[1] + 0.07, p.chest[2]];
      bar('torso', [p.hip[0], p.hip[1] - 0.06, p.hip[2]], neck, 0.22, 0.13, shirt);
      bar('limb', [p.hip[0] - 0.08, p.hip[1] - 0.01, p.hip[2]], [p.hip[0] + 0.08, p.hip[1] - 0.01, p.hip[2]], 0.125, 0.135, legs, [0, 0, 1]);
      const grip = Math.hypot(...p.bat), d = p.bat.map((v) => v / grip), pads = bat || m.role === 'keep';
      for (const i of [0, 1]) {
        bar('limb', l.elbows[i], l.shoulders[i], 0.07, 0.07, shirt); bar('limb', l.hands[i], l.elbows[i], 0.055, 0.055, m.skin);
        bar('limb', l.knees[i], l.hips[i], 0.105, 0.105, legs); bar('limb', l.feet[i], l.knees[i], pads ? 0.055 : 0.075, pads ? 0.055 : 0.075, legs);
        const f = l.feet[i], h = l.hands[i];
        bar('shoe', [f[0], f[1] - 0.02, f[2] - 0.08], [f[0], f[1] - 0.02, f[2] + 0.17], 0.055, 0.06, ump ? '#15151a' : '#f5f5f5');
        if (pads) { const k = l.knees[i]; bar('pad', [f[0], f[1] + 0.02, f[2] + 0.03], [k[0], k[1] + 0.12, k[2] + 0.045], 0.105, 0.105, '#f7f7f2'); }
        if (bat) bar('glove', h.map((v, j) => v - d[j] * 0.055), h.map((v, j) => v + d[j] * 0.055), 0.05, 0.055, '#f7f7f2');
        else if (pads) bar('glove', [h[0], h[1] - 0.08, h[2]], [h[0], h[1] + 0.1, h[2] + 0.03], 0.085, 0.06, KITS[kit[1]]);
        else piece('hand', h, [0.045, 0.055, 0.045], m.skin);
      }
      if (bat) {                                                            // the bat, from the top hand down through the blade
        holdBat(p.hl.map((v, i) => (v + p.hr[i]) / 2), d);
      }
      piece('head', p.head, [1.08, 1.08, 1.08], m.skin); piece(ump ? 'hat' : pads ? 'helmet' : 'cap', p.head, [1.1, 1.1, 1.1], ump ? '#f7f3e6' : KITS[kit[bat ? 0 : 1]]);
      const mid = [m.at[0] + (Math.sin(m.yaw) * p.hip[2] + Math.cos(m.yaw) * p.hip[0]) * SIZE, m.at[1] + (Math.cos(m.yaw) * p.hip[2] - Math.sin(m.yaw) * p.hip[0]) * SIZE];
      for (const [tx, tz] of TOWERS) {                                      // four lights, four shadows
        const dx = mid[0] - tx, dz = mid[1] - tz, d = Math.hypot(dx, dz) || 1;
        X.position.set(mid[0] + dx / d, 0.05, mid[1] + dz / d); X.rotation.set(0, Math.atan2(dx, dz), 0); X.scale.set(0.3, 1, 1.15); X.updateMatrix(); shade.setMatrixAt(s++, X.matrix);
      }
    }
    X.position.set(ball.position.x, 0.055, ball.position.z); X.rotation.set(0, 0, 0); X.scale.setScalar(ball.visible ? ball.scale.x * 1.3 : 0); X.updateMatrix(); shade.setMatrixAt(s++, X.matrix);
    X.scale.setScalar(1); shade.count = s; shade.instanceMatrix.needsUpdate = true;
    for (const k in mesh) { mesh[k].count = used[k]; mesh[k].instanceMatrix.needsUpdate = true; mesh[k].instanceColor.needsUpdate = true; }
  }

  // ---------- stumps, ball, fireworks ----------
  const wood = [], SHAPE = {stump: model(T, 'stump'), light: model(T, 'light'), bail: model(T, 'bail')}, UNLIT = '#8f8472', LIT = '#ff3b30';
  for (const end of [-1, 1]) for (const i of [-1, 0, 1, 2, 3]) {            // three stumps and two bails, all with lights in them
    const bail = i > 1, m = put(SHAPE[bail ? 'bail' : 'stump'], bail ? glow(UNLIT, {vertexColors: true}) : painted), light = bail ? m : new T.Mesh(SHAPE.light, glow('#2a2320'));
    if (!bail) m.add(light);
    wood.push({m, light, end, bail, home: [bail ? (i === 2 ? -0.09 : 0.09) : i * 0.17, bail ? 0.94 : 0.46, end * STUMPS], v: null, spin: null});
  }
  const reset = () => { for (const w of wood) { w.m.position.set(...w.home); w.m.rotation.set(0, 0, 0); w.v = null; w.light.material.color.set(w.bail ? UNLIT : '#2a2320'); } };
  const smash = (end, hard) => { for (const w of wood) if (w.end === end) w.light.material.color.set(LIT); for (const w of wood) if (w.end === end && (w.bail || hard)) { w.v = [(rng() - 0.5) * 3, (w.bail ? 5 : 2.2) + rng() * 2, (end > 0 ? 1 : -1) * (1.5 + rng() * 3) * (hard ? 1 : 0.4)]; w.spin = [rng() * 12 - 6, rng() * 8 - 4, rng() * 12 - 6]; } };
  const ball = put(model(T, 'ball'), mat('#fff', {vertexColors: true, toneMapped: false, emissive: '#5a5a55'}), 'white ball'), TAIL = 26;
  const tail = new T.InstancedMesh(new T.IcosahedronGeometry(1, 0), new T.MeshBasicMaterial({color: '#ffe2b0', transparent: true, opacity: 0.35, depthWrite: false, toneMapped: false}), TAIL);
  tail.frustumCulled = false; scene.add(tail);
  const N = 420, sparks = {p: new Float32Array(N * 3), c: new Float32Array(N * 3), v: new Float32Array(N * 3), left: 0, next: []}, sg = new T.BufferGeometry();
  sg.setAttribute('position', new T.BufferAttribute(sparks.p, 3)); sg.setAttribute('color', new T.BufferAttribute(sparks.c, 3));
  const fire = new T.Points(sg, new T.PointsMaterial({size: 1.7, vertexColors: true, transparent: true, blending: T.AdditiveBlending, depthWrite: false, fog: false, toneMapped: false}));
  fire.material.onBeforeCompile = (s) => {                                   // round sparks, never big ones near the camera
    s.vertexShader = s.vertexShader.replace('#include <fog_vertex>', '#include <fog_vertex>\n\tgl_PointSize = min(gl_PointSize, 16.0);');
    s.fragmentShader = s.fragmentShader.replace('#include <map_particle_fragment>', '#include <map_particle_fragment>\n\tdiffuseColor.a *= smoothstep(0.5, 0.1, length(gl_PointCoord - 0.5));');
  };
  fire.frustumCulled = false; fire.visible = false; scene.add(fire);
  function burst(k, col) {                                                  // one of six groups of 70 sparks
    const a = rng() * TAU, at = [Math.sin(a) * 100, 58 + rng() * 22, Math.cos(a) * 100];
    tint.set(col);
    for (let i = k * 70; i < k * 70 + 70; i++) {
      const u = rng() * 2 - 1, th = rng() * TAU, s = Math.sqrt(1 - u * u), q = 13 + rng() * 9;
      sparks.p.set(at, i * 3); sparks.v.set([Math.cos(th) * s * q, u * q, Math.sin(th) * s * q], i * 3); sparks.c.set([tint.r, tint.g, tint.b], i * 3);
    }
    fire.visible = true; sparks.left = 2.6;
  }
  const fireworks = (side) => { if (!calm) sparks.next = [0, 1, 2, 3, 4, 5].map((k) => [0.15 + k * 0.24, k, k % 2 ? '#ffe9b8' : KITS[side]]); };

  // ---------- one delivery ----------
  let now = null, clock = 0, idle = 0, mode = 'tv', drone = 0.6, joy = [0, 0], info = null;
  const pos = [0, 60, -130], look = [0, 0, 0];
  const HOLD = 2.5;                                                          // seconds the last picture stays after a ball
  let fov = 40, field = FIELD, held = false;                                 // field: where the fielders stand for this ball; held: the camera waits behind the batter
  const face = (from, to) => Math.atan2(to[0] - from[0], to[1] - from[1]);
  const UMPS = [[[1.5, -13.2], 0], [[-24, 9], Math.PI / 2]];
  function places() {                                                       // everyone where he starts
    men[STRIKER].at = [-0.64, CREASE + 0.25]; men[STRIKER].yaw = Math.PI / 2; men[STRIKER].pose = F.STANCE;
    men[PARTNER].at = [1.75, -CREASE - 0.2]; men[PARTNER].yaw = 0; men[PARTNER].pose = {...F.STAND, bat: [0.1, -1, 0.2]};
    field.forEach((f, i) => { const m = men[FIRST + i]; m.at = i === BOWLER ? FROM.slice() : f.slice(); m.yaw = i === BOWLER ? 0 : face(f, [0, CREASE]); m.pose = i === KEEPER ? F.KEEP : i === BOWLER ? F.STAND : F.READY; });
    UMPS.forEach(([at, yaw], i) => { const m = men[UMP + i]; m.at = at.slice(); m.yaw = yaw; m.pose = F.STAND; });
    for (const m of men) m.show = true;
  }
  // e is an engine event; i is {side: who bats, spin, ...what the big screen shows afterwards}
  function bowl(e, i = {}, roll = rng) {
    const p = plan(e, roll, i.spin), d = p.segs.length > 2 ? p.segs[p.contact != null ? 2 : 1] : null, hitTo = p.contact != null && d ? [d.b[0] - d.a[0], d.b[2] - d.a[2]] : [0, 1];
    const n = Math.hypot(...hitTo) || 1, dir = hitTo.map((v) => v / n), far = Math.hypot(p.segs[p.segs.length - 1].b[0], p.segs[p.segs.length - 1].b[2]);
    let deep = p.contact != null && (p.over || (p.chase && Math.hypot(...p.chase.at) > 34));
    kit = i.side ? [1, 0] : [0, 1]; info = i; field = FIELD; held = false;
    reset(); places();
    const contact = p.contact != null ? p.contact : 0.78, stroke = p.contact == null ? (e.kind === 'wide' ? 'leave' : 'drive') : p.over || e.bat > 1 || e.kind === 'wicket' ? (dir[0] < -0.45 ? 'pull' : 'drive') : e.bat ? 'drive' : 'block';
    now = {e, p, dir, deep, far, contact, stroke, t: -RUNUP, runup: RUNUP, done: false, marks: {}, flown: []};
    ball.visible = true; tail.count = 0;
    banner('CRICKET, ADJUSTED');
    return p.end + RUNUP;
  }
  // A ball someone faces: it is on its way to the bat, and nobody knows the rest until hit() says. d also has {field}: the fielders' places.
  const DOWN = 0.11;                                                         // seconds for the bat to come down
  function bowlTo(d, i = {}) {
    kit = i.side ? [1, 0] : [0, 1]; info = i; field = d.field || FIELD;
    reset(); places();
    now = {e: {kind: d.wide ? 'wide' : 'run', bat: 0, runs: 0}, p: approach(d), d, live: true, waiting: true, swung: null, dir: [0, 1], deep: false, far: 0, contact: d.arrive, stroke: 'leave', t: -RUNUP, runup: RUNUP, done: false, marks: {}, flown: []};
    ball.visible = true; tail.count = 0;
    banner('CRICKET, ADJUSTED');
  }
  // The reader bowls: the run-up, with the ball held at the top until release() says what came out and what became of it.
  function runIn(i = {}) { bowlTo({line: 0, bounce: 3, arrive: 0.8, length: 'good', field}, i); Object.assign(now, {mine: true, holding: true}); }
  function release(d, o, at, i) {
    if (!now || !now.holding) return;
    now.holding = false; now.d = {...d, field};
    hit(o, at, i);
  }
  // Where the ball is meant to pitch, and where it did: [x, z], or null for none.
  let target = null, landed = null;
  const oval = (r, col, opacity) => { const m = put(new T.RingGeometry(r, 1, 28).rotateX(-Math.PI / 2), glow(col, {transparent: true, opacity, depthWrite: false}), 'target'); m.visible = false; return m; };
  const lay = (m, at, w, l, y) => { m.visible = !!at; if (at) { m.position.set(at[0], y, at[1]); m.scale.set(w, 1, l); } };
  function mark(want, got) {
    if (!target) { target = oval(0.68, '#d63a12', 0.95); landed = oval(0, '#ffffff', 0.95); }
    lay(target, want, 0.36, 1.25, 0.06); lay(landed, got, 0.13, 0.45, 0.07);
  }
  // o is what assets/last-over-core.js says became of it; at is when he swung (seconds after release), or null if he didn't; i as in bowl().
  function hit(o, at, i) {
    if (!now || !now.waiting) return;
    if (i) info = i;
    const when = at == null ? now.d.arrive : Math.max(now.d.arrive, at + 0.03), p = struck(now.d, o, when);
    const dir = o.path ? [Math.sin(o.path.a), Math.cos(o.path.a)] : [0, 1], last = p.segs[p.segs.length - 1].b;
    Object.assign(now, {waiting: false, e: {kind: o.kind, bat: o.bat, runs: o.runs}, p, dir, contact: p.contact == null ? now.d.arrive : p.contact, swung: at, stroke: at == null ? 'leave' : dir[0] < -0.45 || (!o.path && o.shot.zone === 'leg') ? 'pull' : 'drive',
      deep: p.contact != null && (p.over || (p.chase && Math.hypot(...p.chase.at) > 34)), far: Math.hypot(last[0], last[2])});
  }
  const once = (k, when, fn) => { if (now.t >= when && !now.marks[k]) { now.marks[k] = true; fn(); } };
  function act(dt) {
    const {p, e, t, contact} = now, side = kit[0], tell = p.out ? p.out.at : p.over ? p.segs.slice(0, -1).reduce((s, g) => s + g.d, 0) + p.segs[p.segs.length - 1].d * 0.8 : 99;
    // the bowler
    const b = men[FIRST + BOWLER];
    if (t < -0.42) { const u = clamp((t + now.runup) / (now.runup - 0.42)); b.at = [lerp(FROM[0], TO[0], u), lerp(FROM[1], TO[1] - 1.6, u)]; b.yaw = 0; b.pose = F.run(t * 13, 0.5 + 0.5 * u); }
    else { const u = ease((t + 0.42) / 0.42); b.at = [TO[0], lerp(TO[1] - 1.6, TO[1], u) + 1.9 * ease(t / 0.55)]; b.pose = F.through(F.BOWL, t); }
    // the batters
    const s = men[STRIKER], q = men[PARTNER], went = t - contact - 0.2, legs = p.runs, k = clamp(went / RUN, 0, legs);
    const along = (from, x, m, ph) => { const lap = Math.min(Math.floor(k), Math.max(legs - 1, 0)), u = k - lap, up = lap % 2 === 0, z = lerp(up ? from : -from, up ? -from : from, ease(u) * 0.35 + u * 0.65); m.at = [x, z]; m.yaw = (up ? from > 0 : from < 0) ? Math.PI : 0; m.pose = k >= legs ? {...F.STAND, bat: [0.1, -1, 0.2]} : F.run(went * 12 + ph); };
    s.pose = F.through(now.live ? F.facing(now.stroke, now.d.arrive, now.swung, DOWN) : F.batting(now.stroke, contact), t);
    if (legs && went > 0) { along(CREASE, -1.25, s, 0); along(-CREASE, 1.75, q, 2); }
    else if (t > -0.3 && !p.over) q.at = [1.75, -CREASE - 0.2 + 1.1 * ease((t + 0.3) / 0.8) * (went > 1 ? 1 - ease((went - 1) / 0.8) : 1)];
    // the fielders
    for (let i = 0; i < KEEPER + 1; i++) {
      const m = men[FIRST + i], home = field[i], see = [ball.position.x, ball.position.z];
      m.yaw = face(m.at, t < contact ? [0, CREASE] : see);
      if (i === KEEPER) m.pose = t < contact - 0.1 ? F.KEEP : F.blend(F.KEEP, F.READY, ease((t - contact + 0.1) / 0.3));
    }
    if (p.chase && t > p.chase.from + 0.12) {
      const m = men[FIRST + p.chaser], home = p.chaser === BOWLER ? [TO[0], TO[1] + 1.9] : field[p.chaser], from = p.chase.from + 0.12, u = clamp((t - from) / Math.max(p.chase.to - from, 0.2)), far = Math.hypot(p.chase.at[0] - home[0], p.chase.at[1] - home[1]);
      m.at = [lerp(home[0], p.chase.at[0], u), lerp(home[1], p.chase.at[1], u)];
      const catching = p.out && p.out.how === 'caught';
      if (u < 1 && far > 1.2) { m.yaw = face(home, p.chase.at); m.pose = F.run(t * 13 + m.gait); if (catching && u > 0.82) m.pose = F.blend(m.pose, F.CATCH, (u - 0.82) / 0.18); }
      else if (catching) m.pose = F.CATCH;
      else if (!p.over) { const v = t - p.chase.to; m.pose = v < 0.12 ? F.blend(F.READY, F.PICK, clamp(v / 0.12 + 0.4)) : F.through([[0.12, F.PICK], [0.32, F.THROW], [0.75, F.STAND]], v); }
      else m.pose = F.blend(F.run(t * 13 + m.gait), F.STAND, ease((t - p.chase.to) / 0.3));
    }
    // the verdict
    const u0 = men[UMP];
    if (p.over && e.bat >= 6 && t > tell) u0.pose = F.blend(F.STAND, F.SIX, ease((t - tell) / 0.35));
    else if (p.over && t > tell) u0.pose = F.blend(F.STAND, F.four(t), ease((t - tell) / 0.3));
    else if (e.kind === 'wide' && t > (now.live ? contact + 0.35 : 1.1)) u0.pose = F.blend(F.STAND, F.WIDE, ease((t - (now.live ? contact + 0.35 : 1.1)) / 0.25));
    else if (p.out && t > tell + 0.45) u0.pose = F.blend(F.STAND, F.OUT, ease((t - tell - 0.45) / 0.3));
    if (p.out) {
      once('smash', p.out.at, () => { if (p.out.how === 'bowled') smash(1, true); if (p.out.how === 'runout') smash(p.out.end, false); });
      once('gone', p.out.at + 0.1, () => { joy[kit[1]] = 1; board(info, 'OUT!'); banner('OUT!', '#b3231b'); });
      const v = t - p.out.at - 0.25;
      if (v > 0) {
        const c = men[FIRST + (p.out.how === 'caught' ? p.chaser : BOWLER)], meet = p.out.how === 'caught' ? c.at : [1.5, -4];
        for (let i = 0; i <= BOWLER; i++) {
          const m = men[FIRST + i], a = i / 11 * TAU, to = [meet[0] + Math.sin(a) * 1.8, meet[1] + Math.cos(a) * 1.8], home = i === p.chaser && p.chase ? p.chase.at : i === BOWLER ? [TO[0], TO[1] + 1.9] : field[i], d = Math.hypot(to[0] - home[0], to[1] - home[1]);
          if (m === c) { m.pose = F.blend(m.pose, F.CHEER, ease(v / 0.3)); continue; }
          const w = clamp(v * 8.5 / Math.max(d, 0.1)); m.at = [lerp(home[0], to[0], w), lerp(home[1], to[1], w)]; m.yaw = face(m.at, meet); m.pose = w < 1 ? F.run(v * 12 + m.gait) : F.CHEER;
        }
        const out = p.out.how === 'runout' && p.out.end < 0 ? s : p.out.how === 'runout' ? q : s;
        out.pose = {...F.STAND, head: [0, 1.62, 0.12], bat: [0.1, -1, 0.2]};
      }
    }
    if (p.over) once('rope', tell, () => { joy[side] = e.bat >= 6 ? 1.15 : 0.85; const w = e.bat >= 6 ? 'SIX!' : 'FOUR!'; board(info, w); banner(w, KITS[side]); if (e.bat >= 6) fireworks(side); });
    if (!now.waiting) once('score', p.out || p.over ? p.end - 0.35 : Math.max(p.end - 0.5, contact), () => board(info));
    // the ball: in the bowler's hand, then on its path
    if (t < 0) { const h = b.pose.hr, c = Math.cos(b.yaw), n = Math.sin(b.yaw); ball.position.set(b.at[0] + (h[0] * c + h[2] * n) * SIZE, h[1] * SIZE, b.at[1] + (h[2] * c - h[0] * n) * SIZE); }
    else {
      const caught = p.out && p.out.how === 'caught' && t > p.out.at, w = caught ? men[FIRST + p.chaser] : null;
      if (w) ball.position.set(w.at[0], w.pose.hl[1] * SIZE, w.at[1]); else { const o = ballAt(p.segs, t); ball.position.set(o[0], Math.max(o[1], 0.1), o[2]); }
      now.flown.push(ball.position.clone()); if (now.flown.length > TAIL) now.flown.shift();
    }
  }
  function physics(dt) {
    for (const w of wood) if (w.v) { w.v[1] -= 9.8 * dt; const o = w.m.position; o.x += w.v[0] * dt; o.y += w.v[1] * dt; o.z += w.v[2] * dt; w.m.rotation.x += w.spin[0] * dt; w.m.rotation.z += w.spin[2] * dt; if (o.y < 0.06) { o.y = 0.06; w.v = [w.v[0] * 0.4, Math.abs(w.v[1]) * 0.3, w.v[2] * 0.4]; w.spin = w.spin.map((v) => v * 0.4); if (Math.hypot(...w.v) < 0.4) w.v = null; } }
    sparks.next = sparks.next.filter((s) => { s[0] -= dt; if (s[0] <= 0) burst(s[1], s[2]); return s[0] > 0; });
    if (fire.visible) {
      sparks.left -= dt;
      for (let i = 0; i < N * 3; i += 3) { sparks.v[i + 1] -= 7 * dt; for (let j = 0; j < 3; j++) { sparks.v[i + j] *= 1 - 0.7 * dt; sparks.p[i + j] += sparks.v[i + j] * dt; sparks.c[i + j] *= 1 - 0.95 * dt; } }
      sg.attributes.position.needsUpdate = sg.attributes.color.needsUpdate = true;
      if (sparks.left <= 0) { fire.visible = false; sparks.v.fill(0); sparks.p.fill(-999); }
    }
    joy = joy.map((v) => Math.max(v - dt * 0.42, 0));
    cheer.uCheer.value.set(calm ? 0 : Math.min(joy[0], 1), calm ? 0 : Math.min(joy[1], 1)); cheer.uTime.value = clock;
    cheer.uWave.value = !calm && !now && idle > 5 ? ((idle - 5) * 0.9) % TAU : -9;                                                        // a Mexican wave when play stops
    if (!calm) led.material.color.setHSL(0.07, 1, 0.62 + 0.2 * Math.sin(clock * 2)); if (boards && !calm) boards.t.offset.x += dt * 0.03;
  }

  // ---------- cameras ----------
  const aim = (p, l, f, k) => { for (let i = 0; i < 3; i++) { pos[i] = lerp(pos[i], p[i], k); look[i] = lerp(look[i], l[i], k); } fov = lerp(fov, f, k); };
  const BEHIND = [0.7, 3.15, CREASE + 9], DOWN_THE_PITCH = [0.1, 0.35, -6];
  // From over the bowler's left shoulder: in with the run-up, then up to watch where it goes. Off to the side, so the bowler never hides the batter.
  const MARK = [-4.2, 5.2, -44], IN = [-3.6, 3.5, -25], AT_THEM = [0, 0.7, 8];
  let end = 'bat';                                                           // whose eyes the reader has
  function bowlingView(o, t, contact, dt) {
    const tall = clamp(1.5 / camera.aspect, 1, 1.2), u = calm ? 1 : ease((t + RUNUP) / RUNUP);
    if (now.waiting || t < contact || now.p.contact == null || calm) aim(MARK.map((v, i) => lerp(v, IN[i], u)), AT_THEM, 20 * tall, 1);
    else aim([-2.4, 8.5, -36], [o[0] * 0.75, 1, o[2] * 0.75 + 0.5], 30 * tall, 1 - Math.exp(-dt * 5));
  }
  // From behind the batter: the bowler running in, then the ball going away.
  function facingView(o, t, contact, dt) {
    if (now.mine) { bowlingView(o, t, contact, dt); return; }
    const at = BEHIND, tall = clamp(1.5 / camera.aspect, 1, 1.7);
    if (now.waiting || t < contact || now.p.contact == null) aim(at, DOWN_THE_PITCH, 27 * tall, 1);
    else if (!calm) aim([at[0], 3.2, at[2] + 1], [o[0] * 0.8, clamp(o[1] * 0.7, 0.8, 9), Math.min(o[2], 0)], 34 * tall, 1 - Math.exp(-dt * 7));
  }
  function shoot(dt) {
    const o = [ball.position.x, ball.position.y, ball.position.z], soft = 1 - Math.exp(-dt * 5);
    if (mode === 'free') return;
    const tv = [2.5, 15, -61], pitch = [0, 1.1, 1.5];
    if (!now) {
      if (calm && !held) aim([0, 46, -118], [0, 0, 6], 38, 1);
      else if (idle > HOLD && !held) { drone += dt * 0.07; aim([Math.sin(drone) * 98, 64 + 6 * Math.sin(drone * 1.7), Math.cos(drone) * 98], [0, 2, 0], 42, 1 - Math.exp(-dt * 1.4)); }       // inside the roof, which would hide the front of the ground
    } else if (calm && now.live) facingView(o, now.t, now.contact, dt);
    else if (calm) aim([0, 40, -96], [0, 0, 6], 40, 1);
    else if (mode === 'eyes' && !now.live && now.t < now.contact + 0.05) aim([-0.35, 2.15, CREASE - 0.45], now.t < 0 ? [-0.6, 1.9, -12] : [lerp(-0.6, o[0], 0.5), Math.max(o[1], 0.9), Math.min(o[2] - 4, 2)], 62, 1);
    else {
      const {e, p, t, dir, contact, deep} = now, how = p.out && p.out.how;
      const cut = (k, when, a, l, f) => once(k, when, () => aim(a, l, f, 1));
      if (!now.live) once('tv', -99, () => aim(tv, pitch, 15, 1));
      if ((how === 'bowled' || how === 'lbw') && t > p.out.at - 0.3 && t < p.out.at + 0.9) { cut('close', p.out.at - 0.3, [3.4, 1.5, 4.9], [0, 0.9, STUMPS], 38); aim([3.6, 1.6, 5], [0, 0.9, STUMPS], 38, soft); }
      else if (how && t > p.out.at + (how === 'caught' ? 0.35 : 0.5)) {
        const c = how === 'caught' ? p.chase.at : [1.5, -4], r = Math.hypot(...c) || 1, spot = [c[0] - c[0] / r * 11 + 4, 3.6, c[1] - c[1] / r * 11 - 3];
        cut('party', p.out.at, spot, [c[0], 1.7, c[1]], 34); aim(spot, [c[0], 1.7, c[1]], 30, soft * 0.4);
      } else if (deep && t > contact + 0.12) {                              // from behind the shot, watching it go
        const back = 34, at = [-dir[0] * back, 13, CREASE - dir[1] * back], l = [o[0], o[1] * 0.8, o[2]], dist = Math.hypot(o[0] - at[0], o[2] - at[2]);
        cut('deep', contact + 0.12, at, l, 34); aim(at, l, clamp((e.bat >= 6 ? 1500 : 950) / dist, e.bat >= 6 ? 17 : 9.5, 34), 1 - Math.exp(-dt * 9));
      } else if (now.live) facingView(o, t, contact, dt);
      else if (t > contact + 0.05) aim(tv, [o[0] * 0.75, 1, o[2] * 0.75 + 0.5], 24, soft);
      else aim(tv, pitch, 15, soft);
    }
    camera.position.set(...pos); camera.fov = fov; camera.updateProjectionMatrix(); camera.lookAt(...look);
  }

  reset(); places(); ball.visible = false; tail.count = 0; board(null); banner('CRICKET, ADJUSTED'); draw(); shoot(9);
  function frame(dt) {
    dt = Math.min(dt, 0.1); clock += dt;
    if (now) {
      now.t += dt; if (now.holding) now.t = Math.min(now.t, -0.001);
      act(dt);
      if (now.t >= now.p.end && !now.waiting) { now = null; idle = 0; ball.visible = false; }
    } else idle += dt;
    physics(dt); shoot(dt);
    const gap = camera.position.distanceTo(ball.position), size = Math.max(0.065, gap * 0.0021 * Math.tan(camera.fov * TAU / 720) / Math.tan(0.13));
    ball.scale.setScalar(size);
    if (now && now.t > 0 && !calm) ball.rotation.set(-now.t * 24, info && info.spin ? 0.9 : 0.18, Math.PI / 2); else ball.rotation.set(0, 0.18, Math.PI / 2);      // the seam stands up and turns over backwards, or leans for a spinner
    if (now) { const l = now.flown; tail.count = l.length; l.forEach((v, i) => { X.position.copy(v); X.scale.setScalar(Math.min(size, camera.position.distanceTo(v) * size / Math.max(gap, 1)) * 0.85 * (i + 1) / l.length); X.updateMatrix(); tail.setMatrixAt(i, X.matrix); }); X.scale.setScalar(1); tail.instanceMatrix.needsUpdate = true; } else tail.count = 0;
    draw();
  }
  const stage = () => { const tall = clamp(1.5 / camera.aspect, 1, 1.7); held = true; if (end === 'bowl') aim(calm ? IN : MARK, AT_THEM, 20 * Math.min(tall, 1.2), 1); else aim(BEHIND, DOWN_THE_PITCH, 27 * tall, 1); idle = 0; };      // back to where the reader stands, to see the field
  return {scene, camera, bowl, frame, board, bowlTo, hit, runIn, release, mark, waiting: () => !!now && now.waiting, clock: () => (now ? now.t : null), again: () => { if (now && now.waiting) Object.assign(now, {t: -RUNUP, marks: {}, flown: []}); },
    set: (list, side, who = 'bat') => { if (!now) { end = who; field = list || FIELD; if (side != null) kit = side ? [1, 0] : [0, 1]; reset(); places(); stage(); } },
    skip: () => { if (now && !now.waiting) { now.t = now.p.end; frame(0.001); } }, busy: () => !!now, sinceBall: () => (now ? 0 : idle), win: (side) => { joy[side] = 1.6; fireworks(side); idle = 0; held = false; },
    mode: (m) => { mode = m; }, state: () => ({now, men, ball})};
}

// Puts the ground in `host` and returns {play(event, info, speed), skip, win, show, close}. play() resolves when the ball is dead.
export async function mount(host, three) {
  const T = await import(three), calm = matchMedia('(prefers-reduced-motion: reduce)').matches, small = Math.min(innerWidth, innerHeight) < 700;
  const renderer = new T.WebGLRenderer({antialias: !small, powerPreference: 'high-performance'}), w = world(T, {crowd: small ? 4500 : 9000, calm});
  renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.15;
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, small ? 1.5 : 2));
  const el = renderer.domElement;
  el.setAttribute('role', 'img'); el.setAttribute('aria-label', 'The match in a 3D stadium. The commentary says what happens in words.');
  host.prepend(el);
  const orbit = new T.OrbitControls(w.camera, el);
  Object.assign(orbit, {enabled: false, enablePan: false, minDistance: 12, maxDistance: 210, maxPolarAngle: 1.5, enableDamping: !calm});
  let last = 0, raf = 0, seen = true, speed = 1, done = null, closed = false, stir = 0;
  const fit = () => { const x = host.clientWidth, y = host.clientHeight; if (!x || !y) return; renderer.setSize(x, y, false); w.camera.aspect = x / y; w.camera.updateProjectionMatrix(); wake(); };
  const awake = () => w.busy() || w.sinceBall() < (calm ? 0.5 : 45) || performance.now() - stir < 3000;                                  // then it stops drawing until something happens
  function loop(at) {
    raf = 0;
    if (closed || !seen || document.hidden) return;
    const gap = at - last;
    if (!w.busy() && gap < 30) { raf = requestAnimationFrame(loop); return; }                                                            // 30 frames a second between balls
    last = at;
    const dt = Math.min(gap / 1000, 0.1);
    for (let left = dt * (w.busy() ? speed : 1); left > 0; left -= 0.05) w.frame(Math.min(left, 0.05));
    if (orbit.enabled) orbit.update();
    renderer.render(w.scene, w.camera);
    if (!w.busy() && done) { const f = done; done = null; f(); }
    if (awake()) raf = requestAnimationFrame(loop);
  }
  function wake() { if (!raf && !closed && seen && !document.hidden) { last = performance.now(); raf = requestAnimationFrame(loop); } }
  const finish = () => { if (w.waiting()) { w.again(); return; } w.skip(); if (done) { const f = done; done = null; f(); } };
  const onHide = () => { if (document.hidden) finish(); else wake(); };                                                                 // the match never waits for a picture nobody sees
  const size = new ResizeObserver(fit), sight = new IntersectionObserver((l) => { seen = l[l.length - 1].isIntersecting; if (seen) wake(); else finish(); });
  size.observe(host); sight.observe(host); document.addEventListener('visibilitychange', onHide);
  for (const k of ['pointerdown', 'pointermove', 'wheel']) el.addEventListener(k, () => { if (orbit.enabled) { stir = performance.now(); wake(); } }, {passive: true});
  const lost = (e) => { e.preventDefault(); host.dispatchEvent(new Event('groundlost')); finish(); };
  el.addEventListener('webglcontextlost', lost);
  fit();
  return {
    play(e, info, rate = 1) { finish(); speed = rate; if (!seen || document.hidden) { w.board(info); return Promise.resolve(); } w.bowl(e, info); wake(); return new Promise((ok) => { done = ok; }); },
    // A ball the reader faces. clock(stamp) is seconds since the bowler let go, at a moment on performance.now()'s clock; hit() decides the ball.
    bowlTo(d, info, rate = 1) { finish(); speed = rate; w.bowlTo(d, info); wake(); return new Promise((ok) => { done = ok; }); },
    clock(stamp) { const t = w.clock(); return t == null ? null : t + clamp((stamp - last) / 1000, 0, 0.1) * speed; }, hit: (o, at, i) => w.hit(o, at, i), set: (l, side, who) => { w.set(l, side, who); wake(); },
    // The reader bowls: runIn() starts the run-up, clock() counts up to 0, when the ball leaves the hand, and release() decides the ball.
    runIn(info, rate = 1) { finish(); speed = rate; w.runIn(info); wake(); return new Promise((ok) => { done = ok; }); }, release: (d, o, at, i) => w.release(d, o, at, i), mark: (want, got) => { w.mark(want, got); wake(); },
    skip: finish, busy: () => !!done, win: (side) => { w.win(side); wake(); }, board: (i) => { w.board(i); wake(); },
    view(m) { w.mode(m); orbit.enabled = m === 'free'; el.style.touchAction = m === 'free' ? 'none' : 'pan-y'; if (m === 'free') { w.camera.position.set(0, 24, -52); w.camera.fov = 45; w.camera.updateProjectionMatrix(); orbit.target.set(0, 1, 2); orbit.update(); } stir = performance.now(); wake(); },
    close() { closed = true; finish(); cancelAnimationFrame(raf); size.disconnect(); sight.disconnect(); document.removeEventListener('visibilitychange', onHide); orbit.dispose(); w.scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); for (const m of [].concat(o.material || [])) { if (m.map) m.map.dispose(); m.dispose(); } if (o.isInstancedMesh) o.dispose(); }); renderer.dispose(); renderer.forceContextLoss(); el.remove(); },
  };
}
