// The stadium round the 3D ground: sky, city, stands, roof, floodlights, crowd and grass. Modelled and lit in Blender (blender/arena_models.py,
// blender/arena_crowd.py); assets/stadium.mjs puts the cricket in the middle of it. Metres; an angle A is measured from +z towards +x.
import {TIERS} from './stadium-plan.mjs';
import {TOP, ARENA} from './arena-models.mjs';

const TAU = Math.PI * 2, BAYS = 24, W = TAU / BAYS, PAVILION = 1.5 * Math.PI;
export const ROWS = [13, 15], AISLE = 0.9, HOLE = 1.9, TUNNEL = [[5, 8], [4, 7]];                             // as in blender/arena_models.py
export const TOWERS = [45, 135, 225, 315].map((d) => [Math.sin(d * TAU / 360) * 124, Math.cos(d * TAU / 360) * 124]);
const lerp = (a, b, t) => a + (b - a) * t, clamp = (x, a = 0, b = 1) => Math.min(Math.max(x, a), b), smooth = (t) => { t = clamp(t); return t * t * (3 - 2 * t); };
const apart = (a, b) => Math.abs(((a - b) % TAU + TAU * 1.5) % TAU - TAU / 2);

// Where a corner of a bay is: [distance from the middle, height]. The roof (1) and the masts (2, 3) sweep up at the sides. Must agree with place() in the Blender script.
export function place(kind, A, p, q) {
  if (!kind) return [p, q];
  const k = smooth((Math.abs(Math.sin(A)) - 0.2) / 0.8);
  if (kind === 1) return [lerp(113, lerp(108.5, 91.5, k), p), lerp(38 + 3 * k, lerp(40, 49.5, k), p) + 1.6 * k * Math.sin(Math.PI * p) + q * (0.3 + 0.7 * k)];
  const r = lerp(114, 114.6 + 5 * k, p), y = lerp(36.4, 43.5 + 24 * k, p);
  return kind === 2 ? [r, y + q] : [r + q, y];
}

