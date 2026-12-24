// Draws the globe with three.js: dotted land that lights up as countries join, a glowing pillar on every ground and arcs for tours.
// assets/globe.js loads this only when the browser has WebGL, hands it three and GlobeCore, and tells it what to show. Everything
// repeated is one instanced mesh or one buffer. A frame is drawn only when something has moved.

const LAND_VERT = `
attribute float country; uniform float lit[COUNTRIES]; uniform vec4 pulse[4]; uniform float px, grain; uniform vec2 show; varying vec3 col; varying float a;
void main() {
  float on = country < 0. ? 0. : lit[int(country + .5)], wave = 0.;
  for (int i = 0; i < 4; i++) if (pulse[i].w >= 0.) {
    float d = acos(clamp(dot(normalize(position), pulse[i].xyz), -1., 1.)) - pulse[i].w * .55;
    wave += exp(-d * d / .0011) * (1. - pulse[i].w);
  }
  vec4 mv = viewMatrix * vec4(position * (1. + .014 * wave), 1.);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = clamp(px * grain * (.0046 + .0022 * on + .006 * wave) / -mv.z, 1.3, 11.);
  col = mix(vec3(.13, .2, .33), vec3(.36, .62, .7), on) + wave * vec3(1., .74, .38);
  a = country < 0. ? show.y : show.x;
}`;
const LAND_FRAG = `varying vec3 col; varying float a; void main() { vec2 q = gl_PointCoord - .5; float r = length(q); if (r > .5) discard; gl_FragColor = vec4(col, a * smoothstep(.5, .36, r)); }`;
const SOLID_VERT = `varying vec3 n, v; varying float h; varying vec3 col; varying vec2 flat2;
void main() {
  mat4 m = modelMatrix;
  #ifdef USE_INSTANCING
  m = m * instanceMatrix;
  #endif
  col = vec3(1.);
  #ifdef USE_INSTANCING_COLOR
  col = instanceColor;
  #endif
  vec4 w = m * vec4(position, 1.);
  n = normalize(mat3(m) * normal); v = cameraPosition - w.xyz; h = position.y; flat2 = position.xz;
  gl_Position = projectionMatrix * viewMatrix * w;
}`;
const head = 'varying vec3 n, v; varying float h; varying vec3 col; varying vec2 flat2;';
const SEA_FRAG = `${head} void main() { float f = 1. - max(0., dot(normalize(n), normalize(v))); gl_FragColor = vec4(mix(vec3(.022, .038, .075), vec3(.1, .24, .44), f * f * f), 1.); }`;
// The air: brightness falls off with how far the line of sight passes above the ground.
const AIR_FRAG = `${head} uniform float fall; void main() { float b = length(cross(cameraPosition, normalize(v))) - 1.; gl_FragColor = vec4(vec3(.2, .5, 1.) * exp(-max(0., b) / fall) * .62, 1.); }`;
const CORE_FRAG = `${head} void main() { float f = abs(dot(normalize(n), normalize(v))); gl_FragColor = vec4(col * (.32 + .72 * h) * (.72 + .45 * f) + .3 * smoothstep(.78, 1., h), 1.); }`;
const HALO_FRAG = `${head} void main() { vec3 side = normalize(n), eye = normalize(v); float f = abs(dot(side, eye)); gl_FragColor = vec4(col * f * f * f * (.5 - .3 * h), 1.); }`;
const FOOT_FRAG = `${head} void main() { float r = length(flat2), a = max(0., 1. - r); gl_FragColor = vec4(col * a * a * .85, 1.); }`;
const RING_FRAG = `${head} uniform vec3 tint; void main() { gl_FragColor = vec4(tint, 1.); }`;
const ARC_VERT = `attribute vec3 ahead, tint; attribute vec4 info; uniform vec2 screen; uniform float wide; varying vec3 col; varying vec3 way;
void main() {
  vec4 a = projectionMatrix * viewMatrix * vec4(position, 1.), b = projectionMatrix * viewMatrix * vec4(ahead, 1.);
  vec2 d = (b.xy / b.w - a.xy / a.w) * screen; d = length(d) > 0. ? normalize(d) : vec2(1., 0.);
  a.xy += vec2(-d.y, d.x) / screen * info.x * wide * a.w;
  gl_Position = a; col = tint * info.z; way = vec3(info.y, info.w, info.x);
}`;
const ARC_FRAG = `uniform float grown; varying vec3 col, way;
void main() {
  float to = way.y > .5 ? grown : 1.; if (way.x > to) discard;
  float tip = way.y > .5 && grown < 1. ? exp(-(to - way.x) * 26.) : 0.;
  gl_FragColor = vec4((col * (.25 + .75 * way.x) + tip) * (1. - way.z * way.z), 1.);
}`;

