// Draws Skyline's city with three.js. What stands where comes from skyline-plan.js; when it moves is decided by skyline.js.
// Each kind of building is one instanced mesh, and all of them rise from a single number, `now` (balls bowled so far), so moving
// through the match changes no geometry. The river is a second look at the scene from below the water; the glow is a blur of
// whatever is bright. Nothing here runs on its own: draw() draws one frame.
const NOISE = /* glsl */`
float hash(vec2 p) { p = fract(p * vec2(0.1031, 0.1130)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x * 7.13); }
`;
const HAZE = /* glsl */`
uniform vec3 uHaze;
vec3 haze(vec3 c, float d) { return mix(uHaze, c, exp(-d * d * 0.000028)); }
`;
const RISE = /* glsl */`
uniform float uNow, uSpread;
float rise(float n) { float k = clamp((uNow - n) / uSpread, 0.0, 1.0) - 1.0; return 1.0 + 2.7 * k * k * k + 1.7 * k * k; }
`;

const BUILDING_VERTEX = /* glsl */`
attribute vec2 aBall;
varying vec3 vAt, vFace, vWorld;
varying vec2 vBall;
${RISE}
void main() {
  vec3 size = vec3(instanceMatrix[0][0], instanceMatrix[1][1], instanceMatrix[2][2]);
  float up = rise(aBall.x);
  vAt = position * size;
  vFace = normal;
  vBall = aBall;
  vec4 world = modelMatrix * vec4(instanceMatrix[3].xyz + vAt * vec3(1.0, up, 1.0), 1.0);
  vWorld = world.xyz;
  gl_Position = up <= 0.0 ? vec4(0.0, 0.0, 2.0, 1.0) : projectionMatrix * viewMatrix * world;
}`;
// LOOK: 0 anything else, 1 four, 2 six, 3 wicket
const BUILDING_FRAGMENT = /* glsl */`
uniform vec3 uMoon, uTint;
uniform float uFlash, uPick, uNow;
varying vec3 vAt, vFace, vWorld;
varying vec2 vBall;
${NOISE}
${HAZE}
void main() {
  vec3 n = normalize(vFace);
  bool wall = abs(n.y) < 0.5;
  float across = abs(n.x) > 0.5 ? vAt.z : vAt.x, half_ = abs(n.x) > 0.5 ? abs(vAt.x) : abs(vAt.z);
  float rim = 1.0 - smoothstep(0.03, 0.09, half_ - abs(across));
  vec3 c = vec3(0.010, 0.014, 0.032) + vec3(0.05, 0.07, 0.13) * max(dot(n, uMoon), 0.0) + vec3(0.020, 0.013, 0.006) * exp(-vWorld.y * 0.7);
  if (wall) {
    vec2 cell = vec2(across / 0.31 + 0.5, vAt.y / 0.44 + 0.1), id = floor(cell), f = fract(cell), wide = fwidth(cell);
    float pane = smoothstep(0.14, 0.24, f.x) * smoothstep(0.86, 0.76, f.x) * smoothstep(0.18, 0.28, f.y) * smoothstep(0.86, 0.76, f.y);
    pane = mix(pane, 0.40, smoothstep(0.35, 0.95, max(wide.x, wide.y)));
    vec2 key = id + vec2(vBall.y * 191.0 + n.x * 13.0, vBall.y * 77.0 + n.z * 29.0);
    float one = hash(key), two = hash(key + 41.7);
#if LOOK == 0
    c += mix(vec3(1.0, 0.50, 0.17), vec3(1.0, 0.76, 0.48), two) * pane * step(0.42, one) * (0.25 + 0.95 * two);
#elif LOOK == 1
    c += mix(uTint, vec3(0.75, 0.95, 1.0), two * 0.5) * pane * step(0.30, one) * (0.25 + 0.85 * two) + uTint * rim * 1.7;
#elif LOOK == 2
    c += mix(uTint, vec3(1.0, 0.88, 0.60), two * 0.6) * pane * step(0.12, one) * (0.5 + 1.3 * two) + uTint * rim * 2.2;
#else
    c = c * 0.45 + uTint * rim * 0.42;
#endif
  } else {
#if LOOK == 0
    c += vec3(0.16, 0.085, 0.035) * (0.5 + 0.5 * hash(floor(vAt.xz * 3.0) + vBall.y * 50.0));
#elif LOOK == 3
    c += uTint * 0.05;
#else
    c += uTint * 0.45;
#endif
  }
  c += uTint * uFlash * exp(-max(uNow - vBall.x - 0.4, 0.0) * 1.1) * 0.8;
  if (abs(uPick - vBall.x) < 0.5) c = c * 1.4 + vec3(0.55, 0.62, 0.75) * (0.25 + rim);
  gl_FragColor = vec4(haze(c, distance(cameraPosition, vWorld)), 1.0);
}`;

