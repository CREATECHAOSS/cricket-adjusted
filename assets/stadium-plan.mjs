// What happens on the field for one delivery: where the ball goes, who fields it, how far the batters run. No drawing in here, so
// scripts/test_stadium.mjs can check it. assets/stadium.mjs draws it.
//
// Only the result of a ball is real (or comes from the match engine). Where it was hit, who fielded it and how a man was out are
// invented to fit that result: the data records none of them ball by ball.
//
// Metres. The striker's stumps are at z = +10, the bowler's at z = -10, so the bowler runs towards +z. A right-hander's off side is +x.
export const ROPE = 66, STUMPS = 10.06, CREASE = 8.8;
export const KEEPER = 9, BOWLER = 10;
// Nine fielders, then the keeper and the bowler.
export const FIELD = [[26, 9], [24, -13], [9, -31], [-10, -31], [-26, -6], [-60, 17], [-33, 50], [37, 47], [-26, -56], [0.4, 21], [0.8, -9]];

// The bowl of seats: height at a distance from the middle. Two tiers with a gap between them.
export const TIERS = [[72, 2.2, 88, 13], [91, 17, 109, 32]];
export function seatHeight(r) {
  const [a, b] = TIERS, t = r < a[2] ? a : b, q = Math.min(Math.max((r - t[0]) / (t[2] - t[0]), 0), 1);
  return t[1] + q * (t[3] - t[1]);
}
const lerp = (a, b, t) => a + (b - a) * t;
export const gap = (a, b) => Math.hypot(a[0] - b[0], a[a.length - 1] - b[b.length - 1]);
// How far from p to a circle of radius r round the middle, going in direction d.
export function toCircle(p, d, r) {
  const b = p[0] * d[0] + p[2] * d[1], c = p[0] ** 2 + p[2] ** 2 - r * r;
  return -b + Math.sqrt(Math.max(b * b - c, 0));
}