const read = (s, Type) => new Type(Uint8Array.from(atob(s), (c) => c.charCodeAt(0)).buffer);
const LINEAR = Float32Array.from({length: 256}, (_, i) => { const v = i / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
// One part's corners, as numbers. A phone leaves out the finest pieces: they are last in the list, and its own plainer ones are first.
function part(name, small) {
  const m = ARENA[name], q = read(m.position, Int16Array), index = read(m.index, Uint16Array).slice(small ? 0 : m.coarse, small ? m.base : m.fine);
  let first = Infinity, last = 0; for (const i of index) { if (i < first) first = i; if (i > last) last = i; }
  const n = last - first + 1, pos = new Float32Array(n * 3), rgb = read(m.color, Uint8Array), col = new Float32Array(n * 3);
  for (let i = 0; i < n * 3; i++) { pos[i] = q[first * 3 + i] / 32767 * m.size[i % 3]; col[i] = LINEAR[rgb[first * 3 + i]]; }
  return {n, pos, col, index: index.map((i) => i - first), kind: m.kind && read(m.kind, Uint8Array).slice(first, first + n), light: m.light && read(m.light, Uint8Array).slice(first * 6, (first + n) * 6)};
}

// Which bay of the lit quarter a bay looks like, and whether it is its mirror image.
const like = (b) => { const q = Math.floor(b / 6), j = b % 6; return q % 2 ? [5 - j, true] : [j, false]; };

// Every seat: {r, y, a, light: [r, g, b]}.
export function seats() {
  const list = [], light = read(ARENA.bay.seats, Uint8Array);
  let row0 = 0;
  TIERS.forEach(([r0, y0, r1, y1], t) => {
    const pit = (r1 - r0) / ROWS[t];
    for (let row = 0; row < ROWS[t]; row++) {
      const r = r0 + pit * (row + 0.55), y = lerp(y0, y1, row / (ROWS[t] - 1)), half = W * r / 2 - AISLE, n = Math.floor(2 * half / 0.85), hole = row >= TUNNEL[t][0] && row <= TUNNEL[t][1];
      for (let b = 0; b < BAYS; b++) for (let i = 0; i < n; i++) {
        const s = ((i + 0.5) / n * 2 - 1) * half, a = (b + 0.5) * W + s / r;
        if (hole && Math.abs(s) < HOLE + 0.45) continue;                      // a tunnel
        if (!t && row < 6 && Math.min(apart(a, 0), apart(a, Math.PI)) * r < 8.7) continue;                     // covered up, behind the sight screens
        if (!t && row > 9 && apart(a, PAVILION) * r < 16.2) continue;         // the players' balcony
        const [j, flip] = like(b), u = clamp((flip ? -s : s) / (0.8 * W * r / 2) * 2 + 2, 0, 4), k = Math.min(Math.floor(u), 3), at = (q, c) => light[((row0 + row) * 5 + q) * 18 + j * 3 + c] / 255 * TOP;
        list.push({r, y, a, light: [0, 1, 2].map((c) => lerp(at(k, c), at(k + 1, c), u - k))});
      }
    }
    row0 += ROWS[t];
  });
  return list;
}

// The people who aren't in the seats: {r, y, a, light, shirt, luck, type}. Players in the dugouts and on the balcony, guests in the boxes, stewards along the boards and in some tunnels.
function guests(rng, kits) {
  const list = [], day = [0.8, 0.82, 0.8], lamp = [0.62, 0.42, 0.2], pick = (l) => l[Math.floor(rng() * l.length)], who = () => pick([0, 1, 2, 4, 5, 7]);
  const add = (a, r, y, light, shirt, luck) => list.push({a, r, y, light, shirt, luck: luck + rng() * 0.98, type: who()});
  for (const s of [-1, 1]) for (let i = 0; i < 10; i++) if (i !== 3 && i !== 8) add(PAVILION + s * 13.5 / 71 + (i - 4.5) * 1.04 / 71.2, 71.2, 0.22, [0.6, 0.62, 0.62], kits[s < 0 ? 0 : 1], 0);
  for (let i = 0; i < 17; i++) add(PAVILION + (i - 8 + rng() * 0.5) * 1.72 / 86, 86.1 + rng() * 0.6, 13.05, day, rng() < 0.7 ? kits[i < 8 ? 0 : 1] : '#f0f0ea', 1);
  for (let i = 0; i < BAYS * 6; i++) for (let k = 0; k < 2; k++) { const a = (i + 0.2 + 0.4 * k + rng() * 0.2) * W / 6; if (rng() < 0.75 && apart(a, PAVILION) * 91 > 17) add(a, 91.1 + rng() * 0.8, 13.3, lamp, pick(['#f0f0ea', '#46526f', '#8b2f3f', '#d8c9a6', '#2f3a55']), 1); }
  for (let i = 0; i < 28; i++) { const a = (i + 0.5) / 28 * TAU; if (apart(a, PAVILION) * 71 > 20) add(a, 70.9, 0.03, day, '#d9ea35', 2); }
  TIERS.forEach(([r0, y0, r1, y1], t) => { const [a, b] = TUNNEL[t], pit = (r1 - r0) / ROWS[t]; for (let i = 0; i < BAYS; i++) if (rng() < 0.5) add((i + 0.5) * W + (rng() - 0.5) * 2 / r0, r0 + pit * (b + 0.4), lerp(y0, y1, a / (ROWS[t] - 1)), [0.7, 0.62, 0.5], rng() < 0.6 ? '#d9ea35' : pick(kits), 2); });
  return list;
}

const NOISE = `
float hash2(vec2 p){p=fract(p*vec2(.1031,.1030));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.x*7.13);}
float soft2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash2(i),hash2(i+vec2(1.,0.)),f.x),mix(hash2(i+vec2(0.,1.)),hash2(i+vec2(1.,1.)),f.x),f.y);}`;
// Grass and pitch that hold up close to the camera: worked out for each dot, so there is no picture to download.
export function turf(m) {
  m.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vTurf;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvTurf=(modelMatrix*vec4(position,1.)).xz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec2 vTurf;${NOISE}`).replace('#include <color_fragment>', `#include <color_fragment>
{ vec2 p=vTurf; float wide=length(fwidth(p)), near=clamp(1.-wide*9.,0.,1.), mid=clamp(1.-wide*1.2,0.,1.);
  vec2 e=abs(p); bool strip=e.x<1.525&&e.y<11.3;
  float patchy=soft2(p*.16)*.6+soft2(p*.55)*.4, grain=soft2(p*4.7), fine=soft2(p*vec2(46.,17.));
  if(strip){
    float cracks=smoothstep(.045,.0,abs(soft2(p*vec2(2.6,1.7)+soft2(p*5.)*.7)-.5))*smoothstep(1.35,.5,e.x);
    float feet=smoothstep(1.,.2,length((e-vec2(.55,9.3))*vec2(1.5,.75)))*(.55+.45*grain), length_=smoothstep(2.6,.4,abs(e.y-4.4))*soft2(p*2.3);
    diffuseColor.rgb*=.86+.16*patchy+.1*(grain-.5)*mid+.14*(fine-.5)*near;
    diffuseColor.rgb*=1.-.26*cracks*mid; diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.36,.24,.13),.5*feet+.12*length_);
  }else{
    diffuseColor.rgb*=.84+.3*patchy+.16*(grain-.5)*mid+.42*(fine-.5)*near;
    diffuseColor.r*=1.+.35*(soft2(p*.31+9.)-.5);
    float worn=smoothstep(1.,.0,length((p-vec2(-.9,-14.5))*vec2(.62,.12)))+smoothstep(1.,.0,length((p-vec2(.9,14.5))*vec2(.62,.14)))+smoothstep(1.2,.0,e.x-1.5)*smoothstep(1.5,.0,e.y-11.)*.5;
    diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.33,.27,.12),clamp(worn,0.,1.)*.42*(.4+.6*grain));
  } }`);
  };
  m.customProgramCacheKey = () => 'turf';
  return m;
}

// The show: beams from the roof, a ring of light along its edge, flames by the boards for a six, and phones in the crowd. Never made for readers who want nothing to move.
function show(T, group, {small, kits, rng, spots, house}) {
  const c = new T.Color(), kit = kits.map((k) => new T.Color(k)), white = new T.Color('#dfe9ff'), dim = new T.Color('#24408f'), glow = {vertexColors: true, fog: false, toneMapped: false}, thin = {...glow, transparent: true, depthWrite: false, blending: T.AdditiveBlending};
  const make = (Kind, n, m, name, index) => { const g = new T.BufferGeometry(), x = new Kind(g, m); g.setAttribute('position', new T.BufferAttribute(new Float32Array(n * 3), 3)); g.setAttribute('color', new T.BufferAttribute(new Float32Array(n * 3), 3)); if (index) g.setIndex(index); x.name = name; x.frustumCulled = false; group.add(x); return {x, p: g.attributes.position, c: g.attributes.color}; };
  const soft = (m, most) => { m.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace('#include <fog_vertex>', `#include <fog_vertex>\n\tgl_PointSize = min(gl_PointSize, ${most}.0);`); s.fragmentShader = s.fragmentShader.replace('#include <map_particle_fragment>', '#include <map_particle_fragment>\n\tdiffuseColor.a *= smoothstep(0.5, 0.0, length(gl_PointCoord - 0.5));'); }; m.customProgramCacheKey = () => 'soft' + most; return m; };

  const RING = 144, edge = make(T.Mesh, RING * 4, new T.MeshBasicMaterial({...glow, side: T.DoubleSide}), 'edge', Array.from({length: RING}, (_, i) => [0, 1, 2, 0, 2, 3].map((v) => i * 4 + v)).flat());
  for (let i = 0; i < RING; i++) [[0.06, -0.7], [0.94, -0.7], [0.94, -0.16], [0.06, -0.16]].forEach(([u, q], k) => { const a = (i + u) / RING * TAU, [r, y] = place(1, a, 1.006, q); edge.p.setXYZ(i * 4 + k, Math.sin(a) * r, y, Math.cos(a) * r); });

  // each beam is a strip turned to the camera, bright along its middle
  const N = small ? 12 : 24, ALONG = 6, index = [];
  for (let b = 0; b < N; b++) for (let i = 0; i < ALONG; i++) for (let s = 0; s < 2; s++) { const v = b * (ALONG + 1) * 3 + i * 3 + s; index.push(v, v + 1, v + 4, v, v + 4, v + 3); }
  const beams = make(T.Mesh, N * (ALONG + 1) * 3, new T.MeshBasicMaterial({...thin, side: T.DoubleSide}), 'beams', index), from = Array.from({length: N}, (_, i) => { const a = (i + 0.5) / N * TAU, [r, y] = place(1, a, 0.97, 0.5); return {a, at: new T.Vector3(Math.sin(a) * r, y, Math.cos(a) * r), out: new T.Vector3(Math.sin(a), 0, Math.cos(a)), side: new T.Vector3(Math.cos(a), 0, -Math.sin(a))}; });
  const dir = new T.Vector3(), wide = new T.Vector3(), eye = new T.Vector3();

  const HOME = [0.45, 0.95, 1.57, 2.1, 2.7, 3.55, 4.1, 5.32, 5.85], jets = HOME.slice(), PUFFS = small ? 22 : 40, flames = make(T.Points, HOME.length * PUFFS, soft(new T.PointsMaterial({...thin, size: 3.4}), 90), 'flames'), puff = Array.from({length: HOME.length * PUFFS}, () => [rng(), rng() - 0.5, rng() - 0.5, 0.7 + 0.6 * rng()]), HOT = ['#fff0b8', '#ffa53a', '#d8420c', '#2a0602'].map((v) => new T.Color(v));
  flames.x.visible = false;

  const phones = make(T.Points, spots.length, soft(new T.PointsMaterial({...thin, size: small ? 6 : 7, sizeAttenuation: false}), 20), 'phones'), beat = spots.map(() => [rng(), 0.05 + 0.1 * rng()]);
  const head = spots.map((s) => [Math.sin(s.a) * (s.r - 0.5), s.y + 1.75, Math.cos(s.a) * (s.r - 0.5)]);
  head.forEach((h, i) => phones.p.setXYZ(i, ...h));

  const full = new Map(house.map((m) => [m, m.color.clone()]));
  let left = 0, power = 0, dim_ = 0, level = 0, side = 0, fire = 9, torch = 0, torches = 0;
  return {
    dimmed: () => 1 - 0.76 * dim_,                                          // how much of the floodlights is on: they go down after a win
    // what happened, whose colours to show ('six', 'four', 'out' or 'win'), and for a six which way it went: most of the flames are there
    start(what, whose, a) { side = whose; HOME.forEach((v, i) => { jets[i] = a == null || i % 3 === 2 ? v : a + (i - 3.5) * 0.075; }); [left, power] = {six: [4.5, 1], four: [2.4, 0.6], out: [2.4, 0.5], win: [16, 1]}[what]; if (what === 'six' || what === 'win') fire = 0; torches = what === 'win' ? 16 : 0; },
    stop() { left = torches = 0; fire = Math.max(fire, 1.3); },             // the next ball: dark again
    step(dt, clock, idle, joy, camera) {
      left -= dt; torches -= dt; fire += dt; camera.getWorldPosition(eye);
      const aim = left > 0 ? power : idle ? 0.34 : 0; level += (aim - level) * (1 - Math.exp(-dt * (aim < level ? 3.5 : 7))); torch += ((torches > 0 ? 1 : 0) - torch) * (1 - Math.exp(-dt * 1.5));
      const was = dim_; dim_ += ((torches > 0 ? 1 : 0) - dim_) * (1 - Math.exp(-dt * (torches > 0 ? 1.6 : 5))); if (dim_ < 0.004) dim_ = 0; if (dim_ !== was) for (const [m, k] of full) m.color.copy(k).multiplyScalar(this.dimmed());
      const lively = clamp((level - 0.34) / 0.4);
      for (let i = 0; i < RING; i++) {
        const run = (((i / RING * 6 - clock * (0.12 + 0.6 * lively)) % 1) + 1) % 1, k = clamp(1 - run * 2.2) ** 1.5; c.copy(dim).multiplyScalar(0.8 + (idle ? 1.6 * k : 0)); if (lively > 0.01) c.lerp(run < 0.5 ? kit[side] : white, lively * (0.35 + 0.65 * k));
        for (let v = 0; v < 4; v++) edge.c.setXYZ(i * 4 + v, c.r, c.g, c.b);
      }
      edge.c.needsUpdate = true;
      beams.x.visible = level > 0.02;
      if (beams.x.visible) {
        from.forEach((f, b) => {
          const pair = b % 2 ? 1 : -1, across = (0.75 * Math.sin(clock * (0.5 + 0.5 * lively) + b * 0.52)) * pair, inward = 0.42 + 0.34 * Math.sin(clock * 0.43 + b * 1.57);
          dir.set(0, 1, 0).addScaledVector(f.side, across).addScaledVector(f.out, -inward).normalize(); wide.subVectors(eye, f.at).cross(dir).normalize();
          c.copy(b % 2 ? white : kit[side]).lerp(white, 1 - Math.max(lively, 0.25)); const shine = level * 0.5;
          for (let i = 0; i <= ALONG; i++) {
            const u = i / ALONG, d = 95 * u ** 1.4, w = 0.5 + d * 0.055, k = shine * (1 - u) ** 1.6;
            for (let s = -1; s < 2; s++) { const v = b * (ALONG + 1) * 3 + i * 3 + s + 1, l = s ? 0 : k; beams.p.setXYZ(v, f.at.x + dir.x * d + wide.x * w * s, f.at.y + dir.y * d + wide.y * w * s, f.at.z + dir.z * d + wide.z * w * s); beams.c.setXYZ(v, c.r * l, c.g * l, c.b * l); }
          }
        });
        beams.p.needsUpdate = beams.c.needsUpdate = true;
      }
      flames.x.visible = fire < 2.6;
      if (flames.x.visible) {
        puff.forEach(([p, x, z, tall], i) => {
          const jet = Math.floor(i / PUFFS), a = jets[jet], go = fire * 1.5 - p - jet % 3 * 0.12, age = go < 0 ? 2 : go % 1, born = fire - age / 1.5, k = born < 1.6 && age <= 1 ? (1 - age) ** 1.3 : 0, w = 0.35 + 1.5 * age, r = 70.8 + z * w;
          flames.p.setXYZ(i, Math.sin(a) * r + Math.cos(a) * x * w, 0.8 + 9.5 * tall * age ** 0.75, Math.cos(a) * r - Math.sin(a) * x * w);
          const h = Math.min(age * 3, 2.999), n = Math.floor(h); c.copy(HOT[n]).lerp(HOT[n + 1], h - n).multiplyScalar(k * 0.8); flames.c.setXYZ(i, c.r, c.g, c.b);
        });
        flames.p.needsUpdate = flames.c.needsUpdate = true;
      }
      const eager = 0.3 + 0.35 * +idle + 1.6 * Math.min(joy, 1);             // more pictures are taken when there is something to see
      beat.forEach(([p, rate], i) => {
        const t = (p + clock * rate) % 1 / rate, flash = p * 7 % 1 < eager && t < 0.16 ? 1 - t / 0.16 : 0, k = Math.max(flash, torch * (0.8 + 0.2 * Math.sin(clock * 2 + p * 6)));
        phones.c.setXYZ(i, k, k, k * 1.05); if (torch > 0.01) { const s = Math.sin(clock * 1.7 + p) * 0.35 * torch, a = spots[i].a; phones.p.setXYZ(i, head[i][0] + Math.cos(a) * s, head[i][1] + 0.3 * torch, head[i][2] - Math.sin(a) * s); }
      });
      phones.c.needsUpdate = true; if (torch > 0.01) phones.p.needsUpdate = true;
    },
  };
}

