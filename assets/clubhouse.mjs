// The Draft's clubhouse in 3D: a room that fills up as a career goes on. What stands in it comes from assets/clubhouse-plan.js; the room, its
// light and the things in it are made by blender/clubhouse_*.py. Loaded only when somebody steps inside.
// build() needs no screen, so Node can test and photograph it. Places are in Blender's metres: x across, y into the room, z up.
import {shape} from './shape.mjs';
import {SCALE, PEGS, SHELVES, CABINET, WINDOW, BULBS, ROOM as SIZE} from './clubhouse/places.mjs';

const KIT = '#e8602c', NAVY = '#1c2850', GOLD = '#f2c867', INK = '#2a2320', PAPER = '#f4ecd8', SERIF = 'Georgia, "Times New Roman", serif', SANS = 'system-ui, sans-serif', HAND = '"Segoe Script", "Bradley Hand", "Snell Roundhand", cursive';
const [HW, HD, H] = SIZE, MAX = 4, lerp = (a, b, t) => a + (b - a) * t, clamp = (x, a = 0, b = 1) => Math.min(Math.max(x, a), b), ease = (t) => { t = clamp(t); return t * t * (3 - 2 * t); };
// How much of each light there is, and its colour, at each time of year; and how bright the view and the whole picture are.
export const TIMES = {
  winter: {sky: [0.95, 1.05, 1.18], sun: [0, 0, 0], lamp: [0.95, 0.76, 0.54], view: 0.95, exposure: 1.45},
  spring: {sky: [1.05, 1.09, 1.12], sun: [0.8, 0.74, 0.6], lamp: [0.66, 0.52, 0.36], view: 1.0, exposure: 1.35},
  summer: {sky: [1.15, 1.17, 1.13], sun: [1.15, 1.04, 0.82], lamp: [0.52, 0.41, 0.28], view: 1.0, exposure: 1.3},
  night: {sky: [0.1, 0.12, 0.2], sun: [0, 0, 0], lamp: [1.2, 0.94, 0.64], view: 0.9, exposure: 1.4},
  autumn: {sky: [0.8, 0.74, 0.74], sun: [1.15, 0.68, 0.34], lamp: [0.78, 0.6, 0.4], view: 1.0, exposure: 1.4},
};
// Where you stand to see a thing, where you look, and how much of it must fit: [eye, at, width, height]
const VIEWS = {
  home: [[0.1, -3.05, 1.62], [-0.05, 1.5, 1.42], 8.2, 3.3], cabinet: [[-2.6, -0.45, 1.6], [-2.72, 3, 1.5], 3.0, 2.0], cup: [[-0.5, -0.35, 1.55], [-0.95, 1.35, 1.24], 1.0, 0.95], eleven: [[-0.9, -0.48, 1.6], [-4.4, -0.48, 1.6], 5.1, 1.5],
  records: [[1.75, -1.1, 1.75], [4.45, -1.12, 1.86], 2.85, 1.5], retired: [[1.95, 1.3, 1.85], [4.45, 1.65, 1.88], 2.0, 1.55], desk: [[1.38, 0.2, 1.5], [1.36, 1.02, 0.78], 0.95, 0.6], scouts: [[3.1, 0.75, 1.75], [3.35, 3.2, 1.76], 1.85, 1.3], window: [[0.6, 0.35, 1.62], [0.6, 3.25, 1.82], 3.2, 2.1],
};
const BARE = {home: [[1.9, -3.0, 1.62], [-1.2, 1.1, 1.12], 7.6, 3.2], desk: [[-2.95, -0.55, 1.25], [-4.2, -0.12, 0.5], 1.0, 0.7]};
// What answers a tap: [x from, to, y from, to, z from, to], and where its dot hangs
const HIT = {
  cabinet: [[-4.1, -1.35, 2.7, 3.25, 0, 2.8], [-2.72, 2.72, 2.16]], cup: [[-1.25, -0.65, 1.05, 1.65, 0, 1.75], [-0.95, 1.3, 1.78]], eleven: [[-4.5, -4.05, -3.0, 2.05, 0.9, 2.4], [-4.3, -0.48, 2.02]], records: [[4.35, 4.5, -2.5, 0.25, 1.15, 2.55], [4.4, -1.12, 2.62]],
  retired: [[4.35, 4.5, 0.65, 2.65, 1.1, 2.7], [4.4, 1.65, 2.42]], desk: [[0.6, 2.3, 0.65, 1.55, 0, 1.2], [1.35, 0.95, 1.0]], scouts: [[2.45, 4.25, 3.1, 3.25, 1.1, 2.4], [3.35, 3.16, 2.42]], window: [[-0.95, 2.15, 3.1, 3.4, 0.9, 2.9], [0.6, 3.14, 2.6]],
};
const BAREHIT = {desk: [[-4.5, -3.95, -0.6, 0.35, 0.3, 0.8], [-4.2, -0.12, 0.72]]};

// ---------- writing ----------
const fit = (x, text, wide, most, weight = 600, face = SERIF, least = 11) => { let n = most; for (; n > least; n -= 1) { x.font = `${weight} ${n}px ${face}`; if (x.measureText(text).width <= wide) break; } x.font = `${weight} ${n}px ${face}`; return n; };
function wrapped(x, text, wide) { const out = ['']; for (const w of text.split(' ')) { const l = out[out.length - 1], t = l ? `${l} ${w}` : w; if (l && x.measureText(t).width > wide) out.push(w); else out[out.length - 1] = t; } return out; }