const GROUND_VERTEX = /* glsl */`
varying vec3 vWorld;
void main() { vec4 w = modelMatrix * vec4(position, 1.0); vWorld = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
// The banks: streets with lamps where the match is, then the lights of a city that means nothing, only dots, never buildings.
const GROUND_FRAGMENT = /* glsl */`
varying vec3 vWorld;
${NOISE}
${HAZE}
uniform vec3 uSides[2];
float dotAt(vec2 p, float r) { float d = length(p), w = max(fwidth(d), 0.001); return smoothstep(r + w, r, d) * min(1.0, r / w); }
void main() {
  float z = abs(vWorld.z), x = vWorld.x, along = x + 56.0, inside = step(0.0, along) * step(along, 112.0);
  vec3 c = vec3(0.007, 0.009, 0.018);
  float street = abs(mod(along + 2.8, 5.6) - 2.8), town = inside * smoothstep(23.0, 21.0, z) * step(8.0, z);
  c += vec3(0.010, 0.011, 0.018) * town * smoothstep(0.75, 0.95, street);
  c += vec3(1.0, 0.55, 0.22) * town * dotAt(vec2(street, mod(z, 1.95) - 0.97), 0.075) * 1.6;
  vec2 cell = vWorld.xz / 2.6, id = floor(cell), at = fract(cell) - 0.5 - (vec2(hash(id + 3.1), hash(id + 9.7)) - 0.5) * 0.6;
  float far = max(smoothstep(27.0, 60.0, z), smoothstep(62.0, 85.0, abs(x))), one = hash(id), lit = step(0.62, one) * step(0.35, hash(floor(id / 7.0)));
  vec3 lamp = mix(vec3(1.0, 0.48, 0.16), vec3(0.65, 0.80, 1.0), step(0.86, hash(id + 5.0)));
  float d = distance(cameraPosition, vWorld), dots = dotAt(at * 2.6, 0.13);
  c += lamp * far * lit * dots * 1.7 + uSides[vWorld.z > 0.0 ? 1 : 0] * 0.010 * exp(-(z - 6.0) * 0.12);
  gl_FragColor = vec4(haze(c, d), 1.0);
}`;

const SKY_FRAGMENT = /* glsl */`
varying vec3 vWorld;
uniform vec3 uHaze, uMoon, uSides[2];
${NOISE}
void main() {
  vec3 d = normalize(vWorld - cameraPosition);
  float up = max(d.y, 0.0);
  vec3 low = uHaze + mix(uSides[0], uSides[1], smoothstep(-0.5, 0.5, d.z)) * 0.16 * up * exp(-up * 8.0) * 8.0;
  vec3 c = mix(low, vec3(0.0035, 0.005, 0.016), smoothstep(0.0, 0.40, up));
  vec3 g = floor(d * 170.0);
  float star = hash(g.xy + g.z * 17.0);
  vec3 q = fract(d * 170.0) - 0.5;
  c += vec3(0.8, 0.88, 1.0) * step(0.9965, star) * smoothstep(0.4, 0.05, length(q)) * smoothstep(0.03, 0.25, up) * 0.9;
  // the moon is a white ball: a disc turned into a sphere, with a seam round it
  vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), uMoon)), top = cross(uMoon, side);
  vec2 m = vec2(dot(d, side), dot(d, top)) / 0.052;
  float r = length(m), face = step(0.0, dot(d, uMoon));
  if (r < 1.0 && face > 0.5) {
    vec3 s = vec3(m, sqrt(1.0 - r * r));
    float seam = dot(s, normalize(vec3(0.80, 0.42, 0.42))), turn = atan(s.y, s.x) * 30.0;
    float line = smoothstep(0.022, 0.008, abs(seam)) + smoothstep(0.02, 0.008, abs(abs(seam) - 0.075)) * step(0.0, sin(turn));
    float light = 0.25 + 0.75 * max(dot(s, normalize(vec3(-0.45, 0.35, 0.82))), 0.0);
    c = mix(c, vec3(1.0, 0.95, 0.86) * light * (1.0 - 0.62 * min(line, 1.0)) * 1.15, smoothstep(1.0, 0.96, r));
  }
  c += vec3(0.20, 0.19, 0.20) * exp(-max(r - 1.0, 0.0) * 1.6) * face * 0.22;
  gl_FragColor = vec4(c, 1.0);
}`;

const WATER_FRAGMENT = /* glsl */`
varying vec3 vWorld;
uniform sampler2D uMirror;
uniform mat4 uMirrorAt;
uniform float uTime, uClear;
uniform vec3 uSides[2];
${HAZE}
void main() {
  vec2 p = vWorld.xz;
  float d = distance(cameraPosition, vWorld);
  vec2 wave = vec2(sin(p.x * 1.9 + p.y * 0.7 + uTime * 1.1) + 0.6 * sin(p.x * 4.3 - p.y * 2.1 - uTime * 1.7),
                   sin(p.y * 2.7 - p.x * 0.9 + uTime * 1.3) + 0.6 * sin(p.y * 5.9 + p.x * 3.1 + uTime * 2.1));
  vec4 q = uMirrorAt * vec4(vWorld, 1.0);
  vec2 at = q.xy / q.w + wave * vec2(0.0022, 0.0060) * clamp(40.0 / d, 0.25, 1.6);
  vec3 seen = texture2D(uMirror, at).rgb * 0.6 + texture2D(uMirror, at + vec2(0.0, 0.006)).rgb * 0.25 + texture2D(uMirror, at - vec2(0.0, 0.009)).rgb * 0.15;
  float glance = 1.0 - clamp((cameraPosition.y - vWorld.y) / d, 0.0, 1.0);
  vec3 c = vec3(0.004, 0.009, 0.020) + min(seen, 6.0) * (0.34 + 0.50 * glance * glance) * uClear;
  c += mix(uSides[0], uSides[1], smoothstep(-6.0, 6.0, p.y)) * 0.012;
  gl_FragColor = vec4(haze(c, d), 1.0);
}`;

const STRIP_FRAGMENT = /* glsl */`
varying vec3 vWorld;
uniform vec3 uColour;
uniform float uUpTo;
${HAZE}
void main() {
  float lit = smoothstep(0.4, -0.4, vWorld.x - uUpTo);
  gl_FragColor = vec4(haze(uColour * (0.10 + 1.9 * lit), distance(cameraPosition, vWorld) * 0.6), 1.0);
}`;
const BRIDGE_FRAGMENT = /* glsl */`
varying vec3 vWorld;
${HAZE}
void main() {
  float bulb = smoothstep(0.30, 0.14, abs(mod(vWorld.z, 1.0) - 0.5)) * smoothstep(0.95, 1.05, vWorld.y);
  gl_FragColor = vec4(haze(vec3(0.012, 0.014, 0.024) + vec3(1.0, 0.80, 0.55) * bulb * 1.3, distance(cameraPosition, vWorld)), 1.0);
}`;

// Light with no body: pools on the ground, lamps on roofs and beams into the sky. SHAPE: 0 pool, 1 lamp, 2 beam.
const GLOW_VERTEX = /* glsl */`
attribute vec3 aAt, aHue;
attribute vec4 aLamp;                       // ball, size, height of the building, does it pulse
uniform float uTime;
varying vec2 vUv;
varying vec3 vHue;
varying float vFar;
${RISE}
void main() {
  float up = rise(aLamp.x);
  vUv = uv * 2.0 - 1.0;
  vHue = aHue * clamp(up, 0.0, 1.0) * (1.0 - aLamp.w * 0.35 * (0.5 + 0.5 * sin(uTime * 3.2 + aLamp.x)));
  vec4 at;
#if SHAPE == 0
  at = viewMatrix * vec4(aAt + vec3(position.x, 0.0, position.y) * aLamp.y, 1.0);
#elif SHAPE == 1
  at = viewMatrix * vec4(aAt + vec3(0.0, aLamp.z * up, 0.0), 1.0);
  at.xy += position.xy * aLamp.y;
#else
  vec3 foot = aAt + vec3(0.0, aLamp.z * up, 0.0), side = normalize(cross(vec3(0.0, 1.0, 0.0), cameraPosition - foot));
  at = viewMatrix * vec4(foot + side * position.x * (0.9 + 1.6 * uv.y) + vec3(0.0, uv.y * aLamp.y * clamp(up, 0.0, 1.0), 0.0), 1.0);
#endif
  vFar = -at.z;
  gl_Position = up <= 0.0 ? vec4(0.0, 0.0, 2.0, 1.0) : projectionMatrix * at;
}`;
const GLOW_FRAGMENT = /* glsl */`
varying vec2 vUv;
varying vec3 vHue;
varying float vFar;
void main() {
  float r = length(vUv), a;
#if SHAPE == 0
  a = pow(max(1.0 - r, 0.0), 2.2) * 0.32;
#elif SHAPE == 1
  a = pow(max(1.0 - r, 0.0), 3.0) * 1.1 + smoothstep(0.17, 0.09, r) * 3.0;
#else
  a = exp(-vUv.x * vUv.x * 7.0) * pow(max(0.5 - 0.5 * vUv.y, 0.0), 1.7) * 0.62;
#endif
  gl_FragColor = vec4(vHue * a * exp(-vFar * vFar * 0.000028), 1.0);
}`;

const RIBBON_VERTEX = /* glsl */`
attribute vec3 aAlong;
attribute vec3 aOdds;                       // side of the line, the first side's chance, balls bowled
varying vec3 vOdds;
uniform float uWidth;
void main() {
  vec3 across = normalize(cross(aAlong, cameraPosition - position));
  vOdds = aOdds;
  gl_Position = projectionMatrix * viewMatrix * vec4(position + across * aOdds.x * uWidth, 1.0);
}`;
const RIBBON_FRAGMENT = /* glsl */`
varying vec3 vOdds;
uniform vec3 uSides[2];
uniform float uUntil, uDim;
void main() {
  if (vOdds.z > uUntil) discard;
  float e = abs(vOdds.x), core = smoothstep(0.24, 0.10, e), glow = pow(1.0 - e, 2.5);
  vec3 hue = mix(uSides[1], uSides[0], smoothstep(0.30, 0.70, vOdds.y));
  float head = exp(-(uUntil - vOdds.z) * 0.35);
  gl_FragColor = vec4((mix(hue, vec3(1.0), 0.22) * core * 1.05 + hue * glow * 0.45) * uDim * (1.0 + head), 1.0);
}`;

const SIGN_VERTEX = /* glsl */`
attribute vec3 aAt;
attribute float aCell;
varying vec2 vUv;
varying float vX;
void main() {
  vUv = (vec2(mod(aCell, 5.0), 3.0 - floor(aCell / 5.0)) + uv) / vec2(5.0, 4.0);
  vX = aAt.x;
  gl_Position = projectionMatrix * viewMatrix * vec4(aAt + vec3(-position.y, 0.0, -position.x) * 1.9, 1.0);
}`;
const SIGN_FRAGMENT = /* glsl */`
varying vec2 vUv;
varying float vX;
uniform sampler2D uText;
void main() { gl_FragColor = vec4(vec3(0.80, 0.86, 1.0) * texture2D(uText, vUv).r * 0.55, 1.0); }`;

const FIRE_VERTEX = /* glsl */`
attribute vec3 aGo, aHue;
attribute float aStart;
uniform float uFire, uScale;
varying vec3 vHue;
void main() {
  float t = uFire - aStart, slow = (1.0 - exp(-1.9 * t)) / 1.9;
  vec4 at = viewMatrix * vec4(position + aGo * slow - vec3(0.0, 1.5 * t * t, 0.0), 1.0);
  vHue = aHue * smoothstep(2.4, 0.6, t) * (1.0 + 3.0 * exp(-t * 6.0));
  gl_Position = t <= 0.0 || t > 2.4 ? vec4(0.0, 0.0, 2.0, 1.0) : projectionMatrix * at;
  gl_PointSize = clamp(uScale * 0.55 / max(-at.z, 1.0), 1.5, 24.0);
}`;
const FIRE_FRAGMENT = /* glsl */`
varying vec3 vHue;
void main() { float r = length(gl_PointCoord - 0.5) * 2.0; gl_FragColor = vec4(vHue * pow(max(1.0 - r, 0.0), 1.5) * 2.2, 1.0); }`;

const SCREEN_VERTEX = /* glsl */`
varying vec2 vUv;
void main() { vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const BRIGHT_FRAGMENT = /* glsl */`
varying vec2 vUv;
uniform sampler2D uFrom;
uniform vec2 uStep;
void main() {
  vec3 c = vec3(0.0);
  for (int i = 0; i < 4; i++) {
    vec3 s = min(texture2D(uFrom, vUv + uStep * (vec2(float(i % 2), float(i / 2)) * 2.0 - 1.0)).rgb, vec3(8.0));
    c += s * smoothstep(0.45, 1.5, max(s.r, max(s.g, s.b)));
  }
  gl_FragColor = vec4(c * 0.25, 1.0);
}`;
const BLUR_FRAGMENT = /* glsl */`
varying vec2 vUv;
uniform sampler2D uFrom;
uniform vec2 uStep;
void main() {
  vec3 c = texture2D(uFrom, vUv).rgb * 0.2270;
  c += (texture2D(uFrom, vUv + uStep * 1.3846).rgb + texture2D(uFrom, vUv - uStep * 1.3846).rgb) * 0.3162;
  c += (texture2D(uFrom, vUv + uStep * 3.2308).rgb + texture2D(uFrom, vUv - uStep * 3.2308).rgb) * 0.0703;
  gl_FragColor = vec4(c, 1.0);
}`;
const FINISH_FRAGMENT = /* glsl */`
varying vec2 vUv;
uniform sampler2D uFrom, uNear, uWide;
${NOISE}
void main() {
  vec3 c = texture2D(uFrom, vUv).rgb + texture2D(uNear, vUv).rgb * 0.55 + texture2D(uWide, vUv).rgb * 0.75;
  vec2 v = vUv - 0.5;
  c *= 1.25 * (1.0 - 0.55 * dot(v, v));
  c = clamp(c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14), 0.0, 1.0);      // the ACES film curve
  c = pow(c, vec3(1.0 / 2.2)) + (hash(gl_FragCoord.xy) - 0.5) / 180.0;
  gl_FragColor = vec4(c, 1.0);
}`;
export const SHADERS = {BUILDING_VERTEX, BUILDING_FRAGMENT, GROUND_VERTEX, GROUND_FRAGMENT, SKY_FRAGMENT, WATER_FRAGMENT, STRIP_FRAGMENT, BRIDGE_FRAGMENT, GLOW_VERTEX, GLOW_FRAGMENT,
  RIBBON_VERTEX, RIBBON_FRAGMENT, SIGN_VERTEX, SIGN_FRAGMENT, FIRE_VERTEX, FIRE_FRAGMENT, SCREEN_VERTEX, BRIGHT_FRAGMENT, BLUR_FRAGMENT, FINISH_FRAGMENT};

const LOOKS = ['block', 'four', 'six', 'wicket'], TINTS = ['#ffb46a', '#25d9ff', '#ffb01f', '#ff2418'], WATER = -0.35, FOV = 38;
// Boxes stacked into a tower one unit wide and high: [bottom, top, width]
const TIERS = [[[0, 1, 1]], [[0, 0.86, 1], [0.86, 1, 0.7]], [[0, 0.62, 1], [0.62, 0.82, 0.74], [0.82, 0.92, 0.44], [0.92, 1, 0.12]], [[0, 0.93, 1], [0.93, 1, 0.1]]];

// Throws if the browser can't do WebGL 2. P is SkylinePlan. onChange is called when the view moves by hand.
export function createScene(T, P, canvas, {onChange, onLost} = {}) {
  // asked for here, because three.js writes an error to the console when there is none
  const context = canvas.getContext('webgl2', {alpha: false, antialias: false, powerPreference: 'high-performance'});
  if (!context) throw new Error('no WebGL 2');
  const {CITY} = P, renderer = new T.WebGLRenderer({canvas, context, antialias: false});
  renderer.autoClear = true;
  renderer.setClearColor(0x000000, 1);
  const deep = renderer.extensions.has('EXT_color_buffer_float') || renderer.extensions.has('EXT_color_buffer_half_float') ? T.HalfFloatType : T.UnsignedByteType;
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(FOV, 1, 0.5, 1400), under = new T.PerspectiveCamera(FOV, 1, 0.5, 1400);
  const controls = new T.OrbitControls(camera, canvas);
  Object.assign(controls, {enableDamping: true, dampingFactor: 0.08, minDistance: 9, maxDistance: 210, maxPolarAngle: 1.5, screenSpacePanning: false, zoomSpeed: 0.8, enableZoom: false});
  controls.addEventListener('change', () => onChange && onChange());
  canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); if (onLost) onLost(); });

  // ---------- numbers every material shares ----------
  const u = {uNow: {value: 0}, uSpread: {value: 1}, uFlash: {value: 0}, uPick: {value: -1}, uTime: {value: 0}, uHaze: {value: new T.Color(0.052, 0.031, 0.045)},
    uMoon: {value: new T.Vector3(-0.97, 0.150, -0.17).normalize()}, uSides: {value: [new T.Color(), new T.Color()]}, uMirror: {value: null}, uMirrorAt: {value: new T.Matrix4()}, uClear: {value: 1},
    uUntil: {value: 0}, uFire: {value: 0}, uScale: {value: 1}};
  const material = (vertexShader, fragmentShader, extra, options) => new T.ShaderMaterial({vertexShader, fragmentShader, uniforms: Object.assign({}, u, extra), ...options});
  const light = {transparent: true, depthWrite: false, blending: T.CustomBlending, blendEquation: T.AddEquation, blendSrc: T.OneFactor, blendDst: T.OneFactor};
  const add = (mesh, order) => { mesh.frustumCulled = false; mesh.renderOrder = order || 0; scene.add(mesh); return mesh; };

  // ---------- what every match has ----------
  const sky = add(new T.Mesh(new T.SphereGeometry(900, 32, 16), material(GROUND_VERTEX, SKY_FRAGMENT, null, {side: T.BackSide, depthWrite: false})), -2);
  const ground = material(GROUND_VERTEX, GROUND_FRAGMENT), wallOf = material(GROUND_VERTEX, STRIP_FRAGMENT, {uColour: {value: new T.Color(0.02, 0.02, 0.03)}, uUpTo: {value: 1e4}});
  for (const bank of [-1, 1]) {
    const top = add(new T.Mesh(new T.PlaneGeometry(1200, 1000), ground));
    top.rotation.x = -Math.PI / 2; top.position.z = bank * (CITY.river + 500);
    const wall = add(new T.Mesh(new T.PlaneGeometry(1000, -WATER), wallOf));
    wall.rotation.y = bank > 0 ? Math.PI : 0; wall.position.set(0, WATER / 2, bank * CITY.river);
  }
  const strips = [-1, 1].map((bank) => {
    const m = add(new T.Mesh(new T.BoxGeometry(P.END - P.START, 0.14, 0.14), material(GROUND_VERTEX, STRIP_FRAGMENT, {uColour: {value: new T.Color()}, uUpTo: {value: P.START}})));
    m.position.set(0, 0.07, bank * (CITY.river + 0.07));
    return m;
  });
  const bridge = material(GROUND_VERTEX, BRIDGE_FRAGMENT);
  for (const over of [6, 15]) {                                    // the end of the powerplay and the start of the last five
    const m = add(new T.Mesh(T.mergeGeometries([new T.BoxGeometry(0.9, 0.22, 2 * CITY.river + 1.2), new T.BoxGeometry(0.06, 0.5, 2 * CITY.river + 1.2).translate(0.42, 0.3, 0), new T.BoxGeometry(0.06, 0.5, 2 * CITY.river + 1.2).translate(-0.42, 0.3, 0)]), bridge));
    m.position.set(P.START + over * CITY.pitch, 0.62, 0);
  }
  const water = add(new T.Mesh(new T.PlaneGeometry(1000, 2 * CITY.river), material(GROUND_VERTEX, WATER_FRAGMENT)));
  water.rotation.x = -Math.PI / 2; water.position.y = WATER;
  signs();

  function instanced(source, count, attributes) {                  // many copies of a shape, told apart by `attributes`
    const g = new T.InstancedBufferGeometry();
    g.index = source.index; g.instanceCount = count;
    for (const k of ['position', 'uv', 'normal']) g.setAttribute(k, source.attributes[k]);
    for (const [k, [size, list]] of Object.entries(attributes)) g.setAttribute(k, new T.InstancedBufferAttribute(new Float32Array(list), size));
    return g;
  }
  function signs() {                                               // over numbers along both walks, to be read from the finish
    const c = document.createElement('canvas'), at = [], cell = [];
    c.width = 640; c.height = 512;
    const pen = c.getContext('2d');
    if (!pen) return;
    pen.fillStyle = '#000'; pen.fillRect(0, 0, 640, 512);
    pen.fillStyle = '#fff'; pen.font = '700 74px system-ui, sans-serif'; pen.textAlign = 'center'; pen.textBaseline = 'middle';
    for (let o = 0; o < 20; o++) {
      pen.fillText(String(o + 1), 64 + 128 * (o % 5), 66 + 128 * Math.floor(o / 5));
      for (const bank of [-1, 1]) { at.push(P.START + (o + 0.5) * CITY.pitch, 0.03, bank * (CITY.river + 1.2)); cell.push(o); }
    }
    const text = new T.CanvasTexture(c);
    text.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    add(new T.Mesh(instanced(new T.PlaneGeometry(1, 1), 40, {aAt: [3, at], aCell: [1, cell]}), material(SIGN_VERTEX, SIGN_FRAGMENT, {uText: {value: text}}, {...light, side: T.DoubleSide})), 1);
  }

  // ---------- one match ----------
  let plan = null, city = [], strands = [], fire = null, goal = null;
  const drop = (list) => list.splice(0).forEach((m) => { scene.remove(m); m.geometry.dispose(); m.material.dispose(); if (m.dispose) m.dispose(); });
  const towers = TIERS.map((tiers) => T.mergeGeometries(tiers.map(([low, high, wide]) => new T.BoxGeometry(wide, high - low, wide).translate(0, (low + high) / 2, 0))));
  function load(p) {
    drop(city); drop(strands);
    if (fire) { drop([fire]); fire = null; }
    plan = p;
    p.lights.forEach((hex, i) => { u.uSides.value[i].set(hex); strips[i].material.uniforms.uColour.value.set(hex); });
    LOOKS.forEach((look, k) => {
      const l = p.balls.filter((b) => b.look === look);
      if (!l.length) return;
      const g = towers[k].clone(), m = new T.InstancedMesh(g, material(BUILDING_VERTEX, BUILDING_FRAGMENT, {uTint: {value: new T.Color(TINTS[k])}}, {defines: {LOOK: k}}), l.length), place = new T.Matrix4();
      g.setAttribute('aBall', new T.InstancedBufferAttribute(new Float32Array(l.flatMap((b) => [b.n, (b.n * 0.61803) % 1])), 2));
      l.forEach((b, i) => m.setMatrixAt(i, place.makeScale(b.w, b.h, b.w).setPosition(b.x, 0, b.z)));
      city.push(add(m));
    });
    const lamps = (shape, l, at, lamp, strength, geometry) => {
      if (!l.length) return;
      const hue = l.flatMap((b) => new T.Color(TINTS[LOOKS.indexOf(b.look)]).multiplyScalar(strength(b)).toArray());
      city.push(add(new T.Mesh(instanced(geometry, l.length, {aAt: [3, l.flatMap(at)], aHue: [3, hue], aLamp: [4, l.flatMap(lamp)]}), material(GLOW_VERTEX, GLOW_FRAGMENT, null, {...light, defines: {SHAPE: shape}, side: T.DoubleSide})), 2));
    };
    const flat = () => new T.PlaneGeometry(1, 1);
    lamps(0, p.balls.filter((b) => b.runs || b.out), (b) => [b.x, 0.05, b.z], (b) => [b.n, b.look === 'block' ? 5 : 9, 0, 0], (b) => (b.look === 'block' ? 0.35 + 0.12 * b.runs : b.out ? 1.1 : 0.9), flat());
    lamps(1, p.balls.filter((b) => b.look === 'wicket' || b.look === 'six'), (b) => [b.x, 0, b.z], (b) => [b.n, b.out ? 4.6 : 2.6, b.h, b.out ? 1 : 0], (b) => (b.out ? 1.5 : 0.8), flat());
    lamps(2, p.balls.filter((b) => b.look === 'six'), (b) => [b.x, 0, b.z], (b) => [b.n, 34, b.h * 0.9, 0], () => 0.8, flat());
    u.uPick.value = -1;
  }
  // points: SkylinePlan.ribbon's two strands, each a list of {x, y, z, first, after}
  function setRibbon(points) {
    drop(strands);
    points.forEach((l, k) => {
      const at = [], along = [], odds = [], index = [], n = l.length;
      l.forEach((q, i) => {
        const a = l[Math.max(0, i - 1)], b = l[Math.min(n - 1, i + 1)], way = [b.x - a.x || 0.001, b.y - a.y, b.z - a.z];
        for (const side of [-1, 1]) { at.push(q.x, q.y, q.z); along.push(...way); odds.push(side, q.first, q.after); }
        if (i) index.push(2 * i - 2, 2 * i - 1, 2 * i, 2 * i, 2 * i - 1, 2 * i + 1);
      });
      const g = new T.BufferGeometry();
      g.setIndex(index);
      for (const [name, list] of [['position', at], ['aAlong', along], ['aOdds', odds]]) g.setAttribute(name, new T.Float32BufferAttribute(list, 3));
      strands.push(add(new T.Mesh(g, material(RIBBON_VERTEX, RIBBON_FRAGMENT, {uWidth: {value: k ? 1.15 : 0.8}, uDim: {value: k ? 1 : 0.5}}, {...light, side: T.DoubleSide})), 3));
    });
  }
  function setFire(on, winner) {                                   // over the winner's bank
    if (fire) { drop([fire]); fire = null; }
    if (!on) return;
    const at = [], go = [], hue = [], start = [], bank = winner ? 1 : -1;
    for (let k = 0; k < 9; k++) {
      const c = [P.END - 6 - 11 * ((k * 0.618) % 1) * 5, 25 + 11 * ((k * 0.37) % 1), bank * (9 + 12 * ((k * 0.71) % 1))], colour = k % 3 === 2 ? new T.Color('#ffd9a0') : u.uSides.value[winner].clone();
      for (let j = 0; j < 130; j++) {
        const y = 1 - 2 * (j + 0.5) / 130, r = Math.sqrt(1 - y * y), a = j * 2.39996, v = 13 + 3 * ((j * 0.618) % 1);
        at.push(...c); go.push(r * Math.cos(a) * v, y * v, r * Math.sin(a) * v); hue.push(...colour.toArray()); start.push(0.1 + k * 0.42);
      }
    }
    const g = new T.BufferGeometry();
    for (const [name, list, size] of [['position', at, 3], ['aGo', go, 3], ['aHue', hue, 3], ['aStart', start, 1]]) g.setAttribute(name, new T.Float32BufferAttribute(list, size));
    fire = add(new T.Points(g, material(FIRE_VERTEX, FIRE_FRAGMENT, null, light)), 4);
  }

  // ---------- the camera ----------
  // Moves towards a place at `speed` (a share of what is left, per second), or straight there when speed is 0.
  function aim(view, speed) {
    goal = {at: new T.Vector3(...view.at), look: new T.Vector3(...view.look), speed};
    if (!speed) { camera.position.copy(goal.at); controls.target.copy(goal.look); goal = null; controls.update(); }
  }
  const release = () => { goal = null; };                          // someone has taken hold of the view
  function move(dt) {                                              // true while the view is still changing
    if (goal) {
      const k = 1 - Math.exp(-goal.speed * dt);
      camera.position.lerp(goal.at, k); controls.target.lerp(goal.look, k);
      if (camera.position.distanceTo(goal.at) < 0.05 && controls.target.distanceTo(goal.look) < 0.05) goal = null;
      controls.enableDamping = false; controls.update(); controls.enableDamping = true;
      return true;
    }
    const t = controls.target, was = t.clone();
    t.set(Math.min(60, Math.max(-60, t.x)), Math.min(20, Math.max(0, t.y)), Math.min(26, Math.max(-26, t.z)));
    camera.position.add(t).sub(was);
    return controls.update();
  }
  const ball = new T.Spherical(), arm = new T.Vector3();
  function turn(left, up, nearer) {                                // for the keyboard
    goal = null;
    ball.setFromVector3(arm.copy(camera.position).sub(controls.target));
    ball.theta += left; ball.phi = Math.min(1.5, Math.max(0.05, ball.phi + up)); ball.radius = Math.min(210, Math.max(9, ball.radius * nearer));
    camera.position.copy(controls.target).add(arm.setFromSpherical(ball));
    controls.update();
  }

  // ---------- drawing ----------
  const screen = new T.Scene(), flatCamera = new T.Camera(), sheet = new T.BufferGeometry();
  sheet.setAttribute('position', new T.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  const pass = (fragmentShader, uniforms) => new T.ShaderMaterial({vertexShader: SCREEN_VERTEX, fragmentShader, uniforms, depthTest: false, depthWrite: false});
  const bright = pass(BRIGHT_FRAGMENT, {uFrom: {value: null}, uStep: {value: new T.Vector2()}}), blur = pass(BLUR_FRAGMENT, {uFrom: {value: null}, uStep: {value: new T.Vector2()}});
  const finish = pass(FINISH_FRAGMENT, {uFrom: {value: null}, uNear: {value: null}, uWide: {value: null}});
  const cover = new T.Mesh(sheet, finish);
  cover.frustumCulled = false; screen.add(cover);
  const target = (samples, depthBuffer) => new T.WebGLRenderTarget(4, 4, {type: deep, samples, depthBuffer, generateMipmaps: false});
  let main = target(4, true), mirror = target(0, true), level = 0, css = [1, 1];
  const near = [target(0, false), target(0, false)], wide = [target(0, false), target(0, false)];
  function sizes(w, h) {                                           // in real pixels
    const at = (t, by) => t.setSize(Math.max(2, Math.round(w / by)), Math.max(2, Math.round(h / by)));
    at(main, 1); at(mirror, 2); near.forEach((t) => at(t, 4)); wide.forEach((t) => at(t, 12));
    u.uScale.value = h;
  }
  function resize(w, h) {
    css = [w, h];
    const ratio = level ? 1 : Math.min(2, window.devicePixelRatio || 1), samples = level ? 0 : ratio > 1.4 ? 2 : 4;
    if (samples !== main.samples) { main.dispose(); main = target(samples, true); }
    renderer.setPixelRatio(ratio);
    renderer.setSize(w, h, false);
    sizes(w * ratio, h * ratio);
    camera.aspect = w / h; camera.updateProjectionMatrix();
  }
  function lighter() {                                             // for slow machines: fewer pixels first, then a plain river
    if (level >= 2) return false;
    level++;
    u.uClear.value = level === 2 ? 0 : 1;
    resize(...css);
    return true;
  }
  const show = (mat, to) => { cover.material = mat; renderer.setRenderTarget(to); renderer.render(screen, flatCamera); };
  const half = new T.Matrix4().set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1), over = (v) => { v.y = 2 * WATER - v.y; return v; };
  function reflect() {
    camera.updateMatrixWorld();
    over(under.position.copy(camera.position));
    under.up.set(0, 1, 0).applyQuaternion(camera.quaternion); under.up.y *= -1;
    under.lookAt(over(camera.getWorldDirection(arm).add(camera.position)));
    under.projectionMatrix.copy(camera.projectionMatrix); under.projectionMatrixInverse.copy(camera.projectionMatrixInverse);
    under.updateMatrixWorld();
    u.uMirrorAt.value.copy(half).multiply(under.projectionMatrix).multiply(under.matrixWorldInverse);
    water.visible = false; u.uMirror.value = null;
    renderer.setRenderTarget(mirror); renderer.render(scene, under);
    water.visible = true; u.uMirror.value = mirror.texture;
  }
  function soften(from, pair, w, h) {
    blur.uniforms.uFrom.value = from; blur.uniforms.uStep.value.set(1 / w, 0); show(blur, pair[1]);
    blur.uniforms.uFrom.value = pair[1].texture; blur.uniforms.uStep.value.set(0, 1 / h); show(blur, pair[0]);
  }
  function draw() {
    sky.position.copy(camera.position);
    if (level < 2) reflect();
    renderer.setRenderTarget(main); renderer.render(scene, camera);
    bright.uniforms.uFrom.value = main.texture; bright.uniforms.uStep.value.set(1 / main.width, 1 / main.height);
    show(bright, near[0]);
    soften(near[0].texture, near, near[0].width, near[0].height);
    soften(near[0].texture, wide, wide[0].width, wide[0].height);
    soften(wide[0].texture, wide, wide[0].width, wide[0].height);
    finish.uniforms.uFrom.value = main.texture; finish.uniforms.uNear.value = near[0].texture; finish.uniforms.uWide.value = wide[0].texture;
    show(finish, null);
  }
  // now: balls bowled. spread: how many balls a building takes to rise. until: how far the ribbon is drawn.
  function set({now, spread, flash, pick, until, time, fire: blaze}) {
    if (now != null) {
      u.uNow.value = now;
      const b = plan && plan.balls[Math.min(plan.balls.length, Math.ceil(now)) - 1];
      const upTo = (k) => (!b || b.inn < k ? P.START - 2 : b.inn > k || b.n === plan.balls.length - 1 || b.n === plan.turn - 1 ? P.START + plan.overs[k].length * CITY.pitch : b.x + 1);
      strips.forEach((s, k) => { s.material.uniforms.uUpTo.value = upTo(k); });
    }
    if (spread != null) u.uSpread.value = spread;
    if (flash != null) u.uFlash.value = flash;
    if (pick != null) u.uPick.value = pick;
    if (until != null) u.uUntil.value = until;
    if (time != null) u.uTime.value = time;
    if (blaze != null) u.uFire.value = blaze;
  }
  function pickAt(clientX, clientY, shown, slack) {
    const r = canvas.getBoundingClientRect(), v = new T.Vector3((clientX - r.left) / r.width * 2 - 1, 1 - (clientY - r.top) / r.height * 2, 0.5);
    camera.updateMatrixWorld();
    v.unproject(camera).sub(camera.position).normalize();
    return P.pick(plan, camera.position.toArray(), v.toArray(), shown, slack);
  }
  // The view as it stands, on a new canvas whose longer side is `long` pixels.
  function picture(long) {
    const by = long / Math.max(...css), w = Math.round(css[0] * by), h = Math.round(css[1] * by), out = document.createElement('canvas');
    out.width = w; out.height = h;
    renderer.setPixelRatio(1); renderer.setSize(w, h, false); sizes(w, h);
    draw();
    out.getContext('2d').drawImage(canvas, 0, 0, w, h);            // straight after drawing, while the picture is still there
    resize(...css); draw();
    return out;
  }
  return {load, setRibbon, setFire, aim, release, move, turn, set, draw, resize, lighter, pickAt, picture, controls, camera};
}
