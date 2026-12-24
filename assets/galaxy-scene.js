// Draws the player galaxy with three.js: one Points mesh for the stars, one line mesh for the careers, the decade frames and a team's
// constellation. Where things sit, what is lit and where cameras go comes from assets/galaxy-core.js; the page is assets/galaxy.js.
// Nothing is drawn unless something moved: draw() asks for one frame, and frames follow each other only while `moving` says so.
(function () {
  'use strict';
  const C = window.GalaxyCore;

  const STAR_VERTEX = `
    attribute vec3 tint; attribute float size; attribute float lit;
    uniform float perUnit, most, dpr;
    varying vec3 vTint; varying float vLit; varying float vFlare;
    void main() {
      vec4 eye = modelViewMatrix * vec4(position, 1.0);
      float depth = max(-eye.z, 0.001);
      float r = min(size * perUnit / depth * 0.5, 40.0 * dpr);          // the disc's radius in pixels
      float grown = max(r, 0.9 * dpr);
      vTint = tint;
      vLit = lit * clamp(r / (0.9 * dpr), 0.45, 1.0) * clamp((depth - 6.0) / 40.0, 0.0, 1.0);
      vFlare = clamp((r / dpr - 3.0) / 5.0, 0.0, 1.0);
      gl_Position = projectionMatrix * eye;
      gl_PointSize = min((grown * 3.2 + dpr) * 2.0, most);
    }`;
  // A solid disc that covers what is behind it, with a glow and a four-point flare that add to it.
  const STAR_FRAGMENT = `
    varying vec3 vTint; varying float vLit; varying float vFlare;
    void main() {
      vec2 q = gl_PointCoord * 2.0 - 1.0;
      float d = length(q);
      if (d > 1.0 || vLit < 0.004) discard;
      float core = clamp((0.33 - d) / 0.07, 0.0, 1.0), hot = clamp(1.0 - d / 0.33, 0.0, 1.0), rim = 1.0 - d;
      float halo = rim * rim * rim * 0.42;
      float flare = (exp(-abs(q.x) * 34.0) + exp(-abs(q.y) * 34.0)) * rim * rim * 0.55 * vFlare;
      vec3 body = mix(vTint, vec3(1.0), hot * 0.8) * (0.62 + 0.38 * hot) * core + vTint * (halo + flare);
      gl_FragColor = vec4(body * vLit, clamp(core * vLit, 0.0, 1.0) * 0.94);
    }`;
  const LINE_VERTEX = `
    attribute vec4 paint; varying vec4 vPaint; varying float vDepth;
    void main() { vec4 eye = modelViewMatrix * vec4(position, 1.0); vPaint = paint; vDepth = -eye.z; gl_Position = projectionMatrix * eye; }`;
  const LINE_FRAGMENT = `
    varying vec4 vPaint; varying float vDepth;
    void main() { gl_FragColor = vec4(vPaint.rgb * vPaint.a * clamp((vDepth - 4.0) / 60.0, 0.0, 1.0), 0.0); }`;

  // T: the three.js module. Throws when WebGL can't start. on: {frame(cam), moved(), lost()}.
  function make(T, canvas, g, on) {
    const renderer = new T.WebGLRenderer({canvas, antialias: true, alpha: false, powerPreference: 'high-performance'});
    renderer.setClearColor(new T.Color().setRGB(0.02, 0.027, 0.05, T.SRGBColorSpace), 1);
    renderer.debug.onShaderError = () => on.lost();
    const scene = new T.Scene(), camera = new T.PerspectiveCamera(C.FOV, 1, 1, 8000);
    const blend = {transparent: true, depthTest: false, depthWrite: false, blending: T.CustomBlending, blendEquation: T.AddEquation, blendSrc: T.OneFactor, blendDst: T.OneMinusSrcAlphaFactor};
    const n = g.players.length;
    const attr = (geometry, name, array, size, moving) => { const a = new T.BufferAttribute(array, size); if (moving) a.setUsage(T.DynamicDrawUsage); geometry.setAttribute(name, a); return a; };

    // ---------- stars ----------
    const stars = new T.BufferGeometry();
    attr(stars, 'position', new Float32Array(g.players.flatMap((p) => p.pos)), 3);
    attr(stars, 'tint', new Float32Array(g.players.flatMap((p) => C.rgb(C.colour(p.team)))), 3);
    attr(stars, 'size', new Float32Array(g.players.map((p) => p.size)), 1);
    const lit = attr(stars, 'lit', new Float32Array(n).fill(1), 1, true);
    const order = new T.BufferAttribute(Uint16Array.from({length: n}, (_, i) => i), 1).setUsage(T.DynamicDrawUsage);      // far to near, so near discs cover far ones
    stars.setIndex(order);
    const range = renderer.getContext().getParameter(renderer.getContext().ALIASED_POINT_SIZE_RANGE);
    const uniforms = {perUnit: {value: 1}, dpr: {value: 1}, most: {value: Math.min((range && range[1]) || 64, 512)}};
    const points = new T.Points(stars, new T.ShaderMaterial({uniforms, vertexShader: STAR_VERTEX, fragmentShader: STAR_FRAGMENT, ...blend}));
    points.frustumCulled = false; points.renderOrder = 2;

    // ---------- lines ----------
    const lineMaterial = new T.ShaderMaterial({vertexShader: LINE_VERTEX, fragmentShader: LINE_FRAGMENT, ...blend});
    const lines = (count) => {
      const geometry = new T.BufferGeometry(), position = attr(geometry, 'position', new Float32Array(count * 6), 3, true), paint = attr(geometry, 'paint', new Float32Array(count * 8), 4, true);
      const mesh = new T.LineSegments(geometry, lineMaterial);
      mesh.frustumCulled = false;
      const set = (i, a, b, c, ka, kb) => { position.array.set([...a, ...b], i * 6); paint.array.set([...c, ka, ...c, kb], i * 8); };
      return {mesh, set, touch() { position.needsUpdate = paint.needsUpdate = true; }, paint};
    };
    // Each career, first Test to last: a streak through the star, along time, brightest at the star.
    const careers = lines(n * 2);
    g.players.forEach((p, i) => {
      const at = (year) => [p.pos[0], p.pos[1], C.zOf(year)], c = C.rgb(C.colour(p.team));
      careers.set(2 * i, at(p.first), p.pos, c, 0, 1); careers.set(2 * i + 1, p.pos, at(p.last + 1), c, 1, 0);
    });
    // A frame every ten years, crossed at zero (average with the bat, average with the ball), and the line of the average man through time.
    const {x, y, z} = g.box, decades = [];
    for (let d = Math.ceil(g.first / 10) * 10; d <= g.last; d += 10) decades.push(d);
    const frames = lines(decades.length * 6 + 1), grey = [0.42, 0.55, 0.85];
    decades.forEach((d, i) => {
      const Z = C.zOf(d), c = [[x[0], y[0], Z], [x[1], y[0], Z], [x[1], y[1], Z], [x[0], y[1], Z]];
      c.forEach((a, k) => frames.set(6 * i + k, a, c[(k + 1) % 4], grey, 0.2, 0.2));
      frames.set(6 * i + 4, [x[0], 0, Z], [x[1], 0, Z], grey, 0.13, 0.13); frames.set(6 * i + 5, [0, y[0], Z], [0, y[1], Z], grey, 0.13, 0.13);
    });
    frames.set(decades.length * 6, [0, 0, z[0]], [0, 0, z[1]], grey, 0.6, 0.6);
    const shape = lines(20);
    shape.mesh.visible = false; shape.mesh.renderOrder = 1;
    scene.add(frames.mesh, careers.mesh, shape.mesh, points);

    // ---------- camera ----------
    const controls = new T.OrbitControls(camera, canvas);
    Object.assign(controls, {enableDamping: true, dampingFactor: 0.09, zoomToCursor: true, minDistance: 12, maxDistance: 3000, rotateSpeed: 0.6, zoomSpeed: 0.9, enableZoom: false});
    let w = 1, h = 1, shift = 0, queued = 0, dead = false, steering = false;
    const read = () => ({pos: camera.position.toArray(), target: controls.target.toArray(), aspect: w / h, shift});
    function put(cam) {
      camera.position.fromArray(cam.pos); controls.target.fromArray(cam.target);
      steering = true; controls.update(); steering = false;
    }
    // Lifts the picture by a share of the screen's height, to leave room for the card on a phone.
    function lift(by) { shift = by; if (by) camera.setViewOffset(w, h, 0, h * by, w, h); else camera.clearViewOffset(); draw(); }
    function resize() {
      const r = canvas.parentElement.getBoundingClientRect();
      w = Math.max(1, Math.round(r.width)); h = Math.max(1, Math.round(r.height));
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      renderer.setPixelRatio(dpr); renderer.setSize(w, h, false);
      camera.aspect = w / h; camera.updateProjectionMatrix();
      if (shift) camera.setViewOffset(w, h, 0, h * shift, w, h);
      uniforms.dpr.value = dpr; uniforms.perUnit.value = h * dpr / (2 * Math.tan(C.FOV * Math.PI / 360));
      draw();
    }
    controls.addEventListener('change', () => { if (!steering) { on.moved(); draw(); } });
    controls.addEventListener('start', () => on.moved(true));

    // ---------- frames ----------
    let step = null;                                                             // step(now): moves the camera, false when it has arrived
    function draw() { if (!queued && !dead && !document.hidden) queued = requestAnimationFrame(frame); }
    function frame(now) {
      queued = 0;
      if (dead) return;
      let more = false;
      if (step) { more = step(now) !== false; if (!more) step = null; }
      steering = true; if (controls.update()) more = true; steering = false;
      const c = camera.position, t = controls.target, f = [t.x - c.x, t.y - c.y, t.z - c.z];
      const depth = g.players.map((p) => (p.pos[0] - c.x) * f[0] + (p.pos[1] - c.y) * f[1] + (p.pos[2] - c.z) * f[2]);
      order.array.sort((a, b) => depth[b] - depth[a]); order.needsUpdate = true;
      renderer.render(scene, camera);
      on.frame(read(), w, h);
      if (more || step) draw();
    }
    document.addEventListener('visibilitychange', () => { if (document.hidden) { cancelAnimationFrame(queued); queued = 0; } else draw(); });
    canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); dead = true; cancelAnimationFrame(queued); queued = 0; });
    canvas.addEventListener('webglcontextrestored', () => { dead = false; draw(); });

    // view: what C.light() reads. The careers glow with their stars.
    let team = null;
    function show(view) {
      g.players.forEach((p, i) => {
        const v = C.light(p, view), k = 0.24 * v * (view.pick === p ? 3 : 1);
        lit.array[i] = v;
        careers.paint.array[16 * i + 7] = careers.paint.array[16 * i + 11] = k;            // the two line ends that meet at the star
      });
      lit.needsUpdate = careers.paint.needsUpdate = true;
      if (team !== view.team) {
        team = view.team;
        const men = team ? C.constellation(g.players, team) : [], c = C.rgb(C.colour(team));
        men.slice(1).forEach((p, i) => shape.set(i, men[i].pos, p.pos, c, 0.55, 0.55));
        shape.mesh.geometry.setDrawRange(0, Math.max(0, men.length - 1) * 2); shape.mesh.visible = men.length > 1; shape.touch();
      }
      draw();
    }
    resize();
    return {show, resize, draw, put, read, lift, controls, run(fn) { step = fn; draw(); }, size: () => [w, h],
      zoom(k) { const c = read(); put({...c, pos: c.pos.map((v, i) => c.target[i] + (v - c.target[i]) * k)}); draw(); },
      turn(dx, dy) {                                                              // radians round the target, for the keyboard
        const c = read(), d = c.pos.map((v, i) => v - c.target[i]), r = Math.hypot(...d), side = Math.atan2(d[0], d[2]) + dx, up = C.clamp(Math.asin(d[1] / r) + dy, -1.45, 1.45);
        put({...c, pos: [c.target[0] + r * Math.cos(up) * Math.sin(side), c.target[1] + r * Math.sin(up), c.target[2] + r * Math.cos(up) * Math.cos(side)]}); draw();
      }};
  }
  window.GalaxyScene = {make, shaders: {STAR_VERTEX, STAR_FRAGMENT, LINE_VERTEX, LINE_FRAGMENT}};
})();
