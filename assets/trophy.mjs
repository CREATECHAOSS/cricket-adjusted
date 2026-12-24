// The champions' trophy: a gold cup with a cricket ball in it and the club's name round its base, turning under falling confetti.
// Loaded by assets/draft-season-page.js only when the user has won the title. cup() and confetti() need no WebGL, so Node can test them.
const PROFILE = [[0.64, 0.5], [0.62, 0.57], [0.36, 0.66], [0.17, 0.8], [0.12, 1], [0.13, 1.12], [0.24, 1.18], [0.24, 1.25], [0.13, 1.31], [0.16, 1.4], [0.42, 1.52], [0.68, 1.76], [0.8, 2.05], [0.83, 2.35], [0.82, 2.6], [0.88, 2.76], [0.95, 2.84], [0.93, 2.88], [0.84, 2.78], [0.76, 2.5], [0.74, 2.1], [0.5, 1.72], [0.001, 1.6]];
const HANDLE = [[0.8, 2.52], [1.08, 2.68], [1.34, 2.52], [1.33, 2.2], [1.08, 1.96], [0.84, 1.98]];
export const TOP = 3.42, BASE = 0.86;                 // the ball's top, and the radius of the foot
const COLOURS = [0xffc84a, 0xf4f1ea, 0xc8452f, 0x2f7d5b, 0x3f6fb5];

// face: a canvas for the band round the base, or null
export function cup(T, face) {
  const g = new T.Group(), gold = new T.MeshStandardMaterial({color: 0xffc145, metalness: 1, roughness: 0.2, side: T.DoubleSide}), dark = new T.MeshStandardMaterial({color: 0x15110f, metalness: 0.3, roughness: 0.34});
  const add = (geometry, material, y = 0) => { const m = new T.Mesh(geometry, material); m.position.y = y; g.add(m); return m; };
  add(new T.LatheGeometry(new T.SplineCurve(PROFILE.map(([r, y]) => new T.Vector2(r, y))).getPoints(110), 72), gold);
  for (const side of [1, -1]) add(new T.TubeGeometry(new T.CatmullRomCurve3(HANDLE.map(([x, y]) => new T.Vector3(side * x, y, 0))), 44, 0.055, 12), gold);
  let band = dark;
  if (face) {
    const map = new T.CanvasTexture(face);
    map.colorSpace = T.SRGBColorSpace; map.anisotropy = 8;
    band = new T.MeshStandardMaterial({map, metalness: 0.25, roughness: 0.4});
  }
  add(new T.CylinderGeometry(BASE, BASE, 0.46, 72), [band, dark, dark], 0.25);
  for (const y of [0.03, 0.48]) add(new T.TorusGeometry(BASE, 0.03, 10, 72), gold, y).rotation.x = Math.PI / 2;
  const ball = new T.Group(), leather = new T.MeshStandardMaterial({color: 0x9c1c17, roughness: 0.38}), thread = new T.MeshStandardMaterial({color: 0xf3ead6, roughness: 0.8});
  ball.add(new T.Mesh(new T.SphereGeometry(0.44, 40, 28), leather));
  for (const z of [-0.05, 0, 0.05]) { const s = new T.Mesh(new T.TorusGeometry(Math.sqrt(0.44 ** 2 - z * z), 0.011, 6, 64), thread); s.position.z = z; ball.add(s); }
  ball.position.y = TOP - 0.44; ball.rotation.set(0.5, 0.7, 0.35);
  g.add(ball);
  return g;
}