// The backs of the shirts, four to a row. A shirt's cloth covers its cell from collar to hem.
function shirtFaces(make, men) {
  const S = 512, rows = Math.ceil(men.length / 4), c = make(4 * S, rows * S), x = c.getContext('2d');
  x.fillStyle = KIT; x.fillRect(0, 0, 4 * S, rows * S); x.textAlign = 'center'; x.textBaseline = 'middle';
  men.forEach((m, i) => {
    const a = (i % 4) * S, b = Math.floor(i / 4) * S, mid = a + S / 2;
    x.fillStyle = NAVY; x.fillRect(a, b, S, 60); x.fillRect(a, b + S - 72, S, 14);
    x.fillStyle = '#ffffff'; const name = m.back.toUpperCase(); fit(x, name, 244, 50, 700, SANS); x.fillText(name, mid, b + 138);
    x.font = `700 190px ${SANS}`; x.fillText(String(m.no), mid, b + 262);
  });
  return c;
}
function cupCards(make, cups) {
  const w = 192, h = 96, c = make(8 * w, 3 * h), x = c.getContext('2d');
  x.fillStyle = PAPER; x.fillRect(0, 0, 8 * w, 3 * h); x.textAlign = 'center'; x.textBaseline = 'middle';
  cups.forEach((t, i) => { const a = (i % 8) * w + w / 2, b = Math.floor(i / 8) * h; x.fillStyle = '#7d6a55'; x.font = `600 27px ${SERIF}`; x.fillText('Season', a, b + 26); x.fillStyle = INK; x.font = `600 50px ${SERIF}`; x.fillText(String(t.no), a, b + 64); });
  return c;
}
function honours(make, club, men) {
  const W = 1024, Y = 768, c = make(W, Y), x = c.getContext('2d'); x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = GOLD;
  x.font = `600 64px ${SERIF}`; x.fillText('HONOURS', W / 2, 74); fit(x, club, 760, 36, 400); x.fillText(club, W / 2, 132); x.fillRect(W / 2 - 150, 168, 300, 3);
  const two = men.length > 5, size = two ? 460 : 860;
  men.forEach((m, i) => {
    const at = two ? (i % 2 ? 758 : 266) : W / 2, y = 228 + (two ? Math.floor(i / 2) : i) * 104;
    x.fillStyle = GOLD; fit(x, m.name, size, 42); x.fillText(m.name, at, y); const t = `${m.seasons} season${m.seasons === 1 ? '' : 's'}, ${m.did}`; x.globalAlpha = 0.8; fit(x, t, size, 28, 400); x.fillText(t, at, y + 40); x.globalAlpha = 1;
  });
  return c;
}
// The cards on the record wall, laid out in centimetres from its top left corner: 265 wide, 128 tall.
function recordCards(make, r) {
  const K = 7, c = make(265 * K, 128 * K), x = c.getContext('2d'); x.textAlign = 'center'; x.textBaseline = 'middle';
  const card = (a, b, w, h, title, big, lines) => {
    x.fillStyle = 'rgba(0,0,0,0.3)'; x.fillRect((a + 0.8) * K, (b + 1) * K, w * K, h * K); x.fillStyle = '#b08a3e'; x.fillRect(a * K, b * K, w * K, h * K); x.fillStyle = PAPER; x.fillRect((a + 1) * K, (b + 1) * K, (w - 2) * K, (h - 2) * K);
    const m = (a + w / 2) * K, wide = (w - 7) * K; x.fillStyle = '#8a4a2a'; fit(x, title, wide, 34); x.fillText(title, m, (b + 6.5) * K); x.fillStyle = INK; fit(x, big, wide, h > 36 ? 104 : 62); x.fillText(big, m, (b + (h > 36 ? 19 : 16)) * K);
    lines.forEach((t, i) => { x.fillStyle = i ? '#5e5146' : INK; fit(x, t, wide, i ? 28 : 40, i ? 400 : 600); x.fillText(t, m, (b + (h > 36 ? 31.5 : 24.5) + i * 5.6) * K); });
  };
  if (r.hs) card(64, 14, 68, 50, 'Highest score', r.hs.score, [r.hs.name, `off ${r.hs.balls} balls v ${r.hs.them}`, `Season ${r.hs.no}`]);
  if (r.bf) card(64, 72, 68, 50, 'Best bowling', r.bf.figures, [r.bf.name, `v ${r.bf.them}`, `Season ${r.bf.no}`]);
  if (r.win) card(196, 8, 62, 36, 'Best win', `${r.win.score} to ${r.win.reply}`, [`v ${r.win.them}`, `Season ${r.win.no}`]);
  if (r.runs) card(196, 48, 62, 33, 'Most runs', String(r.runs.n), [r.runs.name]);
  if (r.wickets) card(196, 85, 62, 33, 'Most wickets', String(r.wickets.n), [r.wickets.name]);
  return c;
}
const PINNED = [[0.2, 0.27, -0.05], [0.52, 0.25, 0.03], [0.82, 0.28, -0.02], [0.18, 0.74, 0.04], [0.5, 0.75, -0.04], [0.81, 0.74, 0.03]];      // across, down, turned
function scoutCards(make, young) {
  const W = 1536, Y = 1037, c = make(W, Y), x = c.getContext('2d');
  young.forEach((m, i) => {
    const [u, v, a] = PINNED[i], w = 400, h = 430; x.save(); x.translate(u * W, v * Y); x.rotate(a);
    x.fillStyle = 'rgba(0,0,0,0.28)'; x.fillRect(-w / 2 + 8, -h / 2 + 10, w, h); x.fillStyle = i % 2 ? '#fbf7ea' : PAPER; x.fillRect(-w / 2, -h / 2, w, h);
    x.fillStyle = '#c3cfc4'; x.fillRect(-w / 2 + 24, -h / 2 + 24, w - 48, 196); x.fillStyle = '#7d9080'; x.beginPath(); x.arc(0, -98, 44, 0, 6.3); x.fill(); x.beginPath(); x.ellipse(0, 30, 88, 74, 0, Math.PI, 2 * Math.PI); x.closePath(); x.fill(); x.fillStyle = KIT; x.beginPath(); x.ellipse(0, -112, 46, 34, 0, Math.PI, 2 * Math.PI); x.closePath(); x.fill(); x.fillRect(-8, -118, 66, 10);
    x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = INK; fit(x, m.name, w - 50, 46); x.fillText(m.name, 0, 66); x.fillStyle = '#5e5146'; fit(x, m.note, w - 50, 32, 400); x.fillText(m.note, 0, 112); x.fillStyle = '#a4431f'; fit(x, m.under, w - 50, 36, 400, HAND); x.fillText(m.under, 0, 166); x.restore();
  });
  return c;
}
function letterFace(make, club, owner) {
  const W = 724, Y = 1024, c = make(W, Y), x = c.getContext('2d'), cross = owner.sacked || owner.trust < 25; x.fillStyle = '#fbf4e2'; x.fillRect(0, 0, W, Y); x.textBaseline = 'middle';
  x.fillStyle = '#7a1f1a'; x.textAlign = 'center'; fit(x, club, 560, 46); x.fillText(club, W / 2, 84); x.font = `400 26px ${SERIF}`; x.fillText('From the owner', W / 2, 130); x.fillRect(90, 160, W - 180, 3);
  x.textAlign = 'left'; x.fillStyle = cross ? '#8a1c14' : '#22304f'; x.font = `400 44px ${HAND}`; wrapped(x, owner.text, W - 170).slice(0, 9).forEach((l, i) => x.fillText(l, 86, 240 + i * 66));
  x.fillStyle = '#5e5146'; x.font = `400 26px ${SERIF}`; x.textAlign = 'center'; x.fillText(`Trust in you: ${owner.trust} out of 100`, W / 2, 930);
  return c;
}
function web(make) {
  const c = make(256, 256), x = c.getContext('2d'); x.strokeStyle = '#ffffff'; x.lineWidth = 1.5; x.globalAlpha = 0.55;
  const ends = [0, 0.3, 0.62, 0.95, 1.27, 1.57].map((a) => [Math.cos(a), Math.sin(a)]); for (const [a, b] of ends) { x.beginPath(); x.moveTo(0, 0); x.lineTo(a * 236, b * 236); x.stroke(); }
  for (let r = 34; r < 230; r += 25) { x.beginPath(); ends.forEach(([a, b], i) => { if (!i) x.moveTo(a * r, b * r); else { const [p, q] = ends[i - 1]; x.quadraticCurveTo((a + p) * r * 0.43, (b + q) * r * 0.43, a * r, b * r); } }); x.stroke(); }
  return c;
}
function ring(make) { const c = make(128, 128), x = c.getContext('2d'); x.fillStyle = 'rgba(10,15,38,0.45)'; x.beginPath(); x.arc(64, 64, 56, 0, 6.3); x.fill(); x.strokeStyle = '#ffffff'; x.lineWidth = 8; x.beginPath(); x.arc(64, 64, 52, 0, 6.3); x.stroke(); x.fillStyle = '#ffffff'; x.beginPath(); x.arc(64, 64, 18, 0, 6.3); x.fill(); return c; }