// {crowd: how many people, small: a phone, calm: nothing moves, rng, art: the crowd's picture, or null}
export function arena(T, {crowd, small, calm, rng, art = null, kits, skins}) {
  const group = new T.Group(), add = (geo, m, name) => { const x = new T.Mesh(geo, m); x.name = name; group.add(x); return x; };
  group.name = 'arena';
  const geometry = (pos, col, index) => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); if (col) g.setAttribute('color', new T.Float32BufferAttribute(col, 3)); if (index) g.setIndex(index); return g; };
  const X = new T.Object3D(), c = new T.Color(), M = new T.Matrix4();

  { // the sky: the last of the sunset at the edge, night overhead, thin cloud lit from below
    const g = new T.SphereGeometry(700, 32, 24), p = g.attributes.position, col = new Float32Array(p.count * 3), stops = [[-0.05, '#e08a5c'], [0.06, '#b2577a'], [0.17, '#4f3b86'], [0.36, '#1a2357'], [1, '#070c22']].map(([h, v]) => [h, new T.Color(v)]);
    for (let i = 0; i < p.count; i++) {
      const h = clamp(p.getY(i) / 700, -0.05, 1), west = 0.62 + 0.38 * Math.max(p.getZ(i) / 700, 0), k = Math.max(stops.findIndex((s) => h <= s[0]), 1), [a, b] = [stops[k - 1], stops[k]];
      c.copy(a[1]).lerp(b[1], (h - a[0]) / (b[0] - a[0])).multiplyScalar(lerp(west, 1, clamp(h * 3)));
      col.set([c.r, c.g, c.b], i * 3);
    }
    g.setAttribute('color', new T.BufferAttribute(col, 3));
    const m = new T.MeshBasicMaterial({vertexColors: true, side: T.BackSide, depthWrite: false, fog: false, toneMapped: false});
    m.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vSky;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvSky=position/700.;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vSky;${NOISE}`).replace('#include <color_fragment>', `#include <color_fragment>
{ vec3 v=normalize(vSky); vec2 q=v.xz/(max(v.y,0.)+.12); float n=soft2(q*vec2(1.1,2.6))*.5+soft2(q*vec2(2.7,6.1)+4.)*.3+soft2(q*vec2(6.3,13.)+9.)*.2;
  float cloud=smoothstep(.5,.82,n)*smoothstep(.01,.1,v.y)*smoothstep(.75,.2,v.y);
  diffuseColor.rgb=mix(diffuseColor.rgb,mix(vec3(.62,.2,.22),vec3(.09,.08,.2),smoothstep(.05,.4,v.y)),cloud*.6); }`);
    };
    add(g, m, 'sky').renderOrder = -1;
    const pos = [], shine = [];
    for (let i = 0; i < 500; i++) { const a = rng() * TAU, y = 0.3 + 0.7 * rng(), r = Math.sqrt(1 - y * y), v = 0.25 + 0.75 * rng() ** 3; pos.push(Math.sin(a) * r * 680, y * 680, Math.cos(a) * r * 680); shine.push(v, v, v); }
    group.add(new T.Points(geometry(pos, shine), new T.PointsMaterial({size: 1.6, sizeAttenuation: false, vertexColors: true, fog: false})));
  }

  { // the city outside: towers with windows lit here and there
    const land = add(new T.CircleGeometry(620, 48).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({color: '#0d1528'}), 'land'); land.position.y = -0.6;
    const pos = [], col = [], wall = [], idx = [], N = 230;
    for (let i = 0; i < N; i++) {
      const a = (i + rng() * 0.8) / N * TAU * 3, r = 215 + 95 * Math.floor(i / N * 3) + rng() * 70, tall = 9 + 26 * rng() ** 2 + (rng() < 0.16 ? 38 * rng() : 0) + 20 * Math.max(Math.cos(a * 2 + 0.4), 0) ** 3, w = 8 + rng() * 13, d = 8 + rng() * 10, x = Math.sin(a) * r, z = Math.cos(a) * r, k = 0.75 + rng() * 0.6;
      const at = (u, v) => [x + Math.cos(a) * u + Math.sin(a) * v, z - Math.sin(a) * u + Math.cos(a) * v], P = [at(-w, -d), at(w, -d), at(w, d), at(-w, d)];
      for (let f = 0; f < 5; f++) {
        const s = pos.length / 3, A = P[f % 4], B = P[(f + 1) % 4], len = f % 2 ? 2 * d : 2 * w, top = f === 4;
        if (top) for (const q of P) { pos.push(q[0], tall, q[1]); col.push(0.012 * k, 0.018 * k, 0.045 * k); wall.push(0, 0, -1); }
        else for (const [q, y, u] of [[A, -0.6, 0], [B, -0.6, len], [B, tall, len], [A, tall, 0]]) { pos.push(q[0], y, q[1]); col.push(0.028 * k, 0.034 * k, 0.075 * k); wall.push(u, y, i * 7 + f); }
        idx.push(s, s + 2, s + 1, s, s + 3, s + 2);
      }
    }
    const g = geometry(pos, col, idx), m = new T.MeshBasicMaterial({vertexColors: true, side: T.DoubleSide}); g.setAttribute('aWall', new T.Float32BufferAttribute(wall, 3));
    m.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 aWall;\nvarying vec3 vWall;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvWall=aWall;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vWall;${NOISE}`).replace('#include <color_fragment>', `#include <color_fragment>
if(vWall.z>-.5){ vec2 g=vWall.xy/vec2(2.6,3.1),i=floor(g),f=abs(fract(g)-.5); float h=hash2(i+vec2(floor(vWall.z+.5)*3.7,1.)),far=clamp(length(fwidth(g))*1.3-.2,0.,1.);
  float lit=step(.64,h)*mix(step(max(f.x*1.5,f.y*1.7),.45),.4,far); vec3 lamp=mix(vec3(1.,.62,.27),vec3(.62,.78,1.),step(.93,h)); diffuseColor.rgb+=lamp*lit*(.25+.6*fract(h*37.)); }`);
    };
    add(g, m, 'city');
    const p2 = [], c2 = [];
    for (let i = 0; i < 520; i++) { const a = rng() * TAU, r = 140 + 330 * rng(); p2.push(Math.sin(a) * r, 0.6 + rng() * 3, Math.cos(a) * r); c.set(rng() < 0.8 ? '#ffc37a' : '#a9c6ff').multiplyScalar(0.35 + rng() * 0.65); c2.push(c.r, c.g, c.b); }
    group.add(new T.Points(geometry(p2, c2), new T.PointsMaterial({size: 1.5, vertexColors: true, fog: false})));
  }

  { // mown in a chequer, each strip a row of quads cut to the circle, darker towards the boards
    const R = 69.6, pos = [], col = [], light = new T.Color('#57a340'), dark = new T.Color('#3f8433'), idx = [];
    for (let x = -R; x < R; x += 1.45) {
      const x1 = Math.min(x + 1.45, R), h = (v) => Math.sqrt(Math.max(R * R - v * v, 0)), a = h(x), b = h(x1), n = 12, way = Math.floor((x + R) / 5.8) % 2;
      for (let i = 0; i < n; i++) {
        const z = (v, u) => lerp(-v, v, u), t = Math.floor((z((a + b) / 2, (i + 0.5) / n) + R) / 11.6) % 2, s = pos.length / 3;
        c.copy(way ? light : dark).lerp(t ? light : dark, 0.3);
        for (const [px, pz] of [[x, z(a, i / n)], [x, z(a, (i + 1) / n)], [x1, z(b, (i + 1) / n)], [x1, z(b, i / n)]]) { const k = 1.1 - 0.34 * (Math.hypot(px, pz) / R) ** 3; pos.push(px, 0, pz); col.push(c.r * k, c.g * k, c.b * k); }
        idx.push(s, s + 1, s + 2, s, s + 2, s + 3);
      }
    }
    const g = geometry(pos, col, idx); g.setAttribute('normal', new T.Float32BufferAttribute(pos.map((_, i) => +(i % 3 === 1)), 3));
    add(g, turf(new T.MeshLambertMaterial({vertexColors: true})), 'grass');
  }

  // the stands and their roof, in six pieces so the ones behind the camera aren't drawn
  const shell = new T.MeshBasicMaterial({vertexColors: true}); shell.color.setScalar(TOP);
  const b = part('bay', small), PER = 4;
  for (let s = 0; s < BAYS / PER; s++) {
    const pos = new Float32Array(b.n * PER * 3), col = new Float32Array(b.n * PER * 3), idx = new Uint16Array(b.index.length * PER);
    for (let k = 0; k < PER; k++) {
      const bay = s * PER + k, [j, flip] = like(bay), A = (bay + 0.5) * W;
      for (let i = 0; i < b.n; i++) {
        const a = A + (flip ? -1 : 1) * b.pos[i * 3], [r, y] = place(b.kind[i], a, b.pos[i * 3 + 1], b.pos[i * 3 + 2]), o = (k * b.n + i) * 3, l = b.light[i * 6 + j] / 127;
        pos[o] = Math.sin(a) * r; pos[o + 1] = y; pos[o + 2] = Math.cos(a) * r;
        for (let q = 0; q < 3; q++) col[o + q] = b.col[i * 3 + q] * l;
      }
      for (let i = 0; i < b.index.length; i += 3) { const o = k * b.index.length + i, f = k * b.n; idx[o] = b.index[i] + f; idx[o + 1] = b.index[i + (flip ? 2 : 1)] + f; idx[o + 2] = b.index[i + (flip ? 1 : 2)] + f; }
    }
    add(geometry(pos, col, new T.BufferAttribute(idx, 1)), shell, 'stands');
  }
  { // the pavilion and all that stands in one place, two screen frames, four floodlights
    const pos = [], col = [], idx = [], put = (p, turn, x = 0, z = 0) => {
      const f = pos.length / 3, co = Math.cos(turn), si = Math.sin(turn);
      for (let i = 0; i < p.n * 3; i += 3) { pos.push(p.pos[i] * co + p.pos[i + 2] * si + x, p.pos[i + 1], p.pos[i + 2] * co - p.pos[i] * si + z); col.push(p.col[i], p.col[i + 1], p.col[i + 2]); }
      for (const i of p.index) idx.push(i + f);
    }, tower = part('tower', small), frame = part('screen', small);
    put(part('extras', small), 0); put(frame, 0); put(frame, Math.PI);
    for (const [x, z] of TOWERS) put(tower, Math.atan2(x, z) + Math.PI, x, z);
    add(geometry(pos, col, idx), shell, 'fittings');
  }
  let spots = [];
  const cheer = {uCheer: {value: new T.Vector2(0, 0)}, uTime: {value: 0}, uWave: {value: -9}};

  { // a flag on every mast
    const g = new T.PlaneGeometry(4.6, 2.6, 8, 1).translate(2.3, -1.3, 0), m = new T.MeshBasicMaterial({side: T.DoubleSide}), flags = new T.InstancedMesh(g, m, BAYS);
    for (let i = 0; i < BAYS; i++) { const a = (i + 0.5) * W, [r, y] = place(2, a, 1, 3.4); X.position.set(Math.sin(a) * r, y, Math.cos(a) * r); X.rotation.set(0, 0.5, 0); X.updateMatrix(); flags.setMatrixAt(i, X.matrix); flags.setColorAt(i, c.set(kits[i % 2]).multiplyScalar(0.8)); }
    m.onBeforeCompile = (s) => {
      s.uniforms.uTime = cheer.uTime;
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uTime;\nvarying float vFold;').replace('#include <begin_vertex>', '#include <begin_vertex>\nfloat ph=position.x*1.7-uTime*4.+instanceMatrix[3].x;\ntransformed.z+=sin(ph)*.09*position.x;transformed.y-=.05*position.x*position.x;vFold=1.+.3*cos(ph);');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vFold;').replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb*=vFold;');
    };
    X.rotation.set(0, 0, 0); flags.name = 'flags'; flags.frustumCulled = false; group.add(flags);
  }

  { // the crowd: each person is a card turned to the camera, with a pose picked from the sheet blender/arena_crowd.py made
    const list = seats();
    for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(rng() * (i + 1)); [list[i], list[j]] = [list[j], list[i]]; }       // any part of the list is spread over the whole ground
    spots = list.slice(0, small ? 500 : 1000);
    const part_ = Array.from({length: 6}, () => []);
    for (const s of [...list.slice(0, crowd), ...guests(rng, kits)]) part_[Math.floor(s.a / TAU * 6) % 6].push(s);
    const m = new T.MeshBasicMaterial({alphaToCoverage: !small});
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, cheer, {uSheet: {value: art}});
      s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
