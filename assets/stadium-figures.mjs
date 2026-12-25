// Cricketers as sets of points: a pose says where hips, chest, head, hands and feet are, and limbs() works out elbows and knees.
// No drawing in here. A figure stands at the origin facing +z, its left is +x, and it is 1.8 m tall.
const POINTS = ['hip', 'chest', 'head', 'hl', 'hr', 'fl', 'fr', 'bat'];
const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
export function blend(p, q, t) { const o = {}; for (const k of POINTS) o[k] = mix(p[k], q[k], t); return o; }
const pose = (hip, chest, head, hl, hr, fl, fr, bat) => ({hip, chest, head, hl, hr, fl, fr, bat: bat || [0, -1, 0.1]});

export const STAND = pose([0, 0.93, 0], [0, 1.42, 0], [0, 1.69, 0.03], [0.29, 0.86, 0.06], [-0.29, 0.86, 0.06], [0.13, 0, 0], [-0.13, 0, 0]);
export const READY = pose([0, 0.74, -0.14], [0, 1.14, 0.16], [0, 1.38, 0.3], [0.2, 0.66, 0.42], [-0.2, 0.66, 0.42], [0.3, 0, 0], [-0.3, 0, 0]);
export const KEEP = pose([0, 0.46, -0.16], [0, 0.9, 0.1], [0, 1.16, 0.22], [0.09, 0.42, 0.46], [-0.09, 0.42, 0.46], [0.3, 0, 0], [-0.3, 0, 0]);
export const CATCH = pose([0, 0.85, -0.03], [0, 1.33, 0], [0, 1.6, -0.04], [0.07, 1.5, 0.38], [-0.07, 1.5, 0.38], [0.24, 0, 0.05], [-0.24, 0, -0.08]);
export const PICK = pose([0, 0.5, -0.2], [0, 0.68, 0.3], [0, 0.82, 0.53], [0.08, 0.14, 0.5], [-0.08, 0.14, 0.5], [0.22, 0, 0.12], [-0.2, 0, -0.25]);
export const THROW = pose([0, 0.9, 0], [0, 1.4, 0.1], [0, 1.66, 0.16], [0.42, 1.2, 0.3], [-0.24, 1.95, 0.28], [0.14, 0, 0.38], [-0.16, 0, -0.32]);
export const CHEER = pose([0, 0.95, 0], [0, 1.45, -0.02], [0, 1.72, -0.04], [0.38, 2.02, 0.08], [-0.38, 2.02, 0.08], [0.17, 0, 0], [-0.17, 0, 0]);
// umpires
export const OUT = pose([0, 0.93, 0], [0, 1.42, 0], [0, 1.69, 0.03], [0.29, 0.86, 0.06], [-0.26, 2.02, 0.18], [0.13, 0, 0], [-0.13, 0, 0]);
export const SIX = pose([0, 0.93, 0], [0, 1.42, 0], [0, 1.69, 0], [0.3, 2.02, 0.06], [-0.3, 2.02, 0.06], [0.13, 0, 0], [-0.13, 0, 0]);
export const WIDE = pose([0, 0.93, 0], [0, 1.42, 0], [0, 1.69, 0], [0.84, 1.42, 0.04], [-0.84, 1.42, 0.04], [0.13, 0, 0], [-0.13, 0, 0]);
export const four = (t) => { const s = Math.sin(t * 7); return {...STAND, hr: [-0.14 + 0.26 * s, 1.2 + 0.07 * Math.abs(s), 0.46]}; };

export function run(phase, effort = 1) {
  const s = Math.sin(phase), c = Math.cos(phase), e = effort;
  return pose([0, 0.88 + 0.05 * Math.abs(c), 0], [0, 1.36 + 0.05 * Math.abs(c), 0.13 * e], [0, 1.62 + 0.05 * Math.abs(c), 0.2 * e],
    [0.26, 1.02 + 0.12 * Math.max(-s, 0), 0.1 - 0.36 * s * e], [-0.26, 1.02 + 0.12 * Math.max(s, 0), 0.1 + 0.36 * s * e],
    [0.1, 0.36 * e * Math.max(c, 0), 0.46 * s * e], [-0.1, 0.36 * e * Math.max(-c, 0), -0.46 * s * e], [0.2, -0.5, 0.85]);
}
// Poses at times: [[time, pose], ...]
export function through(keys, t) {
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) if (t < keys[i][0]) { const u = (t - keys[i - 1][0]) / (keys[i][0] - keys[i - 1][0]); return blend(keys[i - 1][1], keys[i][1], u * u * (3 - 2 * u)); }
  return keys[keys.length - 1][1];
}
// The bowler's last strides. 0 is the moment the ball leaves his right hand.
const GATHER = pose([0, 1.02, 0], [0, 1.5, -0.04], [0, 1.77, 0.02], [0.12, 1.75, 0.3], [-0.12, 1.45, 0.24], [0.1, 0.42, 0.24], [-0.1, 0.12, -0.1]);
const STRIDE = pose([0, 0.92, 0], [0.02, 1.4, -0.1], [0.04, 1.67, -0.04], [0.2, 1.86, 0.4], [-0.3, 0.98, -0.5], [0.1, 0.14, 0.62], [-0.12, 0, -0.42]);
const RELEASE = pose([0, 0.92, 0.12], [0.06, 1.4, 0.24], [0.12, 1.66, 0.32], [0.3, 1.02, 0.12], [-0.1, 2.0, 0.36], [0.08, 0, 0.5], [-0.12, 0.05, -0.5]);
const FOLLOW = pose([0, 0.84, 0.2], [0.08, 1.2, 0.52], [0.1, 1.38, 0.72], [0.42, 0.98, 0.1], [0.26, 0.68, 0.66], [0.1, 0, 0.3], [-0.12, 0.4, -0.35]);
export const BOWL = [[-0.42, GATHER], [-0.17, STRIDE], [0, RELEASE], [0.2, FOLLOW], [0.55, READY]];