// e: {kind: run|wide|noball|bye|wicket|runout, bat, runs}, plus how: bowled|lbw|caught for a wicket if it is known. Returns {segs, contact, chaser, chase, runs, out, over, end}: segs is the
// ball's path from the bowler's hand as arcs {a, b, h, d, slow}; times are seconds after release.
export function plan(e, rng, spin) {
  const between = (a, b) => a + (b - a) * rng(), pick = (l) => l[Math.floor(rng() * l.length)];
  const segs = [], add = (b, h, d, slow) => { segs.push({a: segs.length ? segs[segs.length - 1].b : [-0.83, 2.62, -8.6], b, h, d, slow: !!slow}); };
  const time = () => segs.reduce((s, x) => s + x.d, 0);
  const out = {segs, contact: null, chaser: -1, chase: null, runs: 0, out: null, over: false, end: 0};
  const wide = e.kind === 'wide', line = wide ? pick([-1, 1]) * between(1.25, 1.6) : between(-0.25, 0.3), pace = spin ? 1.5 : 1;
  const bounce = spin ? between(3.6, 6) : between(1.5, 6.5);
  add([line * 0.7, 0.1, bounce], 0.25, 0.5 * pace);
  const how = e.kind !== 'wicket' ? null : e.how ? e.how : rng() < 0.27 ? 'bowled' : rng() < 0.1 ? 'lbw' : 'caught';
  const angle = (l) => { const a = pick(l) + between(-0.2, 0.2); return [Math.sin(a), Math.cos(a)]; };
  const all = [0.75, 1.35, 1.75, 2.2, 2.7, 3.5, 4.1, 4.5, 4.9, 5.5];        // round the ground from fine third to fine leg
  const front = [1.9, 2.3, 2.8, 3.4, 3.9, 4.4, 4.8];
  const field = (p, from, late) => {                                        // the nearest man goes after it
    let best = 0;
    for (let i = 1; i < KEEPER; i++) if (gap(FIELD[i], p) < gap(FIELD[best], p)) best = i;
    const f = FIELD[best], t = late ? Math.max(1 - late / Math.max(gap(f, p), 0.1), 0) : 1;
    const at = [lerp(f[0], p[0], t), lerp(f[1], p[2], t)], in_ = Math.min(1, (ROPE - 1.5) / Math.hypot(...at));                  // stops inside the rope
    out.chaser = best; out.chase = {from, to: time(), at: [at[0] * in_, at[1] * in_]};
  };
  const throwIn = (end) => { add([0, 0.9, end], 2.6, 0.5 + Math.abs(segs[segs.length - 1].b[2] - end) / 60); };
  const through = (rows) => { add([line, between(0.7, 1.1), CREASE + 0.4], 0.05, 0.28 * pace); if (rows) add([FIELD[KEEPER][0], 0.9, FIELD[KEEPER][1] - 0.5], 0.3, 0.4 * pace); };

  if (wide || e.kind === 'bye') {                                           // past the bat
    const n = e.runs - (wide ? 1 : 0);
    through(!n);
    if (n >= 4) { const d = angle([-0.25, 0.25]), p = segs[segs.length - 1].b, r = toCircle(p, d, ROPE + 2.5); add([p[0] + d[0] * r, 0.12, p[2] + d[1] * r], 0.4, 1.7, true); out.over = true; field(segs[segs.length - 1].b, time() - 1.7, 5); }
    else if (n) { const d = angle([-0.5, 0.5]), p = segs[segs.length - 1].b, r = between(14, 24) + 8 * n; add([p[0] + d[0] * r, 0.12, p[2] + d[1] * r], 0.3, 1.5, true); field(segs[segs.length - 1].b, time() - 1.5); out.runs = n; throwIn(STUMPS); }
  } else if (how === 'bowled') {
    add([line * 0.4, 0.5, STUMPS], 0.05, 0.32 * pace);
    out.out = {how, at: time(), end: 1};
    add([line * 2 + 0.6, 0.1, STUMPS + 5], 0.5, 0.6, true);
  } else if (how === 'lbw') {
    add([line * 0.3, 0.55, CREASE], 0.03, 0.28 * pace);
    out.out = {how, at: time(), end: 0};
    add([line + 1.6, 0.1, CREASE - 1.2], 0.2, 0.5, true);
  } else {
    const dot = e.kind === 'run' && !e.bat, r = rng();
    if (dot && r < 0.3) through(true);                                      // played and missed, or left alone
    else {
      add([line, between(0.55, 0.95), CREASE - 0.3], 0.03, 0.28 * pace);
      out.contact = time();
      const from = segs[segs.length - 1].b, hit = (d, r_, y) => [from[0] + d[0] * r_, y, from[2] + d[1] * r_];
      if (how === 'caught') {
        const edge = rng() < 0.28, i = edge ? KEEPER : pick([0, 1, 2, 3, 4, 5, 6, 7, 8]), f = FIELD[i], away = edge || i < 5 ? 0 : between(2, 6), a = between(0, 6.28);
        const at = [f[0] + Math.sin(a) * away, edge ? 1.1 : 1.9, f[1] + Math.cos(a) * away - (edge ? 0.5 : 0)], in_ = Math.min(1, (ROPE - 2) / Math.hypot(at[0], at[2]));
        at[0] *= in_; at[2] *= in_;                                         // caught inside the rope
        const far = gap(from, at);
        out.chaser = i;
        add(at, edge ? 0.2 : i < 5 ? between(1, 7) : between(14, 22), edge ? 0.42 : i < 5 ? 0.5 + far / 30 : between(2.3, 2.9));
        out.chase = {from: out.contact, to: time() - 0.1, at: [at[0], at[2]]};
        out.out = {how, at: time(), end: 0};
      } else if (e.kind === 'runout') {
        const end = pick([1, -1]);
        add(hit(angle(all), between(20, 30), 0.12), 0.3, 1.1, true);
        field(segs[segs.length - 1].b, out.contact);
        out.runs = Math.max(e.bat, 0) + 1;
        add([0, 0.5, end * STUMPS], 1.6, 0.75);
        out.out = {how: 'runout', at: time(), end};
      } else if (e.bat >= 6) {
        const d = angle(all.slice(2, 9)), far = between(76, 103), rr = far > 87 && far < 92 ? 94 : far, reach = toCircle(from, d, rr);
        add(hit(d, reach, seatHeight(rr) + 0.9), between(17, 27), between(2.7, 3.3));
        out.over = true;
        field(hit(d, toCircle(from, d, ROPE - 3), 0), out.contact);
      } else if (e.bat === 4) {
        const d = angle(all), rope = toCircle(from, d, ROPE);
        if (rng() < 0.35) { add(hit(d, rope - between(5, 14), 0.1), between(7, 13), between(1.5, 1.9)); add(hit(d, rope + 2.5, 0.12), 1.2, 0.5, true); }
        else { add(hit(d, 5, 0.1), 0.15, 0.14); add(hit(d, rope + 2.5, 0.12), 0, between(1.6, 2.1), true); }
        out.over = true;
        field(segs[segs.length - 1].b, out.contact, between(3, 9));
      } else {
        const n = Math.min(e.bat, 3), d = angle(n || r > 0.6 ? all : front);
        const want = [r < 0.55 ? between(2, 6) : between(15, 24), between(27, 45), between(44, 56), 60][n], reach = Math.min(want, toCircle(from, d, ROPE - 2.5));
        add(hit(d, reach, 0.12), n ? between(0.2, 1.6) : 0.15, 0.5 + reach / (n > 1 ? 26 : 31), true);
        if (reach > 8) field(segs[segs.length - 1].b, out.contact); else { out.chaser = BOWLER; out.chase = {from: out.contact, to: time() + 0.4, at: [segs[segs.length - 1].b[0], segs[segs.length - 1].b[2] - 0.6]}; }
        out.runs = e.bat;
        if (n) throwIn(rng() < 0.7 ? STUMPS : -STUMPS);
      }
    }
  }
  out.end = Math.max(time(), out.runs * 1.25 + (out.contact || 0.8)) + (out.out || out.over ? 1.5 : 0.35);
  return out;
}

