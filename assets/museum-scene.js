// Draws The Long Room with three.js. assets/museum-build.js has already made and lit every room; this puts the rooms on the graphics card, draws the
// words, wallpapers, floors, reflections and sky, and decides which rooms can be seen. assets/museum.js loads it only when the browser has WebGL, and
// asks for a frame with draw(view) only when something has moved.

const COMMON = `
vec3 film(vec3 x) { x = max(x, 0.); return pow(clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.), vec3(1. / 2.2)); }
vec3 linear(vec3 c) { return pow(c, vec3(2.2)); }
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
vec4 seen(vec3 c) { return vec4(film(c) + (hash(gl_FragCoord.xy) - .5) / 255., 1.); }`;
const LAMPS = `uniform vec3 lampP[8]; uniform vec3 lampC[8]; uniform vec3 haze, skyC, groundC;
vec3 gleam(vec3 n, vec3 v, vec3 p, float g) {
  float e = mix(8., 90., g * g); vec3 s = vec3(0.);
  for (int i = 0; i < 8; i++) { vec3 l = lampP[i] - p; float d2 = dot(l, l); s += lampC[i] * pow(max(dot(n, normalize(normalize(l) + v)), 0.), e) / (1. + d2 * .06); }
  return s * (.25 + e * .03);
}
#ifdef BAKED
uniform sampler2D env; uniform float envTop; uniform vec3 envEye, boxLo, boxHi;
// What a mirror at p would show: the picture taken from the middle of the room, as if painted on its walls. g: 1 is sharp, 0 a blur.
vec3 around(vec3 r, vec3 p, float g) {
  vec3 q = r + vec3(1e-5), k = max((boxHi - p) / q, (boxLo - p) / q), d = normalize(p + r * max(.2, min(k.x, min(k.y, k.z))) - envEye);
  vec3 c = textureLod(env, vec2(atan(d.x, -d.z) / 6.2832 + .5, asin(clamp(d.y, -1., 1.)) / 3.14159 + .5), mix(5.5, .6, g)).rgb; return c * c * envTop;
}
#else
vec3 around(vec3 r, vec3 p, float g) { return mix(groundC, skyC * 1.7, smoothstep(-.35, .7, r.y)); }
#endif
vec3 air(vec3 c, float d) { return mix(haze, c, exp(-max(0., d - 6.) * .011)); }`;
const SOLID_VERT = `attribute vec3 tone; attribute vec3 shine; attribute vec2 spot; varying vec3 vN, vP, vC, vS; varying vec2 vU, vL;
void main() { vN = normal; vP = position; vC = tone; vS = shine; vU = uv; vL = spot; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }`;
// The light on a plain surface, from the picture baked in Blender
const LIT = `
#ifdef MAPPED
uniform sampler2D map; uniform float mapTop; vec3 lit(vec3 c, vec2 q) { vec3 l = texture2D(map, q).rgb; return c * l * l * mapTop; }
#else
vec3 lit(vec3 c, vec2 q) { return c; }
#endif
`;
const SOLID_FRAG = `${COMMON}${LAMPS}${LIT} varying vec3 vN, vP, vC, vS; varying vec2 vU, vL;
// Grain, veins and weave, by what a surface is made of (the list is in blender/museum_kit.py)
float grain(int made, vec3 p, vec3 n, float near) {
  float level = p.x + p.z; vec2 q = abs(n.y) > .7 ? p.xz : vec2(level, p.y);
  if (made == 1) { float w = noise(vec2(level * 34., p.y * 1.3)) * .6 + noise(vec2(level * 90., p.y * 4.)) * .4; return .78 + .44 * w; }
  if (made == 2) { vec2 o = abs(n.y) > .7 ? p.zx : vec2(level, p.y); float w = noise(vec2(o.x * 1.3, o.y * 34.)) * .6 + noise(vec2(o.x * 4., o.y * 90.)) * .4; return .78 + .44 * w; }
  if (made == 3) { float w = noise(q * 1.9 + 3. * noise(q * 2.7) + 7.), x = abs(w - .5); return 1.04 - .34 * smoothstep(.05, .0, x) - .12 * noise(q * 6.); }
  if (made == 4) return mix(1., .78 + .44 * hash(floor(p.xz * 260.) + floor(p.y * 260.)), near);
  if (made == 5) return .95 + .1 * noise(q * 3.1);
  if (made == 6) return .82 + .3 * noise(q * 11.) * .6 + .12 * noise(q * 47.);
  if (made == 7) return .86 + .28 * mix(.5, noise(q * 120.), near);
  return 1.;
}
void main() {
  vec3 n = normalize(vN), v = cameraPosition - vP; float d = length(v); v /= d; int made = int(vS.z * 255. / 16. + .5); vec3 base = lit(vC, vL);
  if (made > 0) base *= grain(made, vP, n, clamp(1.6 - d * .4, 0., 1.));
  float f = pow(1. - max(dot(n, v), 0.), 5.); vec3 hue = base / (max(base.r, max(base.g, base.b)) + .02), tint = mix(vec3(.05 + .5 * f), hue * (.75 + .25 * f), vS.y);
#ifdef BAKED
  // Where little light falls, little is reflected: the shade also hides what a mirror there would see
  float open = smoothstep(.0, .12, max(base.r, max(base.g, base.b))); vec3 c = base * (1. - .7 * vS.y) + (gleam(n, v, vP, vS.x) * .5 + around(reflect(-v, n), vP, vS.x)) * tint * vS.x * mix(.35, 1., open);
  if (made == 4) c += base * 1.5 * pow(1. - max(dot(n, v), 0.), 2.5);
#else
  vec3 c = base * (1. - .45 * vS.y) + (gleam(n, v, vP, vS.x) + around(reflect(-v, n), vP, vS.x)) * tint * vS.x;
#endif
  gl_FragColor = seen(air(c, d));
}`;
const GLOW_FRAG = `${COMMON} varying vec3 vN, vP, vC, vS; varying vec2 vU, vL; void main() { gl_FragColor = seen(vC); }`;
// Wallpapers, worked out in the shader. vU counts in lengths of two metres, along the wall and up from the panelling.
const WALL_FRAG = `${COMMON}${LAMPS}${LIT} varying vec3 vN, vP, vC, vS; varying vec2 vU, vL; uniform int paper; uniform vec3 trim;
float line(float d, float w) { float a = fwidth(d) * 1.2 + 1e-4; return 1. - smoothstep(w - a, w + a, abs(d)); }
void main() {
  vec3 v = cameraPosition - vP; float d = length(v), k = 0.; v /= d; vec3 tone = lit(vC, vL), c = tone, ink = vec3(1.18);
  if (paper == 1) {                                                          // damask
    vec2 q = vU * vec2(3., 2.2); q.x += .5 * mod(floor(q.y), 2.); vec2 p = fract(q) - .5; float r = length(p * vec2(1.35, 1.)), a = atan(p.x, p.y);
    k = smoothstep(.02, -.02, r - .2 - .09 * cos(a * 5.) - .05 * cos(a * 2.)) * (1. - smoothstep(.02, -.02, r - .1 - .03 * cos(a * 6.)) * .8);
    k += .8 * line(abs(p.x) - .5 + .32 * cos(p.y * 6.2832) * .5 + .1, .012); ink = vec3(1.5);
  } else if (paper == 2) { float x = fract(vU.x * 5.); k = step(.5, x) + line(x - .25, .02) * .7; ink = vec3(1.22, 1.2, 1.15); }
  else if (paper == 3) {                                                     // fans
    vec2 q = vU * vec2(2.5, 3.6); float best = 9.; for (int j = 1; j >= -1; j--) { float row = floor(q.y) + float(j), x = q.x + .5 * mod(row, 2.); vec2 p = vec2(fract(x) - .5, (q.y - row) * .5); float r = length(p); if (r < .52 && p.y >= 0.) best = r; }
    k = line(best - .5, .022) + .8 * line(best - .38, .012) + .6 * line(best - .26, .012) + .45 * line(best - .14, .012); ink = trim / max(tone, vec3(.004)) * .16 + 1.;
  } else if (paper == 4) {                                                   // one long wave of stripes
    float y = vU.y - 1.55 - .28 * sin(vU.x * .55); vec3 s = c; float w = .15;
    if (y > -w * 2. && y < w * 2.) { float i = floor(y / w); s = i < -1. ? vec3(.30, .05, .02) : i < 0. ? vec3(.95, .42, .06) : i < 1. ? vec3(.98, .72, .3) : vec3(.36, .12, .06); c = s * dot(tone, vec3(1.4)); }
  } else if (paper == 5) {                                                   // rows of seats, above the first few metres
    float h = vU.y * 2. - 3.6; if (h > 0.) { vec2 q = vec2(vU.x * 4., h * 2.1), i = floor(q), p = fract(q); float z = fract(sin(dot(i, vec2(12.99, 78.23))) * 43758.5); k = smoothstep(.0, .08, p.x - .12) * smoothstep(.0, .08, .88 - p.x) * smoothstep(.0, .1, p.y - .15) * smoothstep(0., .1, .8 - p.y) * clamp(1.6 - fwidth(q.x) * 1.6, 0., 1.); c = mix(c * .5, tone * mix(vec3(1.4, 1.6, 2.), vec3(3.4, 1.3, 1.5), step(.86, z)) * (.7 + .8 * z), k); k = 0.; }
  } else if (paper == 6) { vec2 q = vU * vec2(3.6, 8.); q.x += .5 * mod(floor(q.y), 2.); vec2 p = fract(q); k = 1. - smoothstep(.0, .05, min(p.x, 1. - p.x)) * smoothstep(0., .12, min(p.y, 1. - p.y)); ink = vec3(.5); }
  else if (paper == 7) { vec2 p = vec2(fract(vU.x), vU.y * 2. / 4.8); k = line(abs(p.x - .5) - .4, .008) * step(.07, p.y) * step(p.y, .93) + step(abs(p.x - .5), .4) * (line(p.y - .07, .003) + line(p.y - .93, .003)); ink = trim / max(tone, vec3(.004)) * .12 + 1.; }
  c *= mix(vec3(1.), ink, clamp(k, 0., 1.));
  float f = pow(1. - max(dot(normalize(vN), v), 0.), 5.); c += around(reflect(-v, normalize(vN)), vP, .2) * f * .12;
  gl_FragColor = seen(air(c, d));
}`;
const FLOOR_VERT = `varying vec3 vP; varying vec2 vL; uniform vec4 box; void main() { vP = position; vL = (position.xz - box.xy) / box.zw; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }`;
const FLOOR_FRAG = `${COMMON}${LAMPS} varying vec3 vP; varying vec2 vL; uniform sampler2D light, mirror; uniform mat4 through; uniform float polish, mirrored, front; uniform vec3 a, b, trim; uniform vec4 disc, lightAt; uniform float lightTop; uniform int kind;
float edge(float d) { float w = fwidth(d) + 1e-4; return smoothstep(-w, w, d); }
void main() {
  if (disc.w > 0. && length(vP.xz - disc.xy) > disc.z) discard;
  vec2 p = vec2(vP.x, front - vP.z); vec3 c = a; float wet = polish, far = length(cameraPosition - vP), fine = clamp(1.4 - far * .05, 0., 1.);
  if (kind == 0) {                                                           // herringbone
    vec2 q = p * 5.; float n = 5.; vec2 i = floor(q); float m = mod(i.x - i.y, 2. * n), s; vec2 id, r;
    if (m < n) { id = vec2(i.x - m, i.y); r = vec2((q.x - id.x) / n, fract(q.y)); s = 0.; } else { id = vec2(i.x, i.y - (2. * n - 1. - m)); r = vec2((q.y - id.y) / n, fract(q.x)); s = 7.; }
    float h = hash(id + s); c = mix(a, b, h) * (.86 + .28 * noise(vec2(r.x * 3. + h * 9., r.y * 14. + h * 30.))); float g = min(min(r.x, 1. - r.x) * n, min(r.y, 1. - r.y)); c *= mix(1., .5 + .5 * smoothstep(.0, .07, g), fine);
  } else if (kind == 1 || kind == 7) {                                       // tiles
    vec2 q = p / 1.; if (kind == 7) { vec2 o = vP.xz - disc.xy; float r = length(o), ring = floor(r / 1.24), an = atan(o.x, o.y) / 6.2832 * (12. + 12. * floor(ring / 2.)); q = vec2(an, r / 1.24); }
    vec2 w = fwidth(q) + 1e-4, t = abs(fract(q * .5) - .5), s = smoothstep(vec2(.25) - w * .5, vec2(.25) + w * .5, t); float k = s.x + s.y - 2. * s.x * s.y; c = mix(a, b, k); float v = noise(p * 1.7 + 3. * noise(p * 3.)); c *= .9 + .16 * smoothstep(.42, .5, v) * (1. - smoothstep(.5, .58, v)) + .08 * v;
  } else if (kind == 2) {                                                    // black and cream chevrons with a gold line
    vec2 q = vec2(p.x, p.y); float z = q.y + abs(fract(q.x / 4. + .5) - .5) * 4., k = fract(z / 1.6), w = fwidth(z / 1.6) + 1e-4; float s = smoothstep(.0, w, k) - smoothstep(.34, .34 + w, k); c = mix(a, b, s); c = mix(c, trim, smoothstep(.4, .4 + w, k) - smoothstep(.44, .44 + w, k)); c *= .92 + .14 * noise(p * 2.3);
  } else if (kind == 3) {                                                    // terrazzo
    vec2 q = p * 9.; float k = 0.; vec3 chip = a; for (int j = 0; j < 2; j++) { vec2 i = floor(q), f = fract(q); float h = hash(i + float(j) * 31.); vec2 o = vec2(hash(i + 5.), hash(i + 9.)) * .5 + .25; float s = smoothstep(.02, -.02, length((f - o) * vec2(1. + h, 1.5 - h * .6)) - .13 - .16 * h); chip = mix(chip, h < .4 ? b : h < .7 ? vec3(.62, .3, .16) : vec3(.16, .2, .2), s * fine); q = q * 1.7 + 3.1; } c = chip; vec2 g = abs(fract(p / 2.) - .5); c *= 1. - .35 * edge(max(g.x, g.y) - .495);
  } else if (kind == 4) {                                                    // carpet
    vec2 q = p / 1.6; vec2 f = abs(fract(q) - .5); float r = length(fract(q) - .5), r2 = length(f - .5); float s = edge(.36 - r) - edge(.26 - r) + edge(.14 - r) + edge(.36 - r2) - edge(.26 - r2) + edge(.14 - r2); c = mix(a, b, clamp(s, 0., 1.)); c *= .82 + .3 * mix(.5, hash(floor(p * 90.)), fine);
  } else if (kind == 5) { float n = noise(p * .7) * .6 + noise(p * 3.) * .4; c = mix(a, b, n); vec2 g = abs(fract(p / 4.) - .5); c *= 1. - .3 * edge(max(g.x, g.y) - .498); wet *= .7 + .5 * noise(p * .45); }
  else if (kind == 6 || kind == 9) {                                         // mown grass, with a pitch down the middle of the room
    float s = edge(fract(p.y / 4.) - .5); c = mix(a, b, s); c *= .78 + .4 * mix(.5, noise(p * vec2(60., 38.)), fine) + .14 * noise(p * 5.);
    if (kind == 6) { float in1 = edge(1.52 - abs(p.x)) * edge(12. - abs(p.y - 14.)); vec3 clay = vec3(.42, .33, .2) * (.85 + .25 * noise(p * vec2(9., 2.)) + .12 * noise(p * 40.)); c = mix(c, clay, in1 * .92); float w = edge(.03 - abs(abs(p.y - 14.) - 8.84)) * edge(1.83 - abs(p.x)) + edge(.03 - abs(abs(p.y - 14.) - 10.06)) * edge(1.32 - abs(p.x)); c = mix(c, vec3(.8), clamp(w, 0., 1.) * .85); }
  } else { vec2 q = p * vec2(2., 4.); q.x += .5 * mod(floor(q.y), 2.); vec2 f = fract(q); c = mix(a, b, hash(floor(q))) * (.5 + .5 * smoothstep(0., .08, min(min(f.x, 1. - f.x), min(f.y, 1. - f.y)))); }
  vec3 l = texture2D(light, lightAt.xy + vL * lightAt.zw).rgb; l = l * l * lightTop; c *= l;
  vec3 v = normalize(cameraPosition - vP), n = vec3(0., 1., 0.); float f = .05 + .95 * pow(1. - max(v.y, 0.), 4.);
  if (kind != 6 && kind != 9 && kind != 4) { n = normalize(n + .012 * vec3(noise(p * 6.) - .5, 0., noise(p * 6. + 40.) - .5)); }
  vec3 shown;
  if (mirrored > .5 && wet > .2) {
    vec4 s = through * vec4(vP + vec3(n.x, 0., n.z) * min(far, 12.) * .5, 1.); vec2 u = s.xy / s.w * .5 + .5; float o = .0016 + .0034 * (1. - wet);
    vec3 m = texture2D(mirror, u).rgb * .3 + (texture2D(mirror, u + vec2(0., o * 1.5)).rgb + texture2D(mirror, u - vec2(0., o * 1.5)).rgb + texture2D(mirror, u + vec2(o, 0.)).rgb + texture2D(mirror, u - vec2(o, 0.)).rgb) * .175;
    shown = film(air(c, far)); shown = mix(shown, max(shown * .35, m), clamp(f * 1.15, 0., .82) * wet);
  } else shown = film(air(c + (gleam(n, v, vP, .35 + .5 * wet) * f + around(reflect(-v, n), vP, wet) * f * .35) * wet, far));
  gl_FragColor = vec4(shown + (hash(gl_FragCoord.xy) - .5) / 255., 1.);
}`;
const WORDS_VERT = `attribute vec3 lit; varying vec2 vU; varying vec3 vP, vL; void main() { vU = uv; vP = position; vL = lit; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }`;
const WORDS_FRAG = `${COMMON} uniform sampler2D page; uniform vec3 haze; varying vec2 vU; varying vec3 vP, vL; void main() { vec4 t = texture2D(page, vU); if (t.a < .02) discard; vec3 c = linear(t.rgb / max(t.a, .001)) * vL; float d = length(cameraPosition - vP); gl_FragColor = vec4(film(mix(haze, c, exp(-max(0., d - 6.) * .011))), t.a); }`;
const HALO_VERT = `attribute vec3 tone; attribute vec3 corner; varying vec2 q; varying vec3 vC; void main() { vec4 m = viewMatrix * vec4(position, 1.); m.xyz += normalize(-m.xyz) * min(.35, corner.z * .3); m.xy += corner.xy * corner.z; q = corner.xy * 2.; vC = tone; gl_Position = projectionMatrix * m; }`;
const HALO_FRAG = `varying vec2 q; varying vec3 vC; void main() { float r = 1. - min(1., length(q)); gl_FragColor = vec4(vC * (r * r * r * .5 + pow(r, 12.) * .5), 1.); }`;
const SHAFT_FRAG = `varying vec2 q; varying vec3 vC; void main() { float s = 1. - abs(q.x); gl_FragColor = vec4(vC * s * s * (1. - q.y) * smoothstep(0., .06, q.y), 1.); }`;
const GLASS_FRAG = `varying vec3 vN, vP, vC, vS; varying vec2 vU, vL; void main() { vec3 v = normalize(cameraPosition - vP); float f = pow(1. - abs(dot(normalize(vN), v)), 2.5); gl_FragColor = vec4(vec3(.75, .88, 1.) * (.018 + .34 * f), 1.); }`;
const SKY_VERT = `varying vec3 d; void main() { d = position; vec4 p = projectionMatrix * viewMatrix * vec4(position * 200. + cameraPosition, 1.); gl_Position = p.xyww; }`;
const SKY_FRAG = `varying vec3 d; uniform float dusk; void main() { float h = normalize(d).y; vec3 n = mix(vec3(.035, .055, .125), vec3(.008, .012, .035), smoothstep(-.05, .7, h)), e = mix(vec3(.86, .43, .25), vec3(.3, .22, .42), smoothstep(-.02, .2, h)); e = mix(e, vec3(.05, .07, .2), smoothstep(.12, .75, h)); gl_FragColor = vec4(mix(n, e, dusk), 1.); }`;
const STAR_VERT = `attribute float big; uniform float px; varying float a; void main() { vec4 p = projectionMatrix * viewMatrix * vec4(position * 190. + cameraPosition, 1.); gl_Position = p.xyww; gl_PointSize = px * (1. + 3.4 * big); a = (.25 + .75 * big) * smoothstep(-.02, .16, position.y); }`;
const STAR_FRAG = `varying float a; uniform float dusk; void main() { float r = length(gl_PointCoord - .5) * 2.; gl_FragColor = vec4(vec3(1., .93, .8) * a * (1. - .75 * dusk) * (1. - smoothstep(.1, 1., r)), 1.); }`;
const RING_FRAG = `varying vec2 vU; uniform vec3 tint; void main() { float r = length(vU - .5) * 2.; gl_FragColor = vec4(tint * (smoothstep(.62, .8, r) * (1. - smoothstep(.86, 1., r)) + .16 * (1. - smoothstep(.2, 1., r))), 1.); }`;
const PAPERS = {damask: 1, stripe: 2, fan: 3, swoop: 4, seats: 5, brick: 6, hall: 7}, FLOORS = {herring: 0, check: 1, deco: 2, terrazzo: 3, carpet: 4, concrete: 5, grass: 6, hall: 7, brick: 8, lawn: 9};
// Sides on the floor's map, told apart on every floor; not official colours
const SIDE = {Australia: '#e8b01e', England: '#4d8fd6', India: '#2f63c9', 'West Indies': '#9b2f4f', 'South Africa': '#2e8b57', 'New Zealand': '#5c5f66', Pakistan: '#1f7a4d', 'Sri Lanka': '#3b4fa8', Zimbabwe: '#c8452e', Bangladesh: '#3f8f3a', Ireland: '#4bb58a', Afghanistan: '#3a9bc9', 'ICC World XI': '#8a7fb8'};
const SERIF = 'Georgia, "Times New Roman", serif', SANS = '"Segoe UI", system-ui, sans-serif';