// The batter stands side-on: the bowler is on his left (+x) and the ball passes in front of him (+z). `bat` is the way the blade points.
export const STANCE = pose([0, 0.83, -0.08], [0.03, 1.26, 0.1], [0.12, 1.52, 0.17], [-0.03, 0.86, 0.34], [-0.08, 0.76, 0.35], [0.24, 0, 0], [-0.24, 0, 0], [-0.18, -0.97, 0.12]);
const LIFT = pose([-0.05, 0.85, -0.08], [-0.03, 1.29, 0.08], [0.1, 1.55, 0.15], [-0.3, 1.2, 0.26], [-0.4, 1.14, 0.24], [0.3, 0.05, 0.02], [-0.26, 0, 0], [-0.62, 0.78, 0]);
const DRIVE = pose([0.16, 0.76, 0.02], [0.24, 1.18, 0.2], [0.3, 1.43, 0.3], [0.3, 0.98, 0.46], [0.25, 0.88, 0.47], [0.62, 0, 0.16], [-0.3, 0, 0], [-0.12, -0.98, 0.1]);
const DRIVEN = pose([0.18, 0.84, 0.02], [0.26, 1.3, 0.12], [0.32, 1.56, 0.2], [0.44, 1.62, 0.24], [0.36, 1.56, 0.32], [0.62, 0, 0.16], [-0.3, 0.05, 0], [-0.35, 0.72, -0.6]);
const PULL = pose([0, 0.84, -0.04], [0.04, 1.32, 0.08], [0.12, 1.58, 0.16], [0.14, 1.1, 0.46], [0.06, 1.08, 0.48], [0.36, 0, -0.06], [-0.3, 0, 0.04], [0.12, -0.24, 0.96]);
const PULLED = pose([0, 0.88, -0.04], [0.06, 1.36, 0.02], [0.14, 1.62, 0.1], [0.34, 1.5, -0.12], [0.36, 1.46, 0.02], [0.34, 0, -0.16], [-0.3, 0.04, 0.06], [-0.4, 0.42, -0.8]);
const BLOCK = pose([0.12, 0.76, 0], [0.2, 1.16, 0.22], [0.28, 1.4, 0.34], [0.22, 0.96, 0.44], [0.17, 0.84, 0.46], [0.5, 0, 0.14], [-0.28, 0, 0], [-0.3, -0.95, 0.04]);
// kind: 'drive' | 'pull' | 'block' | 'leave'; contact is when bat meets ball, 0 is the release.
export function batting(kind, contact) {
  const hit = {drive: DRIVE, pull: PULL, block: BLOCK, leave: LIFT}[kind], end = {drive: DRIVEN, pull: PULLED, block: BLOCK, leave: LIFT}[kind];
  return [[-0.1, STANCE], [contact - 0.24, LIFT], [contact, hit], [contact + 0.24, end], [contact + 0.85, end], [contact + 1.2, STANCE]];
}

// The same when the moment isn't known until he swings: bat up as the ball comes, then down. `down` is how long that takes; swung is null until he does.
export function facing(kind, arrive, swung, down) {
  const wait = [[-0.1, STANCE], [arrive - 0.45, LIFT]];
  if (swung == null) return kind === 'leave' ? [...wait, [arrive + 0.7, LIFT], [arrive + 1.1, STANCE]] : wait;
  const [hit, end] = {drive: [DRIVE, DRIVEN], pull: [PULL, PULLED]}[kind];
  return [[swung, through(wait, swung)], [swung + down, hit], [swung + down + 0.22, end], [swung + down + 0.85, end], [swung + down + 1.2, STANCE]];
}

// Middle joint of a two-part limb from a to b, bending towards `way`.
export function joint(a, b, upper, lower, way) {
  const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], len = Math.max(Math.hypot(...d), 1e-6), l = Math.min(len, (upper + lower) * 0.999);
  const u = d.map((v) => v / len), along = (upper * upper - lower * lower + l * l) / (2 * l), out = Math.sqrt(Math.max(upper * upper - along * along, 0));
  const dot = way[0] * u[0] + way[1] * u[1] + way[2] * u[2], w = way.map((v, i) => v - dot * u[i]), n = Math.hypot(...w) || 1;
  const k = len > l ? len / l : 1;                                          // out of reach: the limb stretches rather than comes apart
  return a.map((v, i) => v + u[i] * along * k + (w[i] / n) * out);
}
export function limbs(p) {
  const side = [1, -1], sh = side.map((s) => [p.chest[0] + s * 0.21, p.chest[1], p.chest[2]]), hip = side.map((s) => [p.hip[0] + s * 0.1, p.hip[1], p.hip[2]]);
  const hand = [p.hl, p.hr], foot = [p.fl, p.fr].map((f) => [f[0], f[1] + 0.08, f[2]]);
  return {shoulders: sh, hips: hip, hands: hand, feet: foot, elbows: side.map((s, i) => joint(sh[i], hand[i], 0.31, 0.3, [s * 0.5, -0.5, -1])),
    knees: side.map((s, i) => joint(hip[i], foot[i], 0.46, 0.46, [s * 0.15, 0, 1]))};
}