// ---------- a ball someone is facing (assets/last-over-core.js) ----------
// d: {line, bounce, arrive, turn, wide, toss}. A full toss never lands. The path if nobody touches it: to the bat, then through to the keeper. `arrive` is when it gets to the bat.
const HAND = [-0.83, 2.62, -8.6];
export function approach(d) {
  const drop = [d.line - (d.turn || 0) - (d.wide ? 0 : d.line * 0.25), d.toss ? 1 : 0.1, d.bounce], bat = [d.line, d.length === 'short' ? 1.15 : d.length === 'yorker' ? 0.28 : 0.75, CREASE - 0.3], share = Math.min(Math.max((d.bounce - HAND[2]) / (bat[2] - HAND[2]), 0.4), 0.94);
  return {segs: [{a: HAND, b: drop, h: 0.25, d: d.arrive * share}, {a: drop, b: bat, h: 0.05, d: d.arrive * (1 - share)}, {a: bat, b: [FIELD[KEEPER][0], 0.9, FIELD[KEEPER][1] - 0.5], h: 0.3, d: 0.5}],
    contact: d.arrive, chaser: -1, chase: null, runs: 0, out: null, over: false, end: d.arrive + 1.1};
}
// The rest of it once the shot is decided. o is what hit() returned, `when` the moment bat meets ball (or would have).
export function struck(d, o, when) {
  const p = approach(d), at = ballAt(p.segs, when), segs = [{...p.segs[0]}], add = (b, h, t, slow) => segs.push({a: segs[segs.length - 1].b, b, h, d: Math.max(t, 0.05), slow: !!slow}), time = () => segs.reduce((s, x) => s + x.d, 0);
  const out = {segs, contact: null, chaser: -1, chase: null, runs: o.bat, out: null, over: o.bat >= 4, end: 0};
  segs.push({...p.segs[1]});
  if (!o.path) {                                                            // no bat on it
    if (o.how === 'bowled') { add([d.line * 0.5, 0.45, STUMPS], 0.03, 0.08); out.out = {how: 'bowled', at: time(), end: 1}; add([d.line * 2 + 0.7, 0.1, STUMPS + 5], 0.5, 0.6, true); }
    else if (o.how === 'lbw') { add([d.line * 0.7, 0.5, CREASE + 0.1], 0.02, 0.05); out.out = {how: 'lbw', at: time(), end: 0}; add([d.line + 1.5, 0.1, CREASE - 1.3], 0.2, 0.5, true); }
    else segs.push(p.segs[2]);
    out.end = time() + (out.out ? 1.5 : 0.5);
    return out;
  }
  if (when > d.arrive + 0.01) add(at, 0, when - d.arrive);
  out.contact = time();
  const from = segs[segs.length - 1].b, dir = [Math.sin(o.path.a), Math.cos(o.path.a)], to = (x, y) => [dir[0] * x, y, CREASE - 0.3 + dir[1] * x];
  const chase = (late) => { out.chaser = o.by; const k = Math.min(1, (ROPE - 1.2) / Math.hypot(...o.at)); out.chase = {from: out.contact, to: late || time(), at: [o.at[0] * k, o.at[1] * k]}; };
  const throwIn = (end) => add([0, 0.9, end], 2.6, 0.5 + Math.abs(segs[segs.length - 1].b[2] - end) / 60);
  if (o.how === 'caught') {
    const keeper = o.by === KEEPER;
    add([o.at[0], keeper ? 1.1 : 1.9, o.at[1] - (keeper ? 0.5 : 0)], o.path.peak, o.t);
    chase(time() - 0.1);
    out.out = {how: 'caught', at: time(), end: 0};
  } else if (o.bat === 6) {
    const r = Math.min(Math.max(Math.hypot(...[0, 2].map((i) => to(o.path.x, 0)[i])) + 6, 76), 104), rr = r > 87 && r < 92 ? 94 : r;
    add(to(toCircle(from, dir, rr), seatHeight(rr) + 0.9), o.path.peak, o.t);
  } else if (o.bat === 4) {
    const rope = toCircle(from, dir, ROPE);
    if (o.air) { add(to(Math.min(o.path.x, rope - 1), 0.1), o.path.peak, o.t - 0.4); add(to(rope + 2.5, 0.12), 0.8, 0.4, true); }
    else { add(to(5, 0.1), 0.15, 0.14); add(to(rope + 2.5, 0.12), 0, Math.min(Math.max(o.t, 1.6), 3.2), true); }
  } else {
    if (o.air) { add(to(o.path.x, 0.12), o.path.peak, 1.1 + o.path.x / 34); if (Math.hypot(o.at[0] - to(o.path.x, 0)[0], o.at[1] - to(o.path.x, 0)[2]) > 1) add([o.at[0], 0.12, o.at[1]], 0.6, 0.6, true); }
    else add([o.at[0], 0.12, o.at[1]], 0.15, o.t, true);
    chase();
    if (o.kind === 'runout') { out.runs = o.bat + 1; throwIn(o.end * STUMPS); out.out = {how: 'runout', at: time(), end: o.end}; } else if (o.bat) throwIn(o.at[1] < -4 ? -STUMPS : STUMPS);
  }
  if (out.over) {                                                           // the nearest man gives chase, and doesn't get there
    const men = d.field || FIELD, last = segs[segs.length - 1].b, k = (ROPE - 2) / Math.hypot(last[0], last[2]), p2 = [last[0] * k, last[2] * k];
    let best = 0;
    for (let i = 1; i < KEEPER; i++) if (gap(men[i], p2) < gap(men[best], p2)) best = i;
    const t = Math.max(1 - 4 / Math.max(gap(men[best], p2), 0.1), 0);
    out.chaser = best; out.chase = {from: out.contact, to: time(), at: [lerp(men[best][0], p2[0], t), lerp(men[best][1], p2[1], t)]};
  }
  out.end = Math.max(time(), out.runs * 1.25 + out.contact) + (out.out || out.over ? 1.5 : 0.35);
  return out;
}

// Where the ball is t seconds after release.
export function ballAt(segs, t) {
  for (const s of segs) {
    if (t <= s.d) {
      const u = Math.max(t / s.d, 0), q = s.slow ? 1 - (1 - u) ** 1.7 : u;
      return [lerp(s.a[0], s.b[0], q), lerp(s.a[1], s.b[1], q) + 4 * s.h * q * (1 - q), lerp(s.a[2], s.b[2], q)];
    }
    t -= s.d;
  }
  return segs[segs.length - 1].b.slice();
}