export function createScene({THREE, core, maker, canvas, plan, walls, phone = false, fetchRoom = null, renderer, paper = (w, h) => Object.assign(document.createElement('canvas'), {width: w, height: h})}) {
  const gl = renderer || new THREE.WebGLRenderer({canvas, antialias: true, powerPreference: 'high-performance'});
  const world = new THREE.Scene(), lens = new THREE.PerspectiveCamera(56, 1, 0.08, 420), under = new THREE.PerspectiveCamera(56, 1, 0.08, 420), V = (a) => new THREE.Vector3(...a);
  gl.setClearColor(0x000000, 1); gl.autoClear = true;
  let size = [2, 2, 1], polish = true, frames = 0, shift = 0;
  const target = new THREE.WebGLRenderTarget(4, 4, {samples: 0}); target.texture.generateMipmaps = false;
  const mirror = {value: target.texture}, through = {value: new THREE.Matrix4()}, mirrored = {value: 1}, glow = {blending: THREE.AdditiveBlending, transparent: true, depthWrite: false};
  const look = (vertexShader, fragmentShader, uniforms, more) => new THREE.ShaderMaterial({vertexShader, fragmentShader, uniforms, ...more});
  const mesh = (g, m, order = 0) => { const o = new THREE.Mesh(g, m); o.matrixAutoUpdate = false; o.renderOrder = order; return o; };
  const F = (a, n) => new THREE.BufferAttribute(a instanceof Float32Array ? a : new Float32Array(a), n);

  // ---------- one space on the card ----------
  const rooms = plan.spaces.map(() => null);
  const career = walls.rooms.flatMap((r) => r.players);
  function geometry(b) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', F(b.position, 3)).setAttribute('normal', new THREE.BufferAttribute(b.normal, 3, true)).setAttribute('tone', F(b.color, 3)).setAttribute('shine', new THREE.BufferAttribute(b.shine, 3, true)).setIndex(new THREE.BufferAttribute(b.index, 1));
    if (b.uv) g.setAttribute('uv', F(b.uv, 2)); if (b.spot) g.setAttribute('spot', F(b.spot, 2));
    g.computeBoundingSphere();
    return g;
  }
  const marks = {}, files = plan.spaces.map((s) => (fetchRoom && fetchRoom(s.id, true) ? undefined : null)), waits = [];   // undefined: still to come; null: this room is worked out here
  // Fetches the files of a room modelled in Blender. If they don't come, the room is worked out here instead.
  function load(i) {
    if (files[i] !== undefined) return Promise.resolve();
    return waits[i] || (waits[i] = fetchRoom(plan.spaces[i].id).then((f) => { files[i] = f; }, (e) => { console.warn(e.message); files[i] = null; }));
  }
  function picture(img, soft) { const t = new THREE.Texture(img); t.minFilter = soft ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = !!soft; t.wrapS = soft ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping; t.needsUpdate = true; return t; }
  function raise(i) {
    if (rooms[i] || files[i] === undefined) return rooms[i];
    const s = plan.spaces[i], w = s.kind === 'room' ? walls.rooms[s.n] : null, lists = w && {stars: core.starsOf(s, w.players), studs: core.studsOf(s, w.tests), kinds: w.tests.map((t) => t[3])}, m = plan.museum.meta;
    if (w) marks[s.id] = {star: lists.stars, stud: lists.studs};
    const file = files[i], made = file && maker.unpack(file.data, file.shared, s.z0), b = maker.build(core, s, lists, {next: plan.spaces[i + 1] && plan.spaces[i + 1].title, since: plan.museum.rooms[0].start, seal: {tests: m.tests, players: m.players}}, made), T = b.look, group = new THREE.Group();
    const lampP = Array.from({length: 8}, () => new THREE.Vector3(0, -50, 0)), lampC = Array.from({length: 8}, () => new THREE.Vector3()), base = {lampP: {value: lampP}, lampC: {value: lampC}, haze: {value: V(b.haze || [0.01, 0.01, 0.012])}, skyC: {value: V(b.sky)}, groundC: {value: V(b.ground)}};
    const defines = {}, papered = {paper: {value: PAPERS[s.kind === 'dark' ? 'brick' : s.kind === 'hall' ? 'hall' : made && T.pattern === 'seats' ? 'plain' : T.pattern] || 0}, trim: {value: V(maker.ink(T.metal || '#c89b45'))}}; let baked = null;
    if (made) {
      const [x0, x1, y0, y1, z0, z1] = b.box; defines.BAKED = 1; baked = picture(file.light); Object.assign(base, {env: {value: picture(file.env, true)}, envTop: {value: made.env}, envEye: {value: V(made.eye)}, boxLo: {value: V([x0, y0, z1])}, boxHi: {value: V([x1, y1, z0])}});
      const more = {map: {value: baked}, mapTop: {value: made.map}}, both = {defines: {BAKED: 1, MAPPED: 1}};
      group.add(mesh(geometry(made.solid), look(SOLID_VERT, SOLID_FRAG, base, {defines})));
      for (const f of made.flats) if (f.role !== 'floor') group.add(mesh(geometry(f), f.role === 'wall' ? look(SOLID_VERT, WALL_FRAG, {...base, ...more, ...papered}, both) : look(SOLID_VERT, SOLID_FRAG, {...base, ...more}, both)));
      if (made.glow) group.add(mesh(geometry(made.glow), look(SOLID_VERT, GLOW_FRAG, {})));
      if (made.glass) group.add(mesh(geometry(made.glass), look(SOLID_VERT, GLASS_FRAG, {}, {...glow, side: THREE.DoubleSide}), 5));
    }
    group.add(mesh(geometry(b.solid), look(SOLID_VERT, SOLID_FRAG, base, {defines})));
    if (b.wall.index.length) group.add(mesh(geometry(b.wall), look(SOLID_VERT, WALL_FRAG, {...base, ...papered}, {defines})));
    if (b.glass.index.length) group.add(mesh(geometry(b.glass), look(SOLID_VERT, GLASS_FRAG, {}, {...glow, side: THREE.DoubleSide}), 5));
    // Floor
    const [x0, x1, , , z0, z1] = b.box, tex = baked || new THREE.DataTexture(b.light.data, b.light.w, b.light.h); if (!baked) { tex.minFilter = tex.magFilter = THREE.LinearFilter; tex.needsUpdate = true; }
    const lightAt = made ? made.flats.find((f) => f.role === 'floor').rect : [0, 0, 1, 1];
    const tone = s.kind === 'room' ? [T.a, T.b, T.metal, T.shine, T.floor] : s.kind === 'hall' ? ['#d9d3c6', '#3c4866', '#e6b85a', 0.95, 'hall'] : s.kind === 'dark' ? ['#2e2c2a', '#232120', '#555555', 0.3, 'brick'] : ['#3c5f36', '#33522f', '#555555', 0, 'lawn'];
    const ground = mesh(new THREE.BufferGeometry().setAttribute('position', F([x0, 0, z0, x1, 0, z0, x1, 0, z1, x0, 0, z1], 3)).setIndex([0, 1, 2, 0, 2, 3]), look(FLOOR_VERT, FLOOR_FRAG, {...base, light: {value: tex}, lightAt: {value: new THREE.Vector4(...lightAt)}, lightTop: {value: made ? made.map : 4}, mirror, through, mirrored, polish: {value: tone[3]}, front: {value: s.z0}, box: {value: new THREE.Vector4(x0, z0, x1 - x0, z1 - z0)}, a: {value: V(maker.ink(tone[0]))}, b: {value: V(maker.ink(tone[1]))}, trim: {value: V(maker.ink(tone[2]))}, disc: {value: new THREE.Vector4(b.disc ? b.disc.x : 0, b.disc ? b.disc.z : 0, b.disc ? b.disc.r : 0, b.disc ? 1 : 0)}, kind: {value: FLOORS[tone[4]]}}, {defines}));
    ground.geometry.computeBoundingSphere(); group.add(ground);
    // Words
    for (const page of write(b.texts)) group.add(page);
    // Light in the air
    if (b.halos.length) group.add(flares(b.halos));
    if (b.shafts.length) group.add(beams(b.shafts));
    group.visible = false; world.add(group);
    return (rooms[i] = {group, ground, b, lampP, lampC, tone});
  }
  function flares(list) {
    const p = [], c = [], q = [], idx = [];
    list.forEach((h, i) => { for (const [x, y] of [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]]) { p.push(...h.p); c.push(...h.c); q.push(x, y, h.size); } idx.push(4 * i, 4 * i + 1, 4 * i + 2, 4 * i, 4 * i + 2, 4 * i + 3); });
    const g = new THREE.BufferGeometry().setAttribute('position', F(p, 3)).setAttribute('tone', F(c, 3)).setAttribute('corner', F(q, 3)).setIndex(idx), m = mesh(g, look(HALO_VERT, HALO_FRAG, {}, glow), 7); m.frustumCulled = false; return m;
  }
  function beams(list) {
    const p = [], c = [], q = [], idx = [];
    for (const s of list) for (const d of [[1, 0, 0], [0, 0, 1]]) { const i = p.length / 3; for (const [e, t] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) { const o = t ? s.to : s.p; p.push(o[0] + e * d[0] * s.w * (1 + 0.5 * t) / 2, o[1], o[2] + e * d[2] * s.w * (1 + 0.5 * t) / 2); c.push(...s.c); q.push(e, t); } idx.push(i, i + 1, i + 2, i, i + 2, i + 3); }
    const g = new THREE.BufferGeometry().setAttribute('position', F(p, 3)).setAttribute('tone', F(c, 3)).setAttribute('uv', F(q, 2)).setIndex(idx);
    return mesh(g, look('attribute vec3 tone; varying vec2 q; varying vec3 vC; void main() { q = uv; vC = tone; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }', SHAFT_FRAG, {}, {...glow, side: THREE.DoubleSide}), 6);
  }

  // ---------- words ----------
  // Every piece of writing in a space goes on one or two canvases, packed on shelves; big round pictures get a canvas of their own.
  function write(texts) {
    const big = texts.filter((t) => t.style === 'chords' || t.style === 'seal'), rest = texts.filter((t) => !big.includes(t)), out = [], W = 1024;
    const scale = {big: 128, dimbig: 150, board: 176, ticket: 420, year: 170, dim: 170, sign: 180, column: 220, name: 91, since: 120, digit: 200};
    const boxes = rest.map((t) => { const k = scale[t.style]; return {t, w: Math.min(W - 4, Math.ceil(Math.hypot(...t.u) * k)), h: Math.ceil(Math.hypot(...t.v) * k)}; }).sort((a, b) => b.h - a.h);
    let x = 2, y = 2, shelf = 0; const seen = new Map();
    for (const b of boxes) { const key = `${b.t.style}|${b.t.id}`; if (seen.has(key)) { Object.assign(b, {x: seen.get(key).x, y: seen.get(key).y, again: true}); continue; } if (x + b.w + 2 > W) { x = 2; y += shelf + 4; shelf = 0; } Object.assign(b, {x, y}); seen.set(key, b); x += b.w + 4; shelf = Math.max(shelf, b.h); }
    const H = Math.pow(2, Math.ceil(Math.log2(Math.max(64, y + shelf + 2))));
    if (boxes.length) { const c = paper(W, H), d = c.getContext('2d'); for (const b of boxes) if (!b.again) { d.save(); d.translate(b.x, b.y); d.beginPath(); d.rect(0, 0, b.w, b.h); d.clip(); PEN[b.t.style](d, b.w, b.h, b.t.words, b.t.look, b.t); d.restore(); } out.push(sheet(boxes.map((b) => ({t: b.t, uv: [b.x / W, b.y / H, b.w / W, b.h / H]})), c)); }
    for (const t of big) { const n = phone ? 768 : 1024, c = paper(n, n), d = c.getContext('2d'); d.scale(n / 1024, n / 1024); PEN[t.style](d, 1024, 1024, t.words, t.look, t); out.push(sheet([{t, uv: [0, 0, 1, 1]}], c)); }
    return out;
  }
  function sheet(list, c) {
    const p = [], q = [], l = [], idx = [], tex = new THREE.CanvasTexture(c); tex.anisotropy = 8; tex.premultiplyAlpha = true;
    list.forEach(({t, uv}, i) => { const own = t.style === 'board' || t.style === 'dim' || t.style === 'dimbig', k = t.lit.map((x) => (own ? 1 : Math.max(0.34, Math.min(1.5, x)))); for (const [a, b] of [[0, 0], [1, 0], [1, 1], [0, 1]]) { p.push(...[0, 1, 2].map((j) => t.p[j] + a * t.u[j] + b * t.v[j])); q.push(uv[0] + a * uv[2], 1 - uv[1] - (1 - b) * uv[3]); l.push(...k); } idx.push(4 * i, 4 * i + 1, 4 * i + 2, 4 * i, 4 * i + 2, 4 * i + 3); });
    const g = new THREE.BufferGeometry().setAttribute('position', F(p, 3)).setAttribute('uv', F(q, 2)).setAttribute('lit', F(l, 3)).setIndex(idx);
    return mesh(g, look(WORDS_VERT, WORDS_FRAG, {page: {value: tex}, haze: {value: V((list[0].t.look.haze) || [0, 0, 0])}}, {transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, premultipliedAlpha: false}), 2);
  }
  const fit = (d, words, w, px, font) => { d.font = font(px); const m = d.measureText(words).width; if (m > w) d.font = font(px * w / m); };
  const lines = (d, words, w) => { const out = ['']; for (const x of words.split(' ')) { const t = `${out[out.length - 1]} ${x}`.trim(); if (out[out.length - 1] && d.measureText(t).width > w) out.push(x); else out[out.length - 1] = t; } return out; };
  const serif = (px) => `600 ${px}px ${SERIF}`, sans = (px) => `600 ${px}px ${SANS}`;
  const centre = (d, words, w, h, px, font, colour, more = 0) => { d.fillStyle = colour; d.textAlign = 'center'; d.textBaseline = 'middle'; fit(d, words, w * 0.94, px, font); d.fillText(words, w / 2, h / 2 + px * 0.06 + more); };
  // Lamps that spell a line of words: each dot of a small drawing becomes a bulb
  function bulbs(d, x, y, w, h, words, rows, on, off, font) {
    const cols = Math.round(rows * w / h), c = paper(cols, rows), e = c.getContext('2d'); e.fillStyle = '#fff'; e.textAlign = 'center'; e.textBaseline = 'middle'; fit(e, words, cols - 2, rows * 1.18, font); e.fillText(words, cols / 2, rows * 0.56);
    const px = e.getImageData(0, 0, cols, rows).data, s = w / cols; for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) { const lit = px[4 * (j * cols + i) + 3] > 110; if (!lit && !off) continue; d.fillStyle = lit ? on : off; d.beginPath(); d.arc(x + (i + 0.5) * s, y + (j + 0.5) * s, s * (lit ? 0.44 : 0.3), 0, 7); d.fill(); }
  }
  const PEN = {
    big: (d, w, h, words, T) => { d.globalAlpha = 0.92; centre(d, words, w, h, h * 0.86, serif, T.name === 'floodlit' ? '#f4f6f2' : T.name === 'gallery' ? '#5b6570' : T.name === 'midcentury' ? '#8a5a2c' : T.name === 'skylight' ? '#3a1417' : T.metal); d.globalAlpha = 1; },
    dimbig: (d, w, h, words) => centre(d, words, w, h, h * 0.8, serif, '#8d8678'),
    year: (d, w, h, words, T) => centre(d, words, w, h, h * 0.8, serif, T.name === 'skylight' ? '#7b3b3b' : T.name === 'midcentury' ? '#4a2c14' : T.name === 'gallery' ? '#5a6a7a' : T.text),
    dim: (d, w, h, words) => centre(d, words, w, h, h * 0.8, serif, '#a39a88'),
    digit: (d, w, h, words, T) => centre(d, words, w, h, h * 0.9, sans, T.text),
    sign: (d, w, h, words, T) => { d.fillStyle = T.back; d.fillRect(0, 0, w, h); centre(d, `${words}  →`, w, h, h * 0.72, serif, T.text); },
    name: (d, w, h, words) => { d.letterSpacing = '14px'; centre(d, words, w, h, h * 0.78, serif, '#5a4326'); d.letterSpacing = '0px'; },
    since: (d, w, h, words) => centre(d, String(words), w, h, h * 0.8, serif, '#6a5230'),
    ticket: (d, w, h, e, T) => { d.fillStyle = T.back; d.fillRect(0, 0, w, h); d.strokeStyle = T.metal; d.lineWidth = 3; d.strokeRect(6, 6, w - 12, h - 12); d.fillStyle = T.text; d.textAlign = 'center'; d.textBaseline = 'middle'; d.font = serif(h * 0.24); let l = lines(d, e.title, w * 0.86); if (l.length > 2) { d.font = serif(h * 0.19); l = lines(d, e.title, w * 0.88); } l.slice(0, 3).forEach((x, i) => d.fillText(x, w / 2, h * 0.5 + (i - (Math.min(3, l.length) - 1) / 2) * h * 0.27)); },
    column: (d, w, h, v, T) => { d.fillStyle = '#0d1322'; d.fillRect(0, 0, w, h); d.strokeStyle = '#e6b85a'; d.lineWidth = 3; d.strokeRect(5, 5, w - 10, h - 10); d.textAlign = 'center'; d.textBaseline = 'middle'; d.fillStyle = '#c9d3ea'; fit(d, v.what, w * 0.86, h * 0.15, sans); d.fillText(v.what, w / 2, h * 0.17); d.fillStyle = T.text; fit(d, v.value, w * 0.86, h * 0.42, serif); d.fillText(v.value, w / 2, h * 0.48); d.fillStyle = '#ffffff'; fit(d, `${v.who}, ${v.year}`, w * 0.88, h * 0.15, sans); d.fillText(`${v.who}, ${v.year}`, w / 2, h * 0.82); },
    board(d, w, h, v, T) {                                                         // the scoreboard, in the manner of the room
      const led = T.name === 'gallery' || T.name === 'floodlit', lamp = T.name === 'neon', pad = h * 0.08; d.fillStyle = led ? '#05080c' : lamp ? '#140b07' : T.name === 'skylight' ? '#20402c' : T.name === 'midcentury' ? '#1f3b33' : T.name === 'deco' ? '#0d0b09' : '#16100b'; d.fillRect(0, 0, w, h);
      const n = v.score.length, cell = Math.min((w * 0.46) / n, h * 0.62), x0 = pad * 1.5, y0 = (h - cell * 1.36) / 2;
      if (led || lamp) { bulbs(d, pad, h * 0.12, w * 0.45, h * 0.76, v.score, led ? 22 : 17, led ? '#ffd23f' : '#ffc35a', led ? '#11161c' : '#2c1a10', sans); bulbs(d, w * 0.5, h * 0.16, w * 0.47, h * 0.24, v.name.toUpperCase(), led ? 14 : 12, led ? '#ffffff' : '#ffe2a8', '', sans); bulbs(d, w * 0.5, h * 0.47, w * 0.47, h * 0.18, v.side.toUpperCase(), led ? 13 : 12, led ? '#6cc4ff' : '#ff9a4a', '', sans); bulbs(d, w * 0.5, h * 0.7, w * 0.47, h * 0.18, String(v.year), led ? 13 : 12, led ? '#6cc4ff' : '#ff9a4a', '', sans); return; }
      [...v.score].forEach((c, i) => { const x = x0 + i * cell, g = T.name === 'deco' ? ['#e6b85a', '#14110f'] : T.name === 'gaslight' ? ['#efe3c4', '#1a120c'] : ['#111310', '#ffffff']; d.fillStyle = g[0]; d.fillRect(x + 3, y0, cell - 6, cell * 1.36); d.fillStyle = 'rgba(0,0,0,.18)'; d.fillRect(x + 3, y0 + cell * 0.67, cell - 6, 3); d.fillStyle = g[1]; d.textAlign = 'center'; d.textBaseline = 'middle'; d.font = serif(cell * 1.15); d.fillText(c, x + cell / 2, y0 + cell * (c === '*' ? 0.95 : 0.73)); });
      const x = x0 + n * cell + w * 0.03, room = w - x - pad * 1.5; d.textAlign = 'left'; d.textBaseline = 'middle'; d.fillStyle = T.name === 'deco' ? '#f2d694' : '#f7efdb'; fit(d, v.name, room, h * 0.24, serif); d.fillText(v.name, x, h * 0.3); fit(d, v.side, room, h * 0.14, sans); d.fillText(v.side, x, h * 0.56); d.font = sans(h * 0.14); d.fillText(String(v.year), x, h * 0.75);
    },
    chords(d, w, h, v, T) {                                                        // who played whom, laid into the floor
      const dark = !['skylight', 'midcentury', 'gallery'].includes(T.name), c = w / 2, R = w * 0.355, n = v.sides.length, most = Math.max(...v.pairs.map((p) => p[2])), at = (i, r = R) => { const a = i / n * 2 * Math.PI - Math.PI / 2; return [c + r * Math.cos(a), c + r * Math.sin(a)]; };
      d.fillStyle = dark ? 'rgba(12,9,7,.82)' : 'rgba(250,247,240,.86)'; d.beginPath(); d.arc(c, c, w * 0.496, 0, 7); d.fill(); d.lineWidth = 7; d.strokeStyle = T.metal; d.stroke(); d.lineWidth = 2; d.beginPath(); d.arc(c, c, w * 0.475, 0, 7); d.stroke(); d.beginPath(); d.arc(c, c, R, 0, 7); d.globalAlpha = 0.5; d.stroke(); d.globalAlpha = 1;
      for (const [a, b, k] of [...v.pairs].reverse()) { const p = at(a), q = at(b); d.strokeStyle = dark ? '#f1ddb0' : '#4a3a2a'; d.globalAlpha = 0.28 + 0.62 * k / most; d.lineWidth = 2 + 26 * k / most; d.beginPath(); d.moveTo(...p); if (n > 3) d.quadraticCurveTo(c + (p[0] + q[0] - 2 * c) * 0.18, c + (p[1] + q[1] - 2 * c) * 0.18, ...q); else d.lineTo(...q); d.stroke(); } d.globalAlpha = 1;
      v.sides.forEach(([name, , fresh], i) => { const [x, y] = at(i), r = n > 9 ? 26 : 36; d.fillStyle = SIDE[name] || '#999'; d.beginPath(); d.arc(x, y, r, 0, 7); d.fill(); d.lineWidth = fresh ? 8 : 3; d.strokeStyle = fresh ? T.accent : dark ? '#f6ecd6' : '#fff'; d.stroke(); const [tx, ty] = at(i, w * 0.43); d.save(); d.translate(tx, ty); const up = Math.sin(i / n * 2 * Math.PI - Math.PI / 2); d.rotate((i / n) * 2 * Math.PI + (up > 0.25 ? Math.PI : 0)); d.fillStyle = dark ? '#f6ecd6' : '#2a211a'; d.textAlign = 'center'; d.textBaseline = 'middle'; fit(d, name, n > 9 ? 178 : 250, n > 9 ? 29 : 40, sans); d.fillText(name, 0, 0); d.restore(); });
    },
    seal(d, w, h, v) { const c = w / 2; d.fillStyle = 'rgba(13,19,34,.9)'; d.beginPath(); d.arc(c, c, w * 0.49, 0, 7); d.fill(); d.strokeStyle = '#e6b85a'; for (const [r, l] of [[0.488, 10], [0.45, 3], [0.2, 3]]) { d.lineWidth = l; d.beginPath(); d.arc(c, c, w * r, 0, 7); d.stroke(); } for (let i = 0; i < 24; i++) { const a = i / 24 * 2 * Math.PI, r = i % 2 ? 0.33 : 0.43; d.fillStyle = i % 2 ? '#8a6a30' : '#e6b85a'; d.beginPath(); d.moveTo(c + w * r * Math.sin(a), c + w * r * Math.cos(a)); d.lineTo(c + w * 0.205 * Math.sin(a - 0.09), c + w * 0.205 * Math.cos(a - 0.09)); d.lineTo(c + w * 0.205 * Math.sin(a + 0.09), c + w * 0.205 * Math.cos(a + 0.09)); d.fill(); } d.fillStyle = '#ffe6ad'; d.textAlign = 'center'; d.textBaseline = 'middle'; d.font = serif(76); d.fillText(v.tests.toLocaleString('en'), c, c - 88); d.font = sans(34); d.fillText('Tests', c, c - 32); d.font = serif(76); d.fillText(v.players.toLocaleString('en'), c, c + 42); d.font = sans(34); d.fillText('players', c, c + 98); },
  };

  // ---------- sky, and the ring round a chosen thing ----------
  const dusk = {value: 0}, px = {value: 1.4}, sky = mesh(new THREE.SphereGeometry(1, 24, 16), look(SKY_VERT, SKY_FRAG, {dusk}, {side: THREE.BackSide, depthWrite: false}), -9); sky.frustumCulled = false; world.add(sky);
  const roll = core.dice(1877), sp = [], sb = [], most = Math.max(...career.map((p) => p[2])); for (const p of career) { const y = roll(), a = 2 * Math.PI * roll(), r = Math.sqrt(1 - y * y); sp.push(r * Math.sin(a), y, r * Math.cos(a)); sb.push(Math.sqrt(p[2] / most)); }   // one star for every player
  const stars = new THREE.Points(new THREE.BufferGeometry().setAttribute('position', F(sp, 3)).setAttribute('big', F(sb, 1)), look(STAR_VERT, STAR_FRAG, {px, dusk}, {...glow})); stars.frustumCulled = false; stars.renderOrder = -8; world.add(stars);
  const ring = mesh(new THREE.PlaneGeometry(1, 1), look('varying vec2 vU; void main() { vU = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', RING_FRAG, {tint: {value: new THREE.Vector3(1, 0.8, 0.4)}}, {...glow, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4}), 4); ring.visible = false; world.add(ring);
  const plug = mesh(new THREE.PlaneGeometry(core.DOOR.w + 0.1, core.DOOR.h + 0.1), new THREE.MeshBasicMaterial({color: 0x000000}), 0); plug.visible = false; world.add(plug);

  // ---------- which spaces can be seen ----------
  const hull = new THREE.Frustum(), hullM = new THREE.Matrix4(), doorBox = new THREE.Box3();
  function seen(view) {
    const i = plan.spaces.indexOf(core.at(plan, view.z)), list = [i]; hull.setFromProjectionMatrix(hullM.multiplyMatrices(lens.projectionMatrix, lens.matrixWorldInverse));
    const door = (z) => { doorBox.min.set(-core.DOOR.w / 2, 0, z - core.DOOR.deep); doorBox.max.set(core.DOOR.w / 2, core.DOOR.h, z); return hull.intersectsBox(doorBox); }, ahead = phone ? 3 : 4;
    for (let k = i; k < Math.min(plan.spaces.length - 1, i + ahead) && door(plan.spaces[k].z1); k++) list.push(k + 1);
    for (let k = i; k > Math.max(0, i - 2) && door(plan.spaces[k].z0 + core.DOOR.deep); k--) list.push(k - 1);
    return list;
  }
  const P = new THREE.Vector3();
  function draw(view) {
    const cp = Math.cos(view.pitch), f = [Math.sin(view.yaw) * cp, Math.sin(view.pitch), -Math.cos(view.yaw) * cp];
    lens.fov = core.fov(size[0] / size[1]); lens.aspect = size[0] / size[1];
    if (shift) lens.setViewOffset(size[0], size[1], shift, 0, size[0], size[1]); else lens.clearViewOffset();
    lens.updateProjectionMatrix(); lens.up.set(0, 1, 0); lens.position.set(view.x, view.y, view.z); lens.lookAt(view.x + f[0], view.y + f[1], view.z + f[2]); lens.updateMatrixWorld();
    const list = seen(view), up = []; let missing = null;
    for (const i of list) { if (rooms[i]) up.push(rooms[i]); else if (i === list[0] && raise(i)) up.push(rooms[i]); else if (missing === null) missing = i; }
    rooms.forEach((r) => { if (r) r.group.visible = up.includes(r); });
    // A room that isn't ready yet is a glow in the doorway
    plug.visible = missing !== null;
    if (plug.visible) { const s = plan.spaces[missing], on = s.z0 < view.z, c = maker.lookOf(s).haze || [0.02, 0.02, 0.02]; plug.position.set(0, core.DOOR.h / 2, on ? s.z0 + 0.02 : s.z1 - 0.02); plug.rotation.y = on ? 0 : Math.PI; plug.updateMatrix(); plug.material.color.setRGB(...c.map((x) => Math.min(1, x * 2 + 0.02))); }
    for (const r of up) {                                                          // the eight lamps nearest the visitor do the shining
      const near = r.b.lamps.map((l) => ({l, d: (l.p[0] - view.x) ** 2 + (l.p[2] - view.z) ** 2})).sort((a, b) => a.d - b.d).slice(0, 8);
      r.lampP.forEach((q, k) => { if (near[k]) { q.set(...near[k].l.p); r.lampC[k].set(...near[k].l.c); } else { q.set(0, -50, 0); r.lampC[k].set(0, 0, 0); } });
    }
    const night = up.map((r) => r.b.night).find(Boolean); sky.visible = stars.visible = !!night; dusk.value = night && night.dusk ? 1 : 0;
    // The reflection: the same rooms from below the floor
    const wet = polish && up.some((r) => r.tone[3] > 0.2 && r.tone[4] !== 'carpet'); mirrored.value = wet ? 1 : 0;
    if (wet) {
      under.fov = lens.fov; under.aspect = lens.aspect; under.up.set(0, -1, 0); under.position.set(view.x, -view.y, view.z); under.lookAt(P.set(view.x + f[0], -view.y - f[1], view.z + f[2]));
      if (shift) under.setViewOffset(size[0], size[1], -shift, 0, size[0], size[1]); else under.clearViewOffset();
      under.updateProjectionMatrix(); under.updateMatrixWorld(); through.value.multiplyMatrices(under.projectionMatrix, under.matrixWorldInverse);
      for (const r of up) r.ground.visible = false; const was = ring.visible; ring.visible = false; mirrored.value = 0;
      gl.setRenderTarget(target); gl.render(world, under); gl.setRenderTarget(null);
      for (const r of up) r.ground.visible = true; ring.visible = was; mirrored.value = 1;
    }
    gl.render(world, lens); frames++;
    return missing === null;
  }
  return {
    resize(w, h, ratio) { size = [Math.max(1, w), Math.max(1, h), Math.min(phone ? 1.6 : 2, ratio || 1)]; gl.setPixelRatio(size[2]); gl.setSize(size[0], size[1], false); px.value = 1.3 * size[2]; const k = (phone ? 0.42 : 0.6) * size[2]; target.setSize(Math.max(2, Math.round(size[0] * k)), Math.max(2, Math.round(size[1] * k))); },
    draw, raise, load, marks,
    ready: (i) => !!rooms[i],
    next() { for (let d = 0; d < rooms.length; d++) if (!rooms[d]) return d; return -1; },
    slide(px_) { shift = px_; },                                                   // moves the middle of the picture, to make room for the card
    choose(m) {                                                                    // a ring round a star, a stud, or the foot of an exhibit
      ring.visible = !!m; if (!m) return;
      if (m.foot) { ring.position.set(m.x, 0.02, m.z); ring.rotation.set(-Math.PI / 2, 0, 0); ring.scale.setScalar(2.6 * (m.foot + 0.25)); } else { ring.position.set(m.x + (m.x < 0 ? 0.13 : -0.13), m.y, m.z); ring.rotation.set(0, m.x < 0 ? Math.PI / 2 : -Math.PI / 2, 0); ring.scale.setScalar(2 * m.r + 0.26); }
      ring.updateMatrix();
    },
    plain() { polish = false; },                                                   // no reflections, for a slow graphics card
    slow() { return polish; },
    frames: () => frames, seen, lens,
  };
}