// ---------- the room and what is in it ----------
// plan: from ClubhousePlan.plan(). kit: {make: a canvas, picture(name, repeats): a texture, light(names, tints, max): the three lights mixed}. Resolves to {scene, camera, look, hits, ...}.
export async function build(T, plan, kit) {
  const {make} = kit, name = plan.bare ? 'bare' : 'full', now = TIMES[plan.time], scene = new T.Scene(), camera = new T.PerspectiveCamera(50, 1.6, 0.05, 60), room = new T.Group(), extras = new T.Group(); scene.add(room, extras);
  const [{ROOM}, {MODELS}, light, wood, floor, plaster, cork, view, small, big] = await Promise.all([import(`./clubhouse/${name}.mjs`), import('./clubhouse/things.mjs'), kit.light(['sky', 'sun', 'lamp'].map((k) => [`${name}-${k}`, now[k].map((v) => v * SCALE[k])]), MAX),
    ...['wood', 'floor', 'plaster'].map((k) => kit.picture(k, true)), plan.bare ? null : kit.picture('cork', true), kit.picture(`view-${plan.time}`), plan.cups.length ? import('./cup-models.mjs') : null, plan.holds ? import('./trophy.mjs') : null]);
  const put = (geo, mat, [x, y, z] = [0, 0, 0], [a, b, c] = [0, 0, 0], k = 1, to = extras) => { const m = new T.Mesh(geo, mat); m.position.set(x, z, -y); m.rotation.set(a, b, c); m.scale.setScalar(k); to.add(m); return m; };
  const paint = (o = {}) => new T.MeshStandardMaterial({vertexColors: true, roughness: 0.75, ...o}), models = {}, thing = (k) => models[k] || (models[k] = shape(T, MODELS[k]));
  const writing = (c, o = {}) => { const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; return new T.MeshStandardMaterial({map: t, roughness: 0.8, ...o}); };

  // the room: its light is a picture, and the surroundings only add gloss, less of it in dark corners
  const maps = {wood, floor, plaster, cork}, gloss = {wood: 0.42, floor: 0.34, plaster: 0.95, cork: 1, plain: 0.8}, chunk = T.ShaderChunk && T.ShaderChunk.lights_fragment_maps;
  for (const k in ROOM) {
    const m = new T.MeshStandardMaterial({vertexColors: true, map: maps[k] || null, roughness: gloss[k], lightMap: light, lightMapIntensity: Math.PI * MAX});
    if (chunk) m.onBeforeCompile = (s) => { s.fragmentShader = s.fragmentShader.replace('#include <lights_fragment_maps>', `${chunk.replace('irradiance += getIBLIrradiance( geometryNormal );', '')}\n#if defined( USE_LIGHTMAP ) && defined( RE_IndirectSpecular )\n\tradiance *= min( 1.0, dot( texture2D( lightMap, vLightMapUv ).rgb, vec3( ${(MAX * 1.1).toFixed(2)} ) ) );\n#endif`); };
    const g = shape(T, ROOM[k]); g.attributes.uv1 && (light.channel = 1); room.add(new T.Mesh(g, m));
  }
  { // the wall behind you, with the door you came in by
    const wall = plan.bare ? '#7d8072' : '#587263', oak = plan.bare ? '#6a5a48' : '#6b4124', flat = (w, h, x, z, c, d = 0) => put(new T.PlaneGeometry(w, h), new T.MeshStandardMaterial({color: c, roughness: 0.9}), [x, -HD + d, z + h / 2], [0, Math.PI, 0], 1, room);
    flat(2 * HW, H, 0, 0, wall); flat(2 * HW, 1, 0, 0, oak, 0.01); flat(1.2, 2.25, 2.2, 0, plan.bare ? '#c9c2b0' : '#e8dfcc', 0.02); flat(1, 2.12, 2.2, 0, oak, 0.03);
  }
  const glow = (k) => new T.MeshBasicMaterial({color: new T.Color(1, 0.8, 0.52).multiplyScalar(k)}), lit = now.lamp[0];
  for (const [x, y, z] of plan.bare ? [[0.1, 0.2, 2.4]] : BULBS) put(new T.SphereGeometry(plan.bare ? 0.045 : 0.06, 20, 14), glow(2 + 6 * lit), [x, y, z + (plan.bare ? 0 : 0.03)], [0, 0, 0], 1, room);
  const outside = put(new T.PlaneGeometry(20, 11.25), new T.MeshBasicMaterial({map: view, color: new T.Color().setScalar(now.view), toneMapped: false}), [0.6, HD + 12, 1.4], [0, 0, 0], 1, room);

  // sunbeams through the three lights of the window, along the way the sun was baked
  let beams = null;                                                         // seen from the door only: they would cut across anything close by
  if (now.sun[0]) {
    const [a, b, lo, hi] = WINDOW, d = [-3, -9, -5.4], w = (b - a) / 3, pos = [], col = [], tint = new T.Color(...now.sun).multiplyScalar(0.022), q = (p, t) => { pos.push(p[0] + d[0] * t, p[1] + d[2] * t, -(HD + d[1] * t)); const k = Math.max(0, 1 - t / 0.5) ** 1.4; col.push(tint.r * k, tint.g * k, tint.b * k); };
    for (let i = 0; i < 3; i++) { const x0 = a + i * w + 0.05, x1 = a + (i + 1) * w - 0.05, box = [[x0, lo], [x1, lo], [x1, hi], [x0, hi]]; box.forEach((p, k) => { const r = box[(k + 1) % 4]; for (let s = 0; s < 5; s++) { const t = s * 0.1, u = t + 0.1; for (const [e, v] of [[p, t], [r, t], [r, u], [p, t], [r, u], [p, u]]) q(e, v); } }); }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new T.Float32BufferAttribute(col, 3));
    beams = new T.Mesh(g, new T.MeshBasicMaterial({vertexColors: true, transparent: true, blending: T.AdditiveBlending, depthWrite: false, side: T.DoubleSide})); scene.add(beams);
  }

  // cups in the cabinet, the first eight in the middle, then the shelf above, then below
  if (small) {
    const mats = {small_gold: {color: '#f6b93e', metalness: 1, roughness: 0.2}, small_silver: {color: '#e9ecf2', metalness: 1, roughness: 0.16}, small_wood: {color: '#1d1310', roughness: 0.3}}, one = new T.Object3D(), n = plan.cups.length, spot = (i) => { const r = Math.floor(i / 8), many = Math.min(8, n - r * 8); return [(CABINET[0] + CABINET[1]) / 2 + (i % 8 - (many - 1) / 2) * 0.308, [1, 2, 0][r]]; };
    const K = 0.112, foot = Math.min(...Object.keys(mats).map((k) => { const g = models[k] = shape(T, small.MODELS[k]); g.computeBoundingBox(); return g.boundingBox.min.y; }));
    for (const k in mats) { const m = new T.InstancedMesh(models[k], paint({side: T.DoubleSide, ...mats[k]}), n); for (let i = 0; i < n; i++) { const [x, r] = spot(i); one.position.set(x, SHELVES[r] - foot * K, -3.02); one.rotation.set(0, 0.12 * Math.sin(i * 5), 0); one.scale.setScalar(K); one.updateMatrix(); m.setMatrixAt(i, one.matrix); } extras.add(m); }
    if (make) {
      const pos = [], uv = [], nor = [], idx = []; for (let i = 0; i < n; i++) { const [x, r] = spot(i), z = SHELVES[r], u = (i % 8) / 8, v = 1 - Math.floor(i / 8) / 3, k = pos.length / 3; for (const [s, t] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) { pos.push(x + s * 0.052, z + 0.002 + t * 0.052, -2.835 - t * 0.016); uv.push(u + (s + 1) / 16, v - (1 - t) / 3); nor.push(0, 0.3, 0.95); } idx.push(k, k + 1, k + 2, k, k + 2, k + 3); }
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2)); g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); g.setIndex(idx); put(g, writing(cupCards(make, plan.cups), {side: T.DoubleSide}));
    }
  }
  if (big) {
    put(thing('plinth'), paint({roughness: 0.4}), [-0.95, 1.35, 0]); const last = plan.titles[plan.titles.length - 1], g = big.cup(T, {name: plan.club, under: `Champions, season ${last.no}`, star: last.star, titles: plan.titles}, make), k = 0.158; g.scale.setScalar(k); g.position.set(-0.95, 0.9 + g.userData.foot * k, -1.35); g.rotation.y = 0.12; extras.add(g);
  }

  // eleven shirts on their pegs, and a cap on the shelf for every season
  if (plan.eleven.length) {
    const cell = 512, rows = Math.ceil(plan.eleven.length / 4), face = make ? writing(shirtFaces(make, plan.eleven), {vertexColors: true, side: T.DoubleSide, roughness: 0.85}) : paint({color: KIT, side: T.DoubleSide});
    plan.eleven.forEach((m, i) => { const g = thing('shirt').clone(), uv = g.attributes.uv; for (let k = 0; k < uv.count; k++) uv.setXY(k, (i % 4 + uv.getX(k)) / 4, 1 - (Math.floor(i / 4) + 1 - uv.getY(k)) / rows); put(g, face, [-HW + 0.105, PEGS[PEGS.length - 1 - i], 1.9], [0, Math.PI / 2 + 0.09 * Math.sin(i * 2.4), 0], 0.86); });
  }
  if (!plan.bare) for (let i = 0; i < plan.caps; i++) put(thing('cap'), paint({color: KIT, roughness: 0.9}), [-HW + 0.125, PEGS[PEGS.length - 1 - i], 2.13], [0, Math.PI / 2 + 0.25 * Math.sin(i * 1.9), 0]);

  // the record wall and the honours board, on the right-hand wall; the scouting board beside the window
  const right = [0, -Math.PI / 2, 0];
  if (!plan.bare) {
    const {hs, bf} = plan.records, top = 2.5;
    if (hs) put(thing('bat'), paint({roughness: 0.6}), [HW - 0.075, 0.2 - 0.34, top - 0.1], [0, -Math.PI / 2, 0], 1.26);
    if (bf) { put(thing('shield'), paint({roughness: 0.4}), [HW - 0.03, 0.2 - 1.64, top - 0.63], right, 0.42); put(thing('ball'), paint({roughness: 0.35}), [HW - 0.115, 0.2 - 1.64, top - 0.61], [0.2, 0.4, 0], 2.1); }
    if (make && (hs || bf || plan.records.runs)) put(new T.PlaneGeometry(2.65, 1.28), writing(recordCards(make, plan.records), {transparent: true}), [HW - 0.032, -1.125, 1.86], right);
    if (make && plan.retired.length) put(new T.PlaneGeometry(1.8, 1.35), writing(honours(make, plan.club, plan.retired), {transparent: true, metalness: 0.5, roughness: 0.35, emissive: '#7a5518', emissiveIntensity: 0.5}), [HW - 0.034, 1.65, 1.875], right);
    if (plan.young.length && make) { put(new T.PlaneGeometry(1.6, 1.08), writing(scoutCards(make, plan.young), {transparent: true}), [3.35, HD - 0.036, 1.76]); const pin = new T.InstancedMesh(new T.SphereGeometry(0.013, 12, 8), new T.MeshStandardMaterial({color: '#c4231c', roughness: 0.25}), plan.young.length), one = new T.Object3D(); plan.young.forEach((_, i) => { const [u, v, a] = PINNED[i]; one.position.set(2.55 + 1.6 * (u + 0.13 * Math.sin(a)), 2.3 - 1.08 * v + 0.205, -(HD - 0.05)); one.updateMatrix(); pin.setMatrixAt(i, one.matrix); }); extras.add(pin); }
  }

  // the owner's letter: on the desk, or on the bench before there is one
  const top = plan.bare ? [-4.2, -0.1, 0.478] : [1.32, 0.93, 0.775], o = plan.owner, turn = plan.bare ? Math.PI / 2 : 0;
  const lay = (k, mat, dx, dy, dz, a, size = 1) => put(thing(k), mat, [top[0] + dx * Math.cos(turn) - dy * Math.sin(turn), top[1] + dx * Math.sin(turn) + dy * Math.cos(turn), top[2] + dz], [0, turn + a, 0], size);
  if (!plan.bare) put(thing('clutter'), paint({roughness: 0.55}), [1.45, 1.1, 0.773]);
  if (o) {
    const cross = o.sacked || o.trust < 25, page = make ? writing(letterFace(make, plan.club, o), {vertexColors: true, side: T.DoubleSide, roughness: 0.9}) : paint({side: T.DoubleSide});
    lay(cross ? 'crumpled' : 'letter', page, 0, 0, 0, cross ? -0.16 : 0.07, 1.22); lay('envelope', paint({color: '#e9dcbd', roughness: 0.9, side: T.DoubleSide}), 0.27, 0.03, 0, -0.35, 1.1); lay('seal', paint({color: o.trust >= 75 ? '#e0ad3c' : '#9c1f1a', roughness: 0.35, metalness: o.trust >= 75 ? 0.8 : 0}), 0.27, 0.03, 0.004, 0.4, 1.3);
    if (o.sacked) put(thing('carton'), paint({roughness: 0.95}), [0.2, 0.55, 0], [0, 0.4, 0], 1.25);
  }
  if (plan.bare && make) {                                                  // cobwebs, where nobody has been for years
    const m = writing(web(make), {transparent: true, side: T.DoubleSide, depthWrite: false, color: '#c9c9c4', opacity: 0.8});
    put(new T.PlaneGeometry(0.9, 0.9), m, [-HW + 0.42, HD - 0.4, H - 0.73], [0.15, 0.75, 0]); put(new T.PlaneGeometry(0.7, 0.7), m, [HW - 0.4, HD - 0.35, H - 0.63], [0.1, -0.75, 0]).scale.x = -1; put(new T.PlaneGeometry(0.45, 0.45), m, [-4.2, 0.98, 0.21], [0, 0.2, 0]);
  }
  if (plan.party) {                                                         // bunting between the beams, and confetti on the floor
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute([-0.09, 0, 0, 0.09, 0, 0, 0, -0.24, 0.012], 3)); g.setAttribute('normal', new T.Float32BufferAttribute([0, 0, 1, 0, 0, 1, 0, 0, 1], 3)); g.setIndex([0, 2, 1]);
    const many = 78, m = new T.InstancedMesh(g, new T.MeshStandardMaterial({side: T.DoubleSide, roughness: 0.9}), many), one = new T.Object3D(), c = new T.Color(), colours = [KIT, '#f4ecd8', '#e0ad3c', NAVY];
    for (let i = 0; i < many; i++) { const r = Math.floor(i / 26), u = (i % 26 + 0.5) / 26, s = (u * 2) % 1; one.position.set(lerp(-HW, HW, u), 3.12 - 0.34 * 4 * s * (1 - s), -[2.4, 0.6, -1.2][r]); one.rotation.set(0.1 * Math.sin(i), 0.15 * Math.sin(i * 3), (s - 0.5) * 0.5); one.updateMatrix(); m.setMatrixAt(i, one.matrix); m.setColorAt(i, c.set(colours[i % 4])); }
    extras.add(m); const bits = new T.InstancedMesh(new T.PlaneGeometry(0.05, 0.03).rotateX(-Math.PI / 2), new T.MeshStandardMaterial({side: T.DoubleSide}), 260); for (let i = 0; i < 260; i++) { const h = (k) => { const v = Math.sin(i * k) * 43758.5; return v - Math.floor(v); }; one.position.set(lerp(-3.6, 3.9, h(12.9)), 0.024, -lerp(-2.9, 2.5, h(78.2))); one.rotation.set(0, h(3.7) * 6, 0); one.updateMatrix(); bits.setMatrixAt(i, one.matrix); bits.setColorAt(i, c.set(colours[i % 3])); } extras.add(bits);
  }

  // what a tap finds, and a dot over each
  const hits = [], dots = [], disc = make && new T.CanvasTexture(ring(make)); if (disc) disc.colorSpace = T.SRGBColorSpace;
  for (const t of plan.things) {
    const [b, at] = (plan.bare && BAREHIT[t.id]) || HIT[t.id], m = new T.Mesh(new T.BoxGeometry(b[1] - b[0], b[5] - b[4], b[3] - b[2]), new T.MeshBasicMaterial()); m.position.set((b[0] + b[1]) / 2, (b[4] + b[5]) / 2, -(b[2] + b[3]) / 2); m.visible = false; m.userData.id = t.id; m.updateMatrixWorld(); hits.push(m); scene.add(m);
    if (disc) { const s = new T.Sprite(new T.SpriteMaterial({map: disc, transparent: true, depthTest: false, toneMapped: false})); s.position.set(at[0], at[2], -at[1]); s.userData.id = t.id; dots.push(s); scene.add(s); }
  }

  // ---------- where you stand ----------
  const V = (p) => new T.Vector3(p[0], p[2], -p[1]), turned = new T.Spherical(), way = new T.Vector3();
  const place = (id) => { const [e, a, w, h] = (plan.bare && BARE[id]) || VIEWS[id] || VIEWS.home; return {eye: V(e), at: V(a), w, h}; }, stand = place('home');
  function look(s = stand, yaw = 0, pitch = 0) {                            // s: {eye, at, w, h}; yaw and pitch: how far you have turned from it
    const d = s.eye.distanceTo(s.at), need = 2 * Math.atan(Math.max(s.h, s.w / camera.aspect) / 2 / d) * 180 / Math.PI; camera.fov = clamp(need, 20, 66); camera.updateProjectionMatrix();
    turned.setFromVector3(way.subVectors(s.at, s.eye)); turned.theta += yaw; turned.phi = clamp(turned.phi + pitch, 0.5, 2.6); camera.position.copy(s.eye); camera.lookAt(way.setFromSpherical(turned).add(s.eye));
  }
  function between(a, b, t) { const u = ease(t), hop = Math.sin(Math.PI * u) * 0.12; const eye = a.eye.clone().lerp(b.eye, u); eye.y += hop; return {eye, at: a.at.clone().lerp(b.at, u), w: lerp(a.w / a.eye.distanceTo(a.at), b.w / b.eye.distanceTo(b.at), u) * eye.distanceTo(a.at.clone().lerp(b.at, u)), h: lerp(a.h / a.eye.distanceTo(a.at), b.h / b.eye.distanceTo(b.at), u) * eye.distanceTo(a.at.clone().lerp(b.at, u))}; }
  look();
  return {scene, camera, beams, room, extras, outside, hits, dots, place, look, between, exposure: now.exposure};
}