attribute vec4 aSeat;attribute vec4 aSkin;uniform vec2 uCheer;uniform float uTime;uniform float uWave;varying vec2 vAt;varying vec4 vSkin;varying vec3 vShirt;`)
        .replace('#include <project_vertex>', `
float luck=fract(aSeat.x); bool stands=aSeat.x>1.;                                                       // over 1: on their feet all the time; over 2: and never cheering
vec3 seat=instanceMatrix[3].xyz; float size=length(instanceMatrix[1].xyz); vec3 look=cameraPosition-seat; vec2 way=normalize(look.xz+1e-4);
bool back=dot(way,-normalize(seat.xz))<-.1;
float joy=mix(uCheer.x,uCheer.y,aSeat.y),away=abs(mod(aSeat.z-uWave+3.14159,6.28318)-3.14159),beat=fract(uTime*(1.1+luck)+luck*17.);
bool up=aSeat.x<2.&&(joy>luck*.6+.08||(uWave>-1.&&away<.2));
float row=up?(back?5.:(beat<.5?2.:3.)):stands?(back?7.:6.):(back?4.:(joy>.02&&beat<.5?1.:(luck>.86?1.:0.)));
vec3 tall=normalize(vec3(-way.x,0.,-way.y)*.6*clamp(look.y/length(look),0.,1.)+vec3(0.,1.,0.));
vec4 mvPosition=viewMatrix*vec4(seat+vec3(way.y,0.,-way.x)*position.x*size+tall*position.y*size+vec3(0.,up?.22*abs(sin(uTime*(5.+3.*luck)+luck*6.28)):0.,0.),1.);
gl_Position=projectionMatrix*mvPosition;
vAt=vec2((aSeat.w+uv.x)/8.,1.-(row+1.-uv.y)/8.); vSkin=aSkin;
#ifdef USE_INSTANCING_COLOR
vShirt=instanceColor.rgb;
#else
vShirt=vec3(1.);
#endif`);
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D uSheet;varying vec2 vAt;varying vec4 vSkin;varying vec3 vShirt;')
        .replace('#include <color_fragment>', `
vec4 dot_=texture2D(uSheet,vAt); ${small ? 'if(dot_.a<.45)discard;' : 'diffuseColor.a=clamp((dot_.a-.42)/max(fwidth(dot_.a),.001)+.5,0.,1.);if(diffuseColor.a<.02)discard;'}
diffuseColor.rgb=pow(dot_.r,2.2)*(vShirt*dot_.g+vSkin.rgb*dot_.b+vec3(.8,.86,1.)*vSkin.w*max(1.-dot_.g-dot_.b,0.))*diffuse;`);
    };
    for (const l of part_) {
      const g = new T.PlaneGeometry(1.7, 2.75).translate(0, 1.375, 0), people = new T.InstancedMesh(g, m, l.length), extra = new Float32Array(l.length * 4), skin = new Float32Array(l.length * 4);
      l.forEach((s, i) => {
        const end = Math.sin(s.a * 3 + 0.6) + rng() * 1.6 - 0.8, q = rng(), type = s.type == null ? Math.floor(rng() * 8) : s.type, side = s.shirt ? (s.shirt === kits[0] ? 0 : 1) : end > 0 ? 0 : 1, glow = s.light;
        X.position.set(Math.sin(s.a) * s.r, s.y, Math.cos(s.a) * s.r); X.rotation.set(0, s.a + Math.PI, 0); X.scale.setScalar(0.94 + rng() * 0.16); X.updateMatrix(); people.setMatrixAt(i, X.matrix);
        c.set(s.shirt ? s.shirt : q < 0.62 ? kits[side] : ['#f0f0ea', '#e7c84f', '#46526f', '#b9443c', '#2b7a5b', '#d98fb0'][Math.floor(rng() * 6)]).multiplyScalar(0.8 + rng() * 0.5); c.setRGB(c.r * glow[0], c.g * glow[1], c.b * glow[2]); people.setColorAt(i, c);
        extra.set([s.luck == null ? rng() : s.luck, side, s.a, type], i * 4);
        c.set(skins[Math.floor(rng() * skins.length)]); skin.set([c.r * glow[0], c.g * glow[1], c.b * glow[2], (glow[0] + glow[1] + glow[2]) / 3], i * 4);
      });
      g.setAttribute('aSeat', new T.InstancedBufferAttribute(extra, 4)); g.setAttribute('aSkin', new T.InstancedBufferAttribute(skin, 4));
      people.name = 'crowd'; people.visible = !!art || typeof document === 'undefined'; group.add(people);
    }
    X.scale.setScalar(1); X.rotation.set(0, 0, 0);
  }

  // a glow round each bank of lamps
  if (typeof document !== 'undefined') {
    const cv = document.createElement('canvas'), g = cv.getContext && cv.getContext('2d'); cv.width = cv.height = 128;
    if (g) {
      const r = g.createRadialGradient(64, 64, 2, 64, 64, 64); r.addColorStop(0, '#fff'); r.addColorStop(0.18, 'rgba(255,255,255,.42)'); r.addColorStop(0.5, 'rgba(255,255,255,.1)'); r.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = r; g.fillRect(0, 0, 128, 128);
      const m = new T.SpriteMaterial({map: new T.CanvasTexture(cv), color: '#dfe9ff', blending: T.AdditiveBlending, depthWrite: false, transparent: true, opacity: 0.75, fog: false});
      for (const [x, z] of TOWERS) { const s = new T.Sprite(m); s.position.set(x * 0.98, 68.8, z * 0.98); s.scale.setScalar(58); group.add(s); }
    }
  }
  return {group, cheer, show: calm ? null : show(T, group, {small, kits, rng, spots, house: group.children.filter((o) => ['stands', 'fittings', 'flags', 'crowd'].includes(o.name)).map((o) => o.material)})};
}
// The crowd's picture, or null if it doesn't come. Its number goes up when the rows change, so nobody gets an old picture with new code.
export const sheet = (T) => new T.TextureLoader().loadAsync(new URL('arena-crowd.webp?v=2', import.meta.url).href).then((t) => { t.anisotropy = 2; return t; }, () => null);