export function createScene({THREE, core, canvas, data, land, still = false, renderer, raf = requestAnimationFrame, onFrame = () => {}}) {
  const gl = renderer || new THREE.WebGLRenderer({canvas, antialias: true, powerPreference: 'low-power'});
  const scene = new THREE.Scene(), lens = new THREE.PerspectiveCamera(core.FOV, 1, 0.01, 30), N = data.grounds.length;
  gl.setClearColor(0x04070f, 1);
  const glow = {blending: THREE.AdditiveBlending, transparent: true, depthWrite: false};
  const shade = (vertexShader, fragmentShader, more) => new THREE.ShaderMaterial({vertexShader, fragmentShader, ...more});
  const put = (thing, order) => { thing.frustumCulled = false; thing.renderOrder = order; scene.add(thing); return thing; };
  const cloud = (list) => new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(list, 3));

  // Sea, air, stars
  put(new THREE.Mesh(new THREE.SphereGeometry(0.9982, 160, 100), shade(SOLID_VERT, SEA_FRAG)), 0);
  const air = put(new THREE.Mesh(new THREE.SphereGeometry(1.4, 64, 40), shade(SOLID_VERT, AIR_FRAG, {...glow, side: THREE.BackSide, uniforms: {fall: {value: 0.05}}})), 1);
  const sky = [];
  for (let k = 0, a = 7; k < 700; k++) { const r = () => (a = (a * 48271) % 2147483647) / 2147483647, y = 2 * r() - 1, w = 2 * Math.PI * r(), s = Math.sqrt(1 - y * y); sky.push(12 * s * Math.cos(w), 12 * y, 12 * s * Math.sin(w)); }
  put(new THREE.Points(cloud(sky), new THREE.PointsMaterial({color: 0x5b6d8f, size: 1.4, sizeAttenuation: false})), 0);

  // Land
  const lit = new Float32Array(land.countries.length), pulses = [0, 1, 2, 3].map(() => new THREE.Vector4(0, 1, 0, -1));
  const px = {value: 1}, grain = {value: 1}, host = new THREE.Vector2(1, 1), closeUp = new THREE.Vector2(0, 0);     // opacity of dots in host countries, and elsewhere
  function field(D, show) {
    const spots = [];
    D.lat.forEach((y, k) => spots.push(...core.xyz(y, D.lon[k], 1.0006)));
    const look = shade(LAND_VERT.replace('COUNTRIES', land.countries.length), LAND_FRAG, {transparent: true, depthWrite: false, uniforms: {lit: {value: lit}, pulse: {value: pulses}, px, grain, show}});
    return put(new THREE.Points(cloud(spots).setAttribute('country', new THREE.Float32BufferAttribute(D.country, 1)), look), 2);
  }
  field(core.dots(land), {value: host});
  const closer = field(core.dots(land, land.fine), {value: closeUp});  // the host countries on a finer grid, for looking from near by
  const shore = [];
  for (const line of core.coast(land)) for (let k = 1; k < line.length; k++) shore.push(...core.xyz(...line[k - 1], 1.0004), ...core.xyz(...line[k], 1.0004));
  put(new THREE.LineSegments(cloud(shore), new THREE.LineBasicMaterial({color: 0x33507c, transparent: true, opacity: 0.6, depthWrite: false})), 2);

  // Pillars: a solid core, a soft halo and a pool of light at the foot, one instance of each per ground
  const shaft = new THREE.CylinderGeometry(1, 1, 1, 10).translate(0, 0.5, 0), sleeve = new THREE.CylinderGeometry(1, 1, 1, 18, 1, true).translate(0, 0.5, 0);
  const many = (shape, look, order) => { const m = new THREE.InstancedMesh(shape, look, N); m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); m.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(3 * N), 3); return put(m, order); };
  const cores = many(shaft, shade(SOLID_VERT, CORE_FRAG), 3), halos = many(sleeve, shade(SOLID_VERT, HALO_FRAG, glow), 5), feet = many(new THREE.CircleGeometry(1, 28).rotateX(-Math.PI / 2), shade(SOLID_VERT, FOOT_FRAG, glow), 4);
  const ring = put(new THREE.Mesh(new THREE.RingGeometry(0.86, 1, 48).rotateX(-Math.PI / 2), shade(SOLID_VERT, RING_FRAG, {uniforms: {tint: {value: new THREE.Color(1, 1, 1)}}, side: THREE.DoubleSide})), 6);
  ring.visible = false; ring.matrixAutoUpdate = false;
  const base = data.grounds.map((g) => {                   // up, east and south at each ground
    const y = core.xyz(g.lat, g.lon), x = [Math.cos(g.lon * Math.PI / 180), 0, -Math.sin(g.lon * Math.PI / 180)];
    return {y, x, z: [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]]};
  });
  function stand(out, at, b, wide, tall, lift) {           // a column-major matrix that stands a unit shape on the ground
    const p = b.y, r = 1 + lift;
    out[at] = b.x[0] * wide; out[at + 1] = b.x[1] * wide; out[at + 2] = b.x[2] * wide; out[at + 3] = 0;
    out[at + 4] = p[0] * tall; out[at + 5] = p[1] * tall; out[at + 6] = p[2] * tall; out[at + 7] = 0;
    out[at + 8] = b.z[0] * wide; out[at + 9] = b.z[1] * wide; out[at + 10] = b.z[2] * wide; out[at + 11] = 0;
    out[at + 12] = p[0] * r; out[at + 13] = p[1] * r; out[at + 14] = p[2] * r; out[at + 15] = 1;
  }

  // Tours
  const arcLook = shade(ARC_VERT, ARC_FRAG, {...glow, side: THREE.DoubleSide, uniforms: {grown: {value: 1}, wide: {value: 1.5}, screen: {value: new THREE.Vector2(1, 1)}}});
  const arcs = put(new THREE.Mesh(new THREE.BufferGeometry(), arcLook), 4);
  arcs.visible = false;
  function setArcs(list) {                                 // [{from, to, colour, strength 0 to 1, fresh, wide}]
    const SEG = 40, P = [], A = [], T = [], I = [], index = [];
    for (const a of list) {
      const p = core.arc(a.from, a.to, SEG), first = P.length / 3;
      for (let k = 0; k <= SEG; k++) {
        const q = k < SEG ? p[k + 1] : p[k].map((x, j) => 2 * x - p[k - 1][j]);
        for (const side of [-1, 1]) { P.push(...p[k]); A.push(...q); T.push(...a.colour); I.push(side * (a.wide || 1), k / SEG, a.strength, a.fresh ? 1 : 0); }
        if (k) { const i = first + 2 * k; index.push(i - 2, i - 1, i, i - 1, i + 1, i); }
      }
    }
    arcs.geometry.dispose();
    arcs.geometry = cloud(P);
    arcs.geometry.setAttribute('ahead', new THREE.Float32BufferAttribute(A, 3)).setAttribute('tint', new THREE.Float32BufferAttribute(T, 3)).setAttribute('info', new THREE.Float32BufferAttribute(I, 4)).setIndex(index);
    arcs.visible = list.length > 0;
    grown = still || !list.some((a) => a.fresh) ? 1 : 0;
    ask();
  }

  // What is on show now, and what it is moving towards
  const now = data.grounds.map(() => ({h: 0, w: 0, c: [0.5, 0.57, 0.68]})), goal = data.grounds.map(() => ({h: 0, w: 0, c: [0.5, 0.57, 0.68]})), litGoal = new Float32Array(lit.length);
  let view = {lat: 20, lon: 60, zoom: 0}, fly = null, drift = 0, glide = null, grown = 1, chosen = null, over = null, cam = core.camera(view, 1), size = [1, 1], id = 0, last = 0, live = true, frames = 0;
  const near = (a, b, k) => (Math.abs(b - a) < 0.0015 ? b : a + (b - a) * k);

  function step(dt) {
    let busy = false;
    const k = still ? 1 : 1 - Math.exp(-dt * 6);
    now.forEach((s, i) => {
      const g = goal[i];
      if (s.h === g.h && s.w === g.w && s.c.every((x, j) => x === g.c[j])) return;
      s.h = near(s.h, g.h, k); s.w = near(s.w, g.w, k); s.c = s.c.map((x, j) => near(x, g.c[j], k)); busy = true;
    });
    lit.forEach((x, i) => { if (x !== litGoal[i]) { lit[i] = near(x, litGoal[i], still ? 1 : k * 0.6); busy = true; } });
    for (const p of pulses) if (p.w >= 0) { p.w += dt * 0.7; if (p.w >= 1) p.w = -1; busy = true; }
    if (grown < 1) { grown = Math.min(1, grown + dt * 1.1); busy = true; }
    if (fly) { fly.t += dt * 1000 / fly.path.ms; view = fly.path.at(Math.min(1, fly.t)); if (fly.t >= 1) fly = null; busy = true; }
    else if (glide) { view = core.turn(view, glide[0] * dt, glide[1] * dt, size[1], size[0] / size[1]); const f = Math.exp(-dt * 5); glide = glide.map((x) => x * f); if (Math.hypot(...glide) < 6) glide = null; busy = true; }
    if (drift && !fly) { view = {...view, lon: core.wrap(view.lon + drift * dt)}; busy = true; }
    return busy;
  }
  function place() {
    const aspect = size[0] / size[1];
    cam = core.camera(view, aspect);
    lens.aspect = aspect; lens.near = Math.max(0.002, cam.alt * 0.08); lens.updateProjectionMatrix();
    lens.up.set(...cam.up); lens.position.set(...cam.pos); lens.lookAt(...cam.target); lens.updateMatrixWorld();
    px.value = size[1] * size[2] / (2 * Math.tan(core.FOV * Math.PI / 360));
    closeUp.x = core.clamp((view.zoom - 0.2) / 0.2, 0, 1); host.x = 1 - closeUp.x; closer.visible = closeUp.x > 0;
    grain.value = 1 - 0.7 * core.clamp((view.zoom - 0.15) / 0.35, 0, 1);
    air.material.uniforms.fall.value = 0.014 + 0.04 * Math.min(1, cam.alt);
    arcLook.uniforms.grown.value = grown; arcLook.uniforms.screen.value.set(size[0] / 2, size[1] / 2);
    now.forEach((s, i) => {
      const w = 0.0064 * s.w * cam.size * (i === chosen || i === over ? 1.35 : 1), h = Math.max(1e-6, 0.36 * s.h * cam.size);
      stand(cores.instanceMatrix.array, 16 * i, base[i], w, h, 0); stand(halos.instanceMatrix.array, 16 * i, base[i], w * 4, h * 1.03, 0); stand(feet.instanceMatrix.array, 16 * i, base[i], w * 8, 1, 0.0009);
      for (const m of [cores, halos, feet]) m.instanceColor.array.set(s.c, 3 * i);
    });
    for (const m of [cores, halos, feet]) { m.instanceMatrix.needsUpdate = true; m.instanceColor.needsUpdate = true; }
    ring.visible = chosen !== null;
    if (ring.visible) { stand(ring.matrix.elements, 0, base[chosen], 0.03 * cam.size, 1, 0.0011); ring.matrixWorldNeedsUpdate = true; }
  }
  const v = new THREE.Vector3();
  function marks() {                                       // where each pillar on this side of the globe is on screen, in CSS pixels
    const out = [], at = (p, r) => { v.set(p[0] * r, p[1] * r, p[2] * r).project(lens); return [(v.x + 1) / 2 * size[0], (1 - v.y) / 2 * size[1], v.z]; };
    now.forEach((s, i) => {
      if (goal[i].w === 0 || !core.seen(base[i].y, cam.pos)) return;
      const a = at(base[i].y, 1), b = at(base[i].y, 1 + 0.36 * s.h * cam.size);
      if (a[2] < 1 && b[0] > -40 && b[0] < size[0] + 40 && b[1] > -40 && b[1] < size[1] + 40) out.push({i, x0: a[0], y0: a[1], x1: b[0], y1: b[1]});
    });
    return out;
  }
  function tick(time) {
    id = 0;
    if (!live) return;
    const busy = step(last ? Math.min(0.05, Math.max(0, time - last) / 1000) : 0.016);
    place(); gl.render(scene, lens); frames++; onFrame();
    last = busy ? time : 0;
    if (busy) ask();
  }
  function ask() { if (live && !id) id = raf(tick); }

  return {
    resize(w, h, ratio) { size = [Math.max(1, w), Math.max(1, h), Math.min(2, ratio || 1)]; gl.setPixelRatio(size[2]); gl.setSize(size[0], size[1], false); ask(); },
    show(pillars, countries) {                             // pillars from GlobeCore.pillar; countries: which are lit, in land's order
      pillars.forEach((p, i) => { goal[i] = {h: p.height, w: p.width, c: p.colour}; if (now[i].w === 0) now[i].c = p.colour.slice(); });
      countries.forEach((on, i) => { litGoal[i] = on ? 1 : 0; });
      ask();
    },
    setArcs,
    pulse(i) { if (still) return; const p = pulses.reduce((a, b) => ((b.w < 0 ? 9 : b.w) > (a.w < 0 ? 9 : a.w) ? b : a)); p.set(...base[i].y, 0); ask(); },
    choose(i) { chosen = i; ask(); },
    hover(i) { if (i !== over) { over = i; ask(); } },
    fly(to) { glide = null; const target = {...view, ...to}; if (still) view = target; else fly = {path: core.flight(view, target), t: 0}; ask(); },
    turn(dx, dy) { fly = glide = null; view = core.turn(view, dx, dy, size[1], size[0] / size[1]); ask(); },
    throw(vx, vy) { if (!still && Math.hypot(vx, vy) > 60) { glide = [vx, vy]; ask(); } },
    zoom(by) { fly = null; const z = core.clamp(view.zoom + by, 0, 1), moved = z !== view.zoom; view = {...view, zoom: z}; if (moved) ask(); return moved; },
    drift(speed) { drift = still ? 0 : speed; ask(); },
    run(on) { live = on; last = 0; if (on) ask(); },
    marks, view: () => view, frames: () => frames, busy: () => id !== 0,
  };
}