// ---------- on the page ----------
const canvas = (w, h) => Object.assign(document.createElement('canvas'), {width: w, height: h});
function browserKit(T) {
  const url = (f) => new URL(`./clubhouse/${f}.webp`, import.meta.url).href, image = async (f) => { const i = new Image(); i.src = url(f); await i.decode(); return i; };
  return {
    make: canvas,
    async picture(f, repeats) { const t = new T.Texture(await image(f)); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; if (repeats) t.wrapS = t.wrapT = T.RepeatWrapping; t.needsUpdate = true; return t; },
    async light(parts, max) {
      const pics = await Promise.all(parts.map(([f, tint]) => (tint.some((v) => v) ? image(f) : null))), n = pics.find((p) => p).width, c = canvas(n, n), x = c.getContext('2d', {willReadFrequently: true}), sum = new Float32Array(n * n * 3), lin = Float32Array.from({length: 256}, (_, i) => (i / 255 <= 0.04045 ? i / 255 / 12.92 : ((i / 255 + 0.055) / 1.055) ** 2.4));
      pics.forEach((p, k) => { if (!p) return; const [r, g, b] = parts[k][1].map((v) => v / max); x.drawImage(p, 0, 0); const d = x.getImageData(0, 0, n, n).data; for (let i = 0, j = 0; i < d.length; i += 4, j += 3) { const v = lin[d[i]]; sum[j] += v * r; sum[j + 1] += v * g; sum[j + 2] += v * b; } });
      const code = Uint8ClampedArray.from({length: 4097}, (_, i) => { const v = i / 4096; return 255 * (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055); }), out = x.createImageData(n, n), d = out.data;
      for (let i = 0, j = 0; i < d.length; i += 4, j += 3) { for (let k = 0; k < 3; k++) d[i + k] = code[Math.min(4096, Math.round(sum[j + k] * 4096))]; d[i + 3] = 255; }
      x.putImageData(out, 0, 0); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4; return t;
    },
  };
}
// host: a box in the page. on: {chosen(id): the reader tapped a thing, or null for the whole room}. Throws when WebGL can't start.
export async function mount(host, three, plan, on = {}) {
  const T = await import(three), calm = matchMedia('(prefers-reduced-motion: reduce)').matches, renderer = new T.WebGLRenderer({antialias: true}), el = renderer.domElement;
  let r; try { r = await build(T, plan, browserKit(T)); } catch (e) { renderer.dispose(); renderer.forceContextLoss(); throw e; }
  const {scene, camera, dots, hits} = r; renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = r.exposure; let ratio = Math.min(devicePixelRatio || 1, 2), still = calm, slow = 0, drawn = 0; renderer.setPixelRatio(ratio);
  dots.forEach((d) => { d.visible = false; }); r.extras.visible = false; const maker = new T.PMREMGenerator(renderer), light = maker.fromScene(scene, 0, 0.1, 40, {position: new T.Vector3(0, 1.5, 0)}); maker.dispose(); r.extras.visible = true; scene.environment = light.texture;
  // specks of dust in the light
  let dust = null; if (!calm) { const n = plan.bare ? 260 : 110, p = new Float32Array(n * 3).map((_, i) => [(Math.random() - 0.4) * 6 - 0.8, Math.random() * 2.6, (Math.random() - 0.5) * 5][i % 3]), g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(p, 3)); dust = new T.Points(g, new T.PointsMaterial({color: '#fff2d8', size: 0.011, transparent: true, opacity: 0.5, depthWrite: false})); scene.add(dust); }

  let at = r.place('home'), from = null, goal = at, id = null, u = 1, yaw = 0, pitch = 0, drag = null, raf = 0, was = 0, seen = true, closed = false, time = 0;
  const limit = () => (id ? 0.45 : 0.85), ray = new T.Raycaster(), spot = new T.Vector2(), away = new T.Vector3();
  const found = (e) => { const b = el.getBoundingClientRect(); spot.set((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2); ray.setFromCamera(spot, camera); const h = ray.intersectObjects(hits.map((m) => { m.visible = true; return m; })); hits.forEach((m) => { m.visible = false; }); return h.length ? h[0].object.userData.id : null; };
  function go(to) { from = {eye: camera.position.clone(), at: camera.getWorldDirection(away.clone()).multiplyScalar(at.eye.distanceTo(at.at)).add(camera.position), w: at.w, h: at.h}; goal = r.place(to || 'home'); id = to || null; u = calm ? 1 : 0; if (calm) at = goal; yaw = pitch = 0; next(); }
  function draw(t) {
    raf = 0; if (closed) return; if (!host.isConnected) { close(); return; }
    const gap = was ? t - was : 0, dt = Math.min(0.05, gap / 1000); was = t; time += dt;
    // on a slow machine: first a smaller picture, then one drawn only when something moves
    if (gap && ++drawn > 2) slow = gap > 70 ? slow + (gap > 400 ? 5 : 1) : Math.max(0, slow - 1);
    if (slow > 9) { slow = 0; if (ratio > 1) renderer.setPixelRatio(ratio = Math.max(1, ratio * 0.6)); else still = true; }
    if (u < 1) { u = Math.min(1, u + Math.min(still ? 1 : 0.35, gap / 1150)); at = u < 1 ? r.between(from, goal, u) : goal; }
    r.look(at, yaw, pitch); if (r.beams) r.beams.visible = !id && u >= 1;
    for (const d of dots) { d.visible = !id && u >= 1; if (d.visible) d.scale.setScalar(away.copy(d.position).sub(camera.position).length() * 0.036 * (camera.fov / 50) * (still ? 1 : 1 + 0.08 * Math.sin(time * 2.4))); }
    if (dust) { const p = dust.geometry.attributes.position; for (let i = 0; i < p.count; i++) { p.setY(i, (p.getY(i) - dt * (0.012 + 0.01 * Math.sin(i)) + 2.6) % 2.6); p.setX(i, p.getX(i) + dt * 0.03 * Math.sin(time * 0.4 + i)); } p.needsUpdate = true; }
    renderer.render(scene, camera); if (!still || u < 1) next(); else was = 0;
  }
  const next = () => { if (!raf && seen && !document.hidden && !closed) raf = requestAnimationFrame(draw); }, woke = () => { was = 0; next(); };
  const size = new ResizeObserver(() => { const w = host.clientWidth, h = host.clientHeight; if (!w || !h) return; renderer.setSize(w, h, false); camera.aspect = w / h; next(); });
  const sight = new IntersectionObserver(([e]) => { seen = e.isIntersecting; was = 0; if (!host.isConnected) close(); else next(); });
  function close() {
    if (closed) return; closed = true; cancelAnimationFrame(raf); size.disconnect(); sight.disconnect(); document.removeEventListener('visibilitychange', woke);
    scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); for (const m of [].concat(o.material || [])) { for (const k of ['map', 'lightMap', 'bumpMap']) if (m[k]) m[k].dispose(); m.dispose(); } }); light.dispose(); renderer.dispose(); renderer.forceContextLoss(); el.remove();
  }
  el.addEventListener('pointerdown', (e) => { drag = {x: e.clientX, y: e.clientY, far: 0, yaw, pitch}; el.setPointerCapture(e.pointerId); });
  el.addEventListener('pointermove', (e) => {
    if (!drag) { if (e.pointerType === 'mouse') el.style.cursor = found(e) && !id ? 'pointer' : 'grab'; return; }
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y, k = camera.fov * Math.PI / 180 / (el.clientHeight || 1), l = limit(); drag.far = Math.max(drag.far, Math.hypot(dx, dy)); yaw = clamp(drag.yaw + dx * k, -l, l); pitch = clamp(drag.pitch - dy * k, -l / 2, l / 2); next();
  });
  el.addEventListener('pointerup', (e) => { const tap = drag && drag.far < 7; drag = null; if (tap) { const f = found(e); if (f && f !== id) { go(f); on.chosen && on.chosen(f); } else if (id) { go(null); on.chosen && on.chosen(null); } } });
  el.addEventListener('pointercancel', () => { drag = null; }); el.addEventListener('webglcontextlost', () => { if (!closed) { close(); on.lost && on.lost(); } }); document.addEventListener('visibilitychange', woke);
  el.setAttribute('aria-hidden', 'true'); host.prepend(el); size.observe(host); sight.observe(host); next();
  return {go, close, calm};
}