// Falls for `last` seconds, then no more is thrown and what is in the air comes down.
export function confetti(T, rng, count = 240, last = 9) {
  const mesh = new T.InstancedMesh(new T.PlaneGeometry(0.13, 0.075), new T.MeshBasicMaterial({side: T.DoubleSide}), count), one = new T.Object3D(), c = new T.Color(), HIGH = 4.9, LOW = -0.9;
  const bits = Array.from({length: count}, (_, i) => { mesh.setColorAt(i, c.setHex(COLOURS[i % COLOURS.length])); return {x: (rng() - 0.5) * 9, y: HIGH + rng() * 7, z: (rng() - 0.6) * 4, v: 0.9 + rng() * 0.9, a: rng() * 7, s: 1.5 + rng() * 4, on: true}; });
  mesh.frustumCulled = false;
  return {mesh, bits, step(dt, t) {                    // returns whether any is still in the air
    let left = 0;
    bits.forEach((b, i) => {
      if (b.on) {
        b.y -= b.v * dt;
        if (b.y < LOW) { if (t < last) b.y = HIGH + rng(); else b.on = false; }
      }
      left += b.on;
      one.position.set(b.x + 0.25 * Math.sin(t * 1.3 + b.a), b.y, b.z); one.rotation.set(t * b.s + b.a, b.a, t * b.s * 0.6); one.scale.setScalar(b.on ? 1 : 0);
      one.updateMatrix(); mesh.setMatrixAt(i, one.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    return left > 0;
  }};
}

// The name three times round the band, so one of them always faces the reader.
function engrave(name) {
  const c = document.createElement('canvas'), x = c.getContext('2d'), text = name.toUpperCase();
  c.width = 2048; c.height = 174;
  x.fillStyle = '#15110f'; x.fillRect(0, 0, c.width, c.height);
  x.fillStyle = '#ffd27a'; x.textAlign = 'center'; x.textBaseline = 'middle';
  let size = 104;
  do { x.font = `600 ${size}px Georgia, serif`; size -= 4; } while (size > 30 && x.measureText(text).width > 560);
  for (const at of [1, 3, 5]) x.fillText(text, c.width * at / 6, c.height / 2 + 4);
  return c;
}

// host: an element in the page. It tidies up after itself once host leaves the page. Throws when WebGL can't start.
export async function mount(host, three, name) {
  const T = await import(three), calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const renderer = new T.WebGLRenderer({antialias: true, alpha: true}), canvas = renderer.domElement, scene = new T.Scene(), camera = new T.PerspectiveCamera(30, 1, 0.1, 60);
  renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.1;
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  // Gold is only as good as what it mirrors: a dark room with a few bright windows.
  const room = new T.Scene(), panel = (w, h, x, y, z, power, tint = 0xffffff) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({color: new T.Color(tint).multiplyScalar(power), side: T.DoubleSide})); m.position.set(x, y, z); m.lookAt(0, 1, 0); room.add(m); };
  room.background = new T.Color(0x5a4128);
  panel(5, 8, -9, 5, 4, 7); panel(3, 9, 9, 3, 5, 5, 0xffe2b8); panel(9, 3, 0, 11, 0, 8); panel(7, 4, 0, 2, -10, 2.5, 0xffb077); panel(1.2, 7, 3.5, 3, 10, 6); panel(4, 6, -8, 1, -5, 3, 0xffd9a0); panel(4, 6, 8, 1, -5, 3, 0xffd9a0);
  const maker = new T.PMREMGenerator(renderer), light = maker.fromScene(room, 0.03);
  scene.environment = light.texture; maker.dispose();
  const key = new T.DirectionalLight(0xfff1d8, 2.2); key.position.set(-3, 6, 6); scene.add(key);
  const trophy = cup(T, engrave(name)), paper = calm ? null : confetti(T, Math.random);
  trophy.rotation.y = Math.PI; scene.add(trophy);
  if (paper) scene.add(paper.mesh);
  camera.position.set(0, 2.5, 9.6); camera.lookAt(0, 1.72, 0);

  let raf = 0, was = 0, t = 0, seen = true, spin = calm ? 0 : 0.5, drag = null, closed = false;
  function draw(now) {
    raf = 0;
    if (closed) return;
    if (!host.isConnected) { close(); return; }
    const dt = Math.min(0.05, was ? (now - was) / 1000 : 0);
    was = now; t += dt;
    if (!drag) { trophy.rotation.y += spin * dt; spin += ((calm ? 0 : 0.5) - spin) * Math.min(1, dt * 1.5); }
    if (paper && paper.mesh.visible) paper.mesh.visible = paper.step(dt, t);
    renderer.render(scene, camera);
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
    room.traverse((o) => { if (o.geometry) { o.geometry.dispose(); o.material.dispose(); } });
    light.dispose(); renderer.dispose(); renderer.forceContextLoss(); canvas.remove();
  }
  canvas.addEventListener('pointerdown', (e) => { drag = {x: e.clientX, at: e.timeStamp}; canvas.setPointerCapture(e.pointerId); next(); });
  canvas.addEventListener('pointermove', (e) => { if (!drag) return; const d = (e.clientX - drag.x) * 0.012; trophy.rotation.y += d; spin = Math.max(-6, Math.min(6, d / Math.max(0.008, (e.timeStamp - drag.at) / 1000))); drag = {x: e.clientX, at: e.timeStamp}; next(); });
  for (const e of ['pointerup', 'pointercancel']) canvas.addEventListener(e, () => { drag = null; was = 0; next(); });
  canvas.addEventListener('webglcontextlost', () => { if (!closed) { close(); host.hidden = true; } });
  document.addEventListener('visibilitychange', woke);
  host.append(canvas); size.observe(host); sight.observe(host); next();
  return {close};
}
